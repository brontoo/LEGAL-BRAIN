import { NextRequest, NextResponse } from "next/server";
import { DEMO_MODE } from "@/lib/preview";
import { cookieOptions, SCOPE_COOKIE, SESSION_COOKIE, sessionToken, upstreamSession, type Profile } from "@/lib/enterprise-server";
import { resolveScope } from "@/lib/workspace-access";
import { isModule } from "@/lib/workspace-modules";

export async function proxy(request: NextRequest) {
  if (DEMO_MODE) return NextResponse.next();
  const token = request.cookies.get(SESSION_COOKIE)?.value ?? "";
  const response = sessionToken.test(token) ? await upstreamSession(token).catch(() => null) : null;
  const path = request.nextUrl.pathname;
  if (response?.ok) {
    const profile: Profile = await response.json();
    const saved = request.cookies.get(SCOPE_COOKIE)?.value ?? "";
    const scope = resolveScope(profile, saved);
    if (path === "/foundation" || scope?.entity) {
      const next = NextResponse.next();
      if (scope?.entity) {
        const selection = [scope.organization.id, scope.entity.id, scope.matter].filter(Boolean).join(".");
        if (selection !== saved) next.cookies.set(SCOPE_COOKIE, selection, { ...cookieOptions, maxAge: 1800 });
      }
      return next;
    }
    return NextResponse.redirect(new URL("/foundation", request.url));
  }
  const moduleId = path.split("/")[1];
  if (isModule(moduleId)) {
    const target = request.nextUrl.clone();
    target.pathname = "/explore/" + moduleId;
    target.search = "";
    return NextResponse.rewrite(target, { headers: { "cache-control": "private, no-store" } });
  }
  const login = new URL("/login", request.url);
  login.searchParams.set("next", path + request.nextUrl.search);
  return NextResponse.redirect(login);
}

export const config = {
  matcher: ["/chat/:path*", "/workspace/:path*", "/contracts/:path*", "/litigation/:path*", "/mail/:path*", "/workpapers/:path*", "/corporate/:path*", "/operations/:path*", "/library/:path*", "/foundation/:path*"],
};
