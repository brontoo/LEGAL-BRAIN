"""Scoped correspondence register and synthetic processing workflows."""
from datetime import date, datetime
from hashlib import sha256
from typing import Literal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query
from psycopg.types.json import Jsonb

from enterprise.api import access_with_entity, require_row
from enterprise.database import Conflict, ResourceDenied
from knowledge.parser import ParseError, inspect_signature, safe_filename

from .domain import Draft, DraftTemplate, Followup, Grant, Link, Mailbox, Review, analyze, canonical_digest, template
from .providers import PROVIDERS

router = APIRouter(prefix="/enterprise/mail")
BOX = "(org_id,entity_id,id)"
SOURCE = "(org_id,entity_id,mailbox_id,message_id,revision)"
DRAFT_COLUMNS = "id,author,reviewer,prior_id,envelope,digest,state,approved_at,simulated_at,decided_reason"


def access():
    actor = access_with_entity()
    if actor.scope.matter:
        raise HTTPException(422, "select_entity_scope_for_mail")
    return actor


def partition(actor, mailbox):
    return actor.scope.organization, actor.scope.entity, mailbox


def lock(conn, mailbox):
    conn.execute("select pg_advisory_xact_lock(hashtextextended(%s,62))", (str(mailbox),))


def box(conn, actor, mailbox, operation="read", track=True):
    row = require_row(conn.execute(f"""select * from legal_brain.mail_boxes where {BOX}=(%s,%s,%s)
         and legal_brain.mail_box_access(org_id,entity_id,id,%s)""",
         (*partition(actor,mailbox),operation)).fetchone())
    if track:
        actor.include_mail(mailbox,operation=operation)
    return row


def message_row(conn, actor, mailbox, message, revision, operation="read"):
    box(conn,actor,mailbox,operation)
    row = require_row(conn.execute(f"select * from legal_brain.mail_versions where {SOURCE}=(%s,%s,%s,%s,%s)",
                                   (*partition(actor,mailbox),message,revision)).fetchone())
    actor.include_mail(mailbox,message,revision)
    return row


def safe_attachment(item):
    digest = sha256(item.content).hexdigest()
    name = safe_filename(item.name.rsplit("/",1)[-1].rsplit("\\",1)[-1])
    if item.media != "text/plain" or len(item.content) > 16000:
        return name,item.media,digest,None,"blocked"
    try:
        inspect_signature(item.media,item.content)
    except ParseError:
        return name,item.media,digest,None,"blocked"
    return name,item.media,digest,item.content.decode("utf-8-sig"),"quarantined"


def ingest(conn, actor, mailbox, message):
    keys = partition(actor,mailbox)
    attachments = [safe_attachment(item) for item in message.attachments] if not message.deleted else []
    payload = {"thread":message.thread,"sender":message.sender,"recipients":message.recipients,"time":message.received,
               "subject":message.subject,"body":message.body,"files":[[a[0],a[1],a[2]] for a in attachments],
               "withdrawn":message.deleted}
    fingerprint = canonical_digest(payload)
    existing = conn.execute("""select id,current_revision,current_digest from legal_brain.mail_items
        where (org_id,entity_id,mailbox_id,provider_id)=(%s,%s,%s,%s)""",(*keys,message.identity)).fetchone()
    if existing and message.revision <= existing["current_revision"]:
        if message.revision==existing["current_revision"] and fingerprint!=existing["current_digest"]:
            raise Conflict()
        return False
    identity = existing["id"] if existing else uuid4()
    if not existing:
        conn.execute("""insert into legal_brain.mail_items(org_id,entity_id,mailbox_id,id,provider_id,current_revision,current_digest)
            values (%s,%s,%s,%s,%s,%s,%s)""",(*keys,identity,message.identity,message.revision,fingerprint))
    conn.execute("""insert into legal_brain.mail_versions(org_id,entity_id,mailbox_id,message_id,revision,digest,
       thread,sender,recipients,received_at,subject,body,withdrawn) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
       (*keys,identity,message.revision,fingerprint,message.thread,message.sender,Jsonb(message.recipients),
        message.received,message.subject if not message.deleted else "",message.body if not message.deleted else "",message.deleted))
    if existing:
        conn.execute("""update legal_brain.mail_items set current_revision=%s,current_digest=%s
          where (org_id,entity_id,mailbox_id,id)=(%s,%s,%s,%s)""",(message.revision,fingerprint,*keys,identity))
    for name,mime,digest,preview,state in attachments:
        conn.execute("""insert into legal_brain.mail_attachments(org_id,entity_id,mailbox_id,message_id,revision,id,
           filename,mime,digest,preview,state) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
           (*keys,identity,message.revision,uuid4(),name,mime,digest,preview,state))
    return True


def record(conn, actor, keys, kind, payload, *, link=(None,None,None,None)):
    identity = uuid4()
    conn.execute("""insert into legal_brain.mail_records(org_id,entity_id,mailbox_id,message_id,revision,id,
        actor,kind,state,payload,target_kind,target_matter,target_proceeding,target_contract)
        values (%s,%s,%s,%s,%s,%s,%s,%s,'candidate',%s,%s,%s,%s,%s)""",
        (*keys,identity,actor.subject,kind,Jsonb(payload),*link))
    if link[0]:
        actor.include_mail_target(*link)
    actor.audit(conn,"mail."+kind,target=identity)
    return {"id":identity,"kind":kind,"state":"candidate","payload":payload}


@router.get("/mailboxes")
def mailboxes():
    actor = access()
    with actor.transaction() as conn:
        rows = conn.execute("""select id,label,provider,address,consent_at,created_by, cursor is not null as synchronized,
            legal_brain.mail_box_access(org_id,entity_id,id,'admin') as owner,
            legal_brain.mail_box_access(org_id,entity_id,id,'operate') as can_operate,
            legal_brain.mail_box_access(org_id,entity_id,id,'review') as can_review
            from legal_brain.mail_boxes order by label limit 100""").fetchall()
        for row in rows:
            actor.include_mail(row["id"])
        return rows


@router.post("/mailboxes",status_code=201)
def create_box(body: Mailbox):
    actor = access()
    identity = uuid4()
    with actor.transaction() as conn:
        conn.execute("""insert into legal_brain.mail_boxes(org_id,entity_id,id,created_by,provider,address,label,consent)
            values (%s,%s,%s,%s,%s,%s,%s,%s)""",(*partition(actor,identity),actor.subject,body.provider,body.address,body.label,body.consent))
        actor.audit(conn,"mail.consent.grant",target=identity)
        return {"id":identity,"label":body.label,"provider":body.provider}


@router.get("/mailboxes/{mailbox}/grants")
def grants(mailbox: UUID):
    actor = access()
    with actor.transaction() as conn:
        box(conn,actor,mailbox,"admin")
        return conn.execute("""select member_id,role from legal_brain.mail_grants where
            (org_id,entity_id,mailbox_id)=(%s,%s,%s) order by member_id""",partition(actor,mailbox)).fetchall()


@router.post("/mailboxes/{mailbox}/grants")
def grant(mailbox: UUID, body: Grant):
    actor = access()
    with actor.transaction() as conn:
        lock(conn,mailbox)
        box(conn,actor,mailbox,"admin")
        keys = partition(actor,mailbox)
        if body.role == "revoke":
            conn.execute("""delete from legal_brain.mail_grants where (org_id,entity_id,mailbox_id,member_id)=(%s,%s,%s,%s)""",
                         (*keys,body.member))
        else:
            code = {"reader":"mail.read","operator":"mail.manage","reviewer":"mail.review"}[body.role]
            if body.member==actor.subject or not conn.execute("select legal_brain.clm_member(%s,%s,null,%s,%s) as ok",
                                              (*keys[:2],body.member,code)).fetchone()["ok"]:
                raise ResourceDenied()
            conn.execute("""insert into legal_brain.mail_grants(org_id,entity_id,mailbox_id,member_id,role)
                values (%s,%s,%s,%s,%s) on conflict(org_id,entity_id,mailbox_id,member_id) do update set role=excluded.role""",
                (*keys,body.member,body.role))
        actor.audit(conn,"mail.grant."+body.role,target=mailbox)
        return {"member":body.member,"role":body.role}


@router.post("/mailboxes/{mailbox}/revoke")
def revoke(mailbox: UUID):
    actor = access()
    with actor.transaction() as conn:
        lock(conn,mailbox)
        box(conn,actor,mailbox,"admin",track=False)
        conn.execute(f"update legal_brain.mail_boxes set revoked_at=now() where {BOX}=(%s,%s,%s)",partition(actor,mailbox))
        actor.audit(conn,"mail.consent.revoke",target=mailbox)
        return {"revoked":True}


@router.post("/mailboxes/{mailbox}/sync")
def synchronize(mailbox: UUID):
    actor = access()
    with actor.transaction() as conn:
        lock(conn,mailbox)
        item = box(conn,actor,mailbox,"admin")
        inputs = PROVIDERS[item["provider"]]
        try:
            batch = inputs.delta(item["address"],item["cursor"])
        except ValueError as exc:
            raise Conflict() from exc
        if any(item["address"] not in event.recipients for event in batch.events):
            raise Conflict()
        changed = sum(ingest(conn,actor,mailbox,msg) for msg in batch.events)
        conn.execute(f"update legal_brain.mail_boxes set cursor=%s where {BOX}=(%s,%s,%s)",
                     (batch.cursor,*partition(actor,mailbox)))
        actor.audit(conn,"mail.sync",target=mailbox)
        return {"events":len(batch.events),"changed":changed,"more":batch.more}


@router.get("/register")
def register(q: str = Query("",max_length=160), mailbox: UUID | None = None, thread: str = Query("",max_length=100),
             target_kind: Literal["matter","proceeding","contract"] | None = None, target: UUID | None = None,
             offset: int = Query(0,ge=0,le=10000), limit: int = Query(30,ge=1,le=100)):
    actor = access()
    if bool(target_kind)!=bool(target):
        raise HTTPException(422,"target_and_kind_required")
    with actor.transaction() as conn:
        rows = conn.execute("""select v.mailbox_id,v.message_id,v.revision,v.thread,v.sender,v.subject,v.received_at
          from legal_brain.mail_versions v where (%(box)s::uuid is null or v.mailbox_id=%(box)s)
          and (%(thread)s='' or v.thread=%(thread)s)
          and (%(q)s='' or strpos(lower(v.subject||' '||v.sender||' '||v.body),lower(%(q)s))>0)
          and (%(kind)s::text is null or exists(select from legal_brain.mail_records r
           where (r.org_id,r.entity_id,r.mailbox_id,r.message_id,r.revision)=(v.org_id,v.entity_id,v.mailbox_id,v.message_id,v.revision)
           and r.kind='link' and r.state='confirmed' and r.target_kind=%(kind)s
           and (case r.target_kind when 'contract' then target_contract when 'proceeding' then target_proceeding
             else target_matter end)=%(target)s::uuid))
          order by v.received_at desc,v.message_id limit %(limit)s offset %(offset)s""",
          {"q":q,"box":mailbox,"thread":thread,"kind":target_kind,"target":target,"limit":limit+1,"offset":offset}).fetchall()
        for row in rows[:limit]:
            actor.include_mail(row["mailbox_id"],row["message_id"],row["revision"])
            if target_kind:
                links = conn.execute("""select target_kind,target_matter,target_proceeding,target_contract
                    from legal_brain.mail_records where (org_id,entity_id,mailbox_id,message_id,revision)=(%s,%s,%s,%s,%s)
                    and kind='link' and state='confirmed' and target_kind=%s and
                    (case target_kind when 'contract' then target_contract when 'proceeding' then target_proceeding
                      else target_matter end)=%s""",
                    (*partition(actor,row["mailbox_id"]),row["message_id"],row["revision"],target_kind,target)).fetchall()
                if not links:
                    raise ResourceDenied()
                for linked in links:
                    actor.include_mail_target(*linked.values())
        return {"items":rows[:limit],"next_offset":offset+limit if len(rows)>limit else None}


@router.get("/briefing")
def briefing(day: date | None = None):
    actor = access()
    day = day or datetime.now(ZoneInfo("Asia/Dubai")).date()
    with actor.transaction() as conn:
        rows = conn.execute("""select mailbox_id,message_id,revision,subject,received_at from legal_brain.mail_versions
             where (received_at at time zone 'Asia/Dubai')::date=%s order by received_at desc limit 51""",(day,)).fetchall()
        follow = conn.execute("""select mailbox_id,message_id,revision,id,state,payload from legal_brain.mail_records
             where kind='followup' and state='confirmed' and (payload->>'due' is null or payload->>'due'<=%s)
             order by payload->>'due' nulls last,created_at limit 51""",(day.isoformat(),)).fetchall()
        for row in rows[:50]+follow[:50]:
            actor.include_mail(row["mailbox_id"],row["message_id"],row["revision"])
        return {"date":day,"received":rows[:50],"followups":follow[:50],"complete":len(rows)<51 and len(follow)<51}


@router.get("/mailboxes/{mailbox}/messages/{message}/{revision}")
def detail(mailbox: UUID, message: UUID, revision: int):
    actor = access()
    with actor.transaction() as conn:
        row = message_row(conn,actor,mailbox,message,revision)
        keys = (*partition(actor,mailbox),message,revision)
        attachments = conn.execute(f"""select id,filename,mime,digest,state from legal_brain.mail_attachments
           where {SOURCE}=(%s,%s,%s,%s,%s) order by filename,id""",keys).fetchall()
        records = conn.execute(f"""select id,kind,state,payload,actor,reviewer,review_reason,target_kind,target_matter,target_proceeding,target_contract
           from legal_brain.mail_records where {SOURCE}=(%s,%s,%s,%s,%s) order by created_at desc,id limit 100""",keys).fetchall()
        for entry in records:
            if entry["target_kind"]:
                actor.include_mail_target(entry["target_kind"],entry["target_matter"],entry["target_proceeding"],entry["target_contract"])
        drafts = conn.execute(f"select {DRAFT_COLUMNS} from legal_brain.mail_drafts where {SOURCE}=(%s,%s,%s,%s,%s) order by created_at desc limit 100",
                              keys).fetchall()
        if any(draft["author"]!=actor.subject for draft in drafts):
            actor.include_mail(mailbox,message,revision,"review")
        permissions = {mode:conn.execute("select legal_brain.mail_box_access(%s,%s,%s,%s) as ok",
                                        (*keys[:3],mode)).fetchone()["ok"] for mode in ("operate","review")}
        actor.audit(conn,"mail.read",target=message)
        return {"message":row,"attachments":attachments,"records":records,"drafts":drafts,"permissions":permissions,
                "actor":actor.subject}


@router.post("/mailboxes/{mailbox}/messages/{message}/{revision}/analyze",status_code=201)
def analyze_message(mailbox: UUID, message: UUID, revision: int):
    actor = access()
    with actor.transaction() as conn:
        lock(conn,mailbox)
        row = message_row(conn,actor,mailbox,message,revision,"operate")
        keys = (*partition(actor,mailbox),message,revision)
        existing = conn.execute(f"""select id,kind,state,payload from legal_brain.mail_records where
            {SOURCE}=(%s,%s,%s,%s,%s) and kind='analysis'""",keys).fetchone()
        if existing:
            return existing
        payload = {**analyze(row["subject"],row["body"]),"character":"mail_courier","source_digest":row["digest"]}
        return record(conn,actor,keys,"analysis",payload)



@router.post("/mailboxes/{mailbox}/messages/{message}/{revision}/link",status_code=201)
def propose_link(mailbox: UUID, message: UUID, revision: int, body: Link):
    actor = access()
    with actor.transaction() as conn:
        lock(conn,mailbox)
        message_row(conn,actor,mailbox,message,revision,"operate")
        target = (body.kind,body.target if body.kind=="matter" else body.matter if body.kind=="proceeding" else None,
                  body.target if body.kind=="proceeding" else None, body.target if body.kind=="contract" else None)
        if body.kind=="proceeding" and not body.matter:
            raise HTTPException(422,"proceeding_matter_required")
        if body.kind=="matter":
            require_row(conn.execute("select id from legal_brain.matters where (org_id,entity_id,id)=(%s,%s,%s)",
                                     (*partition(actor,mailbox)[:2],body.target)).fetchone())
        if not conn.execute("select legal_brain.mail_target(%s,%s,%s,%s,%s,%s) as ok",
                            (*partition(actor,mailbox)[:2],*target)).fetchone()["ok"]:
            raise ResourceDenied()
        return record(conn,actor,(*partition(actor,mailbox),message,revision),"link",{"reason":body.reason},
                      link=target)


@router.post("/mailboxes/{mailbox}/messages/{message}/{revision}/followup",status_code=201)
def followup(mailbox: UUID, message: UUID, revision: int, body: Followup):
    actor = access()
    with actor.transaction() as conn:
        lock(conn,mailbox)
        row = message_row(conn,actor,mailbox,message,revision,"operate")
        payload = body.model_dump(mode="json")
        payload["source_digest"] = row["digest"]
        payload["quoted_date_match"] = next((d for d in analyze("",row["body"])["date_candidates"]
                                            if d["date"]==payload["due"]),None)
        payload["date_basis"] = "correspondence_candidate" if payload["quoted_date_match"] else "internal"
        return record(conn,actor,(*partition(actor,mailbox),message,revision),"followup",payload)


@router.post("/mailboxes/{mailbox}/messages/{message}/{revision}/records/{entry}/review")
def decide_record(mailbox: UUID, message: UUID, revision: int, entry: UUID, body: Review):
    actor = access()
    with actor.transaction() as conn:
        lock(conn,mailbox)
        message_row(conn,actor,mailbox,message,revision,"review")
        keys = (*partition(actor,mailbox),message,revision,entry)
        row = require_row(conn.execute(f"select * from legal_brain.mail_records where {SOURCE}=(%s,%s,%s,%s,%s) and id=%s",keys).fetchone())
        if row["state"]!="candidate" or row["actor"]==actor.subject:
            raise Conflict()
        if row["target_kind"]:
            actor.include_mail_target(row["target_kind"],row["target_matter"],row["target_proceeding"],row["target_contract"])
        conn.execute(f"update legal_brain.mail_records set state=%s,reviewer=%s,review_reason=%s where {SOURCE}=(%s,%s,%s,%s,%s) and id=%s",
                     (body.decision,actor.subject,body.reason,*keys))
        actor.audit(conn,"mail.record."+body.decision,target=entry)
        return {"state":body.decision}


@router.post("/mailboxes/{mailbox}/messages/{message}/{revision}/records/{entry}/complete")
def complete(mailbox: UUID, message: UUID, revision: int, entry: UUID):
    actor = access()
    with actor.transaction() as conn:
        lock(conn,mailbox)
        message_row(conn,actor,mailbox,message,revision,"operate")
        updated = conn.execute(f"""update legal_brain.mail_records set state='completed' where {SOURCE}=(%s,%s,%s,%s,%s)
          and id=%s and kind='followup' and state='confirmed' returning id""",(*partition(actor,mailbox),message,revision,entry)).fetchone()
        if not updated:
            raise Conflict()
        actor.audit(conn,"mail.followup.complete",target=entry)
        return {"state":"completed"}


@router.get("/mailboxes/{mailbox}/messages/{message}/{revision}/attachments/{attachment}")
def preview_attachment(mailbox: UUID, message: UUID, revision: int, attachment: UUID):
    actor = access()
    with actor.transaction() as conn:
        message_row(conn,actor,mailbox,message,revision)
        value = conn.execute("select legal_brain.mail_attachment(%s,%s,%s,%s,%s,%s) as text",
                             (*partition(actor,mailbox),message,revision,attachment)).fetchone()["text"]
        if value is None:
            raise ResourceDenied()
        actor.include_mail_attachment(mailbox,message,revision,attachment)
        actor.audit(conn,"mail.attachment.preview",target=attachment)
        return {"text":value}


@router.post("/mailboxes/{mailbox}/messages/{message}/{revision}/attachments/{attachment}/review")
def review_attachment(mailbox: UUID, message: UUID, revision: int, attachment: UUID, body: Review):
    actor = access()
    with actor.transaction() as conn:
        lock(conn,mailbox)
        message_row(conn,actor,mailbox,message,revision,"review")
        state = "released" if body.decision=="confirmed" else "blocked"
        row = conn.execute(f"""update legal_brain.mail_attachments set state=%s where {SOURCE}=(%s,%s,%s,%s,%s)
          and id=%s and (state='quarantined' or (%s='blocked' and state='released')) returning id""",(state,*partition(actor,mailbox),message,revision,attachment,state)).fetchone()
        if not row:
            raise Conflict()
        actor.audit(conn,"mail.attachment."+state,target=attachment)
        return {"state":state}


@router.post("/template")
def reply_template(body: DraftTemplate):
    access()
    return {"body":template(body.language,body.purpose)}


@router.post("/mailboxes/{mailbox}/messages/{message}/{revision}/drafts",status_code=201)
def create_draft(mailbox: UUID, message: UUID, revision: int, body: Draft):
    actor = access()
    with actor.transaction() as conn:
        lock(conn,mailbox)
        source = message_row(conn,actor,mailbox,message,revision,"operate")
        keys = (*partition(actor,mailbox),message,revision)
        if body.supersedes:
            updated = conn.execute(f"""update legal_brain.mail_drafts set state='superseded' where {SOURCE}=(%s,%s,%s,%s,%s)
                and id=%s and author=%s and state in ('draft','pending','approved','queued','rejected','cancelled')
                returning id""",(*keys,body.supersedes,actor.subject)).fetchone()
            if not updated:
                raise Conflict()
        attachments = conn.execute(f"""select id,digest from legal_brain.mail_attachments where
             {SOURCE}=(%s,%s,%s,%s,%s) and id=any(%s) and state='released' order by id""",(*keys,body.attachments)).fetchall()
        if len(attachments)!=len(body.attachments):
            raise ResourceDenied()
        envelope = body.model_dump(mode="json",exclude={"supersedes","attachments"})
        envelope["attachments"] = [{"id":str(row["id"]),"digest":row["digest"]} for row in attachments]
        envelope["source_digest"] = source["digest"]
        envelope["sender"] = box(conn,actor,mailbox)["address"]
        digest = conn.execute("select encode(sha256(convert_to(%s::jsonb::text,'UTF8')),'hex') as digest",
                              (Jsonb(envelope),)).fetchone()["digest"]
        identity = uuid4()
        conn.execute("""insert into legal_brain.mail_drafts(org_id,entity_id,mailbox_id,message_id,revision,id,author,prior_id,envelope,digest)
                     values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",(*keys,identity,actor.subject,body.supersedes,Jsonb(envelope),digest))
        actor.audit(conn,"mail.draft.create",target=identity)
        return {"id":identity,"digest":digest,"state":"draft"}


class OutboundDecision(Review):
    digest: str


@router.post("/mailboxes/{mailbox}/messages/{message}/{revision}/drafts/{draft}/{action}")
def advance_draft(mailbox: UUID, message: UUID, revision: int, draft: UUID,
                  action: Literal["request","decide","queue","cancel"], body: OutboundDecision):
    actor = access()
    with actor.transaction() as conn:
        lock(conn,mailbox)
        message_row(conn,actor,mailbox,message,revision,"review" if action=="decide" else "operate")
        keys = (*partition(actor,mailbox),message,revision,draft)
        row = require_row(conn.execute(f"""select {DRAFT_COLUMNS},encode(sha256(convert_to(envelope::text,'UTF8')),'hex') as actual_digest
                       from legal_brain.mail_drafts where {SOURCE}=(%s,%s,%s,%s,%s) and id=%s""",keys).fetchone())
        if body.digest!=row["digest"] or row["actual_digest"]!=row["digest"]:
            raise Conflict()
        if action=="decide":
            if row["state"]!="pending" or row["author"]==actor.subject:
                raise Conflict()
            state = "approved" if body.decision=="confirmed" else "rejected"
            conn.execute(f"""update legal_brain.mail_drafts set state=%s,reviewer=%s,approved_at=now(),decided_reason=%s
               where {SOURCE}=(%s,%s,%s,%s,%s) and id=%s""",(state,actor.subject,body.reason,*keys))
        else:
            applicable = {"request":{"draft"},"queue":{"approved"},"cancel":{"draft","pending","approved","queued"}}
            if row["author"]!=actor.subject or row["state"] not in applicable[action]:
                raise Conflict()
            state = {"request":"pending","queue":"queued","cancel":"cancelled"}[action]
            conn.execute(f"update legal_brain.mail_drafts set state=%s where {SOURCE}=(%s,%s,%s,%s,%s) and id=%s",(state,*keys))
        actor.audit(conn,"mail.draft."+state,target=draft)
        return {"state":state,"digest":row["digest"]}
