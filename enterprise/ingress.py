"""ASGI enforcement for existing and new API routes, including streamed responses."""

import asyncio
import re
import threading
from functools import lru_cache
from uuid import uuid4

from .database import Conflict, ResourceDenied, Scope, StoreUnavailable, configured_store, current_access
from .identity import InvalidIdentity, configured_identity, token_digest


LEGAL_ROUTES = {
    ("GET", "/skills"): "skills.read",
    ("POST", "/skills/resolve"): "skills.read",
    ("POST", "/generate"): "draft.generate",
    ("POST", "/analyze/clauses"): "clause.analyze",
    ("POST", "/chat"): "conversation.write",
    ("POST", "/edit"): "draft.generate",
    ("POST", "/revisions"): "revision.write",
    ("GET", "/revisions/stats"): "revision.stats",
    ("GET", "/archive/overview"): "archive.search",
    ("GET", "/archive/documents"): "archive.search",
    ("GET", "/archive/chunks"): "archive.search",
}

IDENTITY_ROUTES = {
    ("POST", "/enterprise/login"),
    ("POST", "/enterprise/open-session"),
    ("POST", "/enterprise/logout"),
    ("GET", "/enterprise/session"),
}
#: Routes that must not require a bearer token; each enforces its own ingress key.
ANONYMOUS_ROUTES = {
    ("POST", "/enterprise/login"),
    ("POST", "/enterprise/open-session"),
}
ID = r"[0-9a-fA-F-]{36}"
MAIL_BOX = f"/enterprise/mail/mailboxes/{ID}"
MAIL_MESSAGE = MAIL_BOX + f"/messages/{ID}/[0-9]{{1,8}}"
WP = "/enterprise/workpapers"
WP_SHEET = WP + f"/sheets/{ID}"
CORP = "/enterprise/corporate"
CORP_TX = CORP + f"/transactions/{ID}"
PLATFORM_ROUTES = (
    *(("GET",WP+route,"workpaper.read") for route in ("/catalog","/sheets")),
    ("POST",WP+"/sheets","workpaper.write"),
    ("POST",WP+"/intelligence","workpaper.read"),
    ("POST",WP+f"/registers/[a-z_]+/query","workpaper.read"),
    ("POST",WP+f"/registers/[a-z_]+/export","workpaper.export"),
    ("GET",WP_SHEET,"workpaper.read"),
    ("POST",WP_SHEET+"/query","workpaper.read"),
    ("POST",WP_SHEET+"/views","workpaper.read"),
    ("POST",WP_SHEET+"/export","workpaper.export"),
    ("GET",WP_SHEET+f"/rows/{ID}/history","workpaper.read"),
    *(("POST",WP_SHEET+route,"workpaper.write") for route in
       ("/duplicate","/share","/archive","/restore","/rows",f"/rows/{ID}",f"/rows/{ID}/restore",
        "/import-preview","/imports",f"/imports/{ID}/confirm")),
    *(("GET",CORP+route,"governance.read") for route in ("/catalog","/snapshot","/intelligence/review",f"/history/{ID}")),
    ("GET",CORP_TX,"governance.read"),
    ("POST",CORP_TX+"/export","workpaper.export"),
    ("POST",CORP+f"/reminders/{ID}/[0-9]{{1,8}}","governance.review"),
    ("POST",CORP_TX+"/transition","governance.write"),
    ("POST",CORP_TX+"/mail","governance.write"),
    ("POST",CORP_TX+f"/mail/{ID}/review","governance.review"),
    *(("POST",CORP+route,"governance.write") for route in ("/transactions","/records","/assemble")),
    ("POST",CORP+"/authority","governance.read"),
    ("POST",CORP+"/intelligence/extract","governance.read"),
    ("POST",CORP+"/export","workpaper.export"),

    ("GET", "/enterprise/mail/mailboxes", "mail.read"),
    ("POST", "/enterprise/mail/mailboxes", "mail.manage"),
    ("GET", "/enterprise/mail/register", "mail.read"),
    ("GET", "/enterprise/mail/briefing", "mail.read"),
    ("POST", "/enterprise/mail/template", "mail.manage"),
    ("GET", MAIL_BOX + "/grants", "mail.manage"),
    *(("POST", MAIL_BOX + "/" + action, "mail.manage") for action in ("grants","sync","revoke")),
    ("GET", MAIL_MESSAGE, "mail.read"),
    ("GET", MAIL_MESSAGE + f"/attachments/{ID}", "mail.read"),
    ("POST", MAIL_MESSAGE + f"/attachments/{ID}/review", "mail.review"),
    ("POST", MAIL_MESSAGE + f"/records/{ID}/review", "mail.review"),
    ("POST", MAIL_MESSAGE + f"/records/{ID}/complete", "mail.manage"),
    ("POST", MAIL_MESSAGE + f"/drafts/{ID}/decide", "mail.review"),
    ("POST", MAIL_MESSAGE + f"/drafts/{ID}/(?:request|queue|cancel)", "mail.manage"),
    *(("POST", MAIL_MESSAGE + "/" + action, "mail.manage") for action in ("analyze","link","followup","drafts")),

    ("GET", "/enterprise/litigation/catalog", "litigation.read"),
    ("GET", "/enterprise/litigation/dashboard", "litigation.read"),
    ("GET", "/enterprise/litigation/matters", "litigation.read"),
    ("POST", "/enterprise/litigation/matters", "litigation.manage"),
    ("GET", "/enterprise/litigation/export", "litigation.export"),
    ("GET", f"/enterprise/litigation/matters/{ID}", "litigation.read"),
    ("GET", f"/enterprise/litigation/matters/{ID}/evidence/{ID}", "litigation.read"),
    ("POST", f"/enterprise/litigation/matters/{ID}/entries/{ID}/review", "litigation.review"),
    ("POST", f"/enterprise/litigation/matters/{ID}/proceedings/{ID}/state", "litigation.manage"),
    *(("POST", f"/enterprise/litigation/matters/{ID}/{action}", "litigation.manage")
      for action in ("proceedings", "state", "entries", "analysis", "draft", "contract", "attachments")),

    ("GET", "/enterprise/clm/catalog", "clm.read"),
    ("GET", "/enterprise/clm/identity", "clm.read"),
    ("GET", "/enterprise/clm/requests", "clm.request"),
    ("POST", "/enterprise/clm/requests", "clm.request"),
    ("POST", f"/enterprise/clm/requests/{ID}/action", "clm.request"),
    ("GET", "/enterprise/clm/counterparties", "clm.manage"),
    ("POST", "/enterprise/clm/counterparties", "clm.manage"),
    ("POST", f"/enterprise/clm/counterparties/{ID}/reconcile", "clm.manage"),
    ("GET", "/enterprise/clm/dashboard", "clm.read"),
    ("GET", "/enterprise/clm/export", "document.download"),
    ("GET", "/enterprise/clm/contracts", "clm.read"),
    ("POST", "/enterprise/clm/contracts/quick", "clm.manage"),
    ("GET", f"/enterprise/clm/contracts/{ID}", "clm.read"),
    ("GET", f"/enterprise/clm/contracts/{ID}/compare", "clm.read"),
    ("POST", f"/enterprise/clm/contracts/{ID}/terms", "clm.manage"),
    ("POST", f"/enterprise/clm/contracts/{ID}/state", "clm.manage"),
    ("POST", f"/enterprise/clm/contracts/{ID}/draft", "clm.manage"),
    ("POST", f"/enterprise/clm/contracts/{ID}/versions", "clm.manage"),
    ("POST", f"/enterprise/clm/contracts/{ID}/participants", "clm.manage"),
    ("POST", f"/enterprise/clm/contracts/{ID}/approval", "clm.read"),
    ("POST", f"/enterprise/clm/contracts/{ID}/execution", "clm.execute"),
    ("POST", f"/enterprise/clm/contracts/{ID}/execution/confirm", "clm.execute"),
    ("POST", f"/enterprise/clm/contracts/{ID}/analysis", "clm.manage"),
    ("POST", f"/enterprise/clm/contracts/{ID}/entries", "clm.manage"),
    ("POST", f"/enterprise/clm/contracts/{ID}/entry-decision", "clm.manage"),
    ("GET", "/enterprise/studio/catalog", "document.read"),
    ("GET", f"/enterprise/studio/candidates/{ID}", "draft.generate"),
    ("GET", "/enterprise/studio/documents", "document.read"),
    ("POST", "/enterprise/studio/documents", "document.write"),
    ("GET", f"/enterprise/studio/documents/{ID}", "document.read"),
    ("GET", f"/enterprise/studio/documents/{ID}/compare", "document.read"),
    ("POST", f"/enterprise/studio/documents/{ID}/versions", "document.write"),
    ("POST", f"/enterprise/studio/documents/{ID}/share", "approval.request"),
    ("POST", f"/enterprise/studio/documents/{ID}/export", "document.download"),
    ("GET", f"/enterprise/studio/ocr/{ID}/[0-9]{{1,3}}", "document.read"),
    ("GET", f"/enterprise/studio/ocr/{ID}/[0-9]{{1,3}}/image", "document.download"),
    ("POST", f"/enterprise/studio/ocr/{ID}/[0-9]{{1,3}}", "studio.ocr.review"),
    ("POST", "/enterprise/studio/office", "document.read"),
    ("GET", "/enterprise/studio/style", "studio.style.write"),
    ("POST", "/enterprise/studio/style", "studio.style.write"),
    ("POST", "/enterprise/studio/style/promote", "studio.style.write"),
    ("GET", "/enterprise/operations/people", "operations.read"),
    ("GET", "/enterprise/operations/agenda", "operations.read"),
    ("GET", "/enterprise/operations/briefing", "operations.read"),
    ("GET", f"/enterprise/operations/items/{ID}", "operations.read"),
    ("POST", "/enterprise/operations/tasks", "operations.manage"),
    ("POST", "/enterprise/operations/requests", "operations.intake"),
    ("POST", "/enterprise/operations/deadlines", "operations.manage"),
    ("GET", "/enterprise/operations/policies", "operations.read"),
    ("POST", "/enterprise/operations/policies/sla", "operations.manage"),
    ("POST", "/enterprise/operations/policies/rules", "operations.manage"),
    ("POST", f"/enterprise/operations/policies/rules/{ID}/[0-9]{{1,9}}/approve", "operations.review"),
    ("POST", f"/enterprise/operations/items/{ID}/action", "operations.read"),
    ("POST", f"/enterprise/operations/items/{ID}/dependencies", "operations.manage"),
    ("POST", f"/enterprise/operations/items/{ID}/reminders", "operations.manage"),
    ("GET", "/enterprise/operations/notifications", "operations.read"),
    ("POST", f"/enterprise/operations/notifications/{ID}/(?:cancel|acknowledge)", "operations.read"),
    ("GET", "/enterprise/knowledge/owned-archive", "archive.search"),
    ("GET", f"/enterprise/knowledge/owned-archive/{ID}/legal_(?:documents|drafts|contracts|notices|poa)(?:/[0-9]{{1,19}})?", "archive.search"),
    ("GET", "/enterprise/knowledge/admin", "knowledge.review"),
    ("GET", f"/enterprise/knowledge/admin/{ID}", "knowledge.review"),
    ("GET", f"/enterprise/knowledge/admin/{ID}/groups/[a-f0-9]{{64}}", "knowledge.review"),
    ("POST", f"/enterprise/knowledge/admin/{ID}/decisions", "knowledge.review"),
    ("POST", f"/enterprise/knowledge/admin/{ID}/documents/{ID}/access", "knowledge.review"),
    ("POST", f"/enterprise/knowledge/admin/{ID}/jobs", "knowledge.review"),
    ("GET", f"/enterprise/knowledge/admin/{ID}/jobs/{ID}", "knowledge.review"),
    ("POST", f"/enterprise/knowledge/admin/{ID}/jobs/{ID}/cancel", "knowledge.review"),
    ("GET", "/enterprise/knowledge/search", "archive.search"),
    ("GET", f"/enterprise/knowledge/documents/{ID}", "document.read"),
    ("GET", f"/enterprise/knowledge/documents/{ID}/page/[0-9]{{1,4}}", "document.read"),
    ("POST", f"/enterprise/knowledge/documents/{ID}/review", "knowledge.review"),
    ("POST", "/enterprise/knowledge/verify", "archive.search"),
    ("GET", "/enterprise/knowledge/connectors", "knowledge.admin"),
    ("GET", "/enterprise/members", "membership.manage"),
    ("POST", "/enterprise/members", "membership.manage"),
    ("GET", "/enterprise/matters", "matter.read"),
    ("POST", "/enterprise/matters", "matter.create"),
    ("GET", "/enterprise/documents", "document.read"),
    ("POST", "/enterprise/documents", "document.write"),
    ("GET", f"/enterprise/documents/{ID}/versions", "document.read"),
    ("POST", f"/enterprise/documents/{ID}/versions", "document.write"),
    ("GET", f"/enterprise/documents/{ID}/versions/{ID}/content", "document.download"),
    ("POST", f"/enterprise/documents/{ID}/versions/{ID}/approvals", "approval.request"),
    ("POST", f"/enterprise/documents/{ID}/versions/{ID}/jobs", "job.run"),
    ("GET", "/enterprise/approvals", "document.read"),
    ("POST", f"/enterprise/approvals/{ID}", "approval.decide"),
    ("GET", "/enterprise/audit", "audit.read"),
    ("GET", f"/enterprise/jobs/{ID}", "job.run"),
    ("POST", f"/enterprise/jobs/{ID}/cancel", "job.run"),
    ("GET", "/enterprise/office/status", "operations.read"),
    ("GET", "/enterprise/memory", "memory.read"),
    ("POST", "/enterprise/memory", "memory.write"),
    ("DELETE", f"/enterprise/memory/{ID}", "memory.write"),
    ("DELETE", f"/enterprise/conversations/{ID}", "conversation.write"),
)


@lru_cache(maxsize=1)
def runtime_store():
    return configured_store()


@lru_cache(maxsize=1)
def runtime_identity():
    return configured_identity()


def store_for(app):
    return getattr(app.state, "enterprise_store", None) or runtime_store()


def identity_for(app):
    return getattr(app.state, "enterprise_identity", None) or runtime_identity()


def error(status, code, request_id):
    from starlette.responses import JSONResponse

    return JSONResponse({"detail": code, "request_id": str(request_id)}, status_code=status,
                        headers={"Cache-Control": "no-store", "X-Request-ID": str(request_id)})


async def bounded_body(receive, send, scope, request_id):
    body = bytearray()
    try:
        async with asyncio.timeout(8):
            while True:
                event = await receive()
                if event["type"] == "http.disconnect":
                    return None
                size = len(event.get("body", b""))
                ceiling = (1_450_000 if scope["path"].endswith("/versions") else 650_000)
                if len(body) + size > ceiling:
                    await error(413, "request_too_large", request_id)(scope, receive, send)
                    return None
                body.extend(event.get("body", b""))
                if not event.get("more_body"):
                    break
    except TimeoutError:
        await error(408, "request_timeout", request_id)(scope, receive, send)
        return None

    async def replay():
        nonlocal body
        if body is None:
            return await receive()
        message = {"type": "http.request", "body": bytes(body), "more_body": False}
        body = None
        return message

    return replay


class EnterpriseGuard:
    def __init__(self, app):
        self.app = app
        self.legal_slots = threading.BoundedSemaphore(4)

    async def __call__(self, scope, receive, send):
        from starlette.datastructures import Headers
        from starlette.responses import JSONResponse

        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        route = (scope["method"], scope["path"])
        # Correlation is not an authorization input. Only a canonical UUID may
        # cross the gateway; arbitrary header text never reaches logs/audit.
        from uuid import UUID
        headers = Headers(scope=scope)
        try:
            request_id = UUID(headers.get("x-request-id", ""))
        except (ValueError, TypeError, AttributeError):
            request_id = uuid4()
        scope.setdefault("state", {})["enterprise_request_id"] = request_id

        async def fail(status, code):
            return await error(status, code, request_id)(scope, receive, send)

        if route in {("GET", "/health"), ("HEAD", "/health")}:
            return await JSONResponse({"status": "ok"}, headers={"Cache-Control": "no-store"})(scope, receive, send)
        permission = LEGAL_ROUTES.get(route)
        if not permission and route not in IDENTITY_ROUTES:
            permission = next((p for method, pattern, p in PLATFORM_ROUTES
                               if route[0] == method and re.fullmatch(pattern, route[1])), None)
            if permission is None:
                return await fail(404, "route_unavailable")

        headers = Headers(scope=scope)
        access = None
        if route not in ANONYMOUS_ROUTES:
            try:
                scheme, _, supplied = headers.get("authorization", "").partition(" ")
                if scheme.lower() != "bearer":
                    raise InvalidIdentity()
                digest = token_digest(supplied)
                selection = Scope.from_headers(headers) if permission else Scope()
                if permission and selection.organization is None:
                    return await fail(403, "organization_required")
                store = store_for(scope["app"])
                if store is None:
                    return await fail(503, "identity_unavailable")
                subject, access = await asyncio.to_thread(store.get_access, digest, selection, permission, request_id)
                if not subject:
                    return await fail(401, "session_required")
                if not access:
                    return await fail(403, "permission_denied")
            except InvalidIdentity:
                return await fail(401, "session_required")
            except ValueError:
                return await fail(403, "invalid_scope")
            except (StoreUnavailable, Conflict, ResourceDenied):
                return await fail(503, "identity_unavailable")

        if route[0] in ("POST", "DELETE"):
            replay = await bounded_body(receive, send, scope, request_id)
            if replay is None:
                return
            receive = replay

        admitted = route in {("POST", "/generate"), ("POST", "/chat"), ("POST", "/analyze/clauses")}
        if admitted and not self.legal_slots.acquire(blocking=False):
            return await fail(429, "legal_capacity")
        token = current_access.set(access)
        finished = False
        sensitive = route[1].startswith(("/enterprise/operations/", "/enterprise/knowledge/", "/enterprise/studio/", "/enterprise/clm/", "/enterprise/litigation/", "/enterprise/mail/", "/enterprise/workpapers/", "/enterprise/corporate/")) or route[0] == "GET" and route[1].endswith("/content") or route[0] == "POST" and route[1] in ("/generate", "/chat", "/analyze/clauses")

        async def protected_send(message):
            nonlocal finished
            if finished:
                return
            if message["type"] == "http.response.start":
                response_headers = [(k, v) for k, v in message["headers"] if k not in (b"cache-control", b"x-request-id")]
                message["headers"] = response_headers + [
                    (b"cache-control", b"no-store"), (b"x-request-id", str(request_id).encode("ascii"))
                ]
            if sensitive and access and message["type"] == "http.response.body" and message.get("body"):
                try:
                    valid = await asyncio.to_thread(access.valid)
                except (StoreUnavailable, ResourceDenied, Conflict):
                    valid = False
                if not valid:
                    finished = True
                    await send({"type": "http.response.body", "body": b"", "more_body": False})
                    return
            await send(message)

        try:
            await self.app(scope, receive, protected_send)
        finally:
            current_access.reset(token)
            if admitted:
                self.legal_slots.release()
