"""Corporate records, evidence, decisions and reviewed projections."""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal
from itertools import zip_longest
from textwrap import wrap
from uuid import UUID,uuid4

from fastapi import APIRouter, HTTPException
from psycopg.types.json import Jsonb
from pydantic import ValidationError

from enterprise.api import require_row
from enterprise.database import ResourceDenied,Conflict
from litigation.api import source_text
from studio import api as studio
from studio.domain import Block, Draft, Intake
from workpapers.api import access,keys,permission,today
from workpapers.domain import Export
from workpapers.api import export_dataset
from .domain import (FORMS,KINDS,MODELS,SENSITIVE,TRANSACTIONS,TRANSITIONS,Assembly,AuthorityCheck,Evidence,LinkMail,Record,
                     Review,Transaction,Transition,authority_findings,capital_check)

router=APIRouter(prefix="/enterprise/corporate")
PREFIX="(org_id,entity_id,id)"
REVIEWED={"approved","registration_confirmed","effective","rejected"}
EVIDENCE_STATES={"notarized","registration_confirmed"}
SELECTION="id,version,kind,title,payload,proposed_by,transaction_id,effective,expiry,reviewed_by,status,document_id,version_id,source_digest,provenance,related_entity"

def lock(conn,actor):
    # Corporate ownership edges span entities, so effective changes serialize within the organization.
    conn.execute("select pg_advisory_xact_lock(hashtextextended(%s,76))",(str(actor.scope.organization),))

def tx(conn,actor,id):
    row=require_row(conn.execute(f"select * from legal_brain.corp_transactions where {PREFIX}=(%s,%s,%s)",keys(actor,id)).fetchone())
    actor.include_governance("transaction",id)
    return row

def visible_record(conn,actor,id,version):
    row=require_row(conn.execute(f"select {SELECTION} from legal_brain.corp_records where {PREFIX}=(%s,%s,%s) and version=%s",
                                  keys(actor,id,version)).fetchone())
    actor.include_governance("record",id,version)
    return row

def backing(conn,actor,document,version):
    row=require_row(conn.execute("""select d.matter_id,v.digest,v.mime_type from legal_brain.documents d
        join legal_brain.document_versions v on (v.org_id,v.entity_id,v.document_id)=(d.org_id,d.entity_id,d.id)
        where (d.org_id,d.entity_id,d.id,v.id)=(%s,%s,%s,%s) and legal_brain.corp_document(d.org_id,d.entity_id,d.id,v.id)""",
        keys(actor,document,version)).fetchone())
    if row["mime_type"]==studio.MIME:
        raise HTTPException(422,"studio_draft_is_not_registration_evidence")
    actor.include_governance("document_version",document,version)
    return row

def page_text(conn,actor,document,version,page):
    meta=backing(conn,actor,document,version)
    original=conn.execute("""select method from legal_brain.knowledge_pages where document_id=%s and version_id=%s and page=%s""",
                          (document,version,page)).fetchone()
    review=None
    if original and original["method"] in ("ocr_pdf","ocr_image"):
        row=require_row(conn.execute("""select corrected_text,revision from legal_brain.studio_ocr_transcriptions
            where document_id=%s and version_id=%s and page=%s order by revision desc limit 1""",
            (document,version,page)).fetchone())
        review=row["revision"]
        actor.include_governance("ocr",document,version,page,review)
        text=row["corrected_text"]
        method="reviewed_ocr"
    else:
        text,_=source_text(conn,actor,meta["matter_id"],document,version,page)
        method="original_text"
    return text,meta["digest"],method,review

def evidence(conn,actor,ref):
    text,digest,method,review=page_text(conn,actor,ref.document,ref.version,ref.page)
    end=ref.position+len(ref.quotation)
    if text[ref.position:end]!=ref.quotation:
        raise HTTPException(422,"quotation_mismatch")
    return {"page":ref.page,"start":ref.position,"end":end,"quote":ref.quotation,"method":method,"review":review},digest

def event(conn,actor,id,revision,state,note,source=None):
    conn.execute("""insert into legal_brain.corp_events(org_id,entity_id,transaction_id,revision,actor,state,note,document_id,version_id)
      values (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",(*keys(actor,id,revision),actor.subject,state,note,
      source.document if source else None,source.version if source else None))
    actor.audit(conn,"governance."+state,target=id)

def current(conn,actor,as_of,kind=None):
    rows=conn.execute(f"""select {SELECTION} from legal_brain.corp_records where (org_id,entity_id)=(%s,%s)
       and (%s::text is null or kind=%s) and status='effective'
       and version=legal_brain.corp_version_at(org_id,entity_id,id,%s)
       order by kind,title,id limit 501""",(*keys(actor),kind,kind,as_of)).fetchall()
    if len(rows)>500:
        raise HTTPException(422,"corporate_snapshot_limit")
    for row in rows:
        actor.include_governance("record",row["id"],row["version"])
    return rows

@router.get("/catalog")
def catalog():
    access()
    return {"types":KINDS,"forms":FORMS,"transactions":TRANSACTIONS,"transitions":TRANSITIONS,
            "fields":{name:model.model_json_schema()["properties"] for name,model in MODELS.items()}}

@router.get("/snapshot")
def snapshot(as_of:date|None=None):
    actor=access()
    when=as_of or today()
    with actor.transaction() as conn:
        rows=current(conn,actor,when)
        transactions=conn.execute("select id,title,state,revision,kind,owner,sensitive from legal_brain.corp_transactions order by created_at desc limit 100").fetchall()
        for row in transactions:
            actor.include_governance("transaction",row["id"])
        reminders=conn.execute("select record_id,version,run_at,state from legal_brain.corp_reminders order by run_at limit 100").fetchall()
        for reminder in reminders:
            actor.include_governance("record",reminder["record_id"],reminder["version"])
        return {"reminders":reminders,"as_of":when,"entity":actor.scope.entity,"actor":actor.subject,
                "write":permission(conn,actor,"governance.write"),"review":permission(conn,actor,"governance.review"),
                "records":rows,"transactions":transactions}

@router.get("/history/{id}")
def history(id:UUID):
    actor=access()
    with actor.transaction() as conn:
        rows=conn.execute(f"select {SELECTION} from legal_brain.corp_records where {PREFIX}=(%s,%s,%s) order by version desc limit 80",
                          keys(actor,id)).fetchall()
        for row in rows:
            actor.include_governance("record",row["id"],row["version"])
        return rows

@router.post("/transactions",status_code=201)
def create_transaction(body:Transaction):
    actor=access()
    id=uuid4()
    with actor.transaction() as conn:
        sensitive=body.sensitive or body.kind in ("share_transfer","shareholder_admission","shareholder_withdrawal","signatory_change","capital_restructuring")
        conn.execute("""insert into legal_brain.corp_transactions(org_id,entity_id,id,owner,kind,title,instructions,sensitive)
          values (%s,%s,%s,%s,%s,%s,%s,%s)""",(*keys(actor,id),actor.subject,body.kind,body.title,body.instructions,sensitive))
        event(conn,actor,id,1,"requested",body.instructions)
        return {"id":id,"revision":1,"state":"requested"}

@router.get("/transactions/{id}")
def transaction(id:UUID):
    actor=access()
    with actor.transaction() as conn:
        row=tx(conn,actor,id)
        proposals=conn.execute(f"select {SELECTION} from legal_brain.corp_records where (org_id,entity_id,transaction_id)=(%s,%s,%s) order by title",
                                keys(actor,id)).fetchall()
        entries=conn.execute("""select revision,state,note,actor,occurred_at,document_id,version_id from legal_brain.corp_events
                              where (org_id,entity_id,transaction_id)=(%s,%s,%s) order by revision""",keys(actor,id)).fetchall()
        messages=conn.execute("""select id,mailbox_id,message_id,message_revision,owner,reviewer,state from legal_brain.corp_mail_links
                 where (org_id,entity_id,tx_id)=(%s,%s,%s) order by id""",keys(actor,id)).fetchall()
        for proposal in proposals:
            actor.include_governance("record",proposal["id"],proposal["version"])
        for entry in entries:
            if entry["document_id"]:
                actor.include_governance("document_version",entry["document_id"],entry["version_id"])
        for mail in messages:
            actor.include_mail(mail["mailbox_id"],mail["message_id"],mail["message_revision"])
        return {"transaction":row,"proposals":proposals,"history":entries,"mail":messages}

@router.post("/records",status_code=201)
def propose(body:Record):
    actor=access()
    with actor.transaction() as conn:
        lock(conn,actor)
        transaction=tx(conn,actor,body.transaction)
        if transaction["owner"]!=actor.subject or transaction["state"] not in ("requested","document_review","drafting","returned"):
            raise Conflict()
        if body.kind in SENSITIVE and not transaction["sensitive"]:
            raise HTTPException(422,"confidential_transaction_required")
        try:
            value=MODELS[body.kind].model_validate(body.payload)
        except ValidationError as exc:
            raise HTTPException(422,"invalid_corporate_facts") from exc
        payload=value.model_dump(mode="json")
        if getattr(value,"issue",None) and body.expiry and value.issue>body.expiry:
            raise HTTPException(422,"expiry_before_issue")
        if getattr(value,"earlier_document",None):
            backing(conn,actor,value.earlier_document,value.earlier_version)
        if body.kind=="poa" and value.matter:
            require_row(conn.execute("select id from legal_brain.matters where (org_id,entity_id,id)=(%s,%s,%s)",keys(actor,value.matter)).fetchone())
        source,digest=evidence(conn,actor,body.source)
        if body.id:
            prior=visible_record(conn,actor,body.id,body.prior_version)
            current_version=conn.execute("select legal_brain.corp_version_at(%s,%s,%s,%s) as v",keys(actor,body.id,today())).fetchone()["v"]
            if prior["kind"]!=body.kind or current_version!=body.prior_version:
                raise Conflict()
            version=conn.execute(f"select max(version)+1 as v from legal_brain.corp_records where {PREFIX}=(%s,%s,%s)",
                                 keys(actor,body.id)).fetchone()["v"]
            identity=body.id
        elif body.kind=="profile":
            previous=conn.execute("select id from legal_brain.corp_records where kind='profile' limit 1").fetchone()
            if previous:
                raise HTTPException(422,"use_existing_entity_profile")
            identity=actor.scope.entity
            version=1
        else:
            identity=uuid4()
            version=1
        conn.execute("""insert into legal_brain.corp_records(org_id,entity_id,id,version,kind,title,payload,proposed_by,
           transaction_id,expiry,document_id,version_id,source_digest,provenance,related_entity)
           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",(*keys(actor,identity,version),body.kind,body.title,
           Jsonb(payload),actor.subject,body.transaction,body.expiry,body.source.document,body.source.version,
           digest,Jsonb({**source,"prior_version":body.prior_version}),body.related_entity))
        actor.audit(conn,"governance.propose."+body.kind,target=identity)
        return visible_record(conn,actor,identity,version)

def effective_rules(conn,actor,proposals,when):
    projected=[]
    if {row["kind"] for row in proposals}&{"shareholder","profile"}:
        # Never reconcile a partial cap table after loss of a source grant.
        required=conn.execute("select legal_brain.corp_complete(%s,%s,%s) as ok",keys(actor,when)).fetchone()["ok"]
        if not required:
            raise Conflict()
        altered={row["id"] for row in proposals}
        projected=[item for kind in ("shareholder","profile") for item in current(conn,actor,when,kind) if item["id"] not in altered]
        projected+=proposals
        active=[row["payload"] for row in projected if row["kind"]=="shareholder"]
        profile=next((row["payload"] for row in projected if row["kind"]=="profile"),{})
        try:
            capital_check(active,profile)
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
    links=[row for row in proposals if row["kind"]=="ownership"]
    # One graph-edge change per transaction keeps the preflight complete.
    if len(links)>1:
        raise HTTPException(422,"one_ownership_edge_per_transaction")
    for row in links:
        result=conn.execute("select legal_brain.corp_acyclic(%s,%s,%s,%s,%s) as ok",keys(actor,row["related_entity"],
                            row["payload"]["relationship"],when)).fetchone()
        if not result["ok"]:
            raise HTTPException(422,"circular_or_unavailable_ownership_relationship")
    for row in proposals:
        prior=row["provenance"].get("prior_version")
        if prior:
            agreed=conn.execute("select legal_brain.corp_version_at(%s,%s,%s,%s) as current",keys(actor,row["id"],when)).fetchone()
            if agreed["current"]!=prior:
                raise Conflict()
        if row["expiry"] and row["expiry"]<when and row["kind"] not in ("license","poa","signatory","appointment"):
            raise HTTPException(422,"expiry_before_effective")

@router.post("/transactions/{id}/transition")
def transition(id:UUID,body:Transition):
    actor=access()
    with actor.transaction() as conn:
        lock(conn,actor)
        row=tx(conn,actor,id)
        if row["revision"]!=body.expected or body.state not in TRANSITIONS[row["state"]]:
            raise Conflict()
        proposals=[]
        if body.state in REVIEWED:
            if not permission(conn,actor,"governance.review") or row["owner"]==actor.subject:
                raise ResourceDenied()
            proposals=conn.execute(f"""select {SELECTION} from legal_brain.corp_records where (org_id,entity_id,transaction_id)=(%s,%s,%s)
                    and status='candidate' order by id,version""",keys(actor,id)).fetchall()
            count=conn.execute("select legal_brain.corp_proposal_count(%s,%s,%s) as n",keys(actor,id)).fetchone()["n"]
            if len(proposals)!=count or (body.state!="rejected" and not proposals) or any(p["proposed_by"]==actor.subject for p in proposals):
                raise Conflict()
        elif row["owner"]!=actor.subject:
            raise ResourceDenied()
        if body.state in EVIDENCE_STATES and not body.source:
            raise HTTPException(422,"evidence_required")
        if body.source:
            evidence(conn,actor,body.source)
        if body.state=="registration_confirmed":
            earlier=conn.execute("""select document_id,version_id from legal_brain.corp_events where
                (org_id,entity_id,transaction_id)=(%s,%s,%s) and state='notarized' order by revision desc limit 1""",
                keys(actor,id)).fetchone()
            if earlier and (earlier["document_id"],earlier["version_id"])==(body.source.document,body.source.version):
                raise HTTPException(422,"distinct_registration_evidence_required")
        if body.state=="effective":
            if not body.effective:
                raise HTTPException(422,"effective_date_required")
            registered=require_row(conn.execute("""select document_id,version_id from legal_brain.corp_events where
                (org_id,entity_id,transaction_id)=(%s,%s,%s) and state='registration_confirmed'
                and document_id is not null order by revision desc limit 1""",keys(actor,id)).fetchone())
            backing(conn,actor,registered["document_id"],registered["version_id"])
            effective_rules(conn,actor,proposals,body.effective)
        revision=row["revision"]+1
        event(conn,actor,id,revision,body.state,body.reason,body.source)
        conn.execute(f"update legal_brain.corp_transactions set state=%s,revision=%s where {PREFIX}=(%s,%s,%s)",
                     (body.state,revision,*keys(actor,id)))
        if body.state in ("effective","rejected"):
            for proposed in proposals:
                conn.execute(f"""update legal_brain.corp_records set status=%s,effective=%s,reviewed_by=%s
                    where {PREFIX}=(%s,%s,%s) and version=%s""",
                    (body.state,body.effective if body.state=="effective" else None,actor.subject,
                     *keys(actor,proposed["id"],proposed["version"])))
        return {"id":id,"revision":revision,"state":body.state}

@router.post("/transactions/{id}/mail",status_code=201)
def propose_mail(id:UUID,body:LinkMail):
    actor=access()
    with actor.transaction() as conn:
        tx(conn,actor,id)
        ref=uuid4()
        conn.execute("""insert into legal_brain.corp_mail_links(org_id,entity_id,tx_id,id,mailbox_id,message_id,message_revision,owner)
                       values (%s,%s,%s,%s,%s,%s,%s,%s)""",(*keys(actor,id,ref),body.mailbox,body.message,body.revision,actor.subject))
        actor.include_mail(body.mailbox,body.message,body.revision)
        actor.audit(conn,"governance.mail.propose",target=id)
        return {"id":ref,"state":"candidate"}

@router.post("/transactions/{id}/mail/{ref}/review")
def review_mail(id:UUID,ref:UUID,body:Review):
    actor=access()
    with actor.transaction() as conn:
        tx(conn,actor,id)
        row=require_row(conn.execute("""update legal_brain.corp_mail_links set state=%s,reviewer=%s
             where (org_id,entity_id,tx_id,id)=(%s,%s,%s,%s) returning mailbox_id,message_id,message_revision""",
             (body.decision,actor.subject,*keys(actor,id,ref))).fetchone())
        actor.include_mail(row["mailbox_id"],row["message_id"],row["message_revision"])
        actor.audit(conn,"governance.mail."+body.decision,target=id)
        return {"state":body.decision}

@router.post("/intelligence/extract")
def extract(body:Evidence):
    # Extraction is read-only, typed, and derives only from a single authorized page.
    actor=access()
    with actor.transaction() as conn:
        text,digest,method,review=page_text(conn,actor,body.document,body.version,body.page)
        labels={"name","company","license","registration","manager","authority","expiry","issued","capital",
                "الاسم","الشركة","الرخصة","المدير","انتهاء","التسجيل","رأس المال"}
        candidates=[]
        offset=0
        for raw in text.splitlines(keepends=True):
            left,separator,right=raw.partition(":")
            if separator and left.strip().casefold() in labels and right.strip():
                start=offset+len(left)+1+len(right)-len(right.lstrip())
                value=right.strip()[:180]
                candidates.append({"field":left.strip(),"value":value,"start":start,"end":start+len(value)})
            offset+=len(raw)
        actor.audit(conn,"governance.extract",target=body.document)
        return {"status":"candidate","document":body.document,"version":body.version,"page":body.page,
                 "digest":digest,"method":method,"review":review,"findings":candidates[:24]}

@router.get("/intelligence/review")
def intelligence():
    actor=access()
    with actor.transaction() as conn:
        rows=current(conn,actor,today())
        profile=next((item for item in rows if item["kind"]=="profile"),None)
        findings=[]
        for row in rows:
            payload=row["payload"]
            issues=[]
            if row["expiry"] and row["expiry"]<today():
                issues.append("expired")
            elif row["expiry"] and (row["expiry"]-today()).days<=60:
                issues.append("renewal_candidate")
            if payload.get("revoked"):
                issues.append("revoked")
            if row["kind"]=="license" and profile:
                number=profile["payload"].get("license_number")
                if number and number!=payload.get("number"):
                    issues.append("possible_license_number_discrepancy")
            if row["kind"]=="appointment" and not any(other["kind"]=="signatory" and other["payload"].get("person")==payload["person"] for other in rows):
                issues.append("no_visible_signatory_instrument")
            if issues:
                findings.append({"record":row["id"],"version":row["version"],"title":row["title"],"kind":row["kind"],
                                 "document":row["document_id"],"source_version":row["version_id"],"issues":issues})
        actor.audit(conn,"governance.intelligence.review")
        return {"character":"corporate_records_officer","status":"human_review_required","visible_count":len(rows),
                "findings":findings,"profile_available":bool(profile)}

@router.post("/authority")
def check_authority(body:AuthorityCheck):
    actor=access()
    with actor.transaction() as conn:
        target=None
        if body.contract:
            target=require_row(conn.execute("select id,title,category from legal_brain.clm_contracts where (org_id,entity_id,id)=(%s,%s,%s)",
                                             keys(actor,body.contract)).fetchone())
            actor.include_contract(actor.scope.entity,body.contract,"clm.read")
        if body.matter:
            require_row(conn.execute("select id from legal_brain.matters where (org_id,entity_id,id)=(%s,%s,%s)",keys(actor,body.matter)).fetchone())
            actor.include_governance("matter",body.matter)
        query=body.model_copy(update={"category":target["category"]}) if target else body
        entries=[]
        for row in current(conn,actor,body.as_of,"poa" if body.matter else "signatory"):
            payload=row["payload"]
            if payload["person"].casefold()!=body.person.casefold() or (body.matter and payload["matter"] not in (None,str(body.matter))):
                continue
            entries.append({"record":row,"limitations":authority_findings(row,query)})
        actor.audit(conn,"governance.authority.check",target=body.contract or body.matter)
        return {"status":"human_review_required","results":entries,
                "warning":"conflicting_or_multiple_records" if len(entries)>1 else "missing_visible_evidence" if not entries else None}

def corporate_resolution(draft, language, profile):
    def company_details(locale):
        prefix = ("الشركة", "رقم التسجيل", "الاختصاص") if locale == "ar" else (
            "Company", "Registration number", "Jurisdiction")
        values = (profile[f"name_{locale}"], profile["registration_number"], profile["jurisdiction"])
        return [f"{label}: {value}" for label, value in zip(prefix, values, strict=True) if value]

    if language != "bilingual":
        draft.blocks[0].text = "\n".join(company_details(language))
        if draft.intake.objective:
            draft.blocks[1].text = draft.intake.objective
        return draft

    def lines(block):
        return [block.label, *(line for paragraph in block.text.splitlines()
                              for line in wrap(paragraph, width=165))]

    midpoint = len(draft.blocks) // 2
    rows = list(zip_longest(company_details("en"), company_details("ar"), fillvalue=""))
    rows = [[left, right] for left, right in rows]
    for arabic, english in zip(draft.blocks[:midpoint], draft.blocks[midpoint:], strict=True):
        rows.extend([left, right] for left, right in zip_longest(lines(english), lines(arabic), fillvalue=""))
    blocks = [Block(label="", kind="table", direction="ltr", size=12,
                    rows=[["English", "العربية"], *rows[index:index + 19]])
              for index in range(0, len(rows), 19)]
    if draft.intake.objective:
        blocks.append(Block(label="Proposed wording / الصياغة المقترحة", text=draft.intake.objective))
    return Draft(blocks=blocks, intake=draft.intake)


@router.post("/assemble",status_code=201)
def assemble(body:Assembly):
    actor=access()
    with actor.transaction() as conn:
        profile=next(iter(current(conn,actor,today(),"profile")),None)
        if not profile:
            raise HTTPException(422,"effective_company_profile_required")
        payload=profile["payload"]
        company=payload["name_ar"] if body.language=="ar" else payload["name_en"]
        if body.language=="bilingual":
            company=f'{payload["name_en"]} / {payload["name_ar"]}'
        draft=studio.start_in_transaction(conn,actor,studio.Start(title=body.title[:160],document_type=body.type,language=body.language,
            intake=Intake(company=company[:160],represented=company[:160],registration=payload["registration_number"][:160],
                jurisdiction=payload["jurisdiction"][:160],objective=body.objective,address=payload["address"][:160])),
            customize=lambda doc: corporate_resolution(doc,body.language,payload))
        doc=draft["document"]["id"]
        conn.execute("""insert into legal_brain.corp_draft_sources(org_id,entity_id,document_id,record_id,record_version)
          values (%s,%s,%s,%s,%s)""",keys(actor,doc,profile["id"],profile["version"]))
        actor.audit(conn,"governance.assemble",target=doc)
        return {"document":doc,"version":draft["current"]["id"]}

@router.post("/export")
def export(body:Export):
    actor=access()
    with actor.transaction() as conn:
        rows=current(conn,actor,today())
        fields=[("title","السجل" if body.language=="ar" else "Record",""),
                ("kind","النوع" if body.language=="ar" else "Type",""),
                ("effective","تاريخ النفاذ" if body.language=="ar" else "Effective","date"),
                ("expiry","تاريخ الانتهاء" if body.language=="ar" else "Expiry","date"),
                ("status","الحالة" if body.language=="ar" else "Status","")]
        title="تقرير الحوكمة المؤسسية" if body.language=="ar" else "Corporate governance report"
        entries=[{"data":{name:row[name] for name,_,_ in fields}} for row in rows]
        actor.audit(conn,"governance.export")
    return export_dataset((title,fields,entries,True),body)


@router.post("/reminders/{id}/{version}",status_code=201)
def schedule_reminder(id:UUID,version:int):
    actor=access()
    with actor.transaction() as conn:
        lock(conn,actor)
        row=visible_record(conn,actor,id,version)
        latest=conn.execute("select legal_brain.corp_version_at(%s,%s,%s,%s) as v",keys(actor,id,today())).fetchone()["v"]
        if row["status"]!="effective" or latest!=version or not row["expiry"] or row["payload"].get("revoked"):
            raise Conflict()
        run=datetime.combine(row["expiry"]-timedelta(days=30),time(9),tzinfo=ZoneInfo("Asia/Dubai"))
        conn.execute("""insert into legal_brain.corp_reminders(org_id,entity_id,record_id,version,actor,run_at)
            values (%s,%s,%s,%s,%s,%s) on conflict (org_id,entity_id,record_id,version) do nothing""",
            (*keys(actor,id,version),actor.subject,run))
        actor.audit(conn,"governance.reminder.schedule",target=id)
        return {"record":id,"version":version,"run_at":run,"basis":"internal_reminder"}


@router.post("/transactions/{id}/export")
def export_transaction(id:UUID,body:Export):
    actor=access()
    with actor.transaction() as conn:
        item=tx(conn,actor,id)
        history=conn.execute("""select revision,state,occurred_at,document_id,version_id from legal_brain.corp_events
           where (org_id,entity_id,transaction_id)=(%s,%s,%s) order by revision""",keys(actor,id)).fetchall()
        for entry in history:
            if entry["document_id"]:
                actor.include_governance("document_version",entry["document_id"],entry["version_id"])
        fields=[("revision","الإصدار" if body.language=="ar" else "Revision",""),
                ("state","الحالة" if body.language=="ar" else "State",""),
                ("occurred_at","التاريخ" if body.language=="ar" else "Recorded","")]
        entries=[{"data":{key:row[key] for key,_,_ in fields}} for row in history]
        actor.audit(conn,"governance.transaction.export",target=id)
    return export_dataset((item["title"],fields,entries,True),body)
