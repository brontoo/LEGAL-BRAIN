"""Record access, version evidence and append-only contract audit."""

import base64
from datetime import date
from hashlib import sha256
from pathlib import Path
from uuid import NAMESPACE_URL, uuid4, uuid5

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from psycopg.types.json import Jsonb

from enterprise.api import require_row
from enterprise.database import Conflict, ResourceDenied
from knowledge.parser import ParseError, inspect_signature, parse, safe_filename
from studio import api as studio
from studio.domain import Block, Draft, comparison

from .domain import POLICIES

RAW_TYPES = {"text/plain", "application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def scoped(access):
    scope = access.scope
    return scope.organization, scope.entity


def lock(conn, identity):
    conn.execute("select pg_advisory_xact_lock(hashtextextended(%s,41))", (str(identity),))


def contract(conn, access, identity, permission="clm.read", expected=None):
    if expected is not None:
        lock(conn, identity)
    row = require_row(conn.execute("""select c.*,f.payload as financial_terms from legal_brain.clm_contracts c
      left join legal_brain.clm_finance_terms f on (f.org_id,f.entity_id,f.contract_id)=(c.org_id,c.entity_id,c.id)
      where c.id=%s and legal_brain.clm_access(c.org_id,c.entity_id,c.id,%s)""", (identity, permission)).fetchone())
    if expected is not None and row["revision"] != expected:
        raise Conflict()
    access.include_contract(row["entity_id"], identity, permission)
    return row


def bump(conn, row, **updates):
    names = {"terms", "state", "risk", "counterparty_id", "working_version", "approved_version", "executed_version"}
    if set(updates) - names:
        raise ValueError("invalid contract column")
    updates.setdefault("revision", row["revision"]+1)
    assignments = ",".join(f"{key}=%s" for key in updates)
    return require_row(conn.execute(f"""update legal_brain.clm_contracts set {assignments}
        where id=%s and revision=%s returning id,state,revision,working_version,approved_version,executed_version""",
        (*updates.values(), row["id"], row["revision"])).fetchone())


def event(conn, access, code, identity, *, request=False, before=None, after=None, info=None):
    org, entity = scoped(access)
    conn.execute("""insert into legal_brain.clm_events
        (org_id,entity_id,request_id,contract_id,actor,code,from_state,to_state,data)
        values (%s,%s,%s,%s,%s,%s,%s,%s,%s)""", (org, entity, identity if request else None,
        None if request else identity, access.subject, code, before,after,Jsonb(jsonable_encoder(info or {}))))
    access.audit(conn,"clm."+code,target=identity)


def member(conn, access, row, target, permission="clm.read"):
    if not conn.execute("select legal_brain.clm_member(%s,%s,%s,%s,%s) as ok",
                         (*scoped(access),row["matter_id"],target,permission)).fetchone()["ok"]:
        raise ResourceDenied()


def canonical_party(conn, target):
    if target is None:
        return None
    row = require_row(conn.execute("""select id,name from legal_brain.clm_counterparties
        where id=%s and merged_into is null""",(target,)).fetchone())
    return row


def linked(conn, access, row, version):
    item = require_row(conn.execute("""select r.*,v.filename,v.mime_type,v.digest,v.sequence
      from legal_brain.clm_versions r join legal_brain.document_versions v
      on (r.org_id,r.entity_id,r.document_id,r.version_id)=(v.org_id,v.entity_id,v.document_id,v.id)
      where r.contract_id=%s and r.id=%s""", (row["id"],version)).fetchone())
    access.include_contract_version(item["entity_id"],row["id"],item["id"])
    return item


def source_blocks(conn, access, row, item):
    if item["mime_type"] == studio.MIME:
        revision = studio.revision(conn, access, item["document_id"], item["version_id"])
        return {str(part.id):part.text for part in Draft.model_validate(revision["payload"]).blocks}, "studio_section"
    original = require_row(conn.execute("select * from legal_brain.read_content(%s,%s,%s,%s)",
        (item["org_id"],item["entity_id"],item["document_id"],item["version_id"])).fetchone())["content"]
    access.include_download(item["entity_id"],item["document_id"],item["version_id"])
    if sha256(original).hexdigest()!=item["digest"]:
        raise ResourceDenied()
    try:
        pages = parse(item["mime_type"], original, timeout=8)
    except ParseError as exc:
        raise HTTPException(422,"contract_source_unreadable") from exc
    if any(page.method.startswith("ocr") for page in pages):
        raise HTTPException(422,"unreviewed_ocr_requires_transcription")
    if sum(len(page.text) for page in pages)>125000:
        raise HTTPException(413,"contract_review_limit")
    return {str(page.number):page.text for page in pages}, "text_original"


def evidence(conn, access, row, ref):
    item = linked(conn,access,row,ref.version)
    blocks,method = source_blocks(conn,access,row,item)
    text = blocks.get(ref.section)
    if text is None or method!=ref.method:
        raise HTTPException(422,"invalid_clause_anchor")
    start = ref.start if ref.start is not None else text.find(ref.quote)
    if start<0 or text[start:start+len(ref.quote)]!=ref.quote or (ref.start is None and text.count(ref.quote)!=1):
        raise HTTPException(422,"quotation_mismatch_or_ambiguous")
    return {**ref.model_dump(mode="json"),"start":start,"end":start+len(ref.quote),
            "document_version":str(item["version_id"]),"document":str(item["document_id"]),"sha256":item["digest"]}


def lock_current(conn, item, require_ready=False):
    studio.lock_document(conn,item["document_id"])
    current = studio.require_row(conn.execute("""select id from legal_brain.document_versions
      where document_id=%s order by sequence desc limit 1""", (item["document_id"],)).fetchone())["id"]
    if current!=item["version_id"] or not conn.execute("""select legal_brain.studio_current(
      %s,%s,%s,%s,%s) as ok""",(item["org_id"],item["entity_id"],item["document_id"],item["version_id"],require_ready)).fetchone()["ok"]:
        raise Conflict()


def approvals(conn, item):
    return conn.execute("""select id,version_id,requester,reviewer,action,status,decided_at,created_at
      from legal_brain.approvals where document_id=%s and version_id=%s and action like 'clm.%%'
      order by created_at,id""",(item["document_id"],item["version_id"])).fetchall()


def approved(conn, row,item):
    existing={record["action"].split(".")[1] for record in approvals(conn,item)
              if record["status"]=="approved" and record["reviewer"]}
    return set(POLICIES[row["terms"].get("approval_policy","standard")])<=existing


def add_version(conn,access,row,doc,version,origin,notes="",received=None,sent=None):
    item = require_row(conn.execute("""select v.id,d.matter_id,d.kind
       from legal_brain.document_versions v join legal_brain.documents d
         on (d.org_id,d.entity_id,d.id)=(v.org_id,v.entity_id,v.document_id)
       where v.document_id=%s and v.id=%s and v.org_id=%s and v.entity_id=%s
         and d.matter_id is not distinct from %s and d.kind<>'knowledge'""",
           (doc,version,*scoped(access),row["matter_id"])).fetchone())
    result=conn.execute("""select id from legal_brain.clm_versions
          where contract_id=%s and document_id=%s and version_id=%s""",(row["id"],doc,item["id"])).fetchone()
    if not result:
        created=uuid4()
        conn.execute("""insert into legal_brain.clm_versions
          (org_id,entity_id,contract_id,id,document_id,version_id,origin,notes,received_on,sent_on,actor)
          values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
          (*scoped(access),row["id"],created,doc,item["id"],origin,notes,received,sent,access.subject))
        result={"id":created}
    access.include_contract_version(row["entity_id"],row["id"],result["id"])
    return result["id"]


def upload(conn,access,row,attachment):
    try:
        content=base64.b64decode(attachment.base64,validate=True)
        inspect_signature(attachment.mime,content)
        if len(content)>400000 or attachment.mime not in RAW_TYPES:
            raise ValueError()
    except (ValueError,ParseError) as exc:
        raise HTTPException(422,"invalid_contract_attachment") from exc
    filename=safe_filename(Path(attachment.filename).name)
    o,e=scoped(access)
    doc=conn.execute("select legal_brain.create_document(%s,%s,%s,%s,'operational',true) as id",
                     (o,e,row["matter_id"],filename)).fetchone()["id"]
    result=conn.execute("""insert into legal_brain.document_versions
      (org_id,entity_id,document_id,sequence,filename,mime_type,content,digest,created_by)
      values(%s,%s,%s,1,%s,%s,%s,%s,%s) returning id""",
      (o,e,doc,filename,attachment.mime,content,sha256(content).hexdigest(),access.subject)).fetchone()
    return doc,result["id"]


def entry(conn,access,row,kind,payload,source=None,state="candidate",dedupe=None,source_contract=None):
    return conn.execute("""insert into legal_brain.clm_entries
      (org_id,entity_id,contract_id,source_contract_id,source_version,kind,status,payload,actor,changed_by,dedupe)
      values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
      on conflict(org_id,entity_id,contract_id,dedupe) do nothing returning id""",
      (*scoped(access),row["id"],(source_contract or row["id"]) if source else None,source,kind,state,Jsonb(jsonable_encoder(payload)),access.subject,
       access.subject,dedupe)).fetchone()


def compare_versions(conn,access,row,left,right):
    a,b=(linked(conn,access,row,key) for key in (left,right))
    if a["mime_type"]==b["mime_type"]==studio.MIME:
        before,after=(Draft.model_validate(studio.revision(conn,access,item["document_id"],item["version_id"])["payload"]).blocks
                      for item in (a,b))
    else:
        def chunks(item):
            parts,_=source_blocks(conn,access,row,item)
            text="\n\n".join(parts.values())
            return [Block(id=uuid5(NAMESPACE_URL,"clm-part-"+str(i)),label="Section "+str(i+1),text=text[start:start+3600])
                    for i,start in enumerate(range(0,len(text),3600))]
        before,after=chunks(a),chunks(b)
    return {**comparison(before,after),"before_sha256":a["digest"],"after_sha256":b["digest"],
            "mode":"APPLICATION_TEXT_COMPARISON","exact_bytes":a["digest"]==b["digest"]}
