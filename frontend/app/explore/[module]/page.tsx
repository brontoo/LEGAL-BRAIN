import { notFound } from "next/navigation";
import { ModulePreview } from "@/components/module-preview";
import { isModule } from "@/lib/workspace-modules";

/**
 * معاينة القسم لزائر بلا نطاق مخوَّل.
 *
 * ⚠️ هذه ليست نسخة مكررة: `proxy.ts` يحوِّل مسار القسم (مثل /litigation) إلى
 * `/explore/<module>` حين لا يكون للزائر نطاق. فتحويلها إلى القسم نفسه يجعل
 * التحويل يعود إليها بلا نهاية — وهو ما حدث فعلًا وأوقف صفحة التقاضي.
 */
export default async function Explore({ params, searchParams }: { params: Promise<{ module: string }>; searchParams: Promise<{ workspace?: string }> }) {
  const { module } = await params;
  if (!isModule(module) || module === "office") notFound();
  const { workspace } = await searchParams;
  return <ModulePreview module={module} unavailable={workspace === "unavailable"} />;
}
