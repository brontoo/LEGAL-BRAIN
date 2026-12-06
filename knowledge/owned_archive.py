"""Private browsing of original archive records under explicit family grants."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query

from enterprise.database import ResourceDenied, current_access

router = APIRouter(prefix="/enterprise/knowledge/owned-archive")
Family = Literal["legal_documents", "legal_drafts", "legal_contracts", "legal_notices", "legal_poa"]
MAX_ID = 9223372036854775807


@router.get("")
def families():
    access = current_access.get()
    with access.transaction() as conn:
        # Existing deployments can continue serving reviewed research while
        # the additive private archive migration is pending.
        if not conn.execute(
            "select to_regprocedure('legal_brain.owned_archive_families()') is not null as ready"
        ).fetchone()["ready"]:
            return []
        rows = conn.execute("select * from legal_brain.owned_archive_families()").fetchall()
        for row in rows:
            access.include_owned_archive(row["connector"], row["family"])
        return rows


@router.get("/{connector}/{family}")
def search(connector: UUID, family: Family, q: str = Query("", max_length=400),
           after: int = Query(0, ge=0, le=MAX_ID), limit: int = Query(30, ge=1, le=60)):
    access = current_access.get()
    with access.transaction() as conn:
        rows = conn.execute(
            "select * from legal_brain.owned_archive_search(%s,%s,%s,%s,%s)",
            (connector, family, q.strip(), after, limit + 1),
        ).fetchall()
        access.include_owned_archive(connector, family)
        access.audit(conn, "knowledge.owned_archive.search", target=connector)
        return {"rows": rows[:limit], "next": rows[limit - 1]["source_id"] if len(rows) > limit else None}


@router.get("/{connector}/{family}/{record}")
def detail(connector: UUID, family: Family, record: int):
    if not 1 <= record <= MAX_ID:
        raise ResourceDenied()
    access = current_access.get()
    with access.transaction() as conn:
        row = conn.execute(
            "select legal_brain.owned_archive_record(%s,%s,%s) as record",
            (connector, family, record),
        ).fetchone()["record"]
        if row is None:
            raise ResourceDenied()
        access.include_owned_archive(connector, family)
        access.audit(conn, "knowledge.owned_archive.record", target=connector)
        return row
