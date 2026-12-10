"""Authorized Knowledge Hub endpoints. All reads use the Phase 3B transaction scope."""

from datetime import date
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator

from enterprise.database import ResourceDenied, current_access
from enterprise.scoped_data import CHUNKS
from retrieval.normalization import normalize
from . import intelligence
from .terms import search_terms, tsquery
from .legal import CASE, INSTRUMENT, JURISDICTIONS, quotation_dimensions, temporal_status

router = APIRouter(prefix="/enterprise/knowledge")


# The same materialized, row-secured chunks feed both this workspace and the legal agent.
RESEARCH = CHUNKS + """,
 candidates as materialized (
   select c.id,c.document_id,c.version_id,c.document_name,c.chunk_content, c.search_text,c.created_at,
          c.org_id,c.entity_id,c.embedding,
          c.metadata->'phase3c' as passage,
          coalesce(r.metadata,'{}'::jsonb) as review, s.root_id,s.updated_at
   from scoped c join legal_brain.knowledge_sources s
    on (s.org_id,s.entity_id,s.document_id,s.current_version_id)=(c.org_id,c.entity_id,c.document_id,c.version_id)
   left join lateral (
     select metadata from legal_brain.knowledge_metadata_reviews mr
     where (mr.org_id,mr.entity_id,mr.document_id,mr.version_id)=(c.org_id,c.entity_id,c.document_id,c.version_id)
     order by revision desc limit 1
   ) r on true
   where c.metadata ? 'phase3c'
 )
"""


OFFICE_FILTERS = {
    "library": (),
    "drafter": ("legislation", "regulatory", "judicial", "memorandum", "contract", "template"),
    "inspector": ("legislation", "regulatory", "judicial"),
    "polisher": ("memorandum", "template", "commentary", "contract"),
    "sealer": ("legislation", "regulatory", "judicial"),
    "contract_counsel": ("legislation", "regulatory", "contract"),
    "litigation_strategist": ("legislation", "regulatory", "judicial"),
    "mail_courier": ("notice", "template"),
    "corporate_records_officer": ("legislation", "regulatory", "corporate", "contract"),
}

@router.get("/search")
def search(q: str = Query("", max_length=400), category: str = Query("", max_length=40),
           jurisdiction: str = Query("", max_length=24), as_of: date | None = None,
           court: str = Query("", max_length=100), verification: Literal["all", "unverified", "reviewed"] = "all",
           order: Literal["relevance", "recent", "title"] = "relevance", limit: int = Query(40, ge=1, le=60),
           mode: Literal["lexical", "semantic", "hybrid"] = "lexical", group: bool = False,
           office: str = Query("", max_length=32)):
    access = current_access.get()
    query = normalize(q)
    if office and office not in OFFICE_FILTERS:
        raise ResourceDenied()
    article = re.search(r"(?:article|المادة)\s*([\d]+(?:[./][\d]+)*)", query)
    case = CASE.search(query)
    instrument = INSTRUMENT.search(query)
    year = (re.search(r"(?:of|لسنة|لسنه|لعام|year)\s*(\d{4})", query[instrument.end():])
            if instrument else None)
    order_sql = {
        "relevance": "exact desc, score desc, updated_at desc, id",
        "recent": "updated_at desc,id",
        "title": "document_name,id",
    }[order]
    config = intelligence.pinned_manifest() if mode != "lexical" and query else None
    vector = None
    fallback = None
    if mode != "lexical":
        fallback = "no_query" if not query else "encoder_or_qualification_missing"
    if config:
        with access.transaction() as conn:
            # Stop before loading a model if this source scope lacks any approved compatibility.
            ready = conn.execute("""select case when to_regclass('legal_brain.corpus_embedding_qualifications')
                    is null then false else true end as installed""").fetchone()["installed"]
            if ready:
                ready = conn.execute("""select exists(select from legal_brain.corpus_embedding_qualifications
                                      where manifest=%s) as ready""", (config[1],)).fetchone()["ready"]
        if ready:
            vector = intelligence.encode_query(q, config)
            fallback = None if vector else "encoder_unavailable"

    vector_join = """
        left join legal_brain.corpus_embedding_qualifications v on
        (v.org_id,v.entity_id,v.document_id,v.version_id,v.manifest)=
        (c.org_id,c.entity_id,c.document_id,c.version_id,%(manifest)s)
    """ if vector else ""
    similarity_sql = """case when v.manifest is not null and c.embedding is not null then
            1-(c.embedding <=> %(vector)s::vector) end""" if vector else "null::double precision"
    DOC = "regexp_replace(regexp_replace(translate(lower(coalesce(search_text,chunk_content)),'أإآٱ','اااا'),'[\\u064b-\\u065f\\u0670\\u0640]','','g'),'(^|[^[:alnum:]])(وال|بال|كال|فال|لل|ال)(?=[[:alpha:]])','\\\\1','g')"
    with access.transaction() as conn:
        rows = conn.execute(f"""
            with candidates as materialized (select * from legal_brain.knowledge_search_chunks()),
            eligible as materialized (
              select c.*, ({similarity_sql}) as similarity,
                ((%(article)s::text is not null or %(case)s::text is not null or %(instrument)s::text is not null)
                  and (%(article)s::text is null or passage->>'article'=%(article)s)
                  and (%(case)s::text is null or coalesce(review->>'case_number',passage->>'case_number')=%(case)s)
                  and (%(instrument)s::text is null or coalesce(review->>'instrument_number',passage->>'instrument_number')=%(instrument)s)
                  and (%(year)s::text is null or coalesce(review->>'instrument_year',passage->>'instrument_year')=%(year)s)
                ) as reference_match,
                tv.v @@ to_tsquery('simple',%(tsq)s) as lexical_match,
                (select count(*) from unnest(%(terms)s::text[]) w where tv.v @@ to_tsquery('simple',quote_literal(w)))
                  + 0.01*ts_rank(tv.v,to_tsquery('simple',%(tsq)s)) as relevance
              from candidates c {vector_join}
              cross join lateral (select to_tsvector('simple',{DOC}) as v) tv
              where (%(category)s='' or passage->>'kind'=%(category)s)
              and (cardinality(%(office_categories)s::text[])=0 or passage->>'kind'=any(%(office_categories)s))
              and (%(jurisdiction)s='' or coalesce(review->>'jurisdiction',passage->>'jurisdiction')=%(jurisdiction)s)
              and (%(court)s='' or strpos(lower(coalesce(review->>'court','')),lower(%(court)s))>0)
              and (%(verification)s='all' or (%(verification)s='reviewed')=(review ? 'reviewed'))
              and (%(as_of)s::text is null or review->>'effective_from' is null
                   or (review->>'effective_from'<=%(as_of)s::text
                       and (review->>'effective_to' is null or review->>'effective_to'>%(as_of)s::text)))
            ), lex as (
              select id,row_number() over(order by reference_match desc nulls last,relevance desc,id) as rank
              from eligible where %(query)s='' or reference_match or lexical_match
                or strpos(passage->>'title_normalized',%(query)s)>0
              order by rank limit 180
            ), sem as (
              select id,row_number() over(order by similarity desc,id) as rank
              from eligible where similarity>=0.76 order by rank limit 180
            ), scored as (
              select e.*,coalesce(reference_match,false) as exact,
                     (case when lx.rank is not null then 1.0/(60+lx.rank) else 0 end +
                      case when sm.rank is not null then 1.0/(60+sm.rank) else 0 end) as score,
                     lx.rank as lexical_rank,sm.rank as semantic_rank,
                     exists(select from sem) as qualified
              from eligible e left join lex lx using(id) left join sem sm using(id)
              where ((%(mode)s<>'semantic' or not exists(select from sem)
                      or reference_match) and lx.rank is not null) or sm.rank is not null
            ), grouped as (
              select *,row_number() over(partition by document_id order by {order_sql}) as document_rank
              from scored
            )
            select id,document_id,version_id,document_name,chunk_content,passage,review,updated_at,
                   exact,relevance,lexical_rank,semantic_rank,qualified
            from grouped where not %(group)s or document_rank=1 order by {order_sql} limit %(limit)s
            """, dict(query=query, tsq=tsquery(q), terms=search_terms(q), article=article.group(1) if article else None, case=case.group(1) if case else None,
                      instrument=instrument.group(1) if instrument else None, year=year.group(1) if year else None,
                      category=category,jurisdiction=jurisdiction,court=court,verification=verification,
                      office_categories=list(OFFICE_FILTERS.get(office, ())),
                      mode=mode, group=group,manifest=config[1] if config else None,vector=vector,limit=limit,
                      as_of=as_of.isoformat() if as_of else None)).fetchall()
        qualified = False
        filtered = []
        for row in rows:
            qualified = row.pop("qualified") or qualified
            fields = row["review"]
            finding = temporal_status(fields, as_of)
            if as_of and finding == "OUTSIDE_RECORDED_INTERVAL":
                continue
            row["temporal_status"] = finding
            row["authority_status"] = fields.get("trust") or {
                "public_authority": "official", "verified_judicial": "judicial",
                "internal_reference": "internal", "confidential_case": "internal",
            }.get(row["passage"].get("classification"), "unverified")
            filtered.append(row)
        qualified = qualified and any(row["semantic_rank"] is not None for row in filtered)
        if vector and not qualified:
            fallback = "no_ranked_semantic_candidates"
        access.include_sources(row["id"] for row in filtered)
        access.audit(conn, "knowledge.search")
        return {"status": "CANDIDATES_REQUIRE_LEGAL_REVIEW" if filtered else "INSUFFICIENT_EVIDENCE",
                "rows": filtered, "limit": limit, "window_at_limit": len(rows) == limit,
                "requested_mode": mode, "retrieval_mode": mode if vector and qualified else "lexical",
                "fallback": fallback, "office": office or None}


@router.get("/documents/{document_id}")
def detail(document_id: UUID):
    access = current_access.get()
    with access.transaction() as conn:
        source = conn.execute("""select s.org_id,s.entity_id,s.document_id,s.current_version_id,s.updated_at,d.title,s.source_path
            from legal_brain.knowledge_sources s join legal_brain.documents d
              on (s.org_id,s.entity_id,s.document_id)=(d.org_id,d.entity_id,d.id) where s.document_id=%s""",
            (document_id,)).fetchone()
        if not source:
            raise ResourceDenied()
        version_id = source["current_version_id"]
        pages = conn.execute("""select page,method,parser_version,char_length(original_text) as length
             from legal_brain.knowledge_pages where document_id=%s and version_id=%s order by page""",
             (document_id, version_id)).fetchall()
        versions = conn.execute("select * from legal_brain.source_history(%s,%s,%s)",
                                (source["org_id"],source["entity_id"],document_id)).fetchall()
        review = conn.execute("""select revision,metadata,reviewed_at from legal_brain.knowledge_metadata_reviews
             where document_id=%s and version_id=%s order by revision desc limit 1""", (document_id, version_id)).fetchone()
        access.include_sources(row["id"] for row in conn.execute("""select id from legal_brain.knowledge_chunks
             where document_id=%s and version_id=%s""", (document_id, version_id)))
        access.audit(conn, "knowledge.document", target=document_id)
        return dict(source=source, pages=pages, versions=versions, review=review)


@router.get("/documents/{document_id}/page/{page}")
def source_page(document_id: UUID, page: int):
    access = current_access.get()
    with access.transaction() as conn:
        row = conn.execute("""select p.page,p.version_id,p.original_text,p.method,p.parser_version,
                   true as attributed
                from legal_brain.knowledge_pages p join legal_brain.knowledge_sources s
                  on (p.org_id,p.entity_id,p.document_id,p.version_id)=
                     (s.org_id,s.entity_id,s.document_id,s.current_version_id)
                where p.document_id=%s and p.page=%s""", (document_id, page)).fetchone()
        if not row:
            raise ResourceDenied()
        access.include_knowledge_page(document_id, row["version_id"], page)
        access.audit(conn, "knowledge.page", target=document_id)
        return row


class EvidenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chunk_id: int = Field(ge=1, le=2**63 - 1)
    version_id: UUID
    claim: str = Field(min_length=1, max_length=1000)
    quote: str = Field(min_length=1, max_length=3500)
    reference: str | None = Field(default=None, max_length=60)


@router.post("/verify")
def verify(body: EvidenceRequest):
    access = current_access.get()
    with access.transaction() as conn:
        row = conn.execute(RESEARCH + """select id,version_id,document_id,passage,chunk_content,review from candidates
                              where id=%s and version_id=%s""", (body.chunk_id, body.version_id)).fetchone()
        if not row:
            raise ResourceDenied()
        p = row["passage"]
        original = conn.execute("""select original_text from legal_brain.knowledge_pages where document_id=%s
                                and version_id=%s and page=%s""", (row["document_id"], body.version_id, p["page"])).fetchone()
        if not original or original["original_text"][p["start"]:p["end"]] != row["chunk_content"]:
            raise ResourceDenied()
        access.include_sources([row["id"]])
        access.audit(conn, "knowledge.verify", target=row["document_id"])
        evidence = {**p, "text": row["chunk_content"], "verification":
                    "REVIEWED_CANDIDATE" if row["review"] else "METADATA_UNVERIFIED"}
        anchor = {"chunk_id": row["id"], "version_id": row["version_id"],
                  "start": p["start"], "end": p["end"]}
        if p.get("legacy_locator"):
            anchor["legacy_locator"] = p["legacy_locator"]
        else:
            anchor["page"] = p["page"]
        return {"evidence": quotation_dimensions(body.quote, evidence, requested_reference=body.reference),
                "anchor": anchor}


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version_id: UUID
    jurisdiction: str = Field(max_length=24)
    issuing_authority: str | None = Field(default=None, max_length=160)
    court: str | None = Field(default=None, max_length=160)
    judicial_level: Literal["first_instance", "appeal", "cassation", "unknown"] = "unknown"
    judicial_circuit: str | None = Field(default=None, max_length=120)
    case_number: str | None = Field(default=None, max_length=60)
    instrument_number: str | None = Field(default=None, max_length=60)
    instrument_type: str | None = Field(default=None, max_length=80)
    instrument_year: int | None = Field(default=None, ge=1800, le=2200)
    publication_date: date | None = None
    judgment_date: date | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    limitation: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_fields(self):
        if self.jurisdiction not in JURISDICTIONS:
            raise ValueError("unsupported_jurisdiction")
        if self.effective_to and (not self.effective_from or self.effective_to <= self.effective_from):
            raise ValueError("invalid_interval")
        return self


@router.post("/documents/{document_id}/review", status_code=201)
def record_review(document_id: UUID, body: Review):
    from psycopg.types.json import Jsonb

    access = current_access.get()
    with access.transaction() as conn:
        item = conn.execute("""select org_id,entity_id,document_id,current_version_id from legal_brain.knowledge_sources
                               where document_id=%s and current_version_id=%s""", (document_id, body.version_id)).fetchone()
        if not item:
            raise ResourceDenied()
        conn.execute("select pg_advisory_xact_lock(hashtextextended(%s,34))", (str(document_id),))
        revision = conn.execute("""insert into legal_brain.knowledge_metadata_reviews
            (org_id,entity_id,document_id,version_id,revision,metadata,reviewer)
            values(%s,%s,%s,%s,(select coalesce(max(revision),0)+1 from legal_brain.knowledge_metadata_reviews
                where document_id=%s and version_id=%s),%s,%s) returning revision""",
            (item["org_id"], item["entity_id"], document_id, body.version_id, document_id, body.version_id,
             Jsonb(body.model_dump(mode="json", exclude={"version_id"}) | {"reviewed": True}), access.subject)).fetchone()
        access.audit(conn, "knowledge.review", target=document_id)
        return revision


@router.get("/connectors")
def connectors():
    access = current_access.get()
    with access.transaction() as conn:
        return conn.execute("select * from legal_brain.sync_summary(%s)", (access.scope.organization,)).fetchall()
