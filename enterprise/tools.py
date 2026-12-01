"""Policy for the five tools exposed to the existing legal graph."""

from .database import ResourceDenied


FAMILIES = frozenset(("legislation", "drafts", "contracts", "notices", "poa"))
MODEL_OPERATIONS = ("draft.generate", "conversation.write", "clause.analyze")


def authorize_search(access, family):
    """Read-only archive access within the verified caller's current record scope."""
    if family not in FAMILIES or access.permission not in MODEL_OPERATIONS:
        raise ResourceDenied()
    with access.transaction() as conn:
        if not conn.execute("select legal_brain.capability(%s,'archive.search') as ok",
                            (access.scope.organization,)).fetchone()["ok"]:
            raise ResourceDenied()
        access.audit(conn, "ai.search." + family)
