import { NextRequest, NextResponse } from "next/server";
import { createHash, randomUUID } from "node:crypto";
import { gatewayFailure, upstreamTimeout } from "@/lib/legal-timeouts";
import { DEMO_MODE } from "@/lib/preview";
import { OPEN_MARK } from "@/lib/open-access";
import { resolveScope } from "@/lib/workspace-access";
import { demoResponse } from "@/lib/demo-api";
import {
  backend, cookieOptions, Profile, SCOPE_COOKIE, SESSION_COOKIE,
  sessionToken, trustedOrigin, upstreamSession, uuid,
} from "@/lib/enterprise-server";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";
export const maxDuration = 300;

const fixedRoutes = new Set([
  "GET health", "GET skills", "POST skills/resolve", "POST generate", "POST chat",
  "POST analyze/clauses", "POST revisions", "POST edit", "GET revisions/stats",
  "GET archive/overview", "GET archive/documents", "GET archive/chunks",
  "GET enterprise/session", "POST enterprise/login", "POST enterprise/logout",
  "GET enterprise/members", "POST enterprise/members", "GET enterprise/matters",
  "POST enterprise/matters", "GET enterprise/documents", "POST enterprise/documents",
  "GET enterprise/knowledge/search", "POST enterprise/knowledge/verify", "GET enterprise/knowledge/connectors",
  "GET enterprise/workpapers/catalog", "GET enterprise/workpapers/sheets", "POST enterprise/workpapers/sheets",
  "POST enterprise/workpapers/intelligence", "GET enterprise/corporate/catalog", "GET enterprise/corporate/snapshot",
  "GET enterprise/corporate/intelligence/review", "POST enterprise/corporate/intelligence/extract",
  "POST enterprise/corporate/authority", "POST enterprise/corporate/assemble", "POST enterprise/corporate/export",
  "POST enterprise/corporate/records", "POST enterprise/corporate/transactions",
  "GET enterprise/mail/mailboxes", "POST enterprise/mail/mailboxes", "GET enterprise/mail/register",
  "GET enterprise/mail/briefing", "POST enterprise/mail/template",
  "GET enterprise/litigation/catalog", "GET enterprise/litigation/dashboard", "GET enterprise/litigation/matters",
  "POST enterprise/litigation/matters", "GET enterprise/litigation/export",
  "GET enterprise/clm/catalog", "GET enterprise/clm/identity", "GET enterprise/clm/dashboard",
  "GET enterprise/clm/export", "GET enterprise/clm/contracts", "GET enterprise/clm/requests",
  "POST enterprise/clm/requests", "POST enterprise/clm/contracts/quick", "GET enterprise/clm/counterparties", "POST enterprise/clm/counterparties",
  "GET enterprise/studio/catalog", "GET enterprise/studio/documents", "POST enterprise/studio/documents",
  "POST enterprise/studio/style/promote", "POST enterprise/studio/office", "GET enterprise/studio/style", "POST enterprise/studio/style",
  "GET enterprise/approvals", "GET enterprise/audit", "POST enterprise/selection",
  "GET enterprise/memory", "POST enterprise/memory", "GET enterprise/office/status",
]);

function allowed(method: string, path: string[]) {
  if (fixedRoutes.has(`${method} ${path.join("/")}`)) return true;
  // Shared memory: forgetting one entry is the only dynamic verb.
  if (path[0] === "enterprise" && path[1] === "memory" && uuid.test(path[2] ?? "")) {
    return path.length === 3 && method === "DELETE";
  }
  if (path[0] === "enterprise" && path[1] === "operations") {
    if (path.length === 3) {
      return (method === "GET" && ["people","agenda","briefing","policies","notifications"].includes(path[2])) ||
        (method === "POST" && ["tasks","requests","deadlines"].includes(path[2]));
    }
    if (path[2] === "items" && uuid.test(path[3] ?? "")) return (path.length === 4 && method === "GET") ||
      (path.length === 5 && method === "POST" && ["action","dependencies","reminders"].includes(path[4]));
    if (path[2] === "notifications" && uuid.test(path[3] ?? "")) return path.length === 5 && method === "POST" &&
      ["cancel","acknowledge"].includes(path[4]);
    if (path[2] === "policies" && method === "POST") return (path.length === 4 && ["sla","rules"].includes(path[3])) ||
      (path.length === 7 && path[3] === "rules" && uuid.test(path[4]) && /^[0-9]{1,9}$/.test(path[5]) && path[6] === "approve");
    return false;
  }
  if (path[0] === "enterprise" && path[1] === "workpapers") {
    if (path[2] === "registers") return path.length === 5 && /^[a-z_]+$/.test(path[3]) && method === "POST" && ["query","export"].includes(path[4]);
    if (path[2] !== "sheets" || !uuid.test(path[3] ?? "")) return false;
    if (path.length === 4) return method === "GET";
    if (path.length === 5) return method === "POST" && ["duplicate","share","archive","restore","rows","query","views","export","import-preview","imports"].includes(path[4]);
    if (!uuid.test(path[5] ?? "")) return false;
    if (path[4] === "rows") return path.length === 6 && method === "POST" || path.length === 7 &&
      (path[6] === "history" && method === "GET" || path[6] === "restore" && method === "POST");
    return path[4] === "imports" && path.length === 7 && method === "POST" && path[6] === "confirm";
  }
  if (path[0] === "enterprise" && path[1] === "corporate" && uuid.test(path[3] ?? "")) {
    if (path[2] === "reminders") return path.length === 5 && method === "POST" && /^[0-9]{1,8}$/.test(path[4] ?? "");
    if (path[2] === "history") return path.length === 4 && method === "GET";
    if (path[2] !== "transactions") return false;
    if (path.length === 4) return method === "GET";
    if (path.length === 5) return method === "POST" && ["transition","mail","export"].includes(path[4]);
    return path.length === 7 && method === "POST" && path[4] === "mail" && uuid.test(path[5] ?? "") && path[6] === "review";
  }
  if (path[0] === "enterprise" && path[1] === "mail" && path[2] === "mailboxes" && uuid.test(path[3] ?? "")) {
    if (path.length === 5) return path[4] === "grants" && method === "GET" ||
      ["grants", "sync", "revoke"].includes(path[4]) && method === "POST";
    if (path[4] !== "messages" || !uuid.test(path[5] ?? "") || !/^[0-9]{1,8}$/.test(path[6] ?? "")) return false;
    if (path.length === 7) return method === "GET";
    if (path.length === 8) return method === "POST" && ["analyze","link","followup","drafts"].includes(path[7]);
    if (!uuid.test(path[8] ?? "")) return false;
    if (path.length === 9) return method === "GET" && path[7] === "attachments";
    return path.length === 10 && method === "POST" && (
      path[7] === "attachments" && path[9] === "review" ||
      path[7] === "records" && ["review","complete"].includes(path[9]) ||
      path[7] === "drafts" && ["request","decide","queue","cancel"].includes(path[9]));
  }
  if (path[0] === "enterprise" && path[1] === "litigation" && path[2] === "matters" && uuid.test(path[3] ?? "")) {
    if (path.length === 4) return method === "GET";
    if (path.length === 5) return method === "POST" &&
      ["proceedings", "state", "entries", "analysis", "draft", "contract", "attachments"].includes(path[4]);
    if (!uuid.test(path[5] ?? "")) return false;
    if (path.length === 6) return method === "GET" && path[4] === "evidence";
    return path.length === 7 && method === "POST" &&
      (path[4] === "entries" && path[6] === "review" || path[4] === "proceedings" && path[6] === "state");
  }
  if (path[0] === "enterprise" && path[1] === "clm" && uuid.test(path[3] ?? "")) {
    if (path[2] === "requests" || path[2] === "counterparties") {
      return path.length === 5 && method === "POST" && path[4] === (path[2] === "requests" ? "action" : "reconcile");
    }
    if (path[2] !== "contracts") return false;
    if (path.length === 4) return method === "GET";
    if (path.length === 6) return method === "POST" && path[4] === "execution" && path[5] === "confirm";
    return path.length === 5 && (method === "GET" && path[4] === "compare" ||
      method === "POST" && ["terms","state","draft","versions","participants","approval","execution",
        "analysis","entries","entry-decision"].includes(path[4]));
  }
  if (path[0] === "enterprise" && path[1] === "studio" && uuid.test(path[3] ?? "")) {
    if (path[2] === "candidates") return path.length === 4 && method === "GET";
    if (path[2] === "documents") {
      return (path.length === 4 && method === "GET")
        || (path.length === 5 && ((method === "GET" && path[4] === "compare")
          || (method === "POST" && ["versions", "share", "export"].includes(path[4]))));
    }
    return path[2] === "ocr" && /^[0-9]{1,3}$/.test(path[4] ?? "")
      && ((path.length === 5 && ["GET", "POST"].includes(method))
          || (path.length === 6 && path[5] === "image" && method === "GET"));
  }
  if (path[0] === "enterprise" && path[1] === "knowledge" && path[2] === "owned-archive") {
    return method === "GET" && (path.length === 3 ||
      (uuid.test(path[3] ?? "") && /^legal_(documents|drafts|contracts|notices|poa)$/.test(path[4] ?? "") &&
        (path.length === 5 || path.length === 6 && /^[0-9]{1,19}$/.test(path[5]))));
  }
  if (path[0] === "enterprise" && path[1] === "knowledge" && path[2] === "admin") {
    if (path.length === 3) return method === "GET";
    if (!uuid.test(path[3] ?? "")) return false;
    if (path.length === 4) return method === "GET";
    if (path[4] === "groups") return path.length === 6 && method === "GET" && /^[a-f0-9]{64}$/.test(path[5]);
    if (path[4] === "decisions") return path.length === 5 && method === "POST";
    if (path[4] === "documents") return path.length === 7 && uuid.test(path[5]) && path[6] === "access" && method === "POST";
    if (path[4] === "jobs") return (path.length === 5 && method === "POST") ||
      (uuid.test(path[5] ?? "") && ((path.length === 6 && method === "GET") ||
        (path.length === 7 && path[6] === "cancel" && method === "POST")));
    return false;
  }
  if (path[0] === "enterprise" && path[1] === "knowledge" && path[2] === "documents" && uuid.test(path[3] ?? "")) {
    return (path.length === 4 && method === "GET")
      || (path.length === 5 && path[4] === "review" && method === "POST")
      || (path.length === 6 && path[4] === "page" && /^[0-9]{1,4}$/.test(path[5]) && method === "GET");
  }
  if (path[0] !== "enterprise" || !uuid.test(path[2] ?? "")) return false;
  if (path[1] === "approvals") return path.length === 3 && method === "POST";
  if (path[1] === "conversations") return path.length === 3 && method === "DELETE";
  if (path[1] === "jobs") {
    return (path.length === 3 && method === "GET")
      || (path.length === 4 && path[3] === "cancel" && method === "POST");
  }
  if (path[1] !== "documents" || path[3] !== "versions") return false;
  if (path.length === 4) return method === "GET" || method === "POST";
  if (path.length !== 6 || !uuid.test(path[4])) return false;
  return path[5] === "content" ? method === "GET"
    : ["approvals", "jobs"].includes(path[5]) && method === "POST";
}

function problem(status: number, detail: string) {
  return NextResponse.json({ detail }, { status, headers: { "cache-control": "no-store" } });
}

async function readBody(request: NextRequest, limit: number) {
  if (!request.body) return undefined;
  const reader = request.body.getReader();
  const signal = AbortSignal.timeout(8000);
  const cancel = () => void reader.cancel().catch(() => undefined);
  signal.addEventListener("abort", cancel, { once: true });
  try {
    const chunks = [];
    let size = 0;
    for (;;) {
      const { value, done } = await reader.read();
      if (signal.aborted) throw new Error("body_timeout");
      if (done) break;
      size += value.byteLength;
      if (size > limit) throw new Error("body_size");
      chunks.push(value);
    }
    return Buffer.concat(chunks, size);
  } finally {
    signal.removeEventListener("abort", cancel);
    cancel();
  }
}

type Context = { params: Promise<{ path: string[] }> };

async function proxy(request: NextRequest, context: Context): Promise<Response> {
  const requestId = randomUUID();
  const started = Date.now();
  const correlatedProblem = (status: number, detail: string) => NextResponse.json(
    { detail, request_id: requestId },
    { status, headers: { "cache-control": "no-store", "x-request-id": requestId } });
  const { path } = await context.params;
  if (DEMO_MODE) return demoResponse(request, path);
  const method = request.method;
  if (!allowed(method, path)) return correlatedProblem(404, "route_unavailable");
  const route = path.join("/");
  if (route === "health") {
    try {
      const health = await fetch(`${backend}/health`, { cache: "no-store", redirect: "error", signal: AbortSignal.timeout(5000) });
      if (health.ok && (await health.json()).status === "ok") {
        return NextResponse.json({ status: "ok" }, { headers: { "cache-control": "no-store" } });
      }
    } catch { /* The public health response exposes no upstream diagnostics. */ }
    return correlatedProblem(503, "service_unavailable");
  }
  const writes = method !== "GET";
  if (writes && !trustedOrigin(request)) return correlatedProblem(403, "origin_denied");

  // الهوية المفتوحة المشتركة ليست شخصاً: لا ترى أعداد المكتب ولا حالته ولا خطوته
  // التالية عبر الواجهة العامة، ولو أعاد الخادم حمولة مختصرة. المشهد يبقى بلا
  // أرقام حتى يسجّل الزائر دخوله.
  const openMint = !request.cookies.get(SESSION_COOKIE)?.value
    && !!(request.headers.get("authorization") ?? "").trim();
  if (route === "enterprise/office/status" && (openMint || request.cookies.get(OPEN_MARK)?.value)) {
    return NextResponse.json(
      { agents: [], detailed: false, as_of: new Date().toISOString(), totals: { open: 0, waiting: 0, blocked: 0 } },
      { status: 200, headers: { "cache-control": "no-store", "x-request-id": requestId } });
  }

  // The middleware may mint an open-access session and forward it as a bearer
  // header on the very first request, before the cookie exists in the browser.
  const token = (request.headers.get("authorization") ?? "").replace(/^Bearer\s+/i, "")
    || request.cookies.get(SESSION_COOKIE)?.value || "";
  const login = route === "enterprise/login";
  if (!login && !sessionToken.test(token)) return correlatedProblem(401, "session_required");

  const headers = new Headers();
  headers.set("x-request-id", requestId);
  if (login) {
    const key = process.env.LEGAL_BRAIN_INGRESS_KEY ?? "";
    if (key.length < 32) return correlatedProblem(503, "identity_unavailable");
    headers.set("x-legal-brain-service", key);
  } else {
    headers.set("authorization", `Bearer ${token}`);
  }
  const savedScope = request.cookies.get(SCOPE_COOKIE)?.value ?? "";
  let scope = savedScope.split(".");
  if (!login && !uuid.test(scope[1] ?? "") && !["enterprise/session", "enterprise/logout", "enterprise/selection"].includes(route)) {
    try {
      const session = await upstreamSession(token);
      if (!session.ok) return correlatedProblem([401,403].includes(session.status) ? session.status : 502, "session_unavailable");
      const selected = resolveScope(await session.json() as Profile, savedScope);
      if (selected?.entity) scope = [selected.organization.id, selected.entity.id];
    } catch (error) {
      const failure = gatewayFailure(error, request.signal.aborted);
      console.warn(JSON.stringify({ event: "gateway_session_failure", request_id: requestId,
        category: failure.detail, duration_ms: Date.now() - started }));
      return correlatedProblem(failure.status, failure.detail);
    }
  }
  ["organization", "entity", "matter"].forEach((name, index) => {
    if (uuid.test(scope[index] ?? "")) headers.set(`x-legal-brain-${name}`, scope[index]);
  });
  const type = request.headers.get("content-type");
  if (type) headers.set("content-type", type);

  let body;
  try {
    if (writes) body = await readBody(request, login ? 4096 : path.at(-1) === "versions" ? 1_450_000 : 650_000);
  } catch (error) {
    return error instanceof Error && error.message === "body_timeout"
      ? correlatedProblem(408, "request_timeout") : correlatedProblem(413, "request_too_large");
  }

  try {
    if (route === "enterprise/selection") {
      return await selectScope(body, token, scope);
    }
    const upstream = await fetch(`${backend}/${route}${request.nextUrl.search}`, {
      method, headers, body, cache: "no-store", redirect: "error",
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(upstreamTimeout(method, route))]),
    });
    if (login && upstream.ok) {
      const result = await upstream.json();
      if (!sessionToken.test(result.session)) return correlatedProblem(502, "identity_unavailable");
      const session = await upstreamSession(result.session).catch(() => null);
      const selected = session?.ok ? resolveScope(await session.json() as Profile, savedScope) : undefined;
      const response = NextResponse.json({ signed_in: true, scope_ready: !!selected?.entity }, { headers: { "cache-control": "no-store" } });
      response.cookies.set(SESSION_COOKIE, result.session, { ...cookieOptions, maxAge: 1800 });
      response.cookies.set(OPEN_MARK, "", { ...cookieOptions, maxAge: 0 });
      response.cookies.set(SCOPE_COOKIE, selected?.entity ? [selected.organization.id, selected.entity.id, selected.matter].filter(Boolean).join(".") : "",
        { ...cookieOptions, maxAge: selected?.entity ? 1800 : 0 });
      return response;
    }
    if (route === "enterprise/logout" && (upstream.ok || upstream.status === 401)) {
      const response = NextResponse.json({ signed_out: true }, { headers: { "cache-control": "no-store" } });
      for (const name of [SESSION_COOKIE, SCOPE_COOKIE, OPEN_MARK]) {
        response.cookies.set(name, "", { ...cookieOptions, maxAge: 0 });
      }
      return response;
    }
    const output = new Headers({ "cache-control": "no-store, no-transform", "x-accel-buffering": "no" });
    output.set("x-request-id", requestId);
    if (route === "enterprise/session" && upstream.ok) {
      // An opaque browser context marker, never logged; changes with identity/session/scope.
      output.set("x-conversation-context", createHash("sha256").update(token + ":" + savedScope).digest("hex"));
    }
    for (const name of ["content-type", "content-disposition", "x-content-type-options", "x-request-id",
      "x-document-sha256", "x-document-version", "x-content-digest", "x-legal-skill-status", "x-legal-skill", "x-legal-skill-version", "retry-after"]) {
      const value = upstream.headers.get(name);
      if (value) output.set(name, value);
    }
    const content = upstream.headers.get("content-type") ?? "";
    let responseBody: BodyInit | null;
    if (content.includes("text/event-stream") && upstream.body) {
      const reader = upstream.body.getReader();
      responseBody = new ReadableStream({
        async pull(controller) {
          try {
            const next = await reader.read();
            if (next.done) controller.close();
            else controller.enqueue(next.value);
          } catch (error) {
            const failure = gatewayFailure(error, request.signal.aborted);
            console.warn(JSON.stringify({ event: "gateway_stream_failure", request_id: requestId,
              category: failure.detail, duration_ms: Date.now() - started }));
            // Headers have already been delivered; use the existing SSE error contract.
            controller.enqueue(new TextEncoder().encode(`data: ${JSON.stringify({type:"error", message:failure.detail, request_id:requestId})}\n\n`));
            controller.close();
          }
        },
        cancel(reason) { return reader.cancel(reason); },
      });
    } else {
      responseBody = await upstream.arrayBuffer();
    }
    console.info(JSON.stringify({ event: "gateway_result", request_id: requestId,
      upstream_request_id: uuid.test(upstream.headers.get("x-request-id") ?? "") ? upstream.headers.get("x-request-id") : null,
      operation: route === "chat" || route === "generate" ? route : "enterprise",
      status: upstream.status, duration_ms: Date.now() - started }));
    // Consume non-streamed responses here so body timeouts get a structured error.
    return new Response(responseBody,
      { status: upstream.status, headers: output });
  } catch (error) {
    const failure = gatewayFailure(error, request.signal.aborted);
    console.warn(JSON.stringify({ event: "gateway_failure", request_id: requestId,
      category: failure.detail, status: failure.status, duration_ms: Date.now() - started }));
    return correlatedProblem(failure.status, failure.detail);
  }
}

async function selectScope(body: Buffer | undefined, token: string, existing: string[]) {
  let selection;
  try {
    selection = JSON.parse(body?.toString("utf8") ?? "");
    if (!selection || typeof selection !== "object") return problem(400, "invalid_scope");
    if (selection.retain_scope === true) {
      if (Object.keys(selection).some((key) => !["retain_scope", "matter"].includes(key))) {
        return problem(400, "invalid_scope");
      }
      selection = { organization: existing[0], entity: existing[1], matter: selection.matter };
    }
    if (!uuid.test(selection.organization) || selection.entity && !uuid.test(selection.entity)
        || selection.matter && (!selection.entity || !uuid.test(selection.matter))) {
      return problem(400, "invalid_scope");
    }
  } catch {
    return problem(400, "invalid_scope");
  }
  const upstream = await upstreamSession(token);
  if (!upstream.ok) return problem(upstream.status, "session_required");
  const profile: Profile = await upstream.json();
  const organization = profile.organizations.find((item) => item.id === selection.organization);
  if (!organization || selection.entity && !organization.entities.some((item) => item.id === selection.entity)) {
    return problem(403, "permission_denied");
  }
  if (selection.matter) {
    const options = await fetch(`${backend}/enterprise/matters`, {
      headers: {authorization: `Bearer ${token}`, "x-legal-brain-organization":selection.organization,
        "x-legal-brain-entity":selection.entity}, cache:"no-store", redirect:"error",signal:AbortSignal.timeout(5000),
    });
    if (!options.ok || !(await options.json() as {id:string}[]).some(item=>item.id===selection.matter)) {
      return problem(403,"permission_denied");
    }
  }
  const response = NextResponse.json({ selected: true }, { headers: { "cache-control": "no-store" } });
  response.cookies.set(SCOPE_COOKIE,[selection.organization,selection.entity,selection.matter].filter(Boolean).join("."),
    { ...cookieOptions, maxAge: 1800 });
  return response;
}

export const GET = proxy;
export const POST = proxy;
export const DELETE = proxy;
// Preserve the demo's explicit denial responses for these verbs.
// The connected route registry denies every unregistered method.
export const PUT = proxy;
export const PATCH = proxy;
