"""Owner-bound chat turns with immutable scope and optimistic append."""

from uuid import UUID

from .database import Conflict, ResourceDenied


def retrieve(access, session_id):
    scope = access.scope
    with access.transaction() as conn:
        if not session_id:
            return conn.execute("""insert into legal_brain.conversations(org_id,entity_id,matter_id,user_id)
                   values(%s,%s,%s,%s) returning id,revision,history""",
                   (scope.organization, scope.entity, scope.matter, access.subject)).fetchone()
        try:
            identity = UUID(session_id)
        except ValueError as exc:
            raise ResourceDenied() from exc
        record = conn.execute("select id,revision,history from legal_brain.conversations where id=%s",
                              (identity,)).fetchone()
        if not record:
            raise ResourceDenied()
        sources = {source for turn in record["history"] for source in turn.get("sources", [])}
        if not access.check_sources(conn, sources):
            raise ResourceDenied()
        access.include_sources(sources)
        return record


def append(access, record, prompt, answer, max_turns):
    from psycopg.types.json import Jsonb

    updates = record["history"] + [{"prompt": prompt, "answer": answer, "sources": access.sources()}]
    with access.transaction() as conn:
        if not access.check_sources(conn, access.sources()):
            raise ResourceDenied()
        result = conn.execute("""
            update legal_brain.conversations set history=%s,revision=revision+1
            where id=%s and revision=%s returning id""",
            (Jsonb(updates[-max_turns:]), record["id"], record["revision"])).fetchone()
        if not result:
            raise Conflict()
        access.audit(conn, "conversation.write", target=record["id"])


def record_draft(access, text):
    import hashlib

    scope = access.scope
    digest = hashlib.sha256(text.strip().encode()).hexdigest()
    with access.transaction() as conn:
        sources = access.sources()
        if not access.check_sources(conn, sources):
            raise ResourceDenied()
        if access.generation:
            from psycopg.types.json import Jsonb

            result = conn.execute("""insert into legal_brain.draft_runs
                (org_id,entity_id,matter_id,user_id,content_digest,source_ids,studio_context)
                values(%s,%s,%s,%s,%s,%s,%s) returning id""",
                (scope.organization, scope.entity, scope.matter, access.subject, digest, sources,
                 Jsonb(access.generation))).fetchone()
        else:
            result = conn.execute("""insert into legal_brain.draft_runs(org_id,entity_id,matter_id,user_id,content_digest,source_ids)
                values(%s,%s,%s,%s,%s,%s) returning id""",
                (scope.organization, scope.entity, scope.matter, access.subject, digest, sources)).fetchone()
        access.audit(conn, "draft.generate", target=result["id"])
        return str(result["id"])
