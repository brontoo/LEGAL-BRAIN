"""Per-connector durable discovery, cursor staging and deny-first processing."""

import hashlib
from datetime import UTC, datetime
from uuid import uuid4

from .legal import CATEGORIES, metadata, passages
from .parser import ParseError, parse, safe_filename
from .provider import DriveAPI, FOLDER, LIMIT, SHORTCUT, ProviderError


def active_principals(records, now=None):
    """Only explicit, unexpired named individuals qualify. Mapping remains separate."""
    now = now or datetime.now(UTC)
    labels = {}
    for item in records:
        if item.get("deleted") or item.get("type") != "user" or item.get("role") not in {
            "reader", "writer", "owner", "commenter", "organizer", "fileOrganizer"
        }:
            continue
        label = item.get("emailAddress")
        expiration = item.get("expirationTime")
        expires_at = None
        if expiration:
            try:
                expires_at = datetime.fromisoformat(expiration.replace("Z", "+00:00"))
                if expires_at <= now:
                    continue
            except (TypeError, ValueError, AttributeError):
                continue
        if isinstance(label, str) and len(label) <= 254 and label.count("@") == 1:
            key = label.strip().lower()
            lower = [value for value in (labels.get(key), expires_at) if value is not None]
            labels[key] = min(lower) if lower else None
    return labels


def approved_path(provider, file, roots, drive):
    if file.mime in (SHORTCUT, FOLDER):
        raise ProviderError("unsupported_source")
    names = [file.name]
    visited = {file.id}
    while file.drive == drive and len(file.parents) == 1 and len(visited) < 32:
        parent_id = file.parents[0]
        if parent_id in visited:
            break
        visited.add(parent_id)
        file = provider.info(parent_id)
        if file.mime != FOLDER or file.drive != drive:
            break
        names.append(file.name)
        if file.id in roots:
            return file.id, list(reversed(names))
    raise ProviderError("out_of_scope")


class Synchronizer:
    """A read-only worker with short database transactions and a per-connector lease."""

    def __init__(self, connection, provider, connector, *, parser=parse, scanner=None, fixture_encoder=None):
        from .fixture import FixtureDrive

        if isinstance(provider, FixtureDrive):
            self.mode = ("fixture", "fixture")
        elif isinstance(provider, DriveAPI) and scanner is not None and fixture_encoder is None:
            self.mode = ("google_drive", "active")
        else:
            raise ProviderError("approved_provider_and_scanner_required")
        self.conn = connection
        self.provider = provider
        self.connector = connector
        self.parser = parser
        self.scanner = scanner
        self.fixture_encoder = fixture_encoder

    def connector_state(self, *, lock=False):
        query = "select * from legal_brain.knowledge_connectors where id=%s"
        row = self.conn.execute(query + (" for share" if lock else ""), (self.connector,)).fetchone()
        if not row or (row["provider"], row["state"]) != self.mode:
            raise ProviderError("connector_disconnected")
        if self.mode[0] == "google_drive" and row["drive_id"] != self.provider.drive:
            raise ProviderError("wrong_drive")
        return row

    def run(self, *, pages=30, jobs=100, reconcile=False):
        lock = str(self.connector)
        if not self.conn.execute("select pg_try_advisory_lock(hashtextextended(%s,33)) as acquired",
                                 (lock,)).fetchone()["acquired"]:
            raise ProviderError("connector_busy", retry=True)
        try:
            return self._run(pages, jobs, reconcile)
        finally:
            self.conn.execute("select pg_advisory_unlock(hashtextextended(%s,33))", (lock,))

    def _run(self, pages, jobs, reconcile):
        config = self.connector_state()
        roots = {row["external_id"]: row["category"] for row in self.conn.execute(
            "select external_id,category from legal_brain.knowledge_roots where connector_id=%s", (self.connector,))}
        if not roots:
            raise ProviderError("approved_roots_required")
        if not config["cursor"] or reconcile:
            self.discover(config, roots)
        for _ in range(pages):
            config = self.connector_state()
            try:
                feed = self.provider.changes(config["cursor"])
            except ProviderError as exc:
                if exc.reason == "cursor_expired":
                    self.discover(config, roots)
                    continue
                if exc.reason == "unreachable":
                    self.disconnect()
                raise
            if any(change.reconcile or not change.id for change in feed.changes):
                self.discover(config, roots)
                continue
            with self.conn.transaction():
                for change in feed.changes:
                    self.stage(change.id, change.removed)
                self.conn.execute("update legal_brain.knowledge_connectors set cursor=%s where id=%s",
                                  (feed.next_cursor, self.connector))
            if not feed.more:
                break
            if feed.next_cursor == config["cursor"]:
                raise ProviderError("change_pagination_loop")
        else:
            return {"status": "feed_pending", "processed": 0}

        if self.mode[0] == "google_drive":
            # Refresh expiring ACLs even when Drive produces no event. Expired
            # records remain invisible while the bounded queue catches up.
            with self.conn.transaction():
                for row in self.conn.execute("""
                    select s.external_id from legal_brain.knowledge_sources s
                    where s.connector_id=%s and s.state='ready'
                      and s.permission_checked_at<statement_timestamp()-interval '8 minutes'
                    order by s.permission_checked_at limit %s
                """, (self.connector, min(jobs, 100))).fetchall():
                    self.stage(row["external_id"])

        processed = 0
        for job in self.conn.execute("""
            select * from legal_brain.knowledge_work where connector_id=%s and attempts<3
            order by attempts,external_id limit %s""", (self.connector, min(jobs, 100))).fetchall():
            self.process(config, roots, job)
            processed += 1
        self.conn.execute("update legal_brain.knowledge_connectors set last_sync_at=now() where id=%s",
                          (self.connector,))
        return {"status": f"{self.mode[0]}_sync", "processed": processed}

    def stage(self, identity, removed=False):
        if not identity or len(identity) > 256:
            raise ProviderError("invalid_provider_identity")
        self.conn.execute("""update legal_brain.knowledge_sources
            set state=%s,permission_checked_at=null,reason='change_received',updated_at=now()
            where connector_id=%s and external_id=%s""",
            ("deleted" if removed else "pending", self.connector, identity))
        self.conn.execute("""insert into legal_brain.knowledge_work(connector_id,external_id,removed) values(%s,%s,%s)
            on conflict(connector_id,external_id) do update set generation=gen_random_uuid(),
            removed=excluded.removed,attempts=0,last_error=null""", (self.connector, identity, removed))

    def close_sources(self, state, reason):
        self.conn.execute("""update legal_brain.knowledge_sources
            set state=%s,reason=%s,permission_checked_at=null,updated_at=now()
            where connector_id=%s""", (state, reason, self.connector))

    def disconnect(self):
        with self.conn.transaction():
            self.close_sources("quarantined", "connector_disconnected")
            self.conn.execute("""update legal_brain.knowledge_connectors set state='disconnected',cursor=null
                where id=%s""", (self.connector,))

    def discover(self, config, roots):
        # Reconciliation closes visibility before remote calls, including a failed initial scan.
        with self.conn.transaction():
            self.close_sources("quarantined", "reconciling")
            self.conn.execute("update legal_brain.knowledge_connectors set cursor=null where id=%s", (self.connector,))
        cursor = self.provider.start()
        folders, visited, files = list(roots), set(), set()
        while folders:
            folder = folders.pop()
            if folder in visited:
                continue
            if len(visited) >= 2000:
                raise ProviderError("discovery_limit")
            visited.add(folder)
            root = self.provider.info(folder)
            if root.mime != FOLDER or root.drive != config["drive_id"]:
                raise ProviderError("wrong_drive")
            token, seen = None, set()
            for _ in range(100):
                rows, token = self.provider.children(folder, token)
                for child in rows:
                    if child.parents != (folder,) or child.drive != config["drive_id"]:
                        continue
                    if child.mime == FOLDER:
                        folders.append(child.id)
                    elif child.mime != SHORTCUT:
                        files.add(child.id)
                if len(files) > 10000:
                    raise ProviderError("discovery_limit")
                if token is None:
                    break
                if token in seen:
                    raise ProviderError("discovery_pagination_loop")
                seen.add(token)
            else:
                raise ProviderError("discovery_limit")
        with self.conn.transaction():
            self.conn.execute("delete from legal_brain.knowledge_work where connector_id=%s", (self.connector,))
            for identity in sorted(files):
                self.stage(identity)
            self.conn.execute("""update legal_brain.knowledge_connectors set cursor=%s,last_scan_at=now()
                where id=%s""", (cursor, self.connector))

    def process(self, config, roots, job):
        identity = job["external_id"]
        try:
            if job["removed"]:
                raise ProviderError("deleted")
            file = self.provider.info(identity)
            root, path = approved_path(self.provider, file, roots, config["drive_id"])
            checked = datetime.now(UTC)
            labels = active_principals(self.provider.permissions(identity), checked)
            if not labels:
                raise ProviderError("no_resolved_access")
            if file.size is not None and not 0 < file.size <= LIMIT:
                raise ProviderError("size_limit")
            if self.mode[0] == "google_drive" and file.version and self.refresh_unchanged(
                config, job, file, root, path, roots[root], labels
            ):
                return
            mime, data = self.provider.download(file)
            expected_mime = ("application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                             if file.mime == "application/vnd.google-apps.document" else file.mime)
            if mime != expected_mime or file.size is not None and len(data) != file.size:
                raise ProviderError("partial_download", retry=True)
            if file.checksum and hashlib.md5(data, usedforsecurity=False).hexdigest() != file.checksum.lower():
                raise ProviderError("checksum_mismatch", retry=True)
            if self.scanner is not None and self.scanner(mime, data) != "clean":
                raise ProviderError("scan_not_clean")
            digest = hashlib.sha256(data).hexdigest()
            prior = self.existing(identity, digest, mime, root)
            pages = None if prior else self.parser(mime, data)
            if pages is not None and (not pages or any(not page.text.strip() for page in pages)):
                raise ParseError("incomplete_extraction")
            from .embedding import prepared_chunks

            chunks = prepared_chunks(pages, passages, self.fixture_encoder) if pages is not None else []
            current = self.provider.info(identity)
            if current != file or approved_path(self.provider, current, roots, config["drive_id"]) != (root, path):
                raise ProviderError("source_changed", retry=True)
            verified_at = datetime.now(UTC)
            # Re-check after slow parsing. A later change feed can still invalidate this snapshot.
            current_acl = active_principals(self.provider.permissions(identity), verified_at)
            labels = {label: min((value for value in (until, current_acl[label]) if value is not None), default=None)
                      for label, until in labels.items() if label in current_acl}
            self.publish(config, job, current, root, path, roots[root], mime, data, digest, labels, verified_at, pages, chunks)
        except (ProviderError, ParseError) as exc:
            reason = str(exc)
            state = reason if reason in ("out_of_scope", "unreachable", "deleted") else "quarantined"
            self.finish_failed(job, config, state, reason, getattr(exc, "retry", False))

    def refresh_unchanged(self, config, job, file, root, path, category, labels):
        prior = self.conn.execute("""
            select s.provider_mime,v.mime_type,v.digest from legal_brain.knowledge_sources s
            join legal_brain.document_versions v on (s.org_id,s.entity_id,s.document_id,s.current_version_id)
                =(v.org_id,v.entity_id,v.document_id,v.id)
            where s.connector_id=%s and s.external_id=%s and s.external_version=%s
              and s.root_id=%s and s.source_path=%s and s.provider_modified is not distinct from %s
        """, (self.connector, file.id, file.version, root, path, file.modified)).fetchone()
        if prior is None or prior["provider_mime"] != file.mime:
            return False
        current = self.provider.info(file.id)
        if current != file or approved_path(self.provider, current, {root: category}, config["drive_id"]) != (root, path):
            raise ProviderError("source_changed", retry=True)
        checked_at = datetime.now(UTC)
        current_acl = active_principals(self.provider.permissions(file.id), checked_at)
        labels = {label: min((value for value in (until, current_acl[label]) if value is not None), default=None)
                  for label, until in labels.items() if label in current_acl}
        self.publish(config, job, file, root, path, category, prior["mime_type"], None, prior["digest"],
                     labels, checked_at, None, [])
        return True

    def existing(self, identity, digest, mime, root):
        return self.conn.execute("""select v.id from legal_brain.knowledge_sources s
            join legal_brain.document_versions v on (s.org_id,s.entity_id,s.document_id,s.current_version_id)
               =(v.org_id,v.entity_id,v.document_id,v.id)
            join legal_brain.knowledge_pages p on (p.org_id,p.entity_id,p.document_id,p.version_id,p.page)
               =(v.org_id,v.entity_id,v.document_id,v.id,1)
            where s.connector_id=%s and s.external_id=%s and v.digest=%s and v.mime_type=%s and s.root_id=%s""",
            (self.connector, identity, digest, mime, root)).fetchone()

    def finish_failed(self, job, config, state, reason, retry):
        with self.conn.transaction():
            self.conn.execute("""insert into legal_brain.knowledge_sources(connector_id,org_id,entity_id,external_id,state,reason)
                 values(%s,%s,%s,%s,%s,%s) on conflict(connector_id,external_id) do update
                 set state=excluded.state,reason=excluded.reason,permission_checked_at=null,updated_at=now()""",
                (self.connector, config["org_id"], config["entity_id"], job["external_id"], state, reason))
            self.conn.execute("""update legal_brain.knowledge_work set attempts=case when %s then attempts+1 else 3 end,
                last_error=%s where connector_id=%s and external_id=%s and generation=%s""",
                (retry, reason, self.connector, job["external_id"], job["generation"]))

    def publish(self, config, job, file, root, path, category, mime, data, digest, labels, checked, pages, chunks):
        from psycopg.types.json import Jsonb

        org, entity, operator = config["org_id"], config["entity_id"], config["operator_id"]
        with self.conn.transaction():
            self.connector_state(lock=True)
            approved_root = self.conn.execute("""select category from legal_brain.knowledge_roots
                where connector_id=%s and external_id=%s""", (self.connector, root)).fetchone()
            if not approved_root or approved_root["category"] != category:
                raise ProviderError("out_of_scope")
            permitted = self.conn.execute("""select external_principal from legal_brain.knowledge_principals
                where connector_id=%s and external_principal=any(%s)""", (self.connector, sorted(labels))).fetchall()
            if not permitted:
                raise ProviderError("no_resolved_access")
            previous = self.conn.execute("""select document_id,current_version_id,root_id
                from legal_brain.knowledge_sources where connector_id=%s and external_id=%s""",
                (self.connector, file.id)).fetchone()
            if previous and previous["root_id"] != root and pages is None:
                raise ProviderError("root_category_changed", retry=True)
            doc = previous["document_id"] if previous else None
            current = previous["current_version_id"] if previous else None
            title = safe_filename(file.name)
            if not doc:
                doc = uuid4()
                self.conn.execute("""insert into legal_brain.documents(org_id,entity_id,id,title,kind,confidential,created_by)
                    values(%s,%s,%s,%s,'knowledge',true,%s)""", (org, entity, doc, title, operator))
                self.conn.execute("""insert into legal_brain.knowledge_sources(connector_id,org_id,entity_id,external_id,document_id,state)
                    values(%s,%s,%s,%s,%s,'pending') on conflict(connector_id,external_id) do update
                    set document_id=excluded.document_id""", (self.connector, org, entity, file.id, doc))
            else:
                self.conn.execute("update legal_brain.documents set title=%s where (org_id,entity_id,id)=(%s,%s,%s)",
                                  (title, org, entity, doc))
            if pages is not None:
                current = uuid4()
                self.conn.execute("""insert into legal_brain.document_versions
                    (org_id,entity_id,document_id,id,sequence,filename,mime_type,content,digest,created_by)
                    values(%s,%s,%s,%s,(select coalesce(max(sequence),0)+1 from legal_brain.document_versions
                        where (org_id,entity_id,document_id)=(%s,%s,%s)),%s,%s,%s,%s,%s)""",
                    (org, entity, doc, current, org, entity, doc, title, mime, data, digest, operator))
                candidate = metadata(title, category, pages)
                for page in pages:
                    self.conn.execute("""insert into legal_brain.knowledge_pages
                        (org_id,entity_id,document_id,version_id,page,original_text,method,parser_version)
                        values(%s,%s,%s,%s,%s,%s,%s,%s)""",
                        (org, entity, doc, current, page.number, page.text, page.method, page.parser))
                from .embedding import E5_PROFILE
                from retrieval.normalization import normalize

                for index, (page, chunk, vector) in enumerate(chunks):
                    labels_metadata = dict(document_type=category, phase3c={
                        **candidate, "page": chunk.page, "start": chunk.start, "end": chunk.end,
                        "section": chunk.section, "article": chunk.article, "clause": chunk.clause,
                        "version_id": str(current), "sha256": digest, "extraction": page.method,
                    }, retrieval_v1={"source_document_id": str(doc), "content_checksum": digest,
                                     "article_reference": chunk.article, "clause_reference": chunk.clause})
                    self.conn.execute("""insert into legal_brain.knowledge_chunks
                        (org_id,entity_id,document_id,version_id,family,chunk_index,chunk_content,metadata,search_text,
                         embedding,embedding_profile) values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::vector,%s)""",
                        (org,entity,doc,current,CATEGORIES[category],index,chunk.text,Jsonb(labels_metadata),
                         normalize(chunk.text),vector,E5_PROFILE if vector else "lexical-only"))
            provider_version = (file.version or file.modified or "content") + ":" + digest + ":" + root
            self.conn.execute("""insert into legal_brain.knowledge_versions
                (connector_id,external_id,provider_version,org_id,entity_id,document_id,version_id)
                values(%s,%s,%s,%s,%s,%s,%s) on conflict do nothing""",
                (self.connector, file.id, provider_version, org, entity, doc, current))
            self.conn.execute("delete from legal_brain.knowledge_source_acl where connector_id=%s and external_id=%s",
                              (self.connector, file.id))
            for label in permitted:
                self.conn.execute("insert into legal_brain.knowledge_source_acl values(%s,%s,%s,%s)",
                                  (self.connector, file.id, label["external_principal"], labels[label["external_principal"]]))
            self.conn.execute("""update legal_brain.knowledge_sources set state='ready',reason=null,
                root_id=%s,source_path=%s,provider_mime=%s,provider_modified=%s,external_version=%s,
                current_version_id=%s,permission_checked_at=%s,updated_at=now() where connector_id=%s and external_id=%s""",
                (root, path, file.mime, file.modified, file.version, current, checked, self.connector, file.id))
            self.conn.execute("""delete from legal_brain.knowledge_work
                where connector_id=%s and external_id=%s and generation=%s""",
                (self.connector, file.id, job["generation"]))
