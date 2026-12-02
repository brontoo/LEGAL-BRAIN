"""Workpaper CRUD, read projections and authorized document exchange."""
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from typing import Literal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query as Param
from fastapi.encoders import jsonable_encoder
from psycopg.types.json import Jsonb
from starlette.responses import Response

from enterprise.api import access_with_entity, require_row
from enterprise.database import Conflict, ResourceDenied
from .domain import CURRENCIES, Column, Export, Query, Question, Share, Sheet, Version, View, WriteRow, normalize, visible_values
from .exchange import Confirm, Mapping, Upload, display, inspect_workbook, make_pdf, make_xlsx
from .registers import DATASETS, data, register_meta

router=APIRouter(prefix="/enterprise/workpapers")
SHEET="(org_id,entity_id,sheet_id)"
SHEET_ID="(org_id,entity_id,id)"
TEMPLATES={
    "assignments": [
        {"key":"assignment","label":"Assignment","kind":"text","required":True},
        {"key":"due","label":"Due date","kind":"date"},
        {"key":"state","label":"Status","kind":"status","options":["Open","In review","Completed"]}],
    "fees_review": [
        {"key":"reference","label":"Invoice reference","kind":"text","required":True},
        {"key":"matter","label":"Matter ID","kind":"matter"},
        {"key":"amount","label":"Fee amount","kind":"currency","restricted":True}],
    "commission_review":[
        {"key":"contract","label":"Contract ID","kind":"contract"},
        {"key":"property","label":"Property reference","kind":"text"},
        {"key":"transaction","label":"Transaction reference","kind":"text","required":True},
        {"key":"transaction_value","label":"Transaction value","kind":"currency","restricted":True},
        {"key":"rate","label":"Percentage","kind":"percentage"},
        {"key":"basis","label":"Commercial basis","kind":"text"},
        {"key":"entitlement_review","label":"Entitlement review","kind":"status","options":["Required","Under review","Human-confirmed"]},
        {"key":"confirmed_amount","label":"Human-confirmed amount","kind":"currency","restricted":True}],
}
MAX_SNAPSHOT=1000
NUMERIC_KINDS={"integer","decimal","percentage","formula"}
REGISTER_KINDS={"amount":"currency","limit":"decimal","percentage":"percentage","expiry":"date",
                "effective":"date","due":"date","received_at":"datetime"}


def access():
    actor=access_with_entity()
    if actor.scope.matter:
        raise HTTPException(422,"select_entity_scope")
    with actor.transaction() as conn:
        enabled=conn.execute("select legal_brain.governance_online() as ok").fetchone()["ok"]
    if not enabled:
        raise HTTPException(503,"governance_quarantined")
    return actor


def keys(actor,*parts):
    return actor.scope.organization,actor.scope.entity,*parts


def today():
    return datetime.now(ZoneInfo("Asia/Dubai")).date()


def permission(conn,actor,code):
    return actor.store.authorize(conn,actor.scope,code)==actor.subject


def lock(conn,id):
    conn.execute("select pg_advisory_xact_lock(hashtextextended(%s,74))",(str(id),))


def sheet_row(conn,actor,id,mode="read",active=False):
    row=require_row(conn.execute(f"""select * from legal_brain.wp_sheets where {SHEET_ID}=(%s,%s,%s)
         and legal_brain.wp_sheet_access(org_id,entity_id,id,%s)""",(*keys(actor,id),mode)).fetchone())
    if active and row["archived"]:
        raise Conflict()
    actor.include_governance("sheet",id)
    return row


def sheet_columns(conn,actor,row):
    privileged=permission(conn,actor,"workpaper.restricted")
    if privileged:
        actor.include_governance("restricted",row["id"])
    columns=[Column.model_validate(col) for col in row["columns"]]
    return columns,[col for col in columns if privileged or not col.restricted]


def insert_sheet(conn,actor,body):
    id=uuid4()
    if any(col.restricted for col in body.columns) and not permission(conn,actor,"workpaper.restricted"):
        raise ResourceDenied()
    conn.execute("""insert into legal_brain.wp_sheets(org_id,entity_id,id,owner,department_id,title,category,description,columns,visibility)
         values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",(*keys(actor,id),actor.subject,body.department,body.title,body.category,
         body.description,Jsonb([col.model_dump(mode="json") for col in body.columns]),body.visibility))
    actor.audit(conn,"workpaper.create",target=id)
    return {"id":id}


@router.get("/catalog")
def catalog():
    access()
    return {"registers":register_meta(),"templates":TEMPLATES}


@router.get("/sheets")
def sheets():
    actor=access()
    with actor.transaction() as conn:
        rows=conn.execute("""select id,title,category,description,visibility,owner,archived,created_at
           from legal_brain.wp_sheets order by title,id limit 200""").fetchall()
        for row in rows:
            actor.include_governance("sheet",row["id"])
        return rows


@router.post("/sheets",status_code=201)
def create(body:Sheet):
    actor=access()
    with actor.transaction() as conn:
        return insert_sheet(conn,actor,body)


@router.post("/sheets/{id}/duplicate",status_code=201)
def duplicate(id:UUID):
    actor=access()
    with actor.transaction() as conn:
        source=sheet_row(conn,actor,id)
        _,visible=sheet_columns(conn,actor,source)
        return insert_sheet(conn,actor,Sheet(title=(source["title"]+" (copy)")[:180],
                                            category=source["category"],description=source["description"],columns=visible))


@router.get("/sheets/{id}")
def get_sheet(id:UUID):
    actor=access()
    with actor.transaction() as conn:
        row=sheet_row(conn,actor,id)
        _,visible=sheet_columns(conn,actor,row)
        views=conn.execute(f"""select id,payload from legal_brain.wp_views where {SHEET}=(%s,%s,%s) order by id limit 40""",
                           keys(actor,id)).fetchall()
        available={c.key for c in visible}
        views=[v for v in views if set(v["payload"]["order"]+v["payload"]["hidden"]+
               [r["field"] for r in v["payload"]["query"]["filters"]+v["payload"]["query"]["sort"]]+
               [v["payload"]["query"]["measure"],v["payload"]["query"]["group"]])-{""}<=available]
        write=conn.execute("select legal_brain.wp_sheet_access(%s,%s,%s,'write') as ok",keys(actor,id)).fetchone()["ok"]
        peers=conn.execute(f"select member_id,role from legal_brain.wp_collaborators where {SHEET}=(%s,%s,%s)",keys(actor,id)).fetchall()
        return {**row,"columns":[col.model_dump(mode="json") for col in visible],"views":views,
                "can_write":write and not row["archived"],"is_owner":row["owner"]==actor.subject,"collaborators":peers}


@router.post("/sheets/{id}/share")
def share(id:UUID,body:Share):
    actor=access()
    with actor.transaction() as conn:
        lock(conn,id)
        row=sheet_row(conn,actor,id,"owner")
        if row["visibility"]!="shared" or actor.subject==body.user:
            raise Conflict()
        if body.role=="revoke":
            conn.execute(f"delete from legal_brain.wp_collaborators where {SHEET}=(%s,%s,%s) and member_id=%s",(*keys(actor,id),body.user))
        else:
            feature="workpaper.write" if body.role=="editor" else "workpaper.read"
            if not conn.execute("select legal_brain.clm_member(%s,%s,null,%s,%s) as ok",
                                (*keys(actor),body.user,feature)).fetchone()["ok"]:
                raise ResourceDenied()
            conn.execute("""insert into legal_brain.wp_collaborators values (%s,%s,%s,%s,%s)
              on conflict(org_id,entity_id,sheet_id,member_id) do update set role=excluded.role""",(*keys(actor,id),body.user,body.role))
        actor.audit(conn,"workpaper.share."+body.role,target=id)
        return {"role":body.role}


def select_current(conn,actor,id,row):
    return require_row(conn.execute(f"""select v.* from legal_brain.wp_rows r join legal_brain.wp_versions v
        on (r.org_id,r.entity_id,r.sheet_id,r.id,r.current_version)=(v.org_id,v.entity_id,v.sheet_id,v.row_id,v.version)
        where (r.org_id,r.entity_id,r.sheet_id,r.id)=(%s,%s,%s,%s)""",keys(actor,id,row)).fetchone())


def persist_row(conn,actor,id,columns,data,expected,identity=None,origin=None,*,excel=False,prior=None):
    version=expected+1
    try:
        values,errors,refs=normalize(columns,data,excel=excel)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    if errors:
        raise HTTPException(422,{"cells":errors})
    if identity:
        current=prior or select_current(conn,actor,id,identity)
        if current["version"]!=expected:
            raise Conflict()
    else:
        if expected:
            raise Conflict()
        if excel and conn.execute("""select 1 from legal_brain.wp_rows r
            join legal_brain.wp_versions v
            on (r.org_id,r.entity_id,r.sheet_id,r.id,r.current_version)=(v.org_id,v.entity_id,v.sheet_id,v.row_id,v.version)
            where (r.org_id,r.entity_id,r.sheet_id)=(%s,%s,%s) and v.data=%s limit 1""",
            (*keys(actor,id),Jsonb(values))).fetchone():
            raise Conflict()
        identity=uuid4()
        conn.execute("""insert into legal_brain.wp_rows(org_id,entity_id,sheet_id,id,current_version)
         values (%s,%s,%s,%s,1)""",keys(actor,id,identity))
    if not conn.execute("select legal_brain.wp_refs(%s,%s,%s) as ok",(*keys(actor),Jsonb(refs))).fetchone()["ok"]:
        raise ResourceDenied()
    conn.execute("""insert into legal_brain.wp_versions(org_id,entity_id,sheet_id,row_id,version,actor,data,refs,origin)
       values (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",(*keys(actor,id,identity),version,actor.subject,Jsonb(values),Jsonb(refs),Jsonb(origin or {})))
    if expected:
        conn.execute(f"update legal_brain.wp_rows set current_version=%s where {SHEET}=(%s,%s,%s) and id=%s",
                     (version,*keys(actor,id,identity)))
    actor.include_governance("row",id,identity,version)
    actor.audit(conn,"workpaper.row.save",target=identity)
    return {"id":identity,"version":version}


@router.post("/sheets/{id}/rows",status_code=201)
@router.post("/sheets/{id}/rows/{row}")
def write_row(id:UUID,body:WriteRow,row:UUID|None=None):
    actor=access()
    with actor.transaction() as conn:
        lock(conn,id)
        sheet=sheet_row(conn,actor,id,"write",True)
        all_fields,visible=sheet_columns(conn,actor,sheet)
        editable={col.key for col in visible if col.kind!="formula"}
        if set(body.data)-editable:
            raise ResourceDenied()
        prior=select_current(conn,actor,id,row) if row else None
        previous=prior["data"] if prior else {}
        return persist_row(conn,actor,id,all_fields,{**previous,**body.data},body.expected,row,prior=prior)


@router.get("/sheets/{id}/rows/{row}/history")
def history(id:UUID,row:UUID):
    actor=access()
    with actor.transaction() as conn:
        source=sheet_row(conn,actor,id)
        _,visible=sheet_columns(conn,actor,source)
        results=conn.execute(f"""select row_id,version,data,origin,actor,created_at from legal_brain.wp_versions
           where {SHEET}=(%s,%s,%s) and row_id=%s order by version desc limit 80""",keys(actor,id,row)).fetchall()
        for item in results:
            actor.include_governance("row",id,row,item["version"])
            item["data"],item["errors"]=visible_values(visible,item["data"])
        return results


@router.post("/sheets/{id}/rows/{row}/restore")
def restore(id:UUID,row:UUID,body:Version):
    actor=access()
    with actor.transaction() as conn:
        lock(conn,id)
        columns,visible=sheet_columns(conn,actor,sheet_row(conn,actor,id,"write",True))
        if len(columns)!=len(visible):
            raise ResourceDenied()
        selected=require_row(conn.execute(f"""select data from legal_brain.wp_versions where {SHEET}=(%s,%s,%s)
                and row_id=%s and version=%s""",keys(actor,id,row,body.version)).fetchone())
        return persist_row(conn,actor,id,columns,selected["data"],body.expected,row,{"restored":body.version})


def custom_dataset(conn,actor,id):
    sheet=sheet_row(conn,actor,id)
    _,visible=sheet_columns(conn,actor,sheet)
    stored=conn.execute("""select r.id,v.version,v.data from legal_brain.wp_rows r join legal_brain.wp_versions v
       on (r.org_id,r.entity_id,r.sheet_id,r.id,r.current_version)=(v.org_id,v.entity_id,v.sheet_id,v.row_id,v.version)
       where (r.org_id,r.entity_id,r.sheet_id)=(%s,%s,%s) order by r.id limit 1001""",keys(actor,id)).fetchall()
    entries=[]
    for row in stored[:MAX_SNAPSHOT]:
        actor.include_governance("row",id,row["id"],row["version"])
        values,errors=visible_values(visible,row["data"])
        entries.append({"id":row["id"],"version":row["version"],"data":values,"errors":errors})
    return sheet["title"],[(c.key,c.label,c.kind) for c in visible],entries,len(stored)<=MAX_SNAPSHOT


def connected_dataset(conn,actor,name,language="en"):
    if name not in DATASETS:
        raise ResourceDenied()
    rows,fields,complete=data(conn,actor,name,today())
    title=DATASETS[name][language=="ar"]
    return title,[(key,key.replace("_"," ").title(),REGISTER_KINDS.get(key,"text")) for key in fields],rows,complete


def analytics(rows,query,complete):
    counts=Counter()
    totals=defaultdict(lambda:Decimal(0))
    measured=Counter()
    missing=0
    for row in rows:
        if query.group:
            label=display(row["data"].get(query.group)) or "(unknown)"
            counts[label]+=1
        if query.measure:
            value=row["data"].get(query.measure)
            if isinstance(value,dict) and set(value)>={"amount","currency"}:
                c=value["currency"]
                value=value["amount"]
            else:
                c="number"
            try:
                if value is None or isinstance(value,bool):
                    raise InvalidOperation
                totals[c]+=Decimal(str(value))
                measured[c]+=1
            except InvalidOperation:
                missing+=1
    return {"row_count":len(rows),"groups":dict(counts),"amounts":{
        code:{"observed_sum":format(value,"f"),"observed_average":format(value/measured[code],"f"),"count":measured[code]}
        for code,value in totals.items()}, "missing_measure":missing,"complete":complete,"definitive_total":bool(complete and not missing)}


def filter_rows(fields,rows,query):
    allowed={key:kind for key,_,kind in fields}
    requested={x.field for x in query.filters+query.sort}|{query.group,query.measure}
    if requested-{""}-allowed.keys():
        raise HTTPException(422,"query_field_unavailable")
    term=query.search.casefold()

    def ordered_value(kind,value):
        if kind in NUMERIC_KINDS:
            number=Decimal(str(value))
            if not number.is_finite():
                raise InvalidOperation
            return number
        if kind=="currency":
            code,_,amount=display(value).partition(" ")
            number=ordered_value("decimal",amount)
            if code not in CURRENCIES:
                raise ValueError("invalid_currency")
            return code,number
        if kind=="date":
            return date.fromisoformat(str(value))
        if kind=="datetime":
            moment=datetime.fromisoformat(str(value))
            return moment if moment.tzinfo else moment.replace(tzinfo=UTC)
        return display(value).casefold()

    bounds={}
    for index,rule in enumerate(query.filters):
        if rule.operator in ("before","after"):
            try:
                bounds[index]=ordered_value(allowed[rule.field],rule.value)
            except (InvalidOperation,ValueError,OverflowError) as exc:
                raise HTTPException(422,"invalid_filter_value") from exc

    def compare(item,index,rule):
        value=item["data"].get(rule.field)
        text=display(value)
        if rule.operator=="missing":
            return value is None or value==""
        if rule.operator=="eq":
            return text.casefold()==rule.value.casefold()
        if rule.operator=="contains":
            return rule.value.casefold() in text.casefold()
        if value is None:
            return False
        try:
            comparable=ordered_value(allowed[rule.field],value)
        except (InvalidOperation,ValueError,OverflowError):
            return False
        if allowed[rule.field]=="currency" and comparable[0]!=bounds[index][0]:
            return False
        return comparable<bounds[index] if rule.operator=="before" else comparable>bounds[index]
    selected=[row for row in rows if (not term or any(term in display(v).casefold() for v in row["data"].values()))
              and all(compare(row,index,rule) for index,rule in enumerate(query.filters))]
    for rule in reversed(query.sort):
        def sortkey(row):
            value=row["data"].get(rule.field)
            try:
                return (0,ordered_value(allowed[rule.field],value)) if value is not None else (1,"")
            except (InvalidOperation,ValueError,OverflowError):
                return (1,display(value).casefold())
        selected.sort(key=sortkey,reverse=rule.descending)
    return selected


def envelope(dataset,query):
    title,fields,rows,complete=dataset
    selected=filter_rows(fields,rows,query)
    end=query.offset+query.limit
    return {"title":title,"fields":fields,"items":selected[query.offset:end],
            "next_offset":end if end<len(selected) else None,"summary":analytics(selected,query,complete)}


@router.post("/registers/{name}/query")
def query_register(name:str,body:Query):
    actor=access()
    with actor.transaction() as conn:
        return envelope(connected_dataset(conn,actor,name),body)


@router.post("/sheets/{id}/query")
def query_sheet(id:UUID,body:Query):
    actor=access()
    with actor.transaction() as conn:
        return envelope(custom_dataset(conn,actor,id),body)


@router.post("/sheets/{id}/views",status_code=201)
def save_view(id:UUID,body:View):
    actor=access()
    with actor.transaction() as conn:
        row=sheet_row(conn,actor,id,active=True)
        _,visible=sheet_columns(conn,actor,row)
        fields={c.key for c in visible}
        requested=set(body.order+body.hidden)|body.widths.keys()|{body.highlight}
        if requested-{""}-fields or any(not 75<=width<=440 for width in body.widths.values()):
            raise HTTPException(422,"view_field_unavailable")
        filter_rows([(c.key,c.label,c.kind) for c in visible],[],body.query)
        count=conn.execute(f"select count(*) as n from legal_brain.wp_views where {SHEET}=(%s,%s,%s)",
                           keys(actor,id)).fetchone()["n"]
        if count>=40:
            raise Conflict()
        view=uuid4()
        conn.execute("insert into legal_brain.wp_views values (%s,%s,%s,%s,%s,%s)",
                     (*keys(actor,id,view),actor.subject,Jsonb(body.model_dump(mode="json"))))
        actor.audit(conn,"workpaper.view.save",target=id)
        return {"id":view}


@router.post("/intelligence")
def intelligence(body:Question):
    actor=access()
    text=body.text.casefold()
    rules=[
        (("license","رخص"),"licenses",Query(filters=[{"field":"expiry","operator":"after","value":(today()-timedelta(days=1)).isoformat()},
            {"field":"expiry","operator":"before","value":(today()+timedelta(days=61)).isoformat()}],sort=[{"field":"expiry"}])),
        (("fee","أتعاب"),"fees",Query(group="basis",measure="amount")),
        (("lease","إيجار"),"leases",Query(sort=[{"field":"expiry"}])),
        (("counsel","محاما"),"counsel",Query()),
        (("claim","دعاوى","مطالب"),"litigation",Query()),
        (("sign","توقيع"),"signatories",Query()),
        (("manager","مدير"),"management",Query()),
        (("contract","عقود"),"contracts",Query()),
    ]
    match=next(((name,query) for tokens,name,query in rules if any(term in text for term in tokens)),None)
    if not match:
        raise HTTPException(422,"unsupported_read_only_intent")
    name,query=match
    with actor.transaction() as conn:
        dataset=connected_dataset(conn,actor,name)
        if not dataset[1]:
            result=envelope(dataset,Query())
        else:
            result=envelope(dataset,query)
        actor.audit(conn,"workpaper.intelligence."+name)
        return {"character":"corporate_records_officer","dataset":name,"plan":query.model_dump(mode="json"),"result":result}


def import_source(body,worksheet=None):
    try:
        return inspect_workbook(body,worksheet)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc


@router.post("/sheets/{id}/import-preview")
def import_preview(id:UUID,body:Upload):
    actor=access()
    with actor.transaction() as conn:
        sheet_row(conn,actor,id,"write",True)
        _,metadata,rows=import_source(body,body.worksheet or None)
        return {**metadata,"preview":rows[:12]}


@router.post("/sheets/{id}/imports",status_code=201)
def stage(id:UUID,body:Mapping):
    actor=access()
    with actor.transaction() as conn:
        lock(conn,id)
        row=sheet_row(conn,actor,id,"write",True)
        columns,visible=sheet_columns(conn,actor,row)
        if len(columns)!=len(visible):
            raise ResourceDenied()
        raw,metadata,rows=import_source(body,body.worksheet)
        header=metadata["header"]
        if (set(body.mapping)-{col.key for col in columns if col.kind!="formula"}
            or any(str(index) not in header for index in body.mapping.values()) or len(set(body.mapping.values()))!=len(body.mapping)):
            raise HTTPException(422,"invalid_import_mapping")
        metadata["mapping"]=body.mapping
        digest=metadata["digest"]
        prior=conn.execute(f"""select id,payload,report from legal_brain.wp_batches where {SHEET}=(%s,%s,%s)
                          and owner=%s and digest=%s""",(*keys(actor,id),actor.subject,digest)).fetchone()
        if prior:
            if prior["payload"]["worksheet"]!=metadata["worksheet"] or prior["payload"]["mapping"]!=body.mapping:
                raise Conflict()
            return prior
        existing=[row["data"] for row in conn.execute(f"""select v.data from legal_brain.wp_versions v join legal_brain.wp_rows r
                                   on (r.org_id,r.entity_id,r.sheet_id,r.id,r.current_version)=(v.org_id,v.entity_id,v.sheet_id,v.row_id,v.version)
                                   where (v.org_id,v.entity_id,v.sheet_id)=(%s,%s,%s) limit 1001""",keys(actor,id)).fetchall()]
        if len(existing)>MAX_SNAPSHOT:
            raise HTTPException(422,"import_existing_row_limit")
        fingerprints={str(sorted(known.items())) for known in existing}
        review=[]
        for source in rows:
            selected={field:source["values"].get(str(index)) for field,index in body.mapping.items()}
            values,errors,_=normalize(columns,selected,excel=True)
            for field,index in body.mapping.items():
                if index in source["formulas"]:
                    errors[field]="untrusted_formula"
            fingerprint=str(sorted(values.items()))
            review.append({"row":source["row"],"cells":selected,"values":values,"errors":errors,
                           "duplicate":not errors and fingerprint in fingerprints})
            if not errors:
                fingerprints.add(fingerprint)
        metadata["rows"]=review
        batch=uuid4()
        conn.execute("""insert into legal_brain.wp_batches(org_id,entity_id,sheet_id,id,owner,digest,workbook,payload)
              values (%s,%s,%s,%s,%s,%s,%s,%s)""",(*keys(actor,id,batch),actor.subject,digest,raw,Jsonb(metadata)))
        actor.audit(conn,"workpaper.import.stage",target=batch)
        return {"id":batch,"payload":metadata,"report":None}


@router.post("/sheets/{id}/imports/{batch}/confirm")
def confirm_import(id:UUID,batch:UUID,body:Confirm):
    actor=access()
    with actor.transaction() as conn:
        lock(conn,id)
        columns,visible=sheet_columns(conn,actor,sheet_row(conn,actor,id,"write",True))
        if len(columns)!=len(visible):
            raise ResourceDenied()
        staged=require_row(conn.execute(f"""select id,payload,report from legal_brain.wp_batches where {SHEET}=(%s,%s,%s)
           and id=%s""",keys(actor,id,batch)).fetchone())
        if staged["report"] is not None:
            return staged["report"]
        source=staged["payload"]
        by_row={entry["row"]:entry for entry in source["rows"]}
        if len(body.decisions)!=len(by_row) or {item.row for item in body.decisions}!=by_row.keys():
            raise HTTPException(422,"explicit_decision_for_every_row_required")
        results=[]
        for decision in body.decisions:
            item=by_row[decision.row]
            if decision.action in ("skip","review"):
                results.append({"row":decision.row,"action":decision.action})
                continue
            if (set(item["errors"])-decision.corrections.keys()) or (item["duplicate"] and decision.action=="create"):
                raise HTTPException(422,"resolve_import_errors_or_duplicates")
            origin={"batch":str(batch),"file_sha256":source["digest"],"worksheet":source["worksheet"],"row":decision.row,
                    "mapping":source["mapping"],"correction_fields":list(decision.corrections)}
            current=select_current(conn,actor,id,decision.target) if decision.target else None
            submitted={**(current["data"] if current else {}),**item["cells"],**decision.corrections}
            result=persist_row(conn,actor,id,columns,submitted,decision.expected,decision.target,origin,excel=True,prior=current)
            results.append({"row":decision.row,"action":decision.action,"record":str(result["id"]),"version":result["version"]})
        report={"batch":str(batch),"results":results}
        conn.execute(f"update legal_brain.wp_batches set report=%s where {SHEET}=(%s,%s,%s) and id=%s",(Jsonb(report),*keys(actor,id,batch)))
        actor.audit(conn,"workpaper.import.confirm",target=batch)
        return report


def export_dataset(dataset,body):
    title,fields,rows,complete=dataset
    if not complete:
        raise HTTPException(422,"export_snapshot_limit")
    if body.columns and set(body.columns)-{field[0] for field in fields}:
        raise HTTPException(422,"export_column_unavailable")
    rows=filter_rows(fields,rows,body.query)
    fields=[field for field in fields if not body.columns or field[0] in body.columns]
    if not fields or (body.format=="pdf" and len(fields)>12):
        raise HTTPException(422,"select_export_columns")
    day,record_count,filter_count=today().isoformat(),len(rows),len(body.query.filters)
    details=(f"تاريخ التصدير {day} · السجلات المصرح بها {record_count} · المرشحات {filter_count}"
             if body.language=="ar" else f"{day} · {record_count} authorized records · {filter_count} filters")
    visible_keys={field[0] for field in fields}
    summary_query=body.query.model_copy(update={
        "measure":body.query.measure if body.query.measure in visible_keys else "",
        "group":body.query.group if body.query.group in visible_keys else ""})
    if body.format=="xlsx":
        bytes_out=make_xlsx(title,fields,rows,body.language,details,analytics(rows,summary_query,complete))
        media="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        bytes_out=make_pdf(title,fields,rows,body.language,details)
        media="application/pdf"
    return Response(bytes_out,media_type=media,headers={"Content-Disposition":f'attachment; filename="workpaper.{body.format}"'})


@router.post("/sheets/{id}/export")
def export_sheet(id:UUID,body:Export):
    actor=access()
    with actor.transaction() as conn:
        dataset=custom_dataset(conn,actor,id)
        actor.audit(conn,"workpaper.export",target=id)
    return export_dataset(dataset,body)


@router.post("/registers/{name}/export")
def export_register(name:str,body:Export):
    actor=access()
    with actor.transaction() as conn:
        dataset=connected_dataset(conn,actor,name,body.language)
        actor.audit(conn,"workpaper.export."+name)
    return export_dataset(dataset,body)


@router.post("/sheets/{id}/{action}")
def archive(id:UUID,action:Literal["archive","restore"]):
    actor=access()
    with actor.transaction() as conn:
        lock(conn,id)
        sheet_row(conn,actor,id,"owner")
        conn.execute(f"update legal_brain.wp_sheets set archived=%s where {SHEET_ID}=(%s,%s,%s)",(action=="archive",*keys(actor,id)))
        actor.audit(conn,"workpaper."+action,target=id)
        return {"archived":action=="archive"}
