"""Contract register, intake and governed lifecycle API."""

import csv
from datetime import date as Date, datetime, timedelta
from decimal import Decimal
from io import BytesIO, StringIO
import re
from typing import Literal
from uuid import UUID, uuid4
from xml.etree.ElementTree import Element, SubElement, tostring
from zipfile import ZipFile, ZIP_DEFLATED
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from psycopg.types.json import Jsonb
from starlette.responses import Response

from enterprise.api import access_with_entity, require_row
from enterprise.database import Conflict, ResourceDenied
from studio import api as studio
from studio.domain import Intake

from .domain import CATEGORIES, CATEGORY_FIELDS, DEPARTMENTS, INTAKE_TYPES, POLICIES, TRANSITIONS
from .domain import Change, ContractTerms, Counterparty, Label, Language, Model, Request, RequestAction, Risk, TermsChange, Text, register_cell
from .records import add_version, approvals, approved, bump, canonical_party, compare_versions
from .records import contract, event, linked, lock, lock_current, member, scoped, upload

router = APIRouter(prefix="/enterprise/clm")
WRITE_STATES = {"intake","drafting","legal_review","negotiation","internal_approval"}
PRIVATE_FIELDS = {"currency","basis","nominal_value","tax_treatment"}
SEPARATE_FIELDS = {"commission_basis","commission_rate","service_charges","security_deposit","escalation"}
LIST_SQL = """select c.id,c.entity_id,c.reference,c.title,c.category,c.department,c.state,c.risk,c.advisor,
    c.created_at,c.terms->>'commencement' as commencement,c.terms->>'expiry' as expiry,
    (select min(x.payload#>>'{calculation,date}') from legal_brain.clm_entries x where x.contract_id=c.id
       and x.kind='date' and x.status in ('confirmed','scheduled') and x.payload->>'purpose'='notice') as notice_date,
    f.payload as finance,
    coalesce(p.name,r.payload->>'proposed_party') as counterparty
    from legal_brain.clm_contracts c
    left join legal_brain.clm_finance_terms f on (f.org_id,f.entity_id,f.contract_id)=(c.org_id,c.entity_id,c.id)
    left join legal_brain.clm_counterparties p on (p.org_id,p.entity_id,p.id)=(c.org_id,c.entity_id,c.counterparty_id)
    left join legal_brain.clm_requests r on (r.org_id,r.entity_id,r.id)=(c.org_id,c.entity_id,c.request_id)
    where (%(q)s='' or strpos(lower(c.title||' '||c.reference||' '||coalesce(p.name,'')),lower(%(q)s))>0)
      and (%(state)s='' or c.state=%(state)s) and (%(category)s='' or c.category=%(category)s)
      and (%(department)s='' or c.department=%(department)s) and (%(risk)s='' or c.risk=%(risk)s)
      and (%(party)s::uuid is null or c.counterparty_id=%(party)s)
      and (%(advisor)s::uuid is null or c.advisor=%(advisor)s)
      and (%(expiry_from)s::date is null or c.terms->>'expiry'>=%(expiry_from)s::date::text)
      and (%(expiry_to)s::date is null or c.terms->>'expiry'<=%(expiry_to)s::date::text)
      and (%(renewal)s='' or c.terms->>'renewal'=%(renewal)s)"""
SORTS={"recent":"c.created_at desc,c.id","title":"c.title,c.id","expiry":"expiry asc nulls last,c.id",
       "lifecycle":"c.state,c.created_at desc,c.id"}


@router.get("/catalog")
def catalog():
    return {"categories":CATEGORIES,"category_fields":CATEGORY_FIELDS,"departments":DEPARTMENTS,"request_types":INTAKE_TYPES,
            "transitions":TRANSITIONS,"approval_policies":POLICIES,"studio_templates":"synthetic",
            "execution":"registration_only"}


@router.get("/identity")
def identity():
    access=access_with_entity()
    with access.transaction() as conn:
        return {"user_id":access.subject,"entity":access.scope.entity,
                "can_manage":access.store.authorize(conn,access.scope,"clm.manage")==access.subject}


@router.get("/requests")
def requests():
    access=access_with_entity()
    with access.transaction() as conn:
        return conn.execute("""select id,matter_id,requester,advisor,status,revision,payload,created_at
          from legal_brain.clm_requests order by created_at desc,id limit 100""").fetchall()


@router.post("/requests",status_code=201)
def create_request(body:Request):
    access=access_with_entity()
    with access.transaction() as conn:
        identity=uuid4()
        conn.execute("""insert into legal_brain.clm_requests(org_id,entity_id,id,matter_id,requester,payload)
             values (%s,%s,%s,%s,%s,%s)""",
             (*scoped(access),identity,access.scope.matter,access.subject,Jsonb(body.model_dump(mode="json"))))
        event(conn,access,"request.submitted",identity,request=True,after="submitted")
        return {"id":identity,"status":"submitted","revision":1}


@router.post("/requests/{identity}/action")
def update_request(identity:UUID,body:RequestAction):
    access=access_with_entity()
    with access.transaction() as conn:
        lock(conn,identity)
        item=require_row(conn.execute("select * from legal_brain.clm_requests where id=%s",(identity,)).fetchone())
        if item["revision"]!=body.revision or item["status"] in {"cancelled","converted"}:
            raise Conflict()
        manage=access.store.authorize(conn,access.scope,"clm.manage")==access.subject
        if not manage and (body.action!="cancel" or item["requester"]!=access.subject):
            raise ResourceDenied()
        payload=item["payload"].copy()
        if body.priority:
            if not manage:
                raise ResourceDenied()
            payload["priority"]=body.priority
        if body.action in ("clarify","return") and not body.note:
            raise HTTPException(422,"request_note_required")
        if body.advisor:
            if not manage:
                raise ResourceDenied()
            member(conn,access,item,body.advisor,"clm.manage")
        target={"assign":item["status"],"accept":"intake","clarify":"clarification","return":"returned",
                "cancel":"cancelled","convert":"converted"}[body.action]
        advisor=body.advisor or item["advisor"] or (access.subject if manage and body.action=="accept" else None)
        result=None
        if body.action=="convert":
            if item["status"]!="intake" or advisor not in (None,access.subject):
                raise Conflict()
            cp=canonical_party(conn,body.counterparty)
            uid=uuid4()
            conn.execute("""insert into legal_brain.clm_contracts(org_id,entity_id,id,matter_id,request_id,
                counterparty_id,owner_id,advisor,reference,title,category,department,terms)
                values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (*scoped(access),uid,item["matter_id"],identity,cp["id"] if cp else None,item["requester"],
                 access.subject,"CL-"+uid.hex[:12].upper(),payload["title"],payload["category"],payload["department"],
                 Jsonb(_public_terms(ContractTerms()))))
            event(conn,access,"contract.created",uid,after="intake")
            result=uid
        change=conn.execute("""update legal_brain.clm_requests set status=%s,advisor=%s,payload=%s,revision=revision+1
            where id=%s returning id,status,revision""",(target,advisor,Jsonb(payload),identity)).fetchone()
        event(conn,access,"request."+body.action,identity,request=True,before=item["status"],after=target,
              info={"note":body.note,"contract":result})
        return {**change,"contract":result}


class Reconcile(Model):
    target: UUID
    reason: Label


@router.get("/counterparties")
def counterparties():
    access=access_with_entity()
    with access.transaction() as conn:
        return conn.execute("""select id,name,payload,merged_into from legal_brain.clm_counterparties
           order by created_at desc,id limit 150""").fetchall()


@router.post("/counterparties",status_code=201)
def create_party(body:Counterparty):
    access=access_with_entity()
    key=re.sub(r"\s+"," ",("reg:"+body.registration if body.registration else "name:"+body.name).casefold())
    key=f"{body.kind}:{body.jurisdiction.casefold()}:{key}"
    with access.transaction() as conn:
        result=conn.execute("""insert into legal_brain.clm_counterparties
            (org_id,entity_id,name,identity_key,payload,created_by) values(%s,%s,%s,%s,%s,%s)
            returning id,name""",(*scoped(access),body.name,key,Jsonb(body.model_dump(mode="json")),access.subject)).fetchone()
        access.audit(conn,"clm.counterparty.created",target=result["id"])
        return result


@router.post("/counterparties/{identity}/reconcile")
def merge_party(identity:UUID,body:Reconcile):
    if identity==body.target:
        raise Conflict()
    access=access_with_entity()
    with access.transaction() as conn:
        for target in sorted((identity,body.target)):
            lock(conn,target)
        canonical_party(conn,identity)
        canonical_party(conn,body.target)
        require_row(conn.execute("""update legal_brain.clm_counterparties set merged_into=%s
            where id=%s and merged_into is null returning id""",(body.target,identity)).fetchone())
        access.audit(conn,"clm.counterparty.reconciled",target=identity)
        return {"redirect":body.target,"historic_contract_links_preserved":True}


def _public_terms(terms):
    content=terms.model_dump(mode="json",exclude=PRIVATE_FIELDS)
    content["category_fields"]={k:v for k,v in terms.category_fields.items() if k not in SEPARATE_FIELDS}
    return content


@router.get("/contracts")
def register(q:str=Query("",max_length=120),state:str=Query("",max_length=30),category:str=Query("",max_length=40),
             department:str=Query("",max_length=40),risk:str=Query("",max_length=16),party:UUID|None=None,advisor:UUID|None=None,
             expiry_from:Date|None=None,expiry_to:Date|None=None,renewal:str=Query("",max_length=20),
             sort:Literal["recent","title","expiry","lifecycle"]="recent",page:int=Query(1,ge=1,le=500)):
    access=access_with_entity()
    args={"q":q,"state":state,"category":category,"department":department,"risk":risk,"party":party,"advisor":advisor,
          "expiry_from":expiry_from,"expiry_to":expiry_to,"renewal":renewal,"offset":20*(page-1)}
    with access.transaction() as conn:
        rows=conn.execute(LIST_SQL+f" order by {SORTS[sort]} limit 21 offset %(offset)s",args).fetchall()
        return {"rows":rows[:20],"page":page,"next":len(rows)>20}


class QuickContract(Model):
    """عقد جديد بلا استمارة: عنوان وموضوع فقط، والباقي افتراضي."""

    title: Label
    objective: Label
    category: Label = "service"
    counterparty: str = ""


@router.post("/contracts/quick",status_code=201)
def quick_contract(body:QuickContract):
    """يجمع الطلب والقبول والتحويل في معاملة واحدة لمن يملك `clm.manage`.

    السجلّ يبقى كاملاً: أحداث request.submitted وrequest.accept وrequest.convert
    وcontract.created تُكتب كلها. ومن لا يملك الصلاحية يُرفض ويبقى له مسار الطلب العادي.
    """
    access=access_with_entity()
    name=re.sub(r"\s+"," ",body.counterparty).strip()[:180]
    request=Request(title=body.title.strip()[:180] or body.objective[:180],category=body.category,department="legal",
                    request_kind="draft",objective=body.objective.strip()[:4000],proposed_party=name)
    with access.transaction() as conn:
        if access.store.authorize(conn,access.scope,"clm.manage")!=access.subject:
            raise ResourceDenied()
        party=None
        if name:
            key=f"corporate::name:{name.casefold()}"
            party=conn.execute("select id,name from legal_brain.clm_counterparties where identity_key=%s and merged_into is null",
                               (key,)).fetchone()
            if not party:
                data=Counterparty(name=name,kind="corporate")
                party=conn.execute("""insert into legal_brain.clm_counterparties
                    (org_id,entity_id,name,identity_key,payload,created_by) values(%s,%s,%s,%s,%s,%s)
                    returning id,name""",(*scoped(access),name,key,Jsonb(data.model_dump(mode="json")),access.subject)).fetchone()
                access.audit(conn,"clm.counterparty.created",target=party["id"])
        request_id=uuid4()
        conn.execute("""insert into legal_brain.clm_requests(org_id,entity_id,id,matter_id,requester,advisor,status,revision,payload)
             values (%s,%s,%s,%s,%s,%s,'converted',3,%s)""",
             (*scoped(access),request_id,access.scope.matter,access.subject,access.subject,Jsonb(request.model_dump(mode="json"))))
        event(conn,access,"request.submitted",request_id,request=True,after="submitted")
        event(conn,access,"request.accept",request_id,request=True,before="submitted",after="intake")
        uid=uuid4()
        conn.execute("""insert into legal_brain.clm_contracts(org_id,entity_id,id,matter_id,request_id,
            counterparty_id,owner_id,advisor,reference,title,category,department,terms)
            values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (*scoped(access),uid,access.scope.matter,request_id,party["id"] if party else None,access.subject,
             access.subject,"CL-"+uid.hex[:12].upper(),request.title,request.category,request.department,
             Jsonb(_public_terms(ContractTerms()))))
        event(conn,access,"request.convert",request_id,request=True,before="intake",after="converted",info={"contract":uid})
        event(conn,access,"contract.created",uid,after="intake")
        return {"id":uid,"reference":"CL-"+uid.hex[:12].upper(),"state":"intake"}


@router.get("/contracts/{identity}")
def detail(identity:UUID):
    access=access_with_entity()
    with access.transaction() as conn:
        row=contract(conn,access,identity)
        if row["financial_terms"]:
            access.include_contract(row["entity_id"],identity,"clm.finance")
        flags=conn.execute("""select legal_brain.clm_access(%s,%s,%s,'clm.manage') as can_manage,
           legal_brain.clm_access(%s,%s,%s,'clm.approve') as can_approve,
           legal_brain.clm_access(%s,%s,%s,'clm.execute') as can_execute""",(*scoped(access),identity)*3).fetchone()
        versions=conn.execute("""select r.id,r.document_id,r.version_id,r.origin,r.received_on,r.sent_on,
           r.notes,r.actor,r.created_at,v.mime_type,v.filename,v.digest,v.sequence
           from legal_brain.clm_versions r join legal_brain.document_versions v
           on (r.org_id,r.entity_id,r.document_id,r.version_id)=(v.org_id,v.entity_id,v.document_id,v.id)
           where r.contract_id=%s order by r.created_at desc,r.id limit 80""",(identity,)).fetchall()
        part={entry["id"]:entry for entry in versions}
        for version in versions:
            access.include_contract_version(row["entity_id"],identity,version["id"])
        execution=conn.execute("select * from legal_brain.clm_execution where contract_id=%s",(identity,)).fetchone()
        entries=conn.execute("""select id,source_contract_id,source_version,kind,status,payload,revision,actor,changed_by,created_at,changed_at
           from legal_brain.clm_entries where contract_id=%s order by created_at desc,id limit 160""",(identity,)).fetchall()
        for value in entries:
            if value["source_version"]:
                access.include_contract_version(row["entity_id"],value["source_contract_id"],value["source_version"])
        for field in ("working_version","approved_version","executed_version"):
            if row[field] not in part:
                row[field]=None
        return {"contract":row,"permissions":flags,"versions":versions,"entries":entries,"execution":execution,
                "approvals":approvals(conn,part[row["working_version"]]) if row["working_version"] else [],
                "participants":conn.execute("select user_id,role from legal_brain.clm_participants where contract_id=%s",(identity,)).fetchall(),
                "events":conn.execute("""select code,from_state,to_state,actor,created_at from legal_brain.clm_events
                     where contract_id=%s order by id desc limit 80""",(identity,)).fetchall(),
                "reminders":conn.execute("""select id,entry_id,occurrence,run_at,state from legal_brain.clm_reminders
                     where contract_id=%s order by run_at,id limit 80""",(identity,)).fetchall()}


@router.post("/contracts/{identity}/terms")
def change_terms(identity:UUID,body:TermsChange):
    access=access_with_entity()
    with access.transaction() as conn:
        row=contract(conn,access,identity,"clm.manage",body.revision)
        if row["state"] not in WRITE_STATES:
            raise Conflict()
        if row["working_version"] and (row["state"]=="internal_approval"
             or approvals(conn,linked(conn,access,row,row["working_version"]))):
            raise Conflict()
        chosen=canonical_party(conn,body.counterparty) if body.counterparty else None
        permitted=set(CATEGORY_FIELDS.get(CATEGORIES[row["category"]],()))
        if set(body.terms.category_fields)-permitted:
            raise HTTPException(422,"contract_category_field_invalid")
        finance=body.terms.model_dump(mode="json",include=PRIVATE_FIELDS)|{"category_fields":
            {k:v for k,v in body.terms.category_fields.items() if k in SEPARATE_FIELDS}}
        conn.execute("""insert into legal_brain.clm_finance_terms values(%s,%s,%s,%s)
             on conflict(org_id,entity_id,contract_id) do update set payload=excluded.payload""",
             (*scoped(access),identity,Jsonb(finance)))
        changed=bump(conn,row,terms=Jsonb(_public_terms(body.terms)),
                     counterparty_id=chosen["id"] if chosen else row["counterparty_id"],approved_version=None)
        event(conn,access,"contract.terms",identity)
        return changed


@router.post("/contracts/{identity}/state")
def transition(identity:UUID,body:Change):
    access=access_with_entity()
    with access.transaction() as conn:
        row=contract(conn,access,identity,"clm.manage",body.revision)
        proposed=body.state
        if proposed not in TRANSITIONS[row["state"]]:
            raise Conflict()
        settings=conn.execute("select payload->>'request_kind' as kind from legal_brain.clm_requests where id=%s",
                              (row["request_id"],)).fetchone()
        imported=settings and settings["kind"]=="register_signed"
        updates={"state":proposed}
        if proposed=="pending_execution" and row["state"]=="intake" and not imported:
            raise Conflict()
        if row["state"]=="pending_execution" and proposed!="executed" and conn.execute(
               "select id from legal_brain.clm_versions where contract_id=%s and origin='signed' limit 1",(identity,)).fetchone():
            raise Conflict()
        if proposed in ("legal_review","negotiation","internal_approval","pending_execution") and not (
                imported and row["state"]=="intake" and proposed=="pending_execution"):
            if not row["working_version"]:
                raise Conflict()
            current=linked(conn,access,row,row["working_version"])
            lock_current(conn,current,require_ready=proposed in ("internal_approval","pending_execution"))
            if proposed in ("internal_approval","pending_execution") and not row["counterparty_id"]:
                raise Conflict()
            if proposed=="internal_approval" and not conn.execute("""select 1 from legal_brain.clm_entries
                 where contract_id=%s and kind='review' and source_version=%s and status='confirmed' limit 1""",
                 (identity,current["id"])).fetchone():
                raise Conflict()
            if proposed=="pending_execution":
                if not approved(conn,row,current):
                    raise Conflict()
                updates["approved_version"]=current["id"]
        if proposed=="executed":
            proof=require_row(conn.execute("""select signed_version,approved_version,confirmed_by
                from legal_brain.clm_execution where contract_id=%s""",(identity,)).fetchone())
            if not proof["confirmed_by"] or proof["approved_version"]!=row["approved_version"]:
                raise Conflict()
            if row["approved_version"]:
                lock_current(conn,linked(conn,access,row,row["approved_version"]),require_ready=True)
            updates["executed_version"]=proof["signed_version"]
        if proposed in ("active","renewal_review","renewed","terminated","suspended"):
            if not row["executed_version"]:
                raise Conflict()
            linked(conn,access,row,row["executed_version"])
        if proposed=="active":
            effective=row["terms"].get("effective") or row["terms"].get("commencement")
            if not effective or Date.fromisoformat(effective)>datetime.now(ZoneInfo("Asia/Dubai")).date():
                raise Conflict()
        if proposed in ("terminated","renewed"):
            recorded=conn.execute("""select id from legal_brain.clm_entries where contract_id=%s and kind=%s
                and status='confirmed' limit 1""",(identity,"termination" if proposed=="terminated" else "renewal")).fetchone()
            if not recorded:
                raise Conflict()
        if proposed=="expired":
            expires=row["terms"].get("expiry")
            if not expires or Date.fromisoformat(expires)>=datetime.now(ZoneInfo("Asia/Dubai")).date():
                raise Conflict()
        if proposed=="closeout" and conn.execute("""select id from legal_brain.clm_entries where contract_id=%s
             and kind in ('obligation','occurrence') and status in ('confirmed','scheduled','disputed') limit 1""",
             (identity,)).fetchone():
            raise Conflict()
        changed=bump(conn,row,**updates)
        event(conn,access,"contract.transition",identity,before=row["state"],after=proposed,info={"reason":body.reason})
        return changed


class StudioStart(Model):
    revision:int
    language:Language
    instructions:Text=""


class FileBody(Model):
    filename:Label
    mime:Literal["text/plain","application/pdf","application/vnd.openxmlformats-officedocument.wordprocessingml.document"]
    base64:str


class VersionBody(Model):
    revision:int
    origin:Literal["studio","counterparty","internal"]
    document:UUID|None=None
    version:UUID|None=None
    upload:FileBody|None=None
    received_on:Date|None=None
    sent_on:Date|None=None
    notes:Text=""


@router.post("/contracts/{identity}/draft")
def new_draft(identity:UUID,body:StudioStart):
    access=access_with_entity()
    with access.transaction() as conn:
        row=contract(conn,access,identity,"clm.manage",body.revision)
        if row["state"] not in ("intake","drafting","legal_review","negotiation"):
            raise Conflict()
        terms=row["terms"]
        request=require_row(conn.execute("select payload from legal_brain.clm_requests where id=%s",(row["request_id"],)).fetchone())["payload"]
        counterparty=canonical_party(conn,row["counterparty_id"])
        finance=row["financial_terms"] or {}
        value=(finance.get("currency") or "")+" "+(finance.get("nominal_value") or "")
        intake=Intake(objective=request["objective"],represented=terms.get("represented_party",""),
            opponent=counterparty["name"][:160] if counterparty else request.get("proposed_party","")[:160],
            matter_reference=row["reference"],jurisdiction=terms.get("jurisdiction","")[:160],
            amount=value.strip(),instructions=body.instructions,agreement_reference=terms.get("external_reference","")[:160])
        scope=access.scope
        if scope.matter!=row["matter_id"]:
            raise HTTPException(422,"select_contract_matter_scope")
        start=studio.start_in_transaction(conn,access,studio.Start(title=row["title"][:160],language=body.language,
             document_type=CATEGORIES[row["category"]],intake=intake))
        link=add_version(conn,access,row,start["document"]["id"],start["current"]["id"],"studio")
        changed=bump(conn,row,working_version=link,approved_version=None,
                     state="drafting" if row["state"]=="intake" else row["state"])
        event(conn,access,"contract.studio_draft",identity,before=row["state"],after=changed["state"],info={"version":link})
        return {**changed,"studio_document":start["document"]["id"],"studio_version":start["current"]["id"]}


@router.post("/contracts/{identity}/versions",status_code=201)
def attach_version(identity:UUID,body:VersionBody):
    access=access_with_entity()
    with access.transaction() as conn:
        row=contract(conn,access,identity,"clm.manage",body.revision)
        if row["state"] not in WRITE_STATES:
            raise Conflict()
        if body.upload and not body.document and not body.version and body.origin!="studio":
            doc,version=upload(conn,access,row,body.upload)
        elif not body.upload and body.document and body.version:
            doc,version=body.document,body.version
        else:
            raise HTTPException(422,"choose_one_document_source")
        link=add_version(conn,access,row,doc,version,body.origin,body.notes,body.received_on,body.sent_on)
        current=linked(conn,access,row,link)
        lock_current(conn,current)
        changed=bump(conn,row,working_version=link,approved_version=None,state="negotiation" if
            row["state"]=="internal_approval" else "drafting" if row["state"]=="intake" else row["state"])
        event(conn,access,"contract.working_version",identity,before=row["state"],after=changed["state"],info={"version":link})
        return changed


@router.get("/contracts/{identity}/compare")
def difference(identity:UUID,before:UUID,after:UUID):
    access=access_with_entity()
    with access.transaction() as conn:
        row=contract(conn,access,identity)
        output=compare_versions(conn,access,row,before,after)
        access.audit(conn,"clm.version.compare",target=identity)
        return output


@router.get("/dashboard")
def dashboard():
    access=access_with_entity()
    current=datetime.now(ZoneInfo("Asia/Dubai")).date()
    with access.transaction() as conn:
        counts=conn.execute("""select count(*) as contracts,
          count(*) filter(where state in ('active','renewed')) as active,
          count(*) filter(where state in ('drafting','legal_review','negotiation')) as under_review,
          count(*) filter(where state='pending_execution') as pending_execution,
          count(*) filter(where terms->>'expiry' between %s and %s and state in ('active','renewed','renewal_review')) as expiring
          from legal_brain.clm_contracts""",(current.isoformat(),(current+timedelta(days=30)).isoformat())).fetchone()
        counts.update(conn.execute("""select
          count(*) filter(where kind='obligation' and status in ('confirmed','scheduled') and payload->>'due'<%s) as overdue_obligations,
          count(*) filter(where kind='date' and payload->>'purpose'='notice' and status in ('confirmed','scheduled')
             and payload#>>'{calculation,date}' between %s and %s) as notice_deadlines,
          count(*) filter(where kind='review' and status='candidate') as outstanding_reviews
          from legal_brain.clm_entries""",(current.isoformat(),current.isoformat(),(current+timedelta(days=30)).isoformat())).fetchone())
        rollups={}
        for field in ("entity_id","department","category","state"):
            rollups[field]=conn.execute(f"""select {field} as key,count(*) as count
              from legal_brain.clm_contracts group by 1 order by 2 desc,1 limit 50""").fetchall()
        rollups["portfolio"]=conn.execute("""select payload->>'currency' as currency,
             sum((payload->>'nominal_value')::numeric)::text as nominal_value
             from legal_brain.clm_finance_terms where payload->>'currency' is not null
               and payload->>'nominal_value' is not null group by 1 order by 1""").fetchall()
        pending=conn.execute("""select r.contract_id,c.title,a.id,a.requester,a.action,a.status,a.created_at
          from legal_brain.approvals a join legal_brain.clm_versions r
          on (r.org_id,r.entity_id,r.document_id,r.version_id)=(a.org_id,a.entity_id,a.document_id,a.version_id)
          join legal_brain.clm_contracts c on (c.org_id,c.entity_id,c.id,c.working_version)=
                    (r.org_id,r.entity_id,r.contract_id,r.id)
          where a.status='pending' and a.action like 'clm.%' and c.state='internal_approval'
          order by a.created_at limit 100""").fetchall()
        counts["pending_approvals_visible"]=len(pending)
        durations=conn.execute("""select round(avg(extract(epoch from (ended-started)))/86400,2)::text as negotiation_days
          from (select contract_id,min(created_at) filter(where to_state='negotiation') as started,
           max(created_at) filter(where from_state='negotiation') as ended from legal_brain.clm_events
           where contract_id is not null group by contract_id) s where ended>=started""").fetchone()
        durations.update(conn.execute("""select round(avg(extract(epoch from (a.decided_at-a.created_at)))/86400,2)::text
           as approval_days from legal_brain.approvals a join legal_brain.clm_versions r
           on (r.org_id,r.entity_id,r.document_id,r.version_id)=(a.org_id,a.entity_id,a.document_id,a.version_id)
           where a.action like 'clm.%' and a.decided_at is not null""").fetchone())
        counts["upcoming_renewal_decisions"]=conn.execute("""select count(*) as count
           from legal_brain.clm_entries where kind='date' and status in ('confirmed','scheduled')
           and payload->>'purpose'='renewal_decision' and payload#>>'{calculation,date}' between %s and %s""",
           (current.isoformat(),(current+timedelta(days=30)).isoformat())).fetchone()["count"]
        return {"metrics":counts,"grouped":rollups,"inbox":pending,"durations":durations,"as_of":current,"lookahead_days":30}


def _xlsx(columns,rows):
    """Bounded XLSX with explicit inline text cells, including numbers and formulas as text."""
    ns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    sheet=Element("worksheet",xmlns=ns)
    data=SubElement(sheet,"sheetData")
    for index,values in enumerate([columns,*rows],1):
        line=SubElement(data,"row",r=str(index))
        for value in values:
            c=SubElement(line,"c",t="inlineStr")
            SubElement(SubElement(c,"is"),"t").text=str(value or "")
    bundle=BytesIO()
    with ZipFile(bundle,"w",ZIP_DEFLATED) as file:
        file.writestr("[Content_Types].xml",'''<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>''')
        file.writestr("_rels/.rels",'''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>''')
        file.writestr("xl/workbook.xml",f'''<workbook xmlns="{ns}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Contracts" sheetId="1" r:id="rId1"/></sheets></workbook>''')
        file.writestr("xl/_rels/workbook.xml.rels",'''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>''')
        file.writestr("xl/worksheets/sheet1.xml",tostring(sheet,encoding="utf-8"))
    return bundle.getvalue()


@router.get("/export")
def export_register(format:Literal["csv","xlsx"]="csv"):
    access=access_with_entity()
    with access.transaction() as conn:
        filters=dict(q="",state="",category="",department="",risk="",party=None,advisor=None,
                     expiry_from=None,expiry_to=None,renewal="")
        rows=conn.execute(LIST_SQL+" order by c.created_at desc,c.id limit 201",filters).fetchall()
        if len(rows)>200:
            raise HTTPException(413,"contract_export_limit")
        fields=("reference","title","category","counterparty","department","state","risk","expiry","notice_date","currency","nominal_value")
        values=[]
        for row in rows:
            access.include_contract(row["entity_id"],row["id"],"clm.read")
            financed=row["finance"] or {}
            if financed:
                access.include_contract(row["entity_id"],row["id"],"clm.finance")
            merged={**row,**financed}
            values.append([register_cell(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]","",str(merged.get(field) or "")))
                           for field in fields])
        access.audit(conn,"clm.register.export")
    if format=="xlsx":
        data=_xlsx(list(fields),values)
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        out=StringIO(newline="")
        writer=csv.writer(out)
        writer.writerow(fields)
        writer.writerows(values)
        data=out.getvalue().encode("utf-8-sig")
        mime="text/csv"
    return Response(data,media_type=mime,headers={"Content-Disposition":f'attachment; filename="contracts.{format}"',
                                                  "X-Content-Type-Options":"nosniff"})
