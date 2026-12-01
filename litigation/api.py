"""Litigation Center using the shared enterprise scope and immutable document store."""
import csv
from dataclasses import replace
from datetime import datetime
from zoneinfo import ZoneInfo
from io import StringIO
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query
from psycopg.types.json import Jsonb
from pydantic import ValidationError
from starlette.responses import Response

from clm.api import FileBody, _xlsx
from clm.records import upload
from clm.domain import register_cell
from enterprise.api import access_with_entity, require_row
from enterprise.database import Conflict, ResourceDenied
from knowledge.parser import ParseError, parse
from studio import api as studio
from studio.domain import Intake as StudioIntake

from .domain import (
    CATEGORIES, FINANCIAL, FORUMS, LEVELS, MATTER_STATES, PROCEEDING_STATES, SOURCE_REQUIRED, TYPES,
    Analyze, ContractLink, Draft, Intake, Proceeding, Review, Transition, Entry, candidates, deadline_result, finance_totals,
)

router = APIRouter(prefix="/enterprise/litigation")
SCOPED = "(org_id,entity_id,matter_id)"
PROCEEDING_ONLY = {"judgment", "filing", "expert", "expert_report", "hearing", "appeal_ground", "enforcement_action", "recovery"}
REGISTER = """
  from legal_brain.lit_matters
  where (%(category)s='' or category=%(category)s) and (%(state)s='' or state=%(state)s)
    and (%(q)s='' or strpos(lower(title||' '||reference),lower(%(q)s))>0 or exists (
      select from legal_brain.lit_proceedings n where (n.org_id,n.entity_id,n.matter_id)=
        (lit_matters.org_id,lit_matters.entity_id,lit_matters.matter_id) and strpos(lower(n.reference),lower(%(q)s))>0))
    and (%(forum)s='' or exists(select from legal_brain.lit_proceedings p where
      (p.org_id,p.entity_id,p.matter_id)=(lit_matters.org_id,lit_matters.entity_id,lit_matters.matter_id) and p.forum=%(forum)s))
"""


def scope(access, matter):
    return access.scope.organization, access.scope.entity, matter


def matter_row(conn, access, matter, code="litigation.read"):
    row = require_row(conn.execute(f"""select * from legal_brain.lit_matters where {SCOPED}=(%s,%s,%s)
          and legal_brain.lit_matter_access(org_id,entity_id,matter_id,%s)""", (*scope(access, matter), code)).fetchone())
    access.include_litigation(matter, "matter", matter)
    return row


def child_row(conn, access, matter, identity, kind):
    table = "lit_proceedings" if kind == "proceeding" else "lit_entries"
    row = require_row(conn.execute(f"select * from legal_brain.{table} where {SCOPED}=(%s,%s,%s) and id=%s",
                                   (*scope(access, matter), identity)).fetchone())
    access.include_litigation(matter, kind, identity)
    return row


def event(conn, access, matter, code, reason="", *, proceeding=None, entry=None, prior=None, outcome=None, effective=None):
    conn.execute("""insert into legal_brain.lit_history(org_id,entity_id,matter_id,proceeding_id,entry_id,actor_id,
        code,reason,prior,outcome,effective) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (*scope(access, matter), proceeding, entry, access.subject, code, reason, prior, outcome, effective))
    access.audit(conn, "litigation." + code, target=entry or proceeding or matter)


def lock(conn, identity):
    conn.execute("select pg_advisory_xact_lock(hashtextextended(%s,54))", (str(identity),))


def source_version(conn, access, matter, document, version):
    row = require_row(conn.execute("""select v.mime_type,v.digest,d.title from legal_brain.document_versions v
       join legal_brain.documents d on (d.org_id,d.entity_id,d.id)=(v.org_id,v.entity_id,v.document_id)
       where (v.org_id,v.entity_id,v.document_id,v.id)=(%s,%s,%s,%s) and (d.matter_id is null or d.matter_id=%s)
       and legal_brain.lit_source_access(v.org_id,v.entity_id,v.document_id,v.id)""",
       (*scope(access, matter)[:2], document, version, matter)).fetchone())
    access.include_download(access.scope.entity, document, version)
    return row


def source_text(conn, access, matter, document, version, page):
    meta = source_version(conn, access, matter, document, version)
    managed = conn.execute("""select original_text,method from legal_brain.knowledge_pages
       where document_id=%s and version_id=%s and page=%s""", (document, version, page)).fetchone()
    if managed:
        access.include_knowledge_page(document, version, page)
        if managed["method"].startswith("ocr"):
            raise HTTPException(422, "ocr_requires_separate_review")
        return managed["original_text"], meta
    if meta["mime_type"] not in ("text/plain", "application/pdf",
                                  "application/vnd.openxmlformats-officedocument.wordprocessingml.document"):
        raise HTTPException(422, "unsupported_source")
    raw = require_row(conn.execute("select * from legal_brain.read_content(%s,%s,%s,%s)",
                                   (*scope(access, matter)[:2], document, version)).fetchone())["content"]
    try:
        pages = parse(meta["mime_type"], raw, timeout=4)
    except ParseError as exc:
        raise HTTPException(422, "source_extraction_unavailable") from exc
    selected = next((p for p in pages if p.number == page), None)
    if not selected or selected.method.startswith("ocr"):
        raise HTTPException(422, "page_or_transcription_unverified")
    return selected.text, meta


def anchor(conn, access, matter, ref):
    text, meta = source_text(conn, access, matter, ref.document, ref.version, ref.page)
    end = ref.start + len(ref.quote)
    if text[ref.start:end] != ref.quote:
        raise HTTPException(422, "quotation_mismatch")
    return {**ref.model_dump(mode="json"), "end": end, "sha256": meta["digest"], "literal_match": True}


def insert_entry(conn, access, matter, kind, payload, *, proceeding=None, related=None,
                 binding=None, document=None, version=None, contract=None, contract_version=None):
    identity = uuid4()
    conn.execute("""insert into legal_brain.lit_entries(org_id,entity_id,matter_id,id,kind,payload,proceeding_id,related_id,
        anchor,document_id,version_id,contract_id,contract_version,created_by)
        values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (*scope(access, matter), identity, kind, Jsonb(payload), proceeding, related, Jsonb(binding) if binding else None,
         document, version, contract, contract_version, access.subject))
    event(conn, access, matter, kind + ".create", proceeding=proceeding, entry=identity)
    return child_row(conn, access, matter, identity, "entry")


@router.get("/catalog")
def catalog():
    return {"categories": CATEGORIES, "forums": FORUMS, "levels": LEVELS,
            "matter_states": MATTER_STATES, "proceeding_states": PROCEEDING_STATES,
            "record_types": list(TYPES), "source_required": sorted(SOURCE_REQUIRED & TYPES.keys()),
            "studio_types": ["defence", "reply", "appeal", "cassation", "notice", "opinion"]}


@router.get("/dashboard")
def dashboard():
    access = access_with_entity()
    with access.transaction() as conn:
        matters = conn.execute("select matter_id,state from legal_brain.lit_matters limit 500").fetchall()
        proceedings = conn.execute("select matter_id,id,level,state from legal_brain.lit_proceedings limit 500").fetchall()
        records = conn.execute("""select matter_id,id,kind,status,payload from legal_brain.lit_entries
          where status='confirmed' and kind in ('hearing','deadline','exposure','fee','recovery','settlement') limit 500""").fetchall()
        for row in matters:
            access.include_litigation(row["matter_id"], "matter", row["matter_id"])
        for row in proceedings:
            access.include_litigation(row["matter_id"], "proceeding", row["id"])
        for row in records:
            access.include_litigation(row["matter_id"], "entry", row["id"])
        today = datetime.now(ZoneInfo("Asia/Dubai")).date().isoformat()
        hearings = sorted((row for row in records if row["kind"] == "hearing" and row["payload"]["date"]>=today),
                          key=lambda row: row["payload"]["date"])[:12]
        deadlines = sorted((row for row in records if row["kind"] == "deadline"), key=lambda row: row["payload"]["result"]["date"])[:12]
        return {"matter_states": {key: sum(row["state"] == key for row in matters) for key in MATTER_STATES},
                "proceeding_levels": {key: sum(row["level"] == key for row in proceedings) for key in LEVELS},
                "hearings": hearings, "deadlines": deadlines, "finance": finance_totals(records),
                "bounded_at": 500, "complete": all(len(rows)<500 for rows in (matters, proceedings, records))}


@router.get("/matters")
def register(q: str = Query("", max_length=160), category: str = Query("", max_length=40),
             state: str = Query("", max_length=40), forum: str = Query("", max_length=40),
             order: Literal["recent", "title", "reference"] = "recent", view: Literal["matter", "proceeding"] = "matter",
             offset: int = Query(0, ge=0, le=100000), limit: int = Query(30, ge=1, le=100)):
    access = access_with_entity()
    with access.transaction() as conn:
        params = {"q": q, "category": category, "state": state, "forum": forum, "offset": offset, "limit": limit+1}
        order_sql = {"recent": "created_at desc", "title": "title", "reference": "reference"}[order]
        base = "select matter_id,reference,title,category,state,advisor,created_at" + REGISTER
        if view == "matter":
            rows = conn.execute(base + f" order by {order_sql},matter_id limit %(limit)s offset %(offset)s", params).fetchall()
        else:
            rows = conn.execute(f"""with candidates as ({base})
               select m.*,p.id as proceeding_id,p.reference as case_reference,p.level,p.forum,p.state as proceeding_state
               from candidates m join legal_brain.lit_proceedings p using(matter_id)
               where (%(forum)s='' or p.forum=%(forum)s)
               order by m.{order_sql},m.matter_id,p.id limit %(limit)s offset %(offset)s""", params).fetchall()
        for row in rows[:limit]:
            access.include_litigation(row["matter_id"], "matter", row["matter_id"])
            if view == "proceeding":
                access.include_litigation(row["matter_id"], "proceeding", row["proceeding_id"])
        return {"items": rows[:limit], "next_offset": offset+limit if len(rows)>limit else None}


@router.get("/export")
def export(fmt: Literal["csv", "xlsx"] = "csv"):
    access = access_with_entity()
    with access.transaction() as conn:
        rows = conn.execute("""select matter_id,reference,title,category,state from legal_brain.lit_matters
           where legal_brain.lit_matter_access(org_id,entity_id,matter_id,'litigation.export')
           order by reference limit 1001""").fetchall()
        if len(rows) > 1000:
            raise HTTPException(422, "export_limit")
        for row in rows:
            access.include_litigation(row["matter_id"], "matter", row["matter_id"])
        access.audit(conn, "litigation.register_export")
    columns = ["Reference", "Title", "Category", "Status"]
    data = [[register_cell(row[field]) for field in ("reference", "title", "category", "state")] for row in rows]
    if fmt == "xlsx":
        return Response(_xlsx(columns, data), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": 'attachment; filename="litigation-register.xlsx"'})
    out = StringIO()
    writer = csv.writer(out)
    writer.writerow(columns)
    writer.writerows(data)
    return Response(out.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="litigation-register.csv"'})


@router.post("/matters", status_code=201)
def create_matter(body: Intake):
    access = access_with_entity()
    with access.transaction() as conn:
        matter = body.shared_matter
        if matter is None:
            if access.scope.matter:
                raise Conflict()
            matter = conn.execute("select legal_brain.create_matter(%s,%s,%s,null) as id",
                                  (*scope(access, None)[:2], body.title)).fetchone()["id"]
        lock(conn, matter)
        car = scope(access, matter)
        if conn.execute("select 1 from legal_brain.lit_matters where (org_id,entity_id,matter_id)=(%s,%s,%s)", car).fetchone():
            raise Conflict()
        if not conn.execute("select legal_brain.allowed(%s,%s,%s,'litigation.manage') as ok", car).fetchone()["ok"]:
            raise ResourceDenied()
        advisor = body.advisor or access.subject
        if advisor != access.subject and not conn.execute("select legal_brain.clm_member(%s,%s,%s,%s,'litigation.manage') as ok",
                                                        (*car, advisor)).fetchone()["ok"]:
            raise ResourceDenied()
        conn.execute("""insert into legal_brain.lit_matters(org_id,entity_id,matter_id,title,reference,category,advisor,created_by,private,profile)
            values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", (*car, body.title, "LT-" + matter.hex[:12].upper(), body.category,
            advisor, access.subject, body.confidentiality=="assigned_only",
            Jsonb(body.model_dump(mode="json", exclude={"shared_matter","title","category","advisor","confidentiality"}))))
        event(conn, access, matter, "matter.create")
        return matter_row(conn, access, matter)


@router.get("/matters/{matter}")
def detail(matter: UUID):
    access = access_with_entity()
    with access.transaction() as conn:
        row = matter_row(conn, access, matter)
        args = scope(access, matter)
        proceedings = conn.execute(f"""select * from legal_brain.lit_proceedings where {SCOPED}=(%s,%s,%s)
                  order by created_at,id limit 250""", args).fetchall()
        entries = conn.execute(f"""select * from legal_brain.lit_entries where {SCOPED}=(%s,%s,%s)
                  order by created_at desc,id limit 250""", args).fetchall()
        history = conn.execute(f"""select * from legal_brain.lit_history where {SCOPED}=(%s,%s,%s)
                  order by created_at desc,id limit 100""", args).fetchall()
        for item in proceedings:
            access.include_litigation(matter, "proceeding", item["id"])
        for item in entries:
            access.include_litigation(matter, "entry", item["id"])
        for item in history:
            if item["proceeding_id"]:
                access.include_litigation(matter, "proceeding", item["proceeding_id"])
            if item["entry_id"]:
                access.include_litigation(matter, "entry", item["entry_id"])
        permissions = {code: conn.execute("select legal_brain.lit_matter_access(%s,%s,%s,%s) as ok",
                       (*args, "litigation."+code)).fetchone()["ok"] for code in ("manage","review","finance","export")}
        reminders = conn.execute(f"""select entry_id,run_at,state from legal_brain.lit_reminders
            where {SCOPED}=(%s,%s,%s) order by run_at limit 100""",args).fetchall()
        for item in reminders:
            access.include_litigation(matter, "entry", item["entry_id"])
        return {"matter": row, "proceedings": proceedings, "entries": entries, "history": history, "reminders": reminders,
                "permissions": permissions, "actor": access.subject, "finance": finance_totals(entries)}


@router.post("/matters/{matter}/proceedings", status_code=201)
def create_proceeding(matter: UUID, body: Proceeding):
    access = access_with_entity()
    with access.transaction() as conn:
        lock(conn, matter)
        row = matter_row(conn, access, matter, "litigation.manage")
        if row["state"] == "closed":
            raise Conflict()
        if body.parent:
            parent = child_row(conn, access, matter, body.parent, "proceeding")
            if body.level=="enforcement" and not conn.execute(f"""select exists (select from legal_brain.lit_entries
                where {SCOPED}=(%s,%s,%s) and proceeding_id=%s and kind='judgment' and status='confirmed'
                and payload->>'eligibility'='reported_eligible') as ok""",
                (*scope(access,matter),parent["id"])).fetchone()["ok"]:
                raise Conflict()
        if body.viewer and not conn.execute("select legal_brain.clm_member(%s,%s,%s,%s,'litigation.read') as ok",
                                          (*scope(access, matter), body.viewer)).fetchone()["ok"]:
            raise ResourceDenied()
        identity = uuid4()
        conn.execute("""insert into legal_brain.lit_proceedings(org_id,entity_id,matter_id,id,parent_id,viewer,restricted,
          level,forum,reference,profile,created_by) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
          (*scope(access, matter), identity, body.parent, body.viewer, body.restricted, body.level, body.forum,
           body.reference, Jsonb(body.model_dump(mode="json", exclude={"parent","viewer","restricted","level","forum","reference"})),
           access.subject))
        event(conn, access, matter, "proceeding.create", proceeding=identity)
        return child_row(conn, access, matter, identity, "proceeding")


@router.post("/matters/{matter}/state")
@router.post("/matters/{matter}/proceedings/{proceeding}/state")
def transition(matter: UUID, body: Transition, proceeding: UUID | None = None):
    access = access_with_entity()
    with access.transaction() as conn:
        lock(conn, matter)
        row = matter_row(conn, access, matter, "litigation.manage")
        if proceeding:
            if row["state"] == "closed":
                raise Conflict()
            row = child_row(conn, access, matter, proceeding, "proceeding")
        transitions = PROCEEDING_STATES if proceeding else MATTER_STATES
        current = row["state"]
        if row["revision"] != body.expected or body.target not in transitions[current]:
            raise Conflict()
        needs = {"complaint_submitted": "filing", "registered": "filing", "judgment_issued": "judgment",
                 "appealed": "filing", "cassation_filed": "filing", "settled": "settlement",
                 "enforcement_initiated": "enforcement_action", "enforcement_completed": "enforcement_action"}.get(body.target)
        if needs and not body.record:
            raise Conflict()
        if body.record:
            record = child_row(conn, access, matter, body.record, "entry")
            if record["status"] != "confirmed" or record["proceeding_id"] != proceeding or (needs and record["kind"] != needs):
                raise Conflict()
            if body.target=="settled" and (record["payload"].get("basis")!="agreed" or not record["anchor"]):
                raise Conflict()
            if body.target in ("enforcement_initiated","enforcement_completed") and not record["anchor"]:
                raise Conflict()
            if proceeding and (record["related_id"] or record["kind"] in FINANCIAL or record["contract_id"]):
                raise Conflict()
        if proceeding:
            conn.execute(f"""update legal_brain.lit_proceedings set state=%s,revision=revision+1,
              current_entry=coalesce(%s,current_entry) where {SCOPED}=(%s,%s,%s) and id=%s""",
              (body.target, body.record, *scope(access,matter), proceeding))
        else:
            if body.target == "closed" and not conn.execute("select legal_brain.lit_can_close(%s,%s,%s) as ok",
                                                              scope(access,matter)).fetchone()["ok"]:
                raise Conflict()
            conn.execute(f"update legal_brain.lit_matters set state=%s,revision=revision+1 where {SCOPED}=(%s,%s,%s)",
                         (body.target, *scope(access,matter)))
        event(conn, access, matter, "proceeding.state" if proceeding else "matter.state", body.reason, proceeding=proceeding,
              entry=body.record, prior=current, outcome=body.target, effective=body.effective)
        return {"state": body.target, "revision": body.expected+1}


@router.post("/matters/{matter}/entries", status_code=201)
def create_entry(matter: UUID, body: Entry):
    access = access_with_entity()
    with access.transaction() as conn:
        lock(conn, matter)
        row = matter_row(conn, access, matter, "litigation.manage")
        if row["state"]=="closed":
            raise Conflict()
        model = TYPES.get(body.kind)
        if not model or (body.kind in SOURCE_REQUIRED and not body.source) or (body.kind in PROCEEDING_ONLY and not body.proceeding):
            raise HTTPException(422, "record_requirements_unsatisfied")
        if body.proceeding:
            child_row(conn, access, matter, body.proceeding, "proceeding")
        related = child_row(conn, access, matter, body.related, "entry") if body.related else None
        if body.kind in FINANCIAL and access.store.authorize(conn, replace(access.scope, matter=matter), "litigation.finance") != access.subject:
            raise ResourceDenied()
        try:
            value = model.model_validate(body.payload)
        except ValidationError as exc:
            raise HTTPException(422, "invalid_record_fields") from exc
        payload = value.model_dump(mode="json")
        if body.kind == "deadline":
            if related:
                if (related["kind"]!="deadline" or related["proceeding_id"]!=body.proceeding or
                    related["payload"]["purpose"]!=payload["purpose"] or related["status"]!="confirmed"):
                    raise Conflict()
            payload["result"] = deadline_result(value)
        if body.kind in FINANCIAL and payload["basis"] in ("agreed","received","paid","awarded","invoiced") and not body.source:
            raise HTTPException(422, "source_required_for_confirmed_amount")
        binding = anchor(conn, access, matter, body.source) if body.source else None
        return insert_entry(conn, access, matter, body.kind, payload, proceeding=body.proceeding, related=body.related,
                            binding=binding, document=body.source.document if body.source else None,
                            version=body.source.version if body.source else None)


@router.post("/matters/{matter}/entries/{entry}/review")
def review(matter: UUID, entry: UUID, body: Review):
    access = access_with_entity()
    with access.transaction() as conn:
        lock(conn, matter)
        matter_row(conn, access, matter, "litigation.review")
        record = child_row(conn, access, matter, entry, "entry")
        if record["status"] not in ("candidate", "clarify") or record["kind"] in ("draft", "attachment", "contract_link", "opponent_analysis", "judgment_analysis"):
            raise Conflict()
        if body.decision=="confirmed":
            if record["created_by"]==access.subject and (record["kind"] in FINANCIAL | {"filing","judgment","deadline","enforcement_action"}):
                raise Conflict()
            if record["kind"]=="deadline" and not record["payload"]["result"].get("date"):
                raise Conflict()
            if record["kind"] in ("claim","defence","fact","chronology") and not record["anchor"] and record["payload"]["position"]=="supported":
                raise Conflict()
        conn.execute(f"update legal_brain.lit_entries set status=%s,revision=revision+1 where {SCOPED}=(%s,%s,%s) and id=%s",
                     (body.decision,*scope(access,matter),entry))
        if record["kind"]=="deadline" and body.decision=="confirmed":
            if record["related_id"]:
                superseded = child_row(conn,access,matter,record["related_id"],"entry")
                if superseded["status"]!="confirmed":
                    raise Conflict()
                conn.execute(f"""update legal_brain.lit_entries set status='superseded',revision=revision+1
                   where {SCOPED}=(%s,%s,%s) and id=%s""",(*scope(access,matter),superseded["id"]))
                event(conn,access,matter,"deadline.superseded",body.reason,proceeding=record["proceeding_id"],
                      entry=superseded["id"],prior="confirmed",outcome="superseded")
            conn.execute("""insert into legal_brain.lit_reminders(org_id,entity_id,matter_id,entry_id,requested_by,run_at)
               values (%s,%s,%s,%s,%s,%s)""",(*scope(access,matter),entry,access.subject,
                                              record["payload"]["result"]["internal_reminder_at"]))
        event(conn, access, matter, record["kind"]+".review", body.reason, proceeding=record["proceeding_id"],
              entry=entry,prior=record["status"],outcome=body.decision)
        return child_row(conn, access, matter, entry, "entry")


@router.get("/matters/{matter}/evidence/{entry}")
def preview(matter: UUID, entry: UUID):
    access = access_with_entity()
    with access.transaction() as conn:
        matter_row(conn, access, matter)
        row = child_row(conn, access, matter, entry, "entry")
        source = require_row(row["anchor"])
        text, meta = source_text(conn, access, matter, row["document_id"], row["version_id"], source["page"])
        access.audit(conn, "litigation.evidence_preview", target=row["document_id"])
        return {"anchor": source, "title": meta["title"], "text": text, "entry": entry}


@router.post("/matters/{matter}/analysis", status_code=201)
def analysis(matter: UUID, body: Analyze):
    access = access_with_entity()
    with access.transaction() as conn:
        lock(conn, matter)
        matter_row(conn, access, matter, "litigation.manage")
        source = child_row(conn, access, matter, body.evidence, "entry")
        allowed_kind = "judgment" if body.purpose == "judgment_analysis" else "evidence"
        if source["kind"] != allowed_kind:
            raise Conflict()
        a = require_row(source["anchor"])
        text, meta = source_text(conn, access, matter, source["document_id"], source["version_id"], a["page"])
        payload = {"title": meta["title"], "character": "litigation_strategist", "page": a["page"],
                   "digest": meta["digest"], "findings": candidates(text), "method": "deterministic_passage_candidates",
                   "assessment": "human_review_required"}
        return insert_entry(conn, access, matter, body.purpose, payload, proceeding=source["proceeding_id"],
            related=source["id"], binding=a, document=source["document_id"], version=source["version_id"])


@router.post("/matters/{matter}/draft", status_code=201)
def draft(matter: UUID, body: Draft):
    access = access_with_entity()
    with access.transaction() as conn:
        lock(conn, matter)
        row = matter_row(conn, access, matter, "litigation.manage")
        if row["state"] == "closed" or row["private"] or body.document_type not in studio.TYPES:
            raise Conflict()
        proceeding = None
        if body.proceeding:
            proceeding = p = child_row(conn, access, matter, body.proceeding, "proceeding")
            while p:
                if p["restricted"]:
                    raise Conflict()
                p = child_row(conn,access,matter,p["parent_id"],"proceeding") if p["parent_id"] else None
        scoped_access = replace(access, scope=replace(access.scope,matter=matter))
        result = studio.start_in_transaction(conn, scoped_access, studio.Start(title=body.title,document_type=body.document_type,
            language=body.language,intake=StudioIntake(objective=body.objective,matter_reference=row["reference"],
             represented=row["profile"]["represented"],opponent=row["profile"]["opponent"],
             court=proceeding["forum"] if proceeding else "", stage=proceeding["state"] if proceeding else "",
             jurisdiction=proceeding["profile"]["jurisdiction"] if proceeding else "")))
        return insert_entry(conn,access,matter,"draft",{"title":body.title,"document_type":body.document_type},
            proceeding=body.proceeding,document=result["document"]["id"],version=result["current"]["id"])


@router.post("/matters/{matter}/contract", status_code=201)
def link_contract(matter: UUID, body: ContractLink):
    access = access_with_entity()
    with access.transaction() as conn:
        lock(conn, matter)
        matter_row(conn, access, matter, "litigation.manage")
        row = require_row(conn.execute("""select c.reference,v.document_id,v.version_id from legal_brain.clm_contracts c
          join legal_brain.clm_versions v on (v.org_id,v.entity_id,v.contract_id,v.id)=(c.org_id,c.entity_id,c.id,c.executed_version)
          where (c.org_id,c.entity_id,c.id)=(%s,%s,%s) and v.id=%s""",
          (*scope(access,matter)[:2],body.contract,body.version)).fetchone())
        access.include_contract_version(access.scope.entity,body.contract,body.version)
        return insert_entry(conn,access,matter,"contract_link",{"title":row["reference"],"details":body.reason},
                            contract=body.contract,contract_version=body.version)


@router.post("/matters/{matter}/attachments", status_code=201)
def attachment(matter: UUID, body: FileBody):
    access = access_with_entity()
    with access.transaction() as conn:
        lock(conn, matter)
        row = matter_row(conn, access, matter, "litigation.manage")
        if row["state"] == "closed" or row["private"]:
            raise Conflict()
        document,version = upload(conn,access,row,body)
        return insert_entry(conn,access,matter,"attachment",{"title":body.filename},document=document,version=version)
