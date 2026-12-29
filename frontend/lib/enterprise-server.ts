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

/**
 * حدّ انتظار فحص الجلسة داخل الوسيط (`proxy.ts`).
 * ============================================================================
 * ⚠️ **خمس ثوانٍ كانت أقلّ من زمن الخادم الفعلي**: `/enterprise/session` صار
 *    يجيب في ~9 ثوانٍ، فكان الفحص يُقطع دائماً ويُحسب «بلا جلسة» — فيُحوَّل كل
 *    مسار وحدة إلى صفحة المعاينة، ويرى المستخدم المسجَّل «مساحة العمل غير
 *    متاحة» في كل صفحة. الرقم هنا **حاجزُ أمان لا إصلاح**: السبب هو بطء
 *    الخادم نفسه، ويُعالَج في مكانه؛ وهذا يمنع البطء من أن يُقرأ كخروج.
 */
export const SESSION_CHECK_TIMEOUT_MS = 15_000;

export async function upstreamSession(token: string) {
  return fetch(`${backend}/enterprise/session`, {
    headers: { authorization: `Bearer ${token}` },
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(SESSION_CHECK_TIMEOUT_MS),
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
