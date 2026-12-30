"""Shared agent memory: scope-bound, source-bound and owner-bound.

What this is for: today every session starts cold. A specialist researches a
matter, another session asks the same question, and the work is redone. This
store lets one session write a short, sourced note that a later session (or a
different specialist) can read.

The three rules that make it safe, and why each one exists:

  • **Scope**: a row carries org/entity/matter, and every read runs through the
    row-level policy, which pins those to the request's scope settings. A row
    written inside one matter is invisible from another.

  • **Sources**: a row carries the archive chunk ids it was derived from. On
    read we re-check them with the caller's own permissions (`check_sources`),
    the same call conversations use. Revoke a document and the memory derived
    from it stops being returned — memory can never be a side door around a
    revoked permission.

  • **Owner, and the open identity**: a signed-in profile's rows follow the
    person (session_digest null). The open-access identity is shared by every
    anonymous visitor, so its rows are pinned to the session that wrote them:
    one visitor never sees another's memory. The insert policy enforces the
    digest the caller asked for through `legal_brain.memory_session`, so a
    coding mistake cannot quietly write a shared row for the open identity.
"""

import os

from .database import ResourceDenied

KINDS = ("note", "fact", "preference", "open_item", "decision")
OPEN_ISSUER = os.environ.get("LEGAL_BRAIN_OPEN_ISSUER", "").strip()
MAX_BODY = 4000
MAX_AGENT = 64


def _anonymous(conn, access):
    """هل يُثبَّت هذا الكاتب على جلسته؟ (الهوية المفتوحة المشتركة: نعم دائماً)

    ⚠️ **ولا تُقرأ `profiles`**: دور التطبيق لا يملك صلاحية عليها (permission
    denied)، والمحاولة تُسقط الكتابة كلها. فالسؤال يُوجَّه إلى دالة قاعدة البيانات
    إن وُجدت (`session_issuer`)، وإن لم توجد فالجواب «نعم»: التثبيت على الجلسة
    أسوأ حالة، وهو الآمن — أما الافتراض بأن الكاتب مسجَّل فمعناه صفٌّ يقرأه كل
    زائر مجهول، وهو ما لا يجوز.
    """
    if not OPEN_ISSUER:
        return False          # لا هوية مفتوحة في هذا النشر، فلا داعي للتثبيت
    try:
        present = conn.execute(
            "select to_regprocedure('legal_brain.session_issuer()') is not null as present").fetchone()
        if not present or not present["present"]:
            return True
        issuer = conn.execute("select legal_brain.session_issuer() as issuer").fetchone()
    except Exception:  # noqa: BLE001 - unknown identity: fail closed
        return True
    return not issuer or issuer["issuer"] == OPEN_ISSUER


def list_entries(access, query="", limit=50):
    """Memory the caller may read, newest first, sources still permitted."""
    limit = max(1, min(int(limit or 50), 200))
    needle = (query or "").strip()
    with access.transaction() as conn:
        rows = conn.execute("""
            select id, agent, kind, body, sources, created_at
            from legal_brain.memory_entries
            where (%s = '' or body ilike %s or agent ilike %s)
            order by created_at desc, id desc
            limit %s""",
            (needle, f"%{needle}%", f"%{needle}%", limit)).fetchall()
        if not rows:
            return {"entries": [], "dropped": 0}
        # One check for the common case; per-row only when the union fails, so a
        # page of memory does not turn into one query per entry.
        union = {source for row in rows for source in row["sources"]}
        if union and not access.check_sources(conn, union):
            kept = [row for row in rows
                    if not row["sources"] or access.check_sources(conn, set(row["sources"]))]
            dropped = len(rows) - len(kept)
            rows = kept
        else:
            dropped = 0
        if rows:
            access.audit(conn, "memory.read", target=None)
        return {"entries": rows, "dropped": dropped}


def write(access, agent, kind, body, sources):
    """Store one sourced note inside the caller's scope."""
    agent = (agent or "").strip()
    body = (body or "").strip()
    kind = (kind or "note").strip()
    if not agent or len(agent) > MAX_AGENT:
        raise ResourceDenied()
    if not body or len(body) > MAX_BODY:
        raise ResourceDenied()
    if kind not in KINDS:
        raise ResourceDenied()
    clean_sources = sorted({int(source) for source in (sources or [])})
    scope = access.scope
    with access.transaction() as conn:
        if not access.check_sources(conn, set(clean_sources)):
            raise ResourceDenied()
        anonymous = _anonymous(conn, access)
        # The insert policy compares session_digest against this setting.
        conn.execute("select set_config('legal_brain.memory_session',%s,true)",
                     (access.digest if anonymous else "",))
        row = conn.execute("""
            insert into legal_brain.memory_entries
              (org_id, entity_id, matter_id, user_id, session_digest, agent, kind, body, sources)
            values (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            returning id, created_at""",
            (scope.organization, scope.entity, scope.matter, access.subject,
             access.digest if anonymous else None, agent, kind, body, clean_sources)).fetchone()
        access.audit(conn, "memory.write", target=row["id"])
        return {"id": row["id"], "created_at": row["created_at"], "anonymous": anonymous}


def delete(access, entry_id):
    """Forget one entry. The policy limits this to the caller's own rows."""
    with access.transaction() as conn:
        row = conn.execute("delete from legal_brain.memory_entries where id=%s returning id",
                           (entry_id,)).fetchone()
        if not row:
            raise ResourceDenied()
        access.audit(conn, "memory.delete", target=entry_id)
        return {"deleted": True}
