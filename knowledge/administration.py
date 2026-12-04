"""Restricted corpus administration. Decisions and permissions are enforced again in SQL."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, model_validator

from enterprise.database import ResourceDenied, current_access
from .classification import classify_record
from .legal import JURISDICTIONS

router = APIRouter(prefix="/enterprise/knowledge/admin")
GroupKey = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Kind = Literal["federal_legislation", "local_legislation", "regulation", "ministerial_decision",
               "judgment", "judicial_principle", "memorandum", "contract", "notice",
               "power_of_attorney", "internal_precedent", "unknown"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Metadata(Input):
    kind: Kind
    jurisdiction: str = Field(max_length=24)
    trust: Literal["official", "judicial", "internal", "unverified", "quarantined"] = "unverified"
    provenance: str = Field(default="", max_length=500)
    confidence: Literal["unknown", "low", "medium", "high"] = "unknown"
    completeness: Literal["unknown", "incomplete", "complete"] = "unknown"
    confidentiality: Literal["public", "internal", "confidential"] = "confidential"
    currency: Literal["unknown", "current", "superseded", "historical"] = "unknown"
    instrument_number: str | None = Field(default=None, max_length=60)
    instrument_year: int | None = Field(default=None, ge=1800, le=2200)
    case_number: str | None = Field(default=None, max_length=60)
    court: str | None = Field(default=None, max_length=160)
    effective_from: date | None = None
    effective_to: date | None = None
    note: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def verify_fields(self):
        if self.jurisdiction not in JURISDICTIONS:
            raise ValueError("unsupported_jurisdiction")
        if self.effective_to and (not self.effective_from or self.effective_to <= self.effective_from):
            raise ValueError("invalid_effective_interval")
        return self


class Selection(Input):
    key: GroupKey
    manifest: GroupKey
    revision: int = Field(ge=0, lt=2**31-1)
    metadata: Metadata | None = None


class Decision(Input):
    action: Literal["approved", "rejected", "published", "withdrawn", "corrected"]
    items: list[Selection] = Field(min_length=1, max_length=10)
    reader: UUID | None = None

    @model_validator(mode="after")
    def explicit_decisions(self):
        if len({entry.key for entry in self.items}) != len(self.items):
            raise ValueError("duplicate_group")
        if self.action in {"approved", "corrected"} and any(entry.metadata is None for entry in self.items):
            raise ValueError("review_metadata_required")
        if self.action == "published" and self.reader is None:
            raise ValueError("reader_required")
        return self


class Grant(Input):
    user: UUID
    grant: bool


class Job(Input):
    keys: list[GroupKey] = Field(min_length=1, max_length=100)
    request_key: UUID


@router.get("")
def connectors():
    access = current_access.get()
    with access.transaction() as conn:
        rows = conn.execute("select * from legal_brain.corpus_connectors()").fetchall()
        access.include_corpus(*(row["id"] for row in rows))
        return rows


@router.get("/{connector}")
def inventory(connector: UUID, cursor: str = Query("", pattern=r"^(?:[a-f0-9]{64})?$"),
              limit: int = Query(30, ge=1, le=60), q: str = Query("", max_length=200),
              kind: str = Query("", max_length=40), jurisdiction: str = Query("", max_length=24),
              status: str = Query("", max_length=20), trust: str = Query("", max_length=20)):
    access = current_access.get()
    with access.transaction() as conn:
        result = conn.execute("select legal_brain.corpus_inventory(%s,%s,%s,%s,%s,%s,%s,%s) as result",
                              (connector, cursor, limit+1, q, kind, jurisdiction, status, trust)).fetchone()["result"]
        rows = result["rows"][:limit]
        access.include_corpus(connector)
        access.audit(conn, "corpus.inventory", target=connector)
        return {"rows": rows, "total": result["total"],
                "next_cursor": rows[-1]["key"] if len(result["rows"]) > limit else None}


@router.get("/{connector}/groups/{key}")
def group(connector: UUID, key: GroupKey, start: int = Query(0, ge=0, le=10000)):
    access = current_access.get()
    with access.transaction() as conn:
        result = conn.execute("select legal_brain.corpus_detail(%s,%s,%s) as result",
                              (connector, key, start)).fetchone()["result"]
        if not result:
            raise ResourceDenied()
        for record in result["records"]:
            record["proposal"] = classify_record(result["source_table"], record)
        access.include_corpus(connector)
        access.audit(conn, "corpus.inspect", target=connector)
        return result


@router.post("/{connector}/decisions")
def decisions(connector: UUID, body: Decision):
    access = current_access.get()
    with access.transaction() as conn:
        # Deterministic lock order across batches.
        items = sorted(body.items, key=lambda entry: entry.key)
        results = []
        for item in items:
            meta = item.metadata.model_dump(mode="json") if item.metadata else {}
            result = conn.execute("select legal_brain.corpus_decide(%s,%s,%s,%s,%s,%s,%s) as result",
                                  (connector,item.key,item.manifest,item.revision,body.action,Jsonb(meta),body.reader))
            results.append({"key":item.key,**result.fetchone()["result"]})
        access.audit(conn, f"corpus.{body.action}", target=connector)
        return results


@router.post("/{connector}/documents/{document}/access")
def grant(connector: UUID, document: UUID, body: Grant):
    access = current_access.get()
    with access.transaction() as conn:
        conn.execute("select legal_brain.corpus_access(%s,%s,%s,%s)", (connector, document, body.user, body.grant))
        access.audit(conn, "corpus.grant" if body.grant else "corpus.revoke", target=document)
        return {"granted": body.grant}


@router.post("/{connector}/jobs", status_code=202)
def enqueue(connector: UUID, body: Job):
    access = current_access.get()
    with access.transaction() as conn:
        result = conn.execute("select legal_brain.corpus_enqueue(%s,%s,%s) as id",
                              (connector,sorted(set(body.keys)),body.request_key)).fetchone()
        access.audit(conn, "corpus.queue", target=result["id"])
        return result


@router.get("/{connector}/jobs/{job}")
def job_status(connector: UUID, job: UUID):
    return job_action(connector, job, False)


@router.post("/{connector}/jobs/{job}/cancel")
def cancel_job(connector: UUID, job: UUID):
    return job_action(connector, job, True)


def job_action(connector, job, cancel):
    access = current_access.get()
    with access.transaction() as conn:
        result = conn.execute("select legal_brain.corpus_job(%s,%s,%s) as result",
                              (connector,job,cancel)).fetchone()["result"]
        access.include_corpus(connector)
        access.audit(conn, "corpus.cancel" if cancel else "corpus.job", target=job)
        return result
