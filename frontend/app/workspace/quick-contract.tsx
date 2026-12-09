"use client";

import { useId } from "react";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";

/**
 * وضع «العقد السريع»: نوع العقد + الأطراف + أربعة بنود أساسية.
 *
 * ⚠️ لا يغيّر شيئاً في الخادم: يركّب الحقول في نصّ «الوقائع والمعطيات» نفسه الذي
 * يُرسَل اليوم إلى `/generate`، فيبقى المسار (الاسترجاع والأسانيد والفحوص) كما هو.
 * ⚠️ وما لم يُدخَل لا يُخترع: يُطلب من الصياغة تركه فراغاً بين قوسين مربعين.
 */
export type QuickContractFields = {
  firstParty: string;
  firstCapacity: string;
  secondParty: string;
  secondCapacity: string;
  subject: string;
  consideration: string;
  duration: string;
  law: string;
  extra: string;
};

export const EMPTY_QUICK_CONTRACT: QuickContractFields = {
  firstParty: "",
  firstCapacity: "",
  secondParty: "",
  secondCapacity: "",
  subject: "",
  consideration: "",
  duration: "",
  law: "",
  extra: "",
};

/** أنواع المستند التي تفعّل الوضع السريع — وهي قيمة `doc_type` المرسلة. */
export const CONTRACT_DOC_TYPES = [
  "عقد إيجار",
  "عقد خدمات",
  "اتفاقية عدم إفصاح",
  "عقد وساطة",
  "اتفاقية تسوية",
  "عقد توريد",
] as const;

export const isContractDocType = (docType: string) =>
  (CONTRACT_DOC_TYPES as readonly string[]).includes(docType);

const or = (value: string) => (value.trim() ? value.trim() : "[غير محدد — يُترك فراغاً]");

/** يركّب نصّ الوقائع من الحقول؛ وفارغ الحقول كلها يعطي نصّاً فارغاً. */
export function buildQuickContractPrompt(docType: string, f: QuickContractFields): string {
  const filled = Object.values(f).some((v) => v.trim());
  if (!filled) return "";
  const party = (name: string, capacity: string) =>
    capacity.trim() ? `${or(name)} (${capacity.trim()})` : or(name);
  return [
    `المطلوب: صياغة ${docType} كاملاً بالمعطيات التالية.`,
    `الطرف الأول: ${party(f.firstParty, f.firstCapacity)}`,
    `الطرف الثاني: ${party(f.secondParty, f.secondCapacity)}`,
    `موضوع العقد ونطاقه: ${or(f.subject)}`,
    `المقابل وطريقة الدفع: ${or(f.consideration)}`,
    `المدة: ${or(f.duration)}`,
    `القانون الحاكم والاختصاص: ${f.law.trim() || "القوانين السارية في دولة الإمارات العربية المتحدة والمحاكم المختصة"}`,
    f.extra.trim() ? `بنود وشروط خاصة: ${f.extra.trim()}` : "",
    "تعليمات: لا تخترع أسماء أو أرقاماً أو تواريخ أو مبالغ لم تُذكر أعلاه؛ اترك مكانها فراغاً بين قوسين مربعين. التزم بأسلوب مكتبي في الصياغة واستند إلى سوابق الأرشيف والتشريعات المسترجعة.",
  ]
    .filter(Boolean)
    .join("\n");
}

const field = "bg-slate-950 border-slate-800 text-white";

export function QuickContractForm({
  value,
  onChange,
}: {
  value: QuickContractFields;
  onChange: (next: QuickContractFields) => void;
}) {
  const id = useId();
  const set = (key: keyof QuickContractFields) => (v: string) => onChange({ ...value, [key]: v });
  const row = (key: keyof QuickContractFields, label: string, placeholder: string) => (
    <div className="space-y-1" key={key}>
      <label htmlFor={`${id}-${key}`} className="text-xs font-medium text-slate-300">{label}</label>
      <Input
        id={`${id}-${key}`}
        dir="auto"
        className={field}
        placeholder={placeholder}
        value={value[key]}
        onChange={(e) => set(key)(e.target.value)}
      />
    </div>
  );
  return (
    <div className="space-y-3 border border-slate-800 bg-slate-950/40 p-3" dir="rtl">
      <p className="text-xs leading-relaxed text-slate-400">
        املأ ما تعرفه فقط؛ ما تتركه فارغاً يُترك فراغاً في المسودة ولا يُخترع.
      </p>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {row("firstParty", "الطرف الأول", "الاسم الكامل أو اسم الشركة")}
        {row("firstCapacity", "صفته", "مؤجّر / مقدّم الخدمة / ...")}
        {row("secondParty", "الطرف الثاني", "الاسم الكامل أو اسم الشركة")}
        {row("secondCapacity", "صفته", "مستأجر / عميل / ...")}
      </div>
      {row("subject", "موضوع العقد", "مثال: إيجار مكتب في دبي، أو خدمات تسويق")}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {row("consideration", "المقابل وطريقة الدفع", "مثال: 120,000 درهم سنوياً على 4 دفعات")}
        {row("duration", "المدة", "مثال: سنة واحدة تبدأ من ...")}
      </div>
      {row("law", "القانون والاختصاص (اختياري)", "الافتراضي: قوانين الإمارات والمحاكم المختصة")}
      <div className="space-y-1">
        <label htmlFor={`${id}-extra`} className="text-xs font-medium text-slate-300">بنود خاصة (اختياري)</label>
        <Textarea
          id={`${id}-extra`}
          dir="auto"
          className={`${field} min-h-[80px] resize-none`}
          placeholder="أي شرط تريد إدراجه: غرامة تأخير، تجديد تلقائي، سرية..."
          value={value.extra}
          onChange={(e) => set("extra")(e.target.value)}
        />
      </div>
    </div>
  );
}
