import { DEMO_MODE } from "@/lib/preview";
import type { Locale } from "@/lib/workspace-access";

export function DemoNotice({ locale }: { locale: Locale }) {
  if (!DEMO_MODE) return null;
  return (
    <div role="note" className="border-b border-amber-500/30 bg-slate-900 px-4 py-2 text-xs leading-relaxed text-amber-500">
      {locale === "en" ? "Public workspace with fictional examples. Live records, model calls and submissions are unavailable." :
        "مساحة عمل عامة تعرض أمثلة خيالية. السجلات الفعلية واستدعاءات النماذج والإرسال غير متاحة."}
    </div>
  );
}
