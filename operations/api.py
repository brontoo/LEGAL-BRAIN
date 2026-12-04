"""Operations endpoints. Origin records remain owned by their respective modules."""

import hashlib
import json
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, model_validator

from enterprise.database import Conflict, ResourceDenied, current_access
from .calendar import calculate, location, next_occurrence, scheduled, window

router = APIRouter(prefix="/enterprise/operations")
PARTITION = "(org_id,entity_id,id)"
QUALIFIED = {"confirmed_external", "appointment", "contractual", "recorded_expiry"}
DONE = {"done", "closed", "rejected"}
CATEGORIES = Literal["contract_review","drafting","research","litigation","corporate_amendment",
                     "employment","notice","compliance","consultation"]
ORIGINS = Literal["litigation","contracts","mail","corporate","workpapers","studio","approval","jobs","knowledge"]
PRIORITY = Literal["normal","high","urgent"]
TITLE = Field(min_length=1,max_length=180)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Evidence(Input):
    document: UUID
    version: UUID


class Origin(Input):
    module: ORIGINS
    id: UUID
    version: str = Field(min_length=1,max_length=60)


class Item(Input):
    key: UUID
    title: str = TITLE
    matter: UUID | None = None
    assignee: UUID | None = None
    reviewer: UUID | None = None
    parent: UUID | None = None
    priority: PRIORITY = "normal"
    due: datetime | None = None
    zone: str = Field(default="Asia/Dubai",max_length=64)
    evidence: Evidence | None = None
    origin: Origin | None = None
    recurring: Literal["weekly","monthly"] | None = None
    approval_required: bool = False
    note: str = Field(default="",max_length=2000)

    @model_validator(mode="after")
    def recurring_needs_date(self):
        if self.recurring and self.due is None:
            raise ValueError("recurrence_requires_date")
        return self


class Intake(Input):
    key: UUID
    title: str = TITLE
    category: CATEGORIES
    matter: UUID | None = None
    note: str = Field(min_length=1,max_length=2000)
    evidence: Evidence | None = None


class Calendar(Input):
    zone: str = Field(max_length=64)
    weekend: set[int] = Field(max_length=6)
    holidays: set[date] = Field(max_length=120)
    source: str = Field(min_length=1,max_length=400)

    @model_validator(mode="after")
    def weekdays(self):
        if self.weekend - set(range(7)):
            raise ValueError("invalid_weekend")
        location(self.zone)
        return self


class Rule(Input):
    label: str = TITLE
    jurisdiction: str = Field(min_length=1,max_length=100)
    authority: Evidence
    calendar: Calendar
    days: int = Field(ge=0,le=366)
    method: Literal["calendar","business"]
    include_trigger: bool = False
    cutoff: time
    rule_id: UUID | None = None

    @model_validator(mode="after")
    def local_cutoff(self):
        if self.cutoff.tzinfo is not None:
            raise ValueError("cutoff_must_be_local_time")
        return self


class SLA(Input):
    category: CATEGORIES
    hours: int = Field(ge=1,le=720)


class Deadline(Input):
    key: UUID
    title: str = TITLE
    matter: UUID | None = None
    assignee: UUID | None = None
    trigger: str = Field(min_length=1,max_length=400)
    trigger_date: date
    jurisdiction: str = Field(min_length=1,max_length=100)
    days: int = Field(ge=0,le=366)
    method: Literal["calendar","business"]
    include_trigger: bool = False
    assumptions: str = Field(min_length=1,max_length=1000)
    zone: str = Field(default="Asia/Dubai",max_length=64)
    authority: Evidence | None = None
    rule: UUID | None = None
    rule_version: int | None = Field(default=None,ge=1)
    origin: Origin | None = None

    @model_validator(mode="after")
    def exact_rule(self):
        if (self.rule is None)!=(self.rule_version is None):
            raise ValueError("rule_version_required")
        return self


class Action(Input):
    expected: int = Field(ge=1)
    action: Literal["assign","reschedule","start","submit","approve","complete","reopen","reject","confirm","recalculate","next"]
    assignee: UUID | None = None
    reviewer: UUID | None = None
    due: datetime | None = None
    zone: str | None = Field(default=None,max_length=64)
    trigger_date: date | None = None
    assumptions: str | None = Field(default=None,min_length=1,max_length=1000)


class Dependency(Input):
    requires: UUID
    expected: int = Field(ge=1)


class Reminder(Input):
    expected: int = Field(ge=1)
    offsets: list[int] = Field(min_length=1,max_length=8)
    recipient: UUID | None = None
    urgency: Literal["reminder","escalation"] = "reminder"

    @model_validator(mode="after")
    def relevant_offsets(self):
        bounds = (-43200,0) if self.urgency=="reminder" else (1,43200)
        if any(not bounds[0] <= value <= bounds[1] for value in self.offsets):
            raise ValueError("offset_outside_delivery_window")
        return self


def scope(access):
    if access.scope.entity is None:
        raise ResourceDenied()
    return (access.scope.organization,access.scope.entity)


def timestamp(value, zone):
    try:
        location(zone)
        return scheduled(value,zone) if value is not None else None
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from None


def require(conn, sql, values=()):
    row = conn.execute(sql,values).fetchone()
    if not row:
        raise ResourceDenied()
    return row


def permitted(conn, owner_scope, matter, code):
    return conn.execute("select legal_brain.allowed(%s,%s,%s,%s) as allowed",
                       (*owner_scope,matter,code)).fetchone()["allowed"]


def member(conn, tenant, matter, user, code="operations.read"):
    if user and not conn.execute("select legal_brain.clm_member(%s,%s,%s,%s,%s) as ok",
                                 (*tenant,matter,user,code)).fetchone()["ok"]:
        raise ResourceDenied()


def evidence_ok(conn, tenant, matter, evidence):
    if evidence and not conn.execute("select legal_brain.ops_evidence(%s,%s,%s,%s,%s) as ok",
                                      (*tenant,matter,evidence.document,evidence.version)).fetchone()["ok"]:
        raise ResourceDenied()


def read_item(conn, tenant, item, lock=False):
    clause = " for update" if lock else ""
    return require(conn,f"select * from legal_brain.ops_items where {PARTITION}=(%s,%s,%s)"+clause,(*tenant,item))


def history(conn, access, row, operation, prior=None):
    conn.execute("""insert into legal_brain.ops_history(org_id,entity_id,item,revision,actor_id,operation,prior_due,due_at,state)
                    values(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                 (*scope(access),row["id"],row["revision"],access.subject,operation,prior,row["due_at"],row["state"]))
    access.audit(conn,f"operations.{operation}",target=row["id"])


def project(row):
    return {k:v for k,v in row.items() if k not in {"request_hash","request_key"}}


def track_item(access,row):
    access.include_operations("item", row["matter_id"],row["id"],row["revision"])
    return project(row)


def track_source(access,row):
    access.include_operations("source",row["matter_id"],row["module"],row["id"],row["version"])
    return row


def tracking_scope(access, selected):
    if access.scope.matter and selected not in (None,access.scope.matter):
        raise ResourceDenied()
    return selected or access.scope.matter


def add_item(conn,access,body,*,kind,state,matter,due,payload,category,zone="Asia/Dubai",priority="normal",
             assignee=None,reviewer=None,evidence=None,origin=None,parent=None,recurring=None):
    tenant = scope(access)
    request_hash=hashlib.sha256(json.dumps(body.model_dump(mode="json"),sort_keys=True).encode()).hexdigest()
    conn.execute("select pg_advisory_xact_lock(hashtextextended(%s,51))",(str(access.subject)+str(body.key),))
    previous=conn.execute("""select * from legal_brain.ops_items where (org_id,entity_id,owner,request_key)=(%s,%s,%s,%s)""",
                          (*tenant,access.subject,body.key)).fetchone()
    if previous:
        if previous["request_hash"]!=request_hash:
            raise Conflict()
        return track_item(access,previous)
    member(conn,tenant,matter,assignee)
    member(conn,tenant,matter,reviewer,"operations.review")
    if reviewer and reviewer in (access.subject,assignee):
        raise HTTPException(422,"independent_reviewer_required")
    evidence_ok(conn,tenant,matter,evidence)
    if parent:
        prior=read_item(conn,tenant,parent)
        if prior["kind"]!="task" or prior["matter_id"]!=matter:
            raise ResourceDenied()
    if origin:
        require(conn,"""select id from legal_brain.ops_source_feed where (org_id,entity_id,module,id,version)=(%s,%s,%s,%s,%s)
                      and matter_id is not distinct from %s""",(*tenant,origin.module,origin.id,origin.version,matter))
    row=conn.execute("""insert into legal_brain.ops_items
      (org_id,entity_id,matter_id,request_key,kind,title,owner,assignee,reviewer,state,category,priority,due_at,zone,payload,
       evidence_doc,evidence_version,origin_module,origin_id,origin_version,parent,recurring,request_hash)
      values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
      returning *""",(*tenant,matter,body.key,kind,body.title,access.subject,assignee,reviewer,state,category,priority,
        due,zone,Jsonb(payload),evidence.document if evidence else None,evidence.version if evidence else None,
        origin.module if origin else None,origin.id if origin else None,origin.version if origin else None,parent,
        recurring,request_hash)).fetchone()
    history(conn,access,row,"created")
    return track_item(access,row)


@router.get("/agenda")
def agenda(start:date,end:date,zone:str=Query("Asia/Dubai",max_length=64),matter:UUID|None=None,
           person:UUID|None=None,module:str=Query("",max_length=32),limit:int=Query(360,ge=1,le=500)):
    access=current_access.get()
    tenant=scope(access)
    if not 1<=(end-start).days<=366:
        raise HTTPException(422,"invalid_calendar_window")
    timestamp(None,zone)
    begin,finish=window(start,end,zone)
    selected=tracking_scope(access,matter)
    params=(*tenant,selected,selected,person,person,module,module,start,end,limit+1)
    with access.transaction() as conn:
        sources=conn.execute("""select f.*,legal_brain.ops_source_event_at(f.org_id,f.entity_id,f.matter_id,f.module,f.id,f.version) as source_event_at
          from legal_brain.ops_source_feed f
          where (org_id,entity_id)=(%s,%s) and (%s::uuid is null or matter_id=%s)
          and (%s::uuid is null or responsible=%s) and (%s='' or module=%s)
          and ((due>=%s and due<%s) or (due is null and basis in ('work_queue','reference','candidate')))
          order by due nulls last,created_at desc,id limit %s""",params).fetchall()
        items=conn.execute("""select * from legal_brain.ops_items where (org_id,entity_id)=(%s,%s)
          and (%s::uuid is null or matter_id=%s) and (%s::uuid is null or assignee=%s)
          and (due_at is null or (due_at>=%s and due_at<%s) or (due_at<%s and state not in ('done','closed','rejected')))
          order by due_at nulls last,created_at desc,id limit %s""",
          (*tenant,selected,selected,person,person,begin,finish,begin,limit+1)).fetchall() if module in ("","operations") else []
        visible=[track_item(access,row) for row in items[:limit]]
        return {"sources":[track_source(access,row) for row in sources[:limit]],
                "items":visible,"more":len(items)>limit or len(sources)>limit}


@router.get("/briefing")
def briefing(day:date,zone:str=Query("Asia/Dubai",max_length=64)):
    data=agenda(day-timedelta(days=30),day+timedelta(days=31),zone,module="",limit=360)
    today=day.isoformat()
    entries=data["sources"]
    active=[row for row in data["items"] if row["state"] not in DONE]
    loc=location(zone)
    dated=lambda row: row["due_at"].astimezone(loc).date() if row["due_at"] else None
    return {"day":day,"today":[r for r in entries if r["due"]==day and r["basis"] in QUALIFIED],
            "confirmed_deadlines":[r for r in active if r["state"]=="confirmed" and dated(r)==day],
            "hearings":[r for r in entries if r["category"]=="hearing" and r["due"] and r["due"]>=day],
            "notice":[r for r in entries if r["module"]=="contracts" and r["category"] in ("notice","renewal_decision") and r["basis"]=="contractual" and r["due"] and r["due"]>=day],
            "approvals":[r for r in entries if r["category"]=="approval"],
            "overdue":[r for r in active if r["kind"]!="deadline" and dated(r) and dated(r)<day],
            "unassigned":[r for r in active if not r["assignee"]],
            "expiries":[r for r in entries if r["module"]=="corporate" and r["due"] and r["due"]>=day],
            "correspondence":[r for r in entries if r["module"]=="mail"],
            "candidates":[r for r in entries if r["basis"]=="candidate"],
            "deadline_review":[r for r in active if r["state"]=="candidate"],
            "failed_jobs":[r for r in entries if r["category"]=="failed_job"],
            "failed_reminders":[r for r in notifications() if r["state"]=="failed"],
            "conflicts":conflicts(entries,active),"truncated":data["more"],"date_key":today}


def conflicts(sources,items):
    slots={}
    for row in sources:
        if row["category"]!="hearing" or not row["due"] or not row["time_of_day"] or not row["responsible"]:
            continue
        try:
            hour=time.fromisoformat(row["time_of_day"])
            instant=scheduled(datetime.combine(row["due"],hour),row["timezone"])
        except ValueError:
            continue
        slots.setdefault((row["responsible"],instant),[]).append({"module":row["module"],"id":row["id"],"link":row["link"],"title":row["title"]})
    for row in items:
        if row["kind"]=="deadline" or not row["assignee"] or not row["due_at"]:
            continue
        slots.setdefault((row["assignee"],row["due_at"]),[]).append({"module":"operations","id":row["id"],"link":f"/operations?item={row['id']}","title":row["title"]})
    return [{"person":actor,"when":instant,"items":rows} for (actor,instant),rows in slots.items() if len(rows)>1]


@router.get("/items/{item}")
def details(item:UUID):
    access=current_access.get()
    tenant=scope(access)
    with access.transaction() as conn:
        row=read_item(conn,tenant,item)
        return {"item":track_item(access,row),
                "history":conn.execute("""select revision,actor_id,operation,prior_due,due_at,state,recorded_at from legal_brain.ops_history
                          where (org_id,entity_id,item)=(%s,%s,%s) order by revision desc limit 100""",(*tenant,item)).fetchall(),
                "dependencies":conn.execute("""select requires_item from legal_brain.ops_dependencies
                          where (org_id,entity_id,item)=(%s,%s,%s)""",(*tenant,item)).fetchall(),
                "subtasks":[track_item(access,x) for x in conn.execute("""select * from legal_brain.ops_items
                          where (org_id,entity_id,parent)=(%s,%s,%s) order by created_at limit 50""",(*tenant,item))]}


@router.post("/tasks",status_code=201)
def task(body:Item):
    access=current_access.get()
    with access.transaction() as conn:
        return add_item(conn,access,body,kind="task",state="open",matter=tracking_scope(access,body.matter),
                        due=timestamp(body.due,body.zone),payload={"note":body.note,"approval_required":body.approval_required,
                        "recurrence_day":body.due.day if body.due and body.recurring else None},
                        category="internal_task",zone=body.zone,priority=body.priority,assignee=body.assignee,reviewer=body.reviewer,
                        evidence=body.evidence,origin=body.origin,parent=body.parent,recurring=body.recurring)


@router.post("/requests",status_code=201)
def intake(body:Intake):
    access=current_access.get()
    tenant=scope(access)
    matter=tracking_scope(access,body.matter)
    with access.transaction() as conn:
        # Versioned service targets are elapsed hours and never legal time.
        policy=conn.execute("""select version,hours from legal_brain.ops_sla where (org_id,entity_id,category)=(%s,%s,%s)
                               order by version desc limit 1""",(*tenant,body.category)).fetchone()
        due=datetime.now(UTC)+timedelta(hours=policy["hours"]) if policy else None
        return add_item(conn,access,body,kind="request",state="triage",matter=matter,due=due,
                        payload={"note":body.note,"sla":policy,"approval_required":True},
                        category=body.category,evidence=body.evidence)


@router.get("/people")
def people(matter:UUID|None=None):
    access=current_access.get()
    with access.transaction() as conn:
        return conn.execute("select * from legal_brain.ops_people(%s,%s,%s)",
                            (*scope(access),tracking_scope(access,matter))).fetchall()


@router.get("/policies")
def policies():
    access=current_access.get()
    tenant=scope(access)
    with access.transaction() as conn:
        rules=conn.execute("""select * from legal_brain.ops_rules where (org_id,entity_id)=(%s,%s)
                             order by created_at desc limit 120""",tenant).fetchall()
        for rule in rules:
            access.include_operations("evidence",None,rule["document_id"],rule["version_id"])
        return {"rules":rules,"slas":conn.execute("""select distinct on (category) category,version,hours from legal_brain.ops_sla
                where (org_id,entity_id)=(%s,%s) order by category,version desc""",tenant).fetchall()}


@router.post("/policies/sla",status_code=201)
def create_sla(body:SLA):
    access=current_access.get()
    tenant=scope(access)
    with access.transaction() as conn:
        conn.execute("select pg_advisory_xact_lock(hashtextextended(%s,52))",(str(tenant)+body.category,))
        row=conn.execute("""insert into legal_brain.ops_sla(org_id,entity_id,category,version,hours,owner)
         values(%s,%s,%s,(select coalesce(max(version),0)+1 from legal_brain.ops_sla where (org_id,entity_id,category)=(%s,%s,%s)),
          %s,%s) returning category,version,hours""",(*tenant,body.category,*tenant,body.category,body.hours,access.subject)).fetchone()
        access.audit(conn,"operations.sla")
        return row


@router.post("/policies/rules",status_code=201)
def create_rule(body:Rule):
    access=current_access.get()
    tenant=scope(access)
    identity=body.rule_id or uuid4()
    with access.transaction() as conn:
        evidence_ok(conn,tenant,None,body.authority)
        conn.execute("select pg_advisory_xact_lock(hashtextextended(%s,53))",(str(identity),))
        if body.rule_id:
            require(conn,"select id from legal_brain.ops_rules where (org_id,entity_id,id)=(%s,%s,%s) limit 1",(*tenant,identity))
        row=conn.execute("""insert into legal_brain.ops_rules
         (org_id,entity_id,id,version,jurisdiction,label,owner,document_id,version_id,calendar,method,days,include_trigger,cutoff)
         values(%s,%s,%s,(select coalesce(max(version),0)+1 from legal_brain.ops_rules where (org_id,entity_id,id)=(%s,%s,%s)),
          %s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning *""",(*tenant,identity,*tenant,identity,body.jurisdiction,body.label,access.subject,
          body.authority.document,body.authority.version,Jsonb(body.calendar.model_dump(mode="json")),body.method,body.days,body.include_trigger,body.cutoff)).fetchone()
        access.include_operations("evidence",None,body.authority.document,body.authority.version)
        access.audit(conn,"operations.rule.created",target=identity)
        return row


@router.post("/policies/rules/{rule}/{version}/approve")
def approve_rule(rule:UUID,version:int):
    access=current_access.get()
    with access.transaction() as conn:
        row=require(conn,"""update legal_brain.ops_rules set reviewer=%s where (org_id,entity_id,id,version)=(%s,%s,%s,%s)
                             and reviewer is null returning *""",(access.subject,*scope(access),rule,version))
        access.include_operations("evidence",None,row["document_id"],row["version_id"])
        access.audit(conn,"operations.rule.approved",target=rule)
        return row


def compute_deadline(conn,tenant,body):
    record=None
    if body.rule:
        record=require(conn,"""select * from legal_brain.ops_rules where (org_id,entity_id,id,version)=(%s,%s,%s,%s)""",
                       (*tenant,body.rule,body.rule_version))
        if body.jurisdiction!=record["jurisdiction"]:
            raise HTTPException(422,"rule_jurisdiction_mismatch")
        if (body.method,body.days,body.include_trigger)!=(record["method"],record["days"],record["include_trigger"]):
            raise HTTPException(422,"rule_formula_mismatch")
    cal=Calendar.model_validate(record["calendar"]) if record else None
    computed=None
    if cal or body.method=="calendar":
        computed=calculate(body.trigger_date,body.days,body.method,cal.weekend if cal else set(),
                           cal.holidays if cal else set(),body.include_trigger)
    zone=cal.zone if cal else body.zone
    instant=timestamp(datetime.combine(computed,record["cutoff"] if record else time(23,59)),zone) if computed else None
    return record,cal,instant,zone


@router.post("/deadlines",status_code=201)
def deadline(body:Deadline):
    access=current_access.get()
    tenant=scope(access)
    with access.transaction() as conn:
        record,cal,instant,zone=compute_deadline(conn,tenant,body)
        authority=Evidence(document=record["document_id"],version=record["version_id"]) if record else body.authority
        if record and body.authority and body.authority!=authority:
            raise HTTPException(422,"authority_version_mismatch")
        payload=body.model_dump(mode="json",exclude={"key","title","matter","assignee","origin"})
        payload["calendar"]=cal.model_dump(mode="json") if cal else None
        payload["qualification"]="candidate_requires_review"
        payload["cutoff"]=record["cutoff"].isoformat() if record else None
        return add_item(conn,access,body,kind="deadline",state="candidate",matter=tracking_scope(access,body.matter),
                        due=instant,payload=payload,category="deadline",zone=zone,assignee=body.assignee,
                        evidence=authority,origin=body.origin)


def completion_allowed(conn,tenant,row):
    return conn.execute("select legal_brain.ops_requirements_done(%s,%s,%s) as ok",
                        (*tenant,row["id"])).fetchone()["ok"]


def update_record(conn,access,row,data,action):
    previous=row["due_at"]
    changed=conn.execute("""update legal_brain.ops_items set state=%s,assignee=%s,reviewer=%s,due_at=%s,zone=%s,payload=%s,revision=revision+1
       where (org_id,entity_id,id,revision)=(%s,%s,%s,%s) returning *""",(data["state"],data["assignee"],data["reviewer"],
       data["due_at"],data["zone"],Jsonb(data["payload"]),*scope(access),row["id"],row["revision"])).fetchone()
    if not changed:
        raise Conflict()
    history(conn,access,changed,action,previous)
    return track_item(access,changed)


@router.post("/items/{item}/action")
def change(item:UUID,body:Action):
    access=current_access.get()
    tenant=scope(access)
    with access.transaction() as conn:
        row=read_item(conn,tenant,item,lock=True)
        if row["revision"]!=body.expected:
            raise Conflict()
        matter=row["matter_id"]
        owner,assigned,reviewer=row["owner"],row["assignee"],row["reviewer"]
        manages=permitted(conn,tenant,matter,"operations.manage")
        reviews=permitted(conn,tenant,matter,"operations.review")
        data=dict(row)
        action=body.action
        state=row["state"]
        kind=row["kind"]
        permitted_actor=manages or access.subject==assigned
        independent=reviews and access.subject not in (owner,assigned)
        if kind=="deadline":
            if action=="confirm" and state=="candidate" and independent:
                qualified=conn.execute("""select reviewer from legal_brain.ops_rules where (org_id,entity_id,id,version)=(%s,%s,%s,%s)
                   and reviewer is not null and (document_id,version_id)=(%s,%s)
                   and version=(select max(version) from legal_brain.ops_rules where (org_id,entity_id,id)=(%s,%s,%s)
                                and reviewer is not null)""",(*tenant,row["payload"].get("rule"),
                   row["payload"].get("rule_version"),row["evidence_doc"],row["evidence_version"],*tenant,
                   row["payload"].get("rule"))).fetchone()
                if not qualified or row["due_at"] is None:
                    raise HTTPException(409,"qualified_rule_and_evidence_required")
                data.update(state="confirmed",reviewer=access.subject,
                            payload={**row["payload"],"qualification":"confirmed_external"})
            elif action=="recalculate" and manages and state in ("candidate","confirmed") and body.trigger_date and body.assumptions:
                inputs={key:value for key,value in row["payload"].items() if key in Deadline.model_fields}
                request=Deadline.model_validate({**inputs,"key":uuid4(),"title":row["title"],
                    "trigger_date":body.trigger_date,"assumptions":body.assumptions})
                rule,cal,instant,zone=compute_deadline(conn,tenant,request)
                raw=request.model_dump(mode="json",exclude={"key","title","matter","assignee","origin"})
                data.update(state="candidate",reviewer=None,due_at=instant,zone=zone,
                            payload={**raw,"calendar":cal.model_dump(mode="json") if cal else None,
                                     "cutoff":rule["cutoff"].isoformat() if rule else None,"qualification":"candidate_requires_review"})
            elif action=="reject" and state=="candidate" and independent:
                data.update(state="rejected",reviewer=access.subject)
            else:
                raise ResourceDenied()
            return update_record(conn,access,row,data,action)

        if action=="assign" and manages and state not in DONE|{"review"}:
            member(conn,tenant,matter,body.assignee)
            member(conn,tenant,matter,body.reviewer,"operations.review")
            if body.reviewer and body.reviewer in (owner,body.assignee):
                raise HTTPException(422,"independent_reviewer_required")
            data.update(assignee=body.assignee,reviewer=body.reviewer,
                        state="appointed" if kind=="request" and body.assignee else
                              "triage" if kind=="request" else "open")
        elif action=="reschedule" and manages and state not in DONE|{"review"}:
            zone=body.zone or row["zone"]
            data.update(due_at=timestamp(body.due,zone),zone=zone)
        elif action=="start" and permitted_actor and state in ("open","appointed") and assigned:
            data.update(state="in_progress")
        elif action in ("submit","complete") and permitted_actor and state in ("open","in_progress"):
            if not completion_allowed(conn,tenant,row):
                raise HTTPException(409,"unfinished_dependencies")
            data.update(state="review" if kind=="request" or row["payload"].get("approval_required") else "done")
        elif action in ("approve","reject") and state=="review" and independent and reviewer in (None,access.subject):
            if action=="approve" and not completion_allowed(conn,tenant,row):
                raise HTTPException(409,"unfinished_dependencies")
            data.update(state=("closed" if kind=="request" else "done") if action=="approve" else "rejected",reviewer=access.subject)
        elif action=="reopen" and manages and state in DONE:
            data.update(state="triage" if kind=="request" else "open",reviewer=None)
        elif action=="next" and manages and kind=="task" and state=="done" and row["recurring"] and row["due_at"]:
            try:
                due=next_occurrence(row["due_at"],row["zone"],row["recurring"],row["payload"].get("recurrence_day"))
            except ValueError as exc:
                raise HTTPException(422,str(exc)) from None
            from uuid import NAMESPACE_URL,uuid5
            child=Item(key=uuid5(NAMESPACE_URL,f"legal-operations:{item}:{due.isoformat()}"),title=row["title"],
                       due=due.astimezone(location(row["zone"])),zone=row["zone"],recurring=row["recurring"])
            return add_item(conn,access,child,kind="task",state="open",matter=matter,due=due,
                payload=row["payload"],category=row["category"],priority=row["priority"],zone=row["zone"],
                assignee=assigned,reviewer=reviewer if reviewer!=access.subject else None,recurring=row["recurring"],
                evidence=Evidence(document=row["evidence_doc"],version=row["evidence_version"]) if row["evidence_doc"] else None,
                origin=Origin(module=row["origin_module"],id=row["origin_id"],version=row["origin_version"]) if row["origin_module"] else None)
        else:
            raise ResourceDenied()
        return update_record(conn,access,row,data,action)


@router.post("/items/{item}/dependencies",status_code=201)
def add_dependency(item:UUID,body:Dependency):
    access=current_access.get()
    tenant=scope(access)
    with access.transaction() as conn:
        conn.execute("select pg_advisory_xact_lock(hashtextextended(%s,56))",(str(tenant),))
        row=read_item(conn,tenant,item,lock=True)
        prerequisite=read_item(conn,tenant,body.requires)
        if row["revision"]!=body.expected:
            raise Conflict()
        if (row["kind"]=="deadline" or prerequisite["kind"]=="deadline" or
            row["matter_id"]!=prerequisite["matter_id"] or row["state"] in DONE):
            raise ResourceDenied()
        if conn.execute("select legal_brain.ops_dependency_cycle(%s,%s,%s,%s) as ok",(*tenant,item,body.requires)).fetchone()["ok"]:
            raise HTTPException(409,"dependency_cycle")
        conn.execute("insert into legal_brain.ops_dependencies values(%s,%s,%s,%s) on conflict do nothing",
                     (*tenant,item,body.requires))
        return update_record(conn,access,row,row,"dependency")


@router.get("/notifications")
def notifications():
    access=current_access.get()
    with access.transaction() as conn:
        rows=conn.execute("""select r.id,r.item,r.urgency,r.state,r.due_at,r.processed_at,a.title,a.matter_id,a.revision
          from legal_brain.ops_reminders r join legal_brain.ops_items a
           on (r.org_id,r.entity_id,r.item,r.revision)=(a.org_id,a.entity_id,a.id,a.revision)
          where (r.org_id,r.entity_id)=(%s,%s) and (r.state in ('available','acknowledged','failed') or (r.state='queued' and r.sender=legal_brain.actor()))
          order by r.due_at desc limit 100""",scope(access)).fetchall()
        for row in rows:
            access.include_operations("item",row["matter_id"],row["item"],row["revision"])
        return rows


@router.post("/items/{item}/reminders",status_code=201)
def schedule(item:UUID,body:Reminder):
    access=current_access.get()
    tenant=scope(access)
    with access.transaction() as conn:
        row=read_item(conn,tenant,item,lock=True)
        if row["revision"]!=body.expected:
            raise Conflict()
        if not row["due_at"] or row["state"] in DONE or row["kind"]=="deadline" and row["state"]!="confirmed":
            raise HTTPException(409,"schedule_requires_current_due_item")
        recipient=body.recipient or (row["assignee"] if body.urgency=="reminder" else row["reviewer"])
        if not recipient:
            raise HTTPException(422,"recipient_required")
        member(conn,tenant,row["matter_id"],recipient)
        reminders=[]
        for offset in sorted(set(body.offsets)):
            due=row["due_at"]+timedelta(minutes=offset)
            args=(*tenant,item,row["revision"],recipient,due,body.urgency)
            saved=conn.execute("""insert into legal_brain.ops_reminders(org_id,entity_id,item,revision,recipient,due_at,urgency,sender)
                              values(%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing returning id,state""",
                               (*args,access.subject)).fetchone()
            reminders.append(saved or require(conn,"""select id,state from legal_brain.ops_reminders
                where (org_id,entity_id,item,revision,recipient,due_at,urgency)=(%s,%s,%s,%s,%s,%s,%s)""",args))
        access.include_operations("item",row["matter_id"],item,row["revision"])
        access.audit(conn,"operations.reminders",target=item)
        return reminders


@router.post("/notifications/{notice}/{action}")
def notification_action(notice:UUID,action:Literal["cancel","acknowledge"]):
    access=current_access.get()
    account="sender" if action=="cancel" else "recipient"
    required="queued" if action=="cancel" else "available"
    state="cancelled" if action=="cancel" else "acknowledged"
    with access.transaction() as conn:
        row=require(conn,f"""update legal_brain.ops_reminders r set state=%s where (r.org_id,r.entity_id,r.id)=(%s,%s,%s)
                        and r.state=%s and r.{account}=%s and exists(select from legal_brain.ops_items a
                          where (a.org_id,a.entity_id,a.id,a.revision)=(r.org_id,r.entity_id,r.item,r.revision))
                        returning id,state""",(state,*scope(access),notice,required,access.subject))
        access.audit(conn,f"operations.reminder.{action}",target=notice)
        return row
