import { backend } from "./enterprise-server";

/**
 * Open-access mode: the workspace opens without a sign-in screen.
 *
 * The gateway asks the backend for a short-lived session on the visitor's
 * behalf (POST /enterprise/open-session). The backend only mints it when an
 * operator has provisioned the hidden service identity and set
 * LEGAL_BRAIN_OPEN_ISSUER / LEGAL_BRAIN_OPEN_SUBJECT; otherwise the call is a
 * 404 and the workspace keeps its normal behaviour.
 */
export const OPEN_ACCESS = process.env.LEGAL_BRAIN_OPEN_ACCESS === "true";

/**
 * علامة المتصفح الذي يعمل بالهوية المفتوحة المشتركة: تُضبط عند إنشاء الجلسة
 * وتُمسح عند تسجيل الدخول الحقيقي. البوابة تستخدمها لتحجب أرقام المكتب عن
 * الزائر المجهول ولو أعاد الخادم حمولة مختصرة.
 */
export const OPEN_MARK = "lb_open";

export async function openSession(): Promise<string | null> {
  const key = process.env.LEGAL_BRAIN_INGRESS_KEY ?? "";
  if (!OPEN_ACCESS || key.length < 32) return null;
  // The mint costs a database round trip and answers in about 3-9s on the
  // hosted backend; six seconds cut it short and left visitors with no session
  // at all (and so with the preview page). Twenty seconds is a ceiling.
  try {
    const response = await fetch(`${backend}/enterprise/open-session`, {
      method: "POST",
      headers: { "x-legal-brain-service": key },
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(20_000),
    });
    if (!response.ok) return null;
    const body = (await response.json()) as { session?: unknown };
    return typeof body.session === "string" ? body.session : null;
  } catch {
    return null;
  }
}
