"""Contract intelligence, review decisions, execution and ongoing commitments."""

from datetime import date as Date, datetime, time
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from psycopg.types.json import Jsonb

from enterprise.api import access_with_entity, require_row
from enterprise.database import Conflict, ResourceDenied
from .api import FileBody, router
from .domain import Financial, DateRule, Obligation, Passage, Model, Label, Text, POLICIES, RELATION_KINDS
from .domain import CalendarRule, calculate_date, financial_amount
from .records import add_version, approved, bump, compare_versions, contract, entry, event, evidence
from .records import linked, lock, lock_current, member, scoped, source_blocks, upload

POST_SIGNATURE={"executed","active","renewal_review","renewed","suspended","disputed","terminated","expired","closeout"}


class Participant(Model):
    revision:int
    user:UUID
    role:Literal["reader","reviewer","finance"]


@router.post("/contracts/{identity}/participants")
def participate(identity:UUID,body:Participant):
    access=access_with_entity()
    with access.transaction() as conn:
        row=contract(conn,access,identity,"clm.manage",body.revision)
        member(conn,access,row,body.user,{"finance":"clm.finance","reviewer":"clm.approve","reader":"clm.read"}[body.role])
        conn.execute("insert into legal_brain.clm_participants values(%s,%s,%s,%s,%s) on conflict do nothing",
                     (*scoped(access),identity,body.user,body.role))
        count=0
        for record in conn.execute("select id from legal_brain.clm_versions where contract_id=%s limit 80",(identity,)):
            allowed=conn.execute("select legal_brain.clm_grant_document(%s,%s,%s,%s,%s) as ok",
                                (*scoped(access),identity,record["id"],body.user)).fetchone()["ok"]
            count+=bool(allowed)
        event(conn,access,"contract.participant",identity,info={"user":body.user,"role":body.role})
        return {**bump(conn,row),"documents_granted":count}


class ApprovalStage(Model):
    revision:int
    stage:Literal["legal","commercial","finance","department","executive"]
    decision:Literal["request","approved","rejected","changes_requested"]
    reason:Literal["verified","insufficient_evidence","scope_change","other"]="verified"


@router.post("/contracts/{identity}/approval")
def step(identity:UUID,body:ApprovalStage):
    access=access_with_entity()
    permission="clm.manage" if body.decision=="request" else "clm.approve"
    with access.transaction() as conn:
        row=contract(conn,access,identity,permission,body.revision)
        if row["state"]!="internal_approval" or not row["working_version"]:
            raise Conflict()
        chosen=linked(conn,access,row,row["working_version"])
        lock_current(conn,chosen,require_ready=True)
        action="clm."+body.stage
        deciding=body.decision!="request"
        args=(*scoped(access),chosen["document_id"],chosen["version_id"],action)
        if not conn.execute("select legal_brain.clm_approval_step(%s,%s,%s,%s,%s,%s) as ok",(*args,deciding)).fetchone()["ok"]:
            raise Conflict()
        if deciding:
            record=require_row(conn.execute("""update legal_brain.approvals set status=%s,reason_code=%s,
                reviewer=%s,decided_at=now() where (org_id,entity_id,document_id,version_id,action)=(%s,%s,%s,%s,%s)
                and status='pending' and requester<>%s returning id,status""",
                (body.decision,body.reason,access.subject,*args,access.subject)).fetchone())
        else:
            conn.execute("""insert into legal_brain.approvals(org_id,entity_id,document_id,version_id,action,requester)
              values(%s,%s,%s,%s,%s,%s) on conflict do nothing""",(*args,access.subject))
            record=require_row(conn.execute("""select id,status from legal_brain.approvals
                  where (org_id,entity_id,document_id,version_id,action)=(%s,%s,%s,%s,%s)""",args).fetchone())
        event(conn,access,"contract.approval."+body.decision,identity,info={"step":body.stage,"id":record["id"]})
        return record


class ExecutionRegister(Model):
    revision:int
    signed:FileBody
    execution_date:Date
    method:Literal["wet","electronic_reported","imported_unknown"]
    signatory:Label
    capacity:Label
    authority_evidence:Label
    evidence_note:Label


class ExecutionConfirm(Model):
    revision:int
    review_note:Label
    difference_reviewed:bool=False


@router.post("/contracts/{identity}/execution",status_code=201)
def register_execution(identity:UUID,body:ExecutionRegister):
    access=access_with_entity()
    with access.transaction() as conn:
        row=contract(conn,access,identity,"clm.manage",body.revision)
        if not conn.execute("select legal_brain.clm_access(%s,%s,%s,'clm.execute') as ok",
                            (*scoped(access),identity)).fetchone()["ok"]:
            raise ResourceDenied()
        if (row["state"]!="pending_execution" or body.execution_date>datetime.now(ZoneInfo("Asia/Dubai")).date()
             or conn.execute("select 1 from legal_brain.clm_execution where contract_id=%s",(identity,)).fetchone()):
            raise Conflict()
        baseline=linked(conn,access,row,row["approved_version"]) if row["approved_version"] else None
        if baseline:
            lock_current(conn,baseline,require_ready=True)
            if not approved(conn,row,baseline):
                raise Conflict()
        doc,version=upload(conn,access,row,body.signed)
        signed=add_version(conn,access,row,doc,version,"signed")
        uploaded=linked(conn,access,row,signed)
        status=("imported_without_baseline" if baseline is None else
                "exact_bytes" if baseline["digest"]==uploaded["digest"] else "changed_bytes")
        conn.execute("""insert into legal_brain.clm_execution(org_id,entity_id,contract_id,
            signed_version,approved_version,execution_date,sha256,signature_method,signatory,capacity,
            authority_evidence,comparison,evidence_note,registered_by) values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
           (*scoped(access),identity,signed,row["approved_version"],body.execution_date,uploaded["digest"],
             body.method,body.signatory,body.capacity,body.authority_evidence,status,body.evidence_note,access.subject))
        event(conn,access,"execution.registered",identity,info={"signed":signed,"comparison":status})
        return {**bump(conn,row),"signed_version":signed,"signed_document":doc,"comparison":status}


@router.post("/contracts/{identity}/execution/confirm")
def confirm_execution(identity:UUID,body:ExecutionConfirm):
    access=access_with_entity()
    with access.transaction() as conn:
        row=contract(conn,access,identity,"clm.execute",body.revision)
        proof=require_row(conn.execute("select * from legal_brain.clm_execution where contract_id=%s",(identity,)).fetchone())
        if (row["state"]!="pending_execution" or proof["confirmed_by"] or proof["registered_by"]==access.subject
                or proof["approved_version"]!=row["approved_version"]):
            raise Conflict()
        signed=linked(conn,access,row,proof["signed_version"])
        if signed["digest"]!=proof["sha256"]:
            raise Conflict()
        if proof["approved_version"]:
            lock_current(conn,linked(conn,access,row,proof["approved_version"]),require_ready=True)
        comparison_summary={}
        if proof["comparison"]!="exact_bytes" and not body.difference_reviewed:
            raise Conflict()
        if proof["comparison"]=="changed_bytes":
            diff=compare_versions(conn,access,row,proof["approved_version"],proof["signed_version"])
            comparison_summary={"changed_sections":len(diff["changes"]),"exact_bytes":diff["exact_bytes"]}
        result=require_row(conn.execute("""update legal_brain.clm_execution set confirmed_by=%s,confirmed_at=now(),
           discrepancy_reason=%s where contract_id=%s and confirmed_by is null returning confirmed_by,confirmed_at""",
           (access.subject,body.review_note,identity)).fetchone())
        event(conn,access,"execution.confirmed",identity,info={"signed":proof["signed_version"],**comparison_summary})
        return result


class Analysis(Model):
    revision:int
    version:UUID
    language:Literal["en","ar","bilingual"]="en"
    operation:Literal["review","extract"]="review"


def analyze_contract(conn,access,row,version,language):
    from clause_intelligence import AnalysisRequest, ClauseError, Document, analyze

    item=linked(conn,access,row,version)
    parts,method=source_blocks(conn,access,row,item)
    delimiter="\n\n"
    full=delimiter.join(parts.values())
    try:
        result=analyze(AnalysisRequest(Document(str(item["document_id"]),full,str(item["version_id"])),
          document_type=row["category"],client_role=(row["terms"].get("represented_party") or "unspecified")[:120],language=language))
    except ClauseError as exc:
        raise HTTPException(422,"contract_analysis_unavailable") from exc
    bounds=[]
    edge=0
    for name,text in parts.items():
        bounds.append((name,edge,edge+len(text)))
        edge+=len(text)+len(delimiter)
    def source(span):
        for name,start,end in bounds:
            if start<=span["start"]<span["end"]<=end and full[span["start"]:span["end"]]==span["quote"]:
                return {"section":name,"start":span["start"]-start,"end":span["end"]-start,
                  "quote":span["quote"],"document_version":item["version_id"],"document":item["document_id"],
                  "sha256":item["digest"],"method":method,"version":version}
        return None
    result_fields={}
    for group in ("parties","obligations","dates","financial_terms","conditions"):
        result_fields[group]=[{"value":{k:v for k,v in record.items() if k not in ("evidence","context")},
                  "source":mapped} for record in result[group][:40] if (mapped:=source(record["evidence"]))]
    reviewed=[]
    for finding in result["findings"][:40]:
        spans=[mapped for span in finding["evidence"] if (mapped:=source(span))]
        reviewed.append({**{key:value for key,value in finding.items() if key not in ("evidence","contradictory_evidence")},
                         "evidence":spans})
    return {"version":version,"method":"deterministic_clause_engine","approval":"human_review_required",
            "findings":reviewed,"extracted_candidates":result_fields,
            "missing_information":result["missing_information"],"reviewed_scope":list(parts)}


@router.post("/contracts/{identity}/analysis")
def analyze_version(identity:UUID,body:Analysis):
    access=access_with_entity()
    with access.transaction() as conn:
        row=contract(conn,access,identity,"clm.manage",body.revision)
        output=analyze_contract(conn,access,row,body.version,body.language)
        output["extracted_candidates"]["financial_terms"]=[
            {**item,"value":{key:value for key,value in item["value"].items() if key not in ("amount","currency")}}
            for item in output["extracted_candidates"]["financial_terms"]]
        entry_id=entry(conn,access,row,"review",output,body.version)
        event(conn,access,"contract."+body.operation,identity,info={"version":body.version})
        return {"activity":"findings_available","character":"contract_counsel",
                "entry":entry_id["id"],"report":output}


class Round(Model):
    title:Label
    direction:Literal["received","sent","internal"]
    received_on:Date|None=None
    sent_on:Date|None=None
    summary:Text=""
    positions:Text=""
    decision:Literal["open","accepted","rejected"]="open"
    correspondence_reference:Label|None=None


class Relationship(Model):
    target:UUID
    relation:Label
    effective:Date|None=None
    note:Label
    status:Literal["confirmed","candidate"]="candidate"


class Milestone(Model):
    legal_date:Date
    note:Label
    source:Passage


class EntryBody(Model):
    revision:int
    source_contract:UUID|None=None
    kind:Literal["obligation","financial","date","relationship","round","correspondence","termination","renewal"]
    version:UUID|None=None
    obligation:Obligation|None=None
    financial:Financial|None=None
    date:DateRule|None=None
    relationship:Relationship|None=None
    round:Round|None=None
    correspondence:Round|None=None
    renewal:Milestone|None=None
    termination:Milestone|None=None


@router.post("/contracts/{identity}/entries",status_code=201)
def create_entry(identity:UUID,body:EntryBody):
    value=getattr(body,body.kind)
    if value is None or any(getattr(body,key) is not None for key in EntryBody.model_fields
                             if key not in ("revision","kind","version","source_contract",body.kind)):
        raise HTTPException(422,"one_typed_entry_required")
    access=access_with_entity()
    with access.transaction() as conn:
        row=contract(conn,access,identity,"clm.manage",body.revision)
        if row["state"] in ("archived","cancelled","closeout","rejected"):
            raise Conflict()
        content=value.model_dump(mode="json")
        anchor=getattr(value,"source",None)
        source=anchor.version if anchor else body.version
        if source and (body.version is not None and body.version!=source):
            raise HTTPException(422,"source_version_mismatch")
        dependency=row
        if body.source_contract and body.source_contract!=identity:
            if not anchor or body.kind not in ("obligation","financial","date","termination","renewal"):
                raise Conflict()
            if not current_authority(conn,access,row,body.source_contract,source):
                raise Conflict()
            dependency=contract(conn,access,body.source_contract)
        if anchor:
            content["source"]=evidence(conn,access,dependency,anchor)
            content["source"]["contract"]=str(dependency["id"])
        elif source:
            linked(conn,access,row,source)
        if body.kind=="financial":
            try:
                content["calculation"]=financial_amount(value)
            except (ArithmeticError,ValueError) as exc:
                raise HTTPException(422,"financial_bound") from exc
        if body.kind=="date":
            content["calculation"]=calculate_date(value.rule)
        if body.kind=="obligation" and value.owner:
            member(conn,access,row,value.owner)
        if body.kind=="relationship":
            related=contract(conn,access,value.target)
            if value.target==identity or value.relation not in RELATION_KINDS or related["entity_id"]!=row["entity_id"]:
                raise Conflict()
            content["conflict_review_required"]=value.relation in ("amendment","superseding","extension","renewal")
        initial="open" if body.kind in ("round","correspondence") else "candidate"
        result=entry(conn,access,row,body.kind,content,source,initial,source_contract=dependency["id"])
        event(conn,access,"entry."+body.kind,identity,info={"entry":result["id"]} if body.kind!="financial" else {})
        return {**result,"status":initial}


class EntryDecision(Model):
    entry:UUID
    revision:int
    action:Literal["confirm","schedule","complete","waive","dispute","supersede","reject","cancel"]
    reason:Label
    completion_evidence:Text=""
    replacement:UUID|None=None
    risk:Literal["low","medium","high"]|None=None


def current_authority(conn,access,row,source_contract,key):
    if not key:
        return False
    if source_contract==row["id"] and key==row["executed_version"]:
        linked(conn,access,row,key)
        return True
    for relation in conn.execute("""select payload from legal_brain.clm_entries
              where contract_id=%s and kind='relationship' and status='confirmed'""",(row["id"],)):
        target=relation["payload"]
        day=today()
        if target.get("effective") and target["effective"]<=day.isoformat() and target["relation"] in (
              "amendment","extension","renewal","superseding"):
            if UUID(target["target"])!=source_contract:
                continue
            amendment=contract(conn,access,source_contract)
            if amendment["executed_version"]==key:
                linked(conn,access,amendment,key)
                return True
    return False


def today():
    return datetime.now(ZoneInfo("Asia/Dubai")).date()


@router.post("/contracts/{identity}/entry-decision")
def entry_change(identity:UUID,body:EntryDecision):
    access=access_with_entity()
    with access.transaction() as conn:
        lock(conn,identity)
        row=contract(conn,access,identity,"clm.manage")
        record=require_row(conn.execute("""select id,kind,status,payload,source_contract_id,source_version,revision
              from legal_brain.clm_entries where contract_id=%s and id=%s""",(identity,body.entry)).fetchone())
        if record["revision"]!=body.revision:
            raise Conflict()
        allowed={"confirm":{"candidate"},"reject":{"candidate","open"},"schedule":{"confirmed","scheduled"},
          "complete":{"confirmed","scheduled","open"},"waive":{"confirmed","scheduled"},"dispute":{"confirmed","scheduled","completed"},
          "supersede":{"confirmed","scheduled","disputed"},"cancel":{"candidate","confirmed","scheduled","open"}}
        if record["status"] not in allowed[body.action]:
            raise Conflict()
        content=record["payload"].copy()
        kind=record["kind"]
        result={"confirm":"confirmed","reject":"rejected","schedule":"scheduled","complete":"completed",
            "waive":"waived","dispute":"disputed","supersede":"superseded","cancel":"cancelled"}[body.action]
        if record["source_version"]:
            owner=contract(conn,access,record["source_contract_id"]) if record["source_contract_id"]!=identity else row
            linked(conn,access,owner,record["source_version"])
        if body.action=="confirm":
            if kind in ("obligation","financial","date","renewal","termination"):
                if row["state"] not in POST_SIGNATURE or not current_authority(conn,access,row,record["source_contract_id"],record["source_version"]):
                    raise Conflict()
            if kind=="review" and not body.risk:
                raise HTTPException(422,"human_risk_classification_required")
            if kind=="review" and record["source_version"]==row["working_version"]:
                bump(conn,row,risk=body.risk)
            if kind=="obligation" and not content.get("owner"):
                raise HTTPException(422,"obligation_owner_required")
            if kind=="date" and (content["calculation"]["status"]!="calculated_candidate" or content["basis"]=="statutory_unverified"):
                raise Conflict()
            if kind=="relationship":
                target=contract(conn,access,UUID(content["target"]))
                if content["relation"] in ("amendment","extension","renewal","superseding"):
                    if not target["executed_version"] or not content.get("effective"):
                        raise Conflict()
                    linked(conn,access,target,target["executed_version"])
                    exists=conn.execute("""select 1 from legal_brain.clm_entries where contract_id=%s and id<>%s
                     and kind='relationship' and status='confirmed' and payload->>'effective'=%s
                     and payload->>'relation' in ('amendment','extension','renewal','superseding')""",
                     (identity,body.entry,content["effective"])).fetchone()
                    if exists:
                        raise Conflict()
        if body.action=="complete":
            if not body.completion_evidence:
                raise HTTPException(422,"completion_evidence_required")
            content["completion_evidence"]=body.completion_evidence
            if kind=="financial":
                content["fulfilment"]="USER_CONFIRMED_NOT_ACCOUNTING_TRANSACTION"
        if body.action=="supersede":
            replacement=require_row(conn.execute("""select kind,status from legal_brain.clm_entries
                where contract_id=%s and id=%s and id<>%s""",(identity,body.replacement,body.entry)).fetchone())
            if replacement["kind"]!=kind or replacement["status"] not in ("confirmed","scheduled"):
                raise Conflict()
            content["superseded_by"]=str(body.replacement)
        if body.action=="schedule":
            if kind not in ("date","obligation") or row["state"] not in POST_SIGNATURE:
                raise Conflict()
            day=content.get("due") if kind=="obligation" else content["calculation"].get("date")
            if not day:
                raise Conflict()
            offset=0
            repeats=12 if content.get("recurrence") in ("monthly","annual") else 1
            for i in range(repeats):
                if i:
                    offset=i*(1 if content["recurrence"]=="monthly" else 12)
                occur=Date.fromisoformat(calculate_date(CalendarRule(trigger_date=Date.fromisoformat(day),
                        trigger_event="confirmed_due",offset=offset,units="months"))["date"])
                scheduled=datetime.combine(occur,time(9),tzinfo=ZoneInfo(content.get("rule",{}).get("timezone","Asia/Dubai")))
                conn.execute("""insert into legal_brain.clm_reminders
                  (org_id,entity_id,contract_id,entry_id,occurrence,run_at,requested_by,session_digest)
                  values(%s,%s,%s,%s,%s,%s,%s,%s) on conflict(org_id,entity_id,contract_id,entry_id,occurrence) do nothing""",
                  (*scoped(access),identity,body.entry,occur,scheduled,access.subject,access.digest))
        result=require_row(conn.execute("""update legal_brain.clm_entries set status=%s,payload=%s,revision=revision+1,
          changed_by=%s,changed_at=now() where contract_id=%s and id=%s returning id,status,revision""",
          (result,Jsonb(content),access.subject,identity,body.entry)).fetchone())
        event(conn,access,"entry."+body.action,identity,info={"entry":body.entry,"reason":body.reason} if kind!="financial" else {})
        return result
