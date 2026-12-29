/**
 * What the sign-in form should say when something goes wrong.
 *
 * ⚠️ ولماذا هذا الملف موجود؟
 *
 * كان النموذج يقول رسالة واحدة لكل فشل: «تعذّر تسجيل الدخول». وهي لا تفرّق
 * بين كلمة مرور خاطئة (المستخدم يصحّحها بنفسه) وبين خدمة معطّلة (لا شيء
 * يصحّحه المستخدم). فالمستخدم يُعيد المحاولة بلا سبب، أو يظنّ أن حسابه
 * مقفول. والتفريق هنا دالّة خالصة كي تُختبر بلا متصفح.
 *
 * ⚠️ وحقل البريد كان `type="email"`، فيمنع المتصفح الإرسال برسالة إنجليزية
 * («Please include an '@'…») قبل أن يصل الطلب إلى الخادم. ومن يكتب اسم
 * مستخدم بدل بريد لا يرى شيئًا بالعربية ولا يعرف لماذا لم يحدث شيء.
 */

export type LoginProblem = "missing_email" | "malformed_email" | "credentials" | "rate" | "service";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function emailLooksValid(value: string): boolean {
  return EMAIL.test(value.trim());
}

/** HTTP status → what the visitor can actually do about it. */
export function loginProblem(status: number): LoginProblem {
  // 401 وحده يعني «البريد أو كلمة المرور غير صحيحة»؛ و403 هنا origin_denied
  // من البوابة، وهو عطب نشر لا خطأ من المستخدم.
  if (status === 401) return "credentials";
  if (status === 429) return "rate";
  return "service";
}

/** The account the site is actually provisioned for, masked for a public page. */
export const ACCOUNT_HINT = "el••••••••@gmail.com";
