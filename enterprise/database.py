"""Trusted runtime access. All statements run under the restricted application role."""

import os
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from threading import Lock
from uuid import UUID


class StoreUnavailable(Exception):
    pass


class ResourceDenied(Exception):
    pass


class Conflict(Exception):
    pass


@dataclass(frozen=True)
class Scope:
    organization: UUID | None = None
    entity: UUID | None = None
    matter: UUID | None = None

    @classmethod
    def from_headers(cls, headers):
        values = [headers.get("x-legal-brain-" + key) for key in ("organization", "entity", "matter")]
        org, entity, matter = (UUID(value) if value else None for value in values)
        if (entity and not org) or (matter and not entity):
            raise ValueError("Invalid scope")
        return cls(org, entity, matter)


@dataclass(frozen=True)
class Access:
    store: "Database"
    digest: str
    subject: UUID
    scope: Scope
    request_id: UUID
    permission: str | None
    generation: dict = field(default_factory=dict, compare=False, repr=False)
    _chunk_ids: set[int] = field(default_factory=set, compare=False, repr=False)
    _downloads: set[tuple[UUID, UUID, UUID]] = field(default_factory=set, compare=False, repr=False)
    _owned_archive: set[tuple[UUID, str]] = field(default_factory=set, compare=False, repr=False)
    _corpus_connectors: set[UUID] = field(default_factory=set, compare=False, repr=False)
    _operations: set[tuple] = field(default_factory=set, compare=False, repr=False)
    _knowledge_pages: set[tuple[UUID, UUID, int]] = field(default_factory=set, compare=False, repr=False)
    _studio_versions: set[tuple[UUID, UUID, bool]] = field(default_factory=set, compare=False, repr=False)
    _contracts: set[tuple[UUID,UUID,str]] = field(default_factory=set, compare=False, repr=False)
    _contract_versions: set[tuple[UUID,UUID,UUID]] = field(default_factory=set, compare=False, repr=False)
    _litigation: set[tuple[UUID, str, UUID]] = field(default_factory=set, compare=False, repr=False)
    _mail: set = field(default_factory=set, compare=False, repr=False)
    _mail_attachments: set = field(default_factory=set, compare=False, repr=False)
    _mail_targets: set = field(default_factory=set, compare=False, repr=False)
    _governance: set = field(default_factory=set, compare=False, repr=False)
    _lock: Lock = field(default_factory=Lock, compare=False, repr=False)

    def include_sources(self, ids):
        with self._lock:
            self._chunk_ids.update(ids)
            if len(self._chunk_ids) > 4000:
                raise ResourceDenied()

    def include_download(self, entity, document, version):
        with self._lock:
            self._downloads.add((entity, document, version))

    def include_owned_archive(self, connector, family):
        with self._lock:
            self._owned_archive.add((connector, family))

    def include_corpus(self, *connectors):
        with self._lock:
            self._corpus_connectors.update(connectors)

    def include_operations(self, kind, *reference):
        with self._lock:
            self._operations.add((kind, *reference))
            if len(self._operations)>1600:
                raise ResourceDenied()

    def operations_still_visible(self, conn):
        queries = {
            "item": """select exists(select from legal_brain.ops_items
                where (org_id,entity_id)=(%s,%s) and matter_id is not distinct from %s
                  and id=%s and revision=%s) as ok""",
            "source": "select legal_brain.ops_origin_visible(%s,%s,%s,%s,%s,%s) as ok",
            "evidence": "select legal_brain.ops_evidence(%s,%s,%s,%s,%s) as ok",
        }
        return all(conn.execute(queries[kind],(self.scope.organization,self.scope.entity,*reference)).fetchone()["ok"]
                   for kind,*reference in self._operations)

    def include_knowledge_page(self, document, version, page):
        with self._lock:
            self._knowledge_pages.add((document, version, page))

    def include_contract(self, entity, contract, permission):
        with self._lock:
            self._contracts.add((entity,contract,permission))

    def include_contract_version(self, entity, contract, version):
        with self._lock:
            self._contract_versions.add((entity,contract,version))

    def include_studio(self, document, version, final=False):
        with self._lock:
            self._studio_versions.add((document, version, final))

    def include_litigation(self, matter, kind, identity):
        with self._lock:
            self._litigation.add((matter, kind, identity))

    def litigation_still_visible(self, conn):
        if not self._litigation:
            return True
        matters, kinds, identities = zip(*self._litigation)
        return conn.execute("""select bool_and(coalesce(case x.kind
          when 'matter' then legal_brain.lit_matter_access(%s,%s,x.matter,'litigation.read')
          when 'proceeding' then legal_brain.lit_proceeding_access(%s,%s,x.matter,x.identity)
          when 'entry' then legal_brain.lit_entry_access(%s,%s,x.matter,x.identity)
          end,false)) as ok from unnest(%s::uuid[],%s::text[],%s::uuid[]) x(matter,kind,identity)""",
          (self.scope.organization,self.scope.entity)*3 + (list(matters),list(kinds),list(identities))).fetchone()["ok"]

    def include_mail(self, mailbox, message=None, revision=None, operation="read"):
        with self._lock:
            self._mail.add((mailbox,message,revision,operation))

    def include_mail_target(self, kind, matter, proceeding, contract):
        with self._lock:
            self._mail_targets.add((kind,matter,proceeding,contract))

    def include_mail_attachment(self, mailbox, message, revision, attachment):
        with self._lock:
            self._mail_attachments.add((mailbox,message,revision,attachment))

    def mail_still_visible(self, conn):
        scope = (self.scope.organization,self.scope.entity)
        return all(conn.execute("""select legal_brain.mail_box_access(%s,%s,%s,%s)
           and (case when %s::uuid is null then true else legal_brain.mail_source(%s,%s,%s,%s,%s) end) as ok""",
           (*scope,box,mode,message,*scope,box,message,revision)).fetchone()["ok"]
           for box,message,revision,mode in self._mail) and all(
           conn.execute("select legal_brain.mail_target(%s,%s,%s,%s,%s,%s) as ok",
                        (*scope,*target)).fetchone()["ok"] for target in self._mail_targets) and all(
           conn.execute("select legal_brain.mail_attachment(%s,%s,%s,%s,%s,%s) is not null as ok",
                        (*scope,*attachment)).fetchone()["ok"] for attachment in self._mail_attachments)

    def include_governance(self, kind, *key):
        with self._lock:
            self._governance.add((kind,key))

    def governance_still_visible(self, conn):
        if not self._governance:
            return True
        scope = (self.scope.organization,self.scope.entity)
        sql = {
            "sheet": "select legal_brain.wp_sheet_access(%s,%s,%s,'read') as ok",
            "restricted": """select legal_brain.allowed(%s,%s,null,'workpaper.restricted')
                and %s::uuid is not null as ok""",
            "row": """select exists(select from legal_brain.wp_versions
                  where (org_id,entity_id,sheet_id,row_id,version)=(%s,%s,%s,%s,%s)) as ok""",
            "record": "select legal_brain.corp_record_access(%s,%s,%s,%s) as ok",
            "transaction": """select exists(select from legal_brain.corp_transactions where
                  (org_id,entity_id,id)=(%s,%s,%s)) as ok""",
            "document": "select legal_brain.can_document(%s,%s,%s,'document.read') as ok",
            "document_version": "select legal_brain.corp_document(%s,%s,%s,%s) as ok",
            "matter": "select legal_brain.allowed(%s,%s,%s,'matter.read') as ok",
            "ocr": """select max(revision)=%s as ok from legal_brain.studio_ocr_transcriptions where
                (org_id,entity_id,document_id,version_id,page)=(%s,%s,%s,%s,%s)""",
        }
        return all(conn.execute(sql[kind], (key[-1],*scope,*key[:-1]) if kind=="ocr" else (*scope,*key))
                   .fetchone()["ok"] for kind,key in self._governance)

    def sources(self):
        with self._lock:
            return sorted(self._chunk_ids)

    @staticmethod
    def check_sources(conn, source_ids):
        if not source_ids:
            return True
        originals = sorted({identity for identity in source_ids if identity < 0})
        if originals and not conn.execute(
            "select legal_brain.archive_model_sources_valid(%s::bigint[]) as ok", (originals,)
        ).fetchone()["ok"]:
            return False
        managed = sorted({identity for identity in source_ids if identity > 0})
        if not managed:
            return not any(identity == 0 for identity in source_ids)
        count = conn.execute("""select count(*) as count from legal_brain.knowledge_chunks c
          join legal_brain.document_versions v on
            (v.org_id,v.entity_id,v.document_id,v.id)=(c.org_id,c.entity_id,c.document_id,c.version_id)
          where c.id=any(%s) and v.sequence=(
            select max(n.sequence) from legal_brain.document_versions n
            where (n.org_id,n.entity_id,n.document_id)=(v.org_id,v.entity_id,v.document_id))""",
            (managed,)).fetchone()["count"]
        return count == len(managed) and 0 not in source_ids

    def contract_export_permitted(self, conn, document, version):
        installed=conn.execute("select to_regprocedure('legal_brain.clm_clean_export(uuid,uuid,uuid,uuid)') is not null as ok").fetchone()["ok"]
        if not installed:
            return True
        return conn.execute("select legal_brain.clm_clean_export(%s,%s,%s,%s) as ok",
                            (self.scope.organization,self.scope.entity,document,version)).fetchone()["ok"]

    def valid(self):
        with self.store.transaction(self.digest, self.scope) as conn:
            return (self.store.authorize(conn, self.scope, self.permission) == self.subject
                    and self.check_sources(conn, self.sources())
                    and all(conn.execute("select legal_brain.owned_archive_allowed(%s,%s) as ok", item).fetchone()["ok"]
                            for item in self._owned_archive)
                    and self.operations_still_visible(conn)
                    and all(conn.execute("select legal_brain.corpus_scope(%s) as ok",(item,)).fetchone()["ok"]
                            for item in self._corpus_connectors)
                    and self.litigation_still_visible(conn)
                    and self.mail_still_visible(conn)
                    and self.governance_still_visible(conn)
                    and all(conn.execute("select legal_brain.clm_access(%s,%s,%s,%s) as ok",
                        (self.scope.organization,*item)).fetchone()["ok"] for item in self._contracts)
                    and all(conn.execute("select legal_brain.clm_version_access(%s,%s,%s,%s) as ok",
                        (self.scope.organization,*item)).fetchone()["ok"] for item in self._contract_versions)
                    and all(conn.execute("""select exists(select from legal_brain.knowledge_pages
                        where document_id=%s and version_id=%s and page=%s) as ok""",
                        item).fetchone()["ok"] for item in self._knowledge_pages)
                    and all((not final or self.contract_export_permitted(conn,doc,version))
                        and conn.execute("""select exists(select from legal_brain.studio_revisions r
                        where r.document_id=%s and r.version_id=%s and (not %s or (
                          legal_brain.studio_current(r.org_id,r.entity_id,r.document_id,r.version_id,true)
                          and legal_brain.can_document(r.org_id,r.entity_id,r.document_id,'document.download')
                          and exists(select from legal_brain.approvals a where a.document_id=r.document_id
                            and a.version_id=r.version_id and a.status='approved' and a.reviewer is not null)))) as ok""",
                        (doc, version, final)).fetchone()["ok"] for doc, version, final in self._studio_versions)
                    and all(conn.execute("""select legal_brain.can_document(%s,%s,%s,'document.download')
                        and legal_brain.current_knowledge_version(%s,%s,%s,%s) as ok""",
                        (self.scope.organization, entity, doc, self.scope.organization, entity, doc, version)).fetchone()["ok"]
                        for entity, doc, version in self._downloads))

    @contextmanager
    def transaction(self):
        with self.store.transaction(self.digest, self.scope) as conn:
            if self.store.authorize(conn, self.scope, self.permission) != self.subject:
                raise ResourceDenied()
            yield conn

    def audit(self, conn, operation, outcome="allow", target=None):
        conn.execute("select legal_brain.audit(%s,%s,%s,%s)", (operation, outcome, self.request_id, target))


current_access: ContextVar[Access | None] = ContextVar("enterprise_access", default=None)


class Database:
    """Trusted runtime access, over a small pool of warm connections.

    ⚠️ **لماذا حوض اتصالات**: كل طلب كان يفتح اتصالاً جديداً إلى قاعدة البيانات
    المستضافة (`psycopg.connect` داخل `transaction`)، وثمن المصافحة الكاملة
    (TLS + SCRAM) نحو ثلاث ثوانٍ من منطقة التطبيق. فصار الاتصال يُفتح مرةً
    ويُعاد استعماله، والحوض لا يتجاوز ستّة اتصالات (Fly يعمل بنسخة واحدة،
    والـworker نسخة ثانية).
    ولا يتسرّب حالٌ بين الطلبات: كل ما يخصّ الطلب (`set local role`، والمطالبات،
    والمهل) يُضبط داخل المعاملة نفسها، وينتهي بانتهائها.
    """

    def __init__(self, dsn: str, *, worker=False):
        self._dsn = dsn
        self._worker = worker
        self._pool = None
        self._pool_lock = Lock()

    def connections(self):
        if self._pool is not None:
            return self._pool
        with self._pool_lock:
            if self._pool is None:
                from psycopg.rows import dict_row
                from psycopg_pool import ConnectionPool
                pool = ConnectionPool(
                    self._dsn, min_size=1, max_size=6, timeout=15,
                    check=ConnectionPool.check_connection,
                    kwargs={"row_factory": dict_row, "connect_timeout": 10},
                    name="legal-brain-worker" if self._worker else "legal-brain-app",
                    open=False,
                )
                pool.open(wait=False)
                self._pool = pool
        return self._pool

    @contextmanager
    def transaction(self, digest="", scope=Scope()):
        import psycopg
        from psycopg_pool import PoolTimeout

        try:
            with self.connections().connection() as conn:
                # Archive retrieval scans the approved original corpus; 5s cut the
                # legislation family off mid-query (observed as rpc_unavailable).
                conn.execute("set local statement_timeout = '90s'")
                conn.execute("set local lock_timeout = '3s'")
                conn.execute("set local idle_in_transaction_session_timeout = '8s'")
                check = conn.execute("""
                    select r.rolsuper or r.rolbypassrls or r.rolcreaterole or
                       n.nspowner=r.oid or pg_has_role(r.oid,n.nspowner,'MEMBER') as elevated
                    from pg_roles r cross join pg_namespace n
                    where r.rolname=session_user and n.nspname='legal_brain'
                    """).fetchone()
                if check is None or check["elevated"]:
                    raise StoreUnavailable()
                if self._worker:
                    conn.execute("set local role legal_brain_worker")
                else:
                    conn.execute("set local role legal_brain_app")
                conn.execute("set local search_path = pg_catalog, legal_brain, public, extensions")
                conn.execute("""
                    select set_config('legal_brain.session',%s,true),set_config('legal_brain.org',%s,true),
                           set_config('legal_brain.entity',%s,true),set_config('legal_brain.matter',%s,true)
                    """, (digest, *(str(x or "") for x in (scope.organization, scope.entity, scope.matter))))
                yield conn
        except psycopg.errors.InsufficientPrivilege as exc:
            raise ResourceDenied() from exc
        except psycopg.IntegrityError as exc:
            raise Conflict() from exc
        except psycopg.Error as exc:
            raise StoreUnavailable() from exc
        except PoolTimeout as exc:
            raise StoreUnavailable() from exc

    @staticmethod
    def authorize(conn, scope, capability):
        if capability is None:
            result = conn.execute("select legal_brain.actor() as actor").fetchone()
        else:
            result = conn.execute("""select legal_brain.actor() as actor
                where legal_brain.allowed(%s,%s,%s,%s)""",
                (scope.organization, scope.entity, scope.matter, capability)).fetchone()
        return result["actor"] if result else None

    def get_access(self, digest, scope, permission, request_id):
        with self.transaction(digest, scope) as conn:
            actor = self.authorize(conn, Scope(), None)
            allowed = actor and (not permission or self.authorize(conn, scope, permission))
            if not allowed:
                # Do not create a tenant-visible audit row from a rejected scope hint.
                conn.execute("select set_config('legal_brain.org','',true),set_config('legal_brain.entity','',true),set_config('legal_brain.matter','',true)")
                conn.execute("select legal_brain.audit(%s,'denied',%s,null)",
                             (permission or "identity.session", request_id))
                return actor, None
            return actor, Access(self, digest, actor, scope, request_id, permission)

    def mint(self, principal, digest, request_id):
        with self.transaction() as conn:
            created = conn.execute("select legal_brain.mint_session(%s,%s,%s,%s) as ok",
                (principal.issuer, principal.subject, digest, principal.expires_at)).fetchone()["ok"]
            if created:
                conn.execute("select set_config('legal_brain.session',%s,true)", (digest,))
                conn.execute("select legal_brain.audit('identity.login','allow',%s,null)", (request_id,))
            return created


def configured_store():
    dsn = os.environ.get("LEGAL_BRAIN_DATABASE_URL")
    return Database(dsn) if dsn else None
