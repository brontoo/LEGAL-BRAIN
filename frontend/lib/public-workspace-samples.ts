import type { ModuleId, Words } from "./workspace-modules";

// Bilingual examples written for the public workspace. These never use customer records.
type Sample = readonly [name: Words, detail: Words];

export const publicSamples: Partial<Record<ModuleId, readonly Sample[]>> = {
  library: [
    [["Fictional legal research note", "مذكرة بحث قانوني خيالية"], ["An example of recording a research question and listing the sources still to check.", "مثال لتسجيل سؤال بحثي وحصر المصادر التي تحتاج إلى مراجعة."]],
    [["Example source record", "نموذج سجل مصدر"], ["A fictional reference with a title, date and source type. It is not a legal authority.", "مرجع خيالي يتضمن عنوانًا وتاريخًا ونوع مصدر. لا يشكّل سندًا قانونيًا."]],
    [["Example publication queue", "نموذج قائمة النشر"], ["An exhibition-only entry showing how an item can wait for a source review.", "عنصر للعرض يوضح كيف يمكن أن ينتظر السجل مراجعة المصدر."]],
  ],
  contracts: [
    [["Fictional office services agreement", "اتفاقية خدمات مكتبية خيالية"], ["The sample register records the agreement type, parties and review status.", "يوضح السجل النموذجي نوع الاتفاقية والأطراف وحالة المراجعة."]],
    [["Monthly service report", "تقرير الخدمة الشهري"], ["An example of an obligation linked to the fictional services agreement.", "مثال لالتزام مرتبط باتفاقية الخدمات الخيالية."]],
    [["Example renewal review", "نموذج مراجعة التجديد"], ["Set aside a review date ahead of a fictional renewal window.", "مثال لتحديد موعد مراجعة قبل انتهاء فترة تجديد خيالية."]],
  ],
  litigation: [
    [["Fictional delivery dispute", "نزاع توريد خيالي"], ["The sample case records the parties, issues and current stage.", "يسجل الملف النموذجي الأطراف والمسائل والمرحلة الحالية."]],
    [["Sample procedural chronology", "تسلسل إجرائي نموذجي"], ["Example entries organize a filing, a response and the next step.", "ترتب القيود النموذجية الإيداع والرد والخطوة التالية."]],
    [["Fictional directions hearing", "جلسة توجيهية خيالية"], ["A sample calendar entry. It carries no official hearing date.", "قيد تقويمي للعرض دون موعد جلسة رسمي."]],
  ],
  corporate: [
    [["Fictional Cedar Services", "شركة خدمات الأرز الخيالية"], ["An example entity profile with entity type and registry information.", "نموذج لملف كيان يتضمن نوعه وبيانات تسجيله."]],
    [["Example licence and appointment records", "نماذج سجلات الرخص والتعيينات"], ["Sample entries distinguish the licence expiry from the appointment review date.", "تميز القيود النموذجية تاريخ انتهاء الرخصة عن تاريخ مراجعة التعيين."]],
    [["Sample governance transaction", "معاملة حوكمة نموذجية"], ["A fictional proposed amendment awaiting document review.", "تعديل خيالي مقترح ينتظر مراجعة المستندات."]],
  ],
  mail: [
    [["Fictional request for documents", "طلب مستندات خيالي"], ["This example shows how correspondence can be linked to a matter.", "يوضح المثال كيف يمكن ربط المراسلات بمسألة."]],
    [["Sample correspondence follow-up", "متابعة مراسلات نموذجية"], ["An example of linking a response task to a fictional message.", "مثال لربط مهمة الرد برسالة خيالية."]],
    [["Sample reply for review", "رد نموذجي للمراجعة"], ["Fictional text for inspection. Outbound delivery is unavailable.", "نص خيالي للفحص. الإرسال الخارجي غير متاح."]],
  ],
  workpapers: [
    [["Fictional legal fee register", "سجل أتعاب قانونية خيالي"], ["Sample data shows the matter, currency and review status fields.", "يوضح النموذج حقول المسألة والعملة وحالة المراجعة."]],
    [["Example document checklist", "قائمة مستندات نموذجية"], ["A fictional workpaper for tracking supplied and missing items.", "ورقة عمل خيالية لمتابعة العناصر الواردة والناقصة."]],
    [["Sample workbook mapping", "نموذج مطابقة أعمدة المصنف"], ["Example columns map to title, status and reference. Uploads are unavailable here.", "ترتبط الأعمدة النموذجية بالعنوان والحالة والمرجع. رفع الملفات غير متاح هنا."]],
  ],
  operations: [
    [["Example obligations calendar", "تقويم التزامات نموذجي"], ["An illustrative internal milestone, separate from statutory deadlines.", "مثال لموعد داخلي مستقل عن المواعيد القانونية."]],
    [["Fictional document review task", "مهمة مراجعة مستند خيالية"], ["An example task records the owner and intended review date.", "توضح المهمة النموذجية حقلي المسؤول وتاريخ المراجعة."]],
    [["Sample contract review request", "طلب مراجعة عقد نموذجي"], ["A fictional request shows the intake category and priority.", "يوضح الطلب الخيالي فئة الاستلام والأولوية."]],
    [["Example internal reminder", "تذكير داخلي نموذجي"], ["An illustrative reminder entry. No message was sent.", "قيد تذكير للعرض دون إرسال أي رسالة."]],
  ],
};
