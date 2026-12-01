import { NextRequest } from "next/server";

export const SESSION_COOKIE = process.env.NODE_ENV === "production" ? "__Host-lb_session" : "lb_session";
export const SCOPE_COOKIE = process.env.NODE_ENV === "production" ? "__Host-lb_scope" : "lb_scope";
export const cookieOptions = {
  httpOnly: true,
  secure: process.env.NODE_ENV === "production",
  sameSite: "strict" as const,
  path: "/",
};

export const backend = (process.env.BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
export const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
export const sessionToken = /^[A-Za-z0-9_-]{43}$/;

export function trustedOrigin(request: NextRequest) {
  const expected = process.env.LEGAL_BRAIN_APP_ORIGIN
    ?? (process.env.NODE_ENV === "production" ? "" : request.nextUrl.origin);
  return !!expected && request.headers.get("origin") === expected;
}

export async function upstreamSession(token: string) {
  return fetch(`${backend}/enterprise/session`, {
    headers: { authorization: `Bearer ${token}` },
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(5000),
  });
}

export type Organization = {
  id: string;
  name: string;
  role: string;
  permissions: string[];
  entities: { id: string; name: string }[];
};
export type Profile = { name: string; user_id: string; organizations: Organization[] };
