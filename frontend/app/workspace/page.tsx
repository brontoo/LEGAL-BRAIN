import { WorkSurface } from "./work-surface";

/**
 * اعمل — سطحٌ واحد للصياغة والمساعد.
 * ============================================================================
 * ما يبنيه هذا الملف، ولماذا:
 *
 *   • كان للمساعد صفحةٌ مستقلة (`/chat`) وللصياغة صفحةٌ مستقلة (`/workspace`)،
 *     والرجل ينتقل بينهما ليعمل عملاً واحداً: يسأل ثم يصوغ. فصار السؤال
 *     والصياغة تبويبين في صفحة واحدة، والمراجعة تبقى داخل لوحة الاستوديو
 *     لأنها تحتاج مسودّةً قائمة.
 *
 *   • `/chat` لم يُحذف: يُحوَّل إلى `?tab=assistant` أدناه في `app/chat/page.tsx`،
 *     فتبقى الروابط القديمة والمراجع في الرسائل تعمل.
 *
 *   • التبويب في العنوان (`?tab=`) لا في حال العميل، حتى يبقى الرابط قابلاً
 *     للمشاركة، ولأن الوسيط (`proxy.ts`) يحوّل الصفحات بلا جلسة إلى المعاينة
 *     قبل أن يصل الطلب إلى هنا.
 */
export default async function WorkPage({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { tab } = await searchParams;
  return <WorkSurface initialTab={tab === "assistant" ? "assistant" : "studio"} />;
}
