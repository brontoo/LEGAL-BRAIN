import { NextRequest, NextResponse } from "next/server";
import { DEMO_MODE } from "@/lib/preview";
import { OPEN_ACCESS, openSession } from "@/lib/open-access";
import { cookieOptions, SCOPE_COOKIE, SESSION_COOKIE, sessionToken, upstreamSession, type Profile } from "@/lib/enterprise-server";
import { resolveScope } from "@/lib/workspace-access";
import { isModule } from "@/lib/workspace-modules";


/**
 * ذاكرة فحص الجلسة داخل الوسيط — دقيقة واحدة لكل رمز.
 * ============================================================================
 * كل انتقال بين صفحة وأخرى كان ينتظر `/enterprise/session` عند الخادم الخلفي
 * (~6 ثوانٍ اليوم)، والانتقال نفسه لا يغيّر شيئاً في الهوية. فصار الفحص الناجح
 * يُحفظ دقيقةً واحدة، والمفتاح رمز الجلسة نفسه، فلا تُشارك نتيجة مستخدم مع
 * غيره، ولا يُحفظ إلا فحص ناجح. والخروج يُلغي المدخل فوراً.
 *
 * والثمن معروف ومقبول بقرار المالك: سحب صلاحية لا يظهر في الصفحات قبل انقضاء
 * الدقيقة (نداءات `/api` لا تمرّ من هنا، فهي تُفحص عند الخادم كما هي).
 */
const SESSION_CACHE_MS = 60_000;
const SESSION_CACHE_MAX = 500;
const sessionCache = new Map<string, { profile: Profile; expires: number }>();

function readSession(token: string): Profile | null {
  const entry = sessionCache.get(token);
  if (!entry) return null;
  if (entry.expires <= Date.now()) {
    sessionCache.delete(token);
    return null;
  }
  return entry.profile;
}

function rememberSession(token: string, profile: Profile) {
  if (sessionCache.size >= SESSION_CACHE_MAX) {
    const now = Date.now();
    for (const [key, entry] of sessionCache) if (entry.expires <= now) sessionCache.delete(key);
    while (sessionCache.size >= SESSION_CACHE_MAX) {
      const oldest = sessionCache.keys().next().value;
      if (oldest === undefined) break;
      sessionCache.delete(oldest);
    }
  }
  sessionCache.set(token, { profile, expires: Date.now() + SESSION_CACHE_MS });
}

export async function proxy(request: NextRequest) {
  const path = request.nextUrl.pathname;
  const moduleId = path.split("/")[1];
  if (DEMO_MODE) {
    // Next may normalize nextUrl to its internal listener. Either incoming
    // host header can only restrict demo access, never enable it.
    const hosts = [request.nextUrl.hostname, request.headers.get("host") ?? "", request.headers.get("x-forwarded-host") ?? ""];
    if (hosts.some(value => value.split(",").some(host =>
      host.trim().toLowerCase().replace(/:\d+$/, "") === "legal-brain-six.vercel.app"))) {
      return NextResponse.json({ detail: "workspace_configuration_invalid" },
        { status: 503, headers: { "cache-control": "no-store" } });
    }
    if (path === "/login" || path === "/foundation") return NextResponse.redirect(new URL("/", request.url));
    if (isModule(moduleId) && !["chat","workspace","office"].includes(moduleId)
      && (moduleId !== "library" || request.nextUrl.searchParams.get("view") !== "sample-archive")) {
      const target = request.nextUrl.clone();
      target.pathname = "/explore/" + moduleId;
      return NextResponse.rewrite(target, { headers: { "cache-control": "private, no-store" } });
    }
    return NextResponse.next();
  }
  // Explicit sign-in stays available beside the open workspace. Do not mint an
  // anonymous session for the sign-in page or for the credential exchange.
  if (path === "/login" || (path === "/api/enterprise/login" && request.method === "POST")) {
    return NextResponse.next();
  }

  // Open access: mint a hidden session before any page decision so visitors
  // never meet a sign-in screen. Inert unless the backend identity is set.
  let token = request.cookies.get(SESSION_COOKIE)?.value ?? "";
  let minted = false;
  if (!sessionToken.test(token) && OPEN_ACCESS) {
    const fresh = await openSession();
    if (fresh) {
      token = fresh;
      minted = true;
    }
  }
  const upstreamHeaders = new Headers(request.headers);
  if (minted) upstreamHeaders.set("authorization", `Bearer ${token}`);
  const pass = () => {
    const passed = NextResponse.next({ request: { headers: upstreamHeaders } });
    if (minted) passed.cookies.set(SESSION_COOKIE, token, { ...cookieOptions, maxAge: 1800 });
    return passed;
  };

  // Signing out drops the cached verification for this token at once.
  if (path === "/api/enterprise/logout" && request.method === "POST" && sessionToken.test(token)) {
    sessionCache.delete(token);
  }

  // These public pages and the independently guarded API never use the page-session redirect.
  if (["", "api", "office", "explore", "files"].includes(moduleId)) {
    return pass();
  }
  const cached = sessionToken.test(token) ? readSession(token) : null;
  const response = !cached && sessionToken.test(token) ? await upstreamSession(token).catch(() => null) : null;
  let profile: Profile | null = cached;
  if (!profile && response?.ok) {
    profile = (await response.json()) as Profile;
    rememberSession(token, profile);
  }
  if (profile) {
    const saved = request.cookies.get(SCOPE_COOKIE)?.value ?? "";
    const scope = resolveScope(profile, saved);
    if (path === "/foundation" || scope?.entity) {
      const next = pass();
      if (scope?.entity) {
        const selection = [scope.organization.id, scope.entity.id, scope.matter].filter(Boolean).join(".");
        if (selection !== saved) next.cookies.set(SCOPE_COOKIE, selection, { ...cookieOptions, maxAge: 1800 });
      }
      return next;
    }
    return NextResponse.redirect(new URL("/foundation", request.url));
  }
  if (isModule(moduleId)) {
    const target = request.nextUrl.clone();
    target.pathname = "/explore/" + moduleId;
    target.search = "";
    if (sessionToken.test(token) && !cached && (!response || response.status >= 500)) {
      target.searchParams.set("workspace", "unavailable");
    }
    return NextResponse.rewrite(target, { headers: { "cache-control": "private, no-store" } });
  }
  const login = new URL("/login", request.url);
  login.searchParams.set("next", path + request.nextUrl.search);
  return NextResponse.redirect(login);
}

export const config = {
  matcher: ["/", "/api/:path*", "/office/:path*", "/explore/:path*", "/login", "/chat/:path*", "/workspace/:path*", "/files/:path*", "/contracts/:path*", "/litigation/:path*", "/mail/:path*", "/workpapers/:path*", "/corporate/:path*", "/operations/:path*", "/library/:path*", "/foundation/:path*"],
};
