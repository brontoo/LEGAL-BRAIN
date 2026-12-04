import { NextRequest, NextResponse } from "next/server";
import { DEMO_MODE } from "@/lib/preview";
import { SCOPE_COOKIE, SESSION_COOKIE, sessionToken, upstreamSession } from "@/lib/enterprise-server";

export async function proxy(request: NextRequest) {
  if (DEMO_MODE) return NextResponse.next();
  const token = request.cookies.get(SESSION_COOKIE)?.value ?? "";
  const login = () => NextResponse.redirect(new URL("/login", request.url));
  if (!sessionToken.test(token)) return login();
  try {
    const session = await upstreamSession(token);
    if (!session.ok) return login();
  } catch {
    return login();
  }
  if (request.nextUrl.pathname !== "/foundation" && !request.cookies.has(SCOPE_COOKIE)) {
    return NextResponse.redirect(new URL("/foundation", request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/", "/chat/:path*", "/workspace/:path*", "/contracts/:path*", "/litigation/:path*", "/mail/:path*", "/workpapers/:path*", "/corporate/:path*", "/operations/:path*", "/library/:path*", "/foundation/:path*", "/credits/:path*"],
};
