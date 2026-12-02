"""Read-only projections of authorized operational stores."""
from datetime import date

# SQL identifiers and columns are constants. All search and filtering is applied to scoped rows.
LITIGATION = "legal_brain.lit_matters"
PROCEEDINGS = "legal_brain.lit_proceedings"
CONTRACTS = "legal_brain.clm_contracts"
CORPORATE = "legal_brain.corp_records"

DATASETS = {
    "litigation": ("Litigation Register","سجل التقاضي",LITIGATION,"matter_id as id,title,reference,category,state","", "matter"),
    "proceedings": ("Court Proceedings Register","سجل الإجراءات القضائية",PROCEEDINGS,"id,matter_id,reference,forum,level,state","", "proceeding"),
    "enforcement": ("Enforcement and Recovery Register","سجل التنفيذ والتحصيل","legal_brain.lit_entries",
                    "id,matter_id,payload->>'title' as title,kind,status,payload",
                    "kind in ('enforcement_action','recovery')","lit_entry"),
    "contracts": ("Contract Register","سجل العقود",CONTRACTS,"id,title,reference,category,state","", "contract"),
    "leases": ("Lease Register","سجل الإيجارات",CONTRACTS,"id,title,reference,category,state,terms->>'expiry' as expiry",
               "category in ('office_lease','retail_lease','residential_lease','commercial_lease')","contract"),
    "fees": ("Legal Fees Register","سجل الأتعاب","legal_brain.lit_entries","id,matter_id,proceeding_id,payload->>'title' as title,status,payload",
             "kind='fee'","lit_entry"),
    "counsel": ("External Counsel Register","سجل المحامين الخارجيين","legal_brain.lit_entries",
                "id,matter_id,payload->>'title' as title,status,payload","kind='counsel'","lit_entry"),
    "entities": ("Corporate Entity Register","سجل الكيانات",CORPORATE,"id,version,title,effective,status,payload","kind='profile'","corporate"),
    "licenses": ("Trade License Register","سجل الرخص",CORPORATE,"id,version,title,effective,expiry,status,payload","kind='license'","corporate"),
    "shareholders": ("Shareholder Register","سجل الشركاء",CORPORATE,"id,version,title,effective,status,payload","kind='shareholder'","corporate"),
    "management": ("Management Register","سجل الإدارة",CORPORATE,"id,version,title,effective,expiry,status,payload","kind='appointment'","corporate"),
    "signatories": ("Authorized Signatory Register","سجل المفوضين",CORPORATE,"id,version,title,effective,expiry,status,payload","kind='signatory'","corporate"),
    "poas": ("Powers of Attorney Register","سجل الوكالات",CORPORATE,"id,version,title,effective,expiry,status,payload","kind='poa'","corporate"),
    "notices": ("Legal Notices Register","سجل الإنذارات","legal_brain.studio_documents s join legal_brain.documents d using(org_id,entity_id)",
                "d.id,d.title,s.document_type","d.id=s.document_id and s.document_type in ('notice','demand')","document"),
    "settlements": ("Settlement Register","سجل التسويات","legal_brain.lit_entries",
                   "id,matter_id,payload->>'title' as title,status,payload","kind='settlement'","lit_entry"),
    "debt_recovery": ("Debt Recovery Register","سجل استرداد الديون",LITIGATION,"matter_id as id,title,reference,state","category='debt_recovery'","matter"),
    "commission": ("Brokerage Commission Register","سجل عمولات الوساطة",CONTRACTS,"id,title,reference,state",
                   "category in ('brokerage','referral')","contract"),
    "obligations": ("Contractual Obligations Register","سجل الالتزامات","legal_brain.clm_entries",
                    "id,contract_id,source_contract_id,source_version,kind,status,payload","kind in ('obligation','occurrence')","clm_entry"),
    "correspondence": ("Correspondence Register","سجل المراسلات","legal_brain.mail_versions",
                      "message_id as id,mailbox_id,revision,subject as title,thread,received_at","", "mail"),
    "risk": ("Legal Risk Register","سجل المخاطر",CONTRACTS,"id,title,reference,risk,state","", "contract"),
}

PARTIAL = {"fees","commission","debt_recovery","risk","notices","enforcement"}
# Flatten only expressly approved fields from existing restricted records.
PAYLOAD_FIELDS={
    "fees": ("amount","currency","basis","direction","component"),
    "enforcement": ("amount","currency","basis","direction"),
    "counsel": ("firm","assignment","conflicts"),
    "settlements": ("amount","currency","basis","direction"),
    "entities": ("name_ar","name_en","legal_form","registration_number"),
    "licenses": ("number","authority","license_kind"),
    "shareholders": ("person","percentage","share_class"),
    "management": ("person","position"),
    "signatories": ("person","authority_type","currency","limit","signature_mode"),
    "poas": ("person","power_type","scope"),
    "obligations": ("description","status","due"),
}
HIDDEN={"id","matter_id","proceeding_id","contract_id","mailbox_id","revision","version","source_contract_id","source_version"}

def register_meta():
    return [{"id":name,"en":row[0],"ar":row[1],"partial":name in PARTIAL} for name,row in DATASETS.items()]

def data(conn,actor,name,asof:date):
    _,_,table,selected,condition,kind=DATASETS[name]
    where=[condition] if condition else []
    args=()
    if kind=="corporate":
        where.append("status='effective' and version=legal_brain.corp_version_at(org_id,entity_id,id,%s)")
        args=(asof,)
    query=f"select {selected} from {table}" + (" where "+" and ".join(where) if where else "")
    rows=conn.execute(query+" order by 1 limit 1001",args).fetchall()
    result=[]
    for row in rows[:1000]:
        identity=row["id"]
        entity=actor.scope.entity
        if kind=="contract":
            actor.include_contract(entity,identity,"clm.read")
            href="/contracts?contract="+str(identity)
        elif kind in {"matter","proceeding","lit_entry"}:
            matter=identity if kind=="matter" else row["matter_id"]
            actor.include_litigation(matter,{"matter":"matter","proceeding":"proceeding","lit_entry":"entry"}[kind],identity)
            href="/litigation?matter="+str(matter)+("&section=proceedings" if kind=="proceeding" else "")
        elif kind=="clm_entry":
            actor.include_contract(entity,row["contract_id"],"clm.read")
            if row["source_version"]:
                actor.include_contract_version(entity,row["source_contract_id"],row["source_version"])
            href="/contracts?contract="+str(row["contract_id"])
        elif kind=="corporate":
            actor.include_governance("record",identity,row["version"])
            href="/corporate"
        elif kind=="mail":
            actor.include_mail(row["mailbox_id"],identity,row["revision"])
            href="/mail?mailbox="+str(row["mailbox_id"])
        else:
            actor.include_governance("document",identity)
            href="/workspace?contractDraft="+str(identity)
        payload=row.pop("payload",None) or {}
        values={key:value for key,value in row.items() if key not in HIDDEN}
        values.update({key:payload.get(key) for key in PAYLOAD_FIELDS.get(name,())})
        if values.get("amount") is not None and values.get("currency"):
            values["amount"]={"amount":values["amount"],"currency":values["currency"]}
        result.append({"id":identity,"data":values,"href":href})
    names={column.rsplit(" as ",1)[-1].rsplit(".",1)[-1] for column in selected.split(",")}
    names=(names-HIDDEN-{"payload"})|set(PAYLOAD_FIELDS.get(name,()))
    return result,sorted(names),len(rows)<=1000
