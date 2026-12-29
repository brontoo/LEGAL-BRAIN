import type { Profile } from "./enterprise-server";

/**
 * ذاكرة فحص الجلسة — دقيقة واحدة لكل رمز، ولا تُشارك بين مستخدمين.
 * ============================================================================
 * كل صفحة كانت تنتظر `/enterprise/session` مرّتين: مرّة في الوسيط (`proxy.ts`)
 * ومرّة في ترويسة الصفحة (`workspace-profile.ts`). ونداءٌ واحد منها يقارب ستّ
 * ثوانٍ على الخادم المستضاف، فصارت كل نقلة تدفع الثمن كاملاً مرّتين، والصفحة
 * الواحدة تفتح في ١١ ثانية.
 *
 * فصار الفحص الناجح يُحفظ دقيقةً واحدة، والمفتاح رمز الجلسة نفسه:
 *   • لا تُشارك نتيجة مستخدم مع غيره، ولو تطابق الوقت.
 *   • ولا يُحفظ إلا فحص ناجح؛ الفشل يُعاد فحصه في الطلب التالي.
 *   • والخروج يُلغي المدخل فوراً (`forgetSession`).
 *
 * والثمن معروف ومقبول بقرار المالك: سحب صلاحية لا يظهر أثره في الصفحات قبل
 * انقضاء الدقيقة. ونداءات `/api` لا تمرّ من هنا، فتُفحص عند الخادم كما هي.
 */
export const SESSION_CACHE_MS = 60_000;
const SESSION_CACHE_MAX = 500;
const store = new Map<string, { profile: Profile; expires: number }>();

export function readSession(token: string): Profile | null {
  const entry = store.get(token);
  if (!entry) return null;
  if (entry.expires <= Date.now()) {
    store.delete(token);
    return null;
  }
  return entry.profile;
}

export function rememberSession(token: string, profile: Profile) {
  if (store.size >= SESSION_CACHE_MAX) {
    const now = Date.now();
    for (const [key, entry] of store) if (entry.expires <= now) store.delete(key);
    while (store.size >= SESSION_CACHE_MAX) {
      const oldest = store.keys().next().value;
      if (oldest === undefined) break;
      store.delete(oldest);
    }
  }
  store.set(token, { profile, expires: Date.now() + SESSION_CACHE_MS });
}

export function forgetSession(token: string) {
  store.delete(token);
}
