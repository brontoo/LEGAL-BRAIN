"""Foundation endpoints. Principal and resource scope come from the ASGI guard."""

import base64
import binascii
import hashlib
import hmac
import os
import re
from datetime import UTC, datetime, timedelta
from typing import Literal
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from starlette.responses import Response

from .database import Conflict, ResourceDenied, StoreUnavailable, current_access
from .identity import InvalidIdentity, LoginBudget, Principal, new_token, token_digest
from .ingress import error, identity_for, store_for

router = APIRouter(prefix="/enterprise")
login_budget = LoginBudget()


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(Payload):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=1024)


class MemberChange(Payload):
    user_id: UUID
    role: Literal["advisor", "reader", "auditor"]
    active: bool


class MatterCreate(Payload):
    title: str = Field(min_length=1, max_length=160)
    department_id: UUID | None = None


class DocumentCreate(Payload):
    title: str = Field(min_length=1, max_length=160)
    kind: Literal["operational", "draft", "evidence"]
    confidential: bool = True


class Upload(Payload):
    filename: str = Field(min_length=1, max_length=120)
    mime_type: Literal["text/plain"]
    base64_content: str = Field(min_length=4, max_length=1_398_104)


class Decision(Payload):
    decision: Literal["approved", "rejected", "changes_requested"]
    reason: Literal["verified", "insufficient_evidence", "scope_change", "other"]


class JobRequest(Payload):
    idempotency_key: UUID


def access_with_entity():
    access = current_access.get()
    if not access.scope.entity:
        raise HTTPException(403, "entity_required")
    return access


def require_row(row):
    if row is None:
        raise ResourceDenied()
    return row


def lock_document(conn, document_id):
    conn.execute("select pg_advisory_xact_lock(hashtextextended(%s,17))", (str(document_id),))


def current_version(conn, document_id):
    return require_row(conn.execute("""select id from legal_brain.document_versions
         where document_id=%s order by sequence desc limit 1""", (document_id,)).fetchone())["id"]


@router.post("/login")
def login(body: Credentials, request: Request):
    key = os.environ.get("LEGAL_BRAIN_INGRESS_KEY", "")
    provided = request.headers.get("x-legal-brain-service", "")
    if len(key) < 32 or not hmac.compare_digest(provided.encode(), key.encode()):
        raise HTTPException(401, "ingress_required")
    if not login_budget.allow():
        raise HTTPException(429, "login_capacity")
    store, identity = store_for(request.app), identity_for(request.app)
    if store is None or identity is None:
        raise StoreUnavailable()
    try:
        principal = identity.login(body.email, body.password)
    except InvalidIdentity as exc:
        raise HTTPException(401, "invalid_credentials") from exc
    except Exception as exc:
        raise StoreUnavailable() from exc
    token = new_token()
    if not store.mint(principal, token_digest(token), request.state.enterprise_request_id):
        raise HTTPException(401, "invalid_credentials")
    return {"session": token, "max_age": 1800}


@router.post("/open-session")
def open_session(request: Request):
    """Mint a session for the configured open-access identity.

    The identity is provisioned once by an operator (see scripts/open_access.sql)
    and never shown to visitors: the frontend gateway asks for a session on the
    visitor's behalf, so the workspace opens with no sign-in screen. Disabled
    unless both LEGAL_BRAIN_OPEN_ISSUER and LEGAL_BRAIN_OPEN_SUBJECT are set.
    """
    key = os.environ.get("LEGAL_BRAIN_INGRESS_KEY", "")
    provided = request.headers.get("x-legal-brain-service", "")
    if len(key) < 32 or not hmac.compare_digest(provided.encode(), key.encode()):
        raise HTTPException(401, "ingress_required")
    issuer = os.environ.get("LEGAL_BRAIN_OPEN_ISSUER", "").strip()
    subject = os.environ.get("LEGAL_BRAIN_OPEN_SUBJECT", "").strip()
    if not issuer or not subject:
        raise HTTPException(404, "open_access_disabled")
    store = store_for(request.app)
    if store is None:
        raise StoreUnavailable()
    token = new_token()
    principal = Principal(issuer, subject, datetime.now(UTC) + timedelta(minutes=30))
    if not store.mint(principal, token_digest(token), request.state.enterprise_request_id):
        raise HTTPException(403, "open_identity_unavailable")
    return {"session": token, "max_age": 1800}


@router.post("/logout")
def logout():
    access = current_access.get()
    with access.transaction() as conn:
        access.audit(conn, "identity.logout")
        conn.execute("select legal_brain.revoke_session()")
    return {"signed_out": True}


@router.get("/session")
def session():
    access = current_access.get()
    with access.transaction() as conn:
        return conn.execute("select legal_brain.spaces() as profile").fetchone()["profile"]


@router.get("/members")
def members():
    access = current_access.get()
    with access.transaction() as conn:
        return conn.execute("select * from legal_brain.member_list(%s)", (access.scope.organization,)).fetchall()


@router.post("/members")
def change_member(body: MemberChange):
    access = current_access.get()
    with access.transaction() as conn:
        changed = conn.execute("select legal_brain.change_membership(%s,%s,%s,%s) as changed",
            (access.scope.organization, body.user_id, body.role, body.active)).fetchone()["changed"]
        if not changed:
            raise ResourceDenied()
        access.audit(conn, "membership.change", target=body.user_id)
    return {"changed": True}


@router.get("/matters")
def matters():
    access = current_access.get()
    with access.transaction() as conn:
        return conn.execute("""select id,entity_id,title,state,created_at from legal_brain.matters
            order by created_at desc,id limit 200""").fetchall()


@router.post("/matters", status_code=201)
def create_matter(body: MatterCreate):
    access = access_with_entity()
    with access.transaction() as conn:
        record = conn.execute("select legal_brain.create_matter(%s,%s,%s,%s) as id",
             (access.scope.organization, access.scope.entity, body.title.strip(), body.department_id)).fetchone()
        access.audit(conn, "matter.create", target=record["id"])
        return record


@router.get("/documents")
def documents():
    access = current_access.get()
    with access.transaction() as conn:
        return conn.execute("""select id,entity_id,matter_id,title,kind,confidential,created_at
            from legal_brain.documents order by created_at desc,id limit 200""").fetchall()


@router.post("/documents", status_code=201)
def create_document(body: DocumentCreate):
    access = access_with_entity()
    with access.transaction() as conn:
        record = conn.execute("select legal_brain.create_document(%s,%s,%s,%s,%s,%s) as id",
             (access.scope.organization, access.scope.entity, access.scope.matter,
              body.title.strip(), body.kind, body.confidential)).fetchone()
        access.audit(conn, "document.create", target=record["id"])
        return record


@router.get("/documents/{document_id}/versions")
def versions(document_id: UUID):
    access = access_with_entity()
    with access.transaction() as conn:
        require_row(conn.execute("select id from legal_brain.documents where id=%s", (document_id,)).fetchone())
        rows = conn.execute("""select id,sequence,filename,mime_type,digest,byte_size,created_at from legal_brain.document_versions
             where document_id=%s order by sequence desc limit 200""", (document_id,)).fetchall()
        access.audit(conn, "document.versions", target=document_id)
        return rows


@router.post("/documents/{document_id}/versions", status_code=201)
def append_version(document_id: UUID, body: Upload):
    access = access_with_entity()
    filename = body.filename.strip()
    try:
        content = base64.b64decode(body.base64_content, validate=True)
        text = content.decode("utf-8")
        if not re.fullmatch(r"[\w .()-]+", filename) or filename in (".", "..") or filename.startswith("."):
            raise ValueError()
        if not 0 < len(content) <= 1_048_576 or "\0" in text or any(ord(c)<32 and c not in "\t\r\n" for c in text):
            raise ValueError()
    except (UnicodeError, ValueError, binascii.Error) as exc:
        raise HTTPException(400, "invalid_text_attachment") from exc
    with access.transaction() as conn:
        scope = access.scope
        lock_document(conn, document_id)
        require_row(conn.execute("select id from legal_brain.documents where id=%s", (document_id,)).fetchone())
        record = conn.execute("""insert into legal_brain.document_versions(
            org_id,entity_id,document_id,sequence,filename,mime_type,content,digest,created_by)
            values(%s,%s,%s,(select coalesce(max(sequence),0)+1 from legal_brain.document_versions where document_id=%s),
                %s,%s,%s,%s,%s) returning id,sequence,digest,byte_size""",
            (scope.organization, scope.entity, document_id, document_id, filename, body.mime_type,
             content, hashlib.sha256(content).hexdigest(), access.subject)).fetchone()
        access.audit(conn, "document.version.create", target=record["id"])
        return record


@router.get("/documents/{document_id}/versions/{version_id}/content")
def download(document_id: UUID, version_id: UUID):
    access = access_with_entity()
    with access.transaction() as conn:
        scope = access.scope
        item = require_row(conn.execute("select * from legal_brain.read_content(%s,%s,%s,%s)",
            (scope.organization, scope.entity, document_id, version_id)).fetchone())
        if item["mime_type"] == "application/vnd.legal-brain.studio+json":
            raise ResourceDenied()
        if hashlib.sha256(item["content"]).hexdigest() != item["digest"]:
            raise StoreUnavailable()
        access.include_download(scope.entity, document_id, version_id)
        access.audit(conn, "document.download", target=version_id)
        return Response(item["content"], media_type=item["mime_type"], headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(item['filename'], safe='')}",
            "X-Content-Type-Options": "nosniff",
        })


@router.post("/documents/{document_id}/versions/{version_id}/approvals")
def request_approval(document_id: UUID, version_id: UUID):
    access = access_with_entity()
    with access.transaction() as conn:
        lock_document(conn, document_id)
        if current_version(conn, document_id) != version_id:
            raise Conflict()
        scope = access.scope
        if not conn.execute("select legal_brain.studio_current(%s,%s,%s,%s,true) as allowed",
                            (scope.organization, scope.entity, document_id, version_id)).fetchone()["allowed"]:
            raise Conflict()
        conn.execute("""insert into legal_brain.approvals(org_id,entity_id,document_id,version_id,requester,action)
            values(%s,%s,%s,%s,%s,'internal_review') on conflict do nothing""",
            (scope.organization, scope.entity, document_id, version_id, access.subject))
        record = require_row(conn.execute("""select id,status from legal_brain.approvals
            where org_id=%s and entity_id=%s and document_id=%s and version_id=%s and requester=%s""",
            (scope.organization, scope.entity, document_id, version_id, access.subject)).fetchone())
        access.audit(conn, "approval.request", target=record["id"])
        return record


@router.get("/approvals")
def approvals():
    access = current_access.get()
    with access.transaction() as conn:
        return conn.execute("""select a.id,a.document_id,a.version_id,a.status,a.requester,a.reviewer,a.decided_at,
            a.version_id=(select v.id from legal_brain.document_versions v
              where (v.org_id,v.entity_id,v.document_id)=(a.org_id,a.entity_id,a.document_id)
              order by v.sequence desc limit 1) as current_version
            from legal_brain.approvals a order by a.created_at desc,a.id limit 200""").fetchall()


@router.post("/approvals/{approval_id}")
def approve(approval_id: UUID, body: Decision):
    access = current_access.get()
    with access.transaction() as conn:
        record = require_row(conn.execute("select * from legal_brain.approvals where id=%s", (approval_id,)).fetchone())
        lock_document(conn, record["document_id"])
        if current_version(conn, record["document_id"]) != record["version_id"] or record["status"] != "pending":
            raise Conflict()
        decision = require_row(conn.execute("""update legal_brain.approvals set
           status=%s,reason_code=%s,reviewer=%s,decided_at=now() where id=%s and status='pending' returning id,status""",
           (body.decision, body.reason, access.subject, approval_id)).fetchone())
        access.audit(conn, "approval.decide", target=approval_id)
        return decision


@router.get("/audit")
def audit():
    access = current_access.get()
    with access.transaction() as conn:
        return conn.execute("""select id,request_id,operation,outcome,happened_at from legal_brain.audit_events
           order by happened_at desc,id desc limit 200""").fetchall()


@router.post("/documents/{document_id}/versions/{version_id}/jobs")
def enqueue(document_id: UUID, version_id: UUID, body: JobRequest):
    access = access_with_entity()
    scope = access.scope
    with access.transaction() as conn:
        document = require_row(conn.execute("select matter_id from legal_brain.documents where id=%s",
                                            (document_id,)).fetchone())
        version = require_row(conn.execute("""select id,mime_type from legal_brain.document_versions
            where document_id=%s and id=%s""", (document_id, version_id)).fetchone())
        if version["mime_type"] == "application/vnd.legal-brain.studio+json":
            raise ResourceDenied()

        conn.execute("""insert into legal_brain.jobs(org_id,entity_id,matter_id,document_id,version_id,user_id,
             session_digest,idempotency_key) values(%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing""",
             (scope.organization, scope.entity, document["matter_id"], document_id, version_id,
              access.subject, access.digest, body.idempotency_key))
        record = require_row(conn.execute("""select id,state,document_id,version_id from legal_brain.jobs
            where org_id=%s and user_id=%s and idempotency_key=%s""",
            (scope.organization, access.subject, body.idempotency_key)).fetchone())
        if (record["document_id"], record["version_id"]) != (document_id, version_id):
            raise Conflict()
        access.audit(conn, "job.integrity", "queued", record["id"])
        return record


@router.get("/jobs/{job_id}")
def job_status(job_id: UUID):
    access = current_access.get()
    with access.transaction() as conn:
        return require_row(conn.execute("select id,state,attempts,created_at from legal_brain.jobs where id=%s",
                                        (job_id,)).fetchone())


@router.post("/jobs/{job_id}/cancel")
def cancel(job_id: UUID):
    access = current_access.get()
    with access.transaction() as conn:
        record = require_row(conn.execute("update legal_brain.jobs set state='cancelled' where id=%s returning id,state",
                                        (job_id,)).fetchone())
        access.audit(conn, "job.integrity", "cancelled", job_id)
        return record


class MemoryWrite(Payload):
    agent: str = Field(min_length=1, max_length=64)
    kind: Literal["note", "fact", "preference", "open_item", "decision"] = "note"
    body: str = Field(min_length=1, max_length=4000)
    sources: list[int] = Field(default_factory=list)


@router.get("/office/status")
def office_status():
    from . import office

    return office.status(current_access.get())


@router.get("/memory")
def memory_entries(limit: int = 50, q: str = ""):
    from . import memory as agent_memory

    return agent_memory.list_entries(current_access.get(), query=q, limit=limit)


@router.post("/memory", status_code=201)
def remember(body: MemoryWrite):
    from . import memory as agent_memory

    return agent_memory.write(current_access.get(), body.agent, body.kind, body.body, body.sources)


@router.delete("/memory/{entry_id}")
def forget(entry_id: UUID):
    from . import memory as agent_memory

    return agent_memory.delete(current_access.get(), entry_id)


@router.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: UUID):
    access = current_access.get()
    with access.transaction() as conn:
        require_row(conn.execute("delete from legal_brain.conversations where id=%s returning id", (conversation_id,)).fetchone())
        access.audit(conn, "conversation.delete", target=conversation_id)
    return {"deleted": True}


def install(app):
    from fastapi.exceptions import RequestValidationError

    from .ingress import EnterpriseGuard

    from knowledge.api import router as knowledge_router
    from knowledge.administration import router as knowledge_admin_router
    from knowledge.owned_archive import router as owned_archive_router
    from operations.api import router as operations_router
    from studio.api import router as studio_router
    from workpapers.api import router as workpapers_router
    from corporate.api import router as corporate_router
    from mailcenter.api import router as mail_router
    from litigation.api import router as litigation_router
    from clm.api import router as clm_router
    import clm.workflows  # Registers workflow endpoints on the CLM router.

    app.include_router(router)
    app.include_router(knowledge_router)
    app.include_router(knowledge_admin_router)
    app.include_router(owned_archive_router)
    app.include_router(operations_router)
    app.include_router(studio_router)
    app.include_router(clm_router)
    app.include_router(litigation_router)
    app.include_router(mail_router)
    app.include_router(workpapers_router)
    app.include_router(corporate_router)
    app.add_middleware(EnterpriseGuard)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, _exc):
        return error(422, "invalid_request", request.state.enterprise_request_id)

    for exception_type, status, code in (
        (ResourceDenied, 404, "record_unavailable"),
        (Conflict, 409, "record_conflict"),
        (StoreUnavailable, 503, "service_unavailable"),
    ):
        def handler(status=status, code=code):
            async def handle(request, _exc):
                return error(status, code, request.state.enterprise_request_id)

            return handle

        app.add_exception_handler(exception_type, handler())
