"use client";

import Image from "next/image";
import Link from "next/link";
import { ArrowUpRight, ChevronRight, FileCheck2 } from "lucide-react";
import { DEMO_MODE } from "@/lib/preview";
import registry from "@/lib/intelligent-office.json";
import { useWords, useWorkspaceLocale } from "./workspace-locale";

const assignments: Record<keyof typeof registry, string> = {
  library: "/library",
  drafter: "/workspace",
  inspector: "/workspace?office=inspector",
  polisher: "/workspace?office=polisher",
  sealer: "/workspace?office=sealer",
  contract_counsel: "/contracts?view=office",
  litigation_strategist: "/litigation?view=office",
  mail_courier: "/mail?view=office",
  corporate_records_officer: "/corporate?view=office",
  deadline_controller: "/operations?office=deadline_controller",
};
const capabilityNames: Record<string, readonly [string,string]> = {
  research:["Legal research","البحث القانوني"],outline:["Document outlines","هياكل المستندات"],
  clause_compare:["Compare clauses","مقارنة البنود"],verify:["Evidence verification","التحقق من الأدلة"],
  opposing_review:["Opposing review","المراجعة من منظور الخصم"],contract_review:["Contract consistency","اتساق العقود"],
  language:["Language review","المراجعة اللغوية"],quality:["Quality checks","فحص الجودة"],
  contract_extract:["Extract contract terms","استخراج شروط العقد"],contract_legal_review:["Contract legal review","المراجعة القانونية للعقد"],
  contract_comparison:["Compare contract versions","مقارنة إصدارات العقد"],opponent_analysis:["Opposing arguments","تحليل حجج الخصم"],
  judgment_analysis:["Review judgments","مراجعة الأحكام"],mail_classify:["Classify mail","تصنيف البريد"],
  mail_action_candidates:["Suggest follow-ups","اقتراح إجراءات المتابعة"],mail_reply_template:["Draft reply templates","صياغة قوالب الرد"],
  governance_consistency:["Review governance records","مراجعة سجلات الحوكمة"],governance_extract:["Extract corporate information","استخراج بيانات الشركات"],
  workpaper_register_query:["Query workpaper registers","البحث في سجلات أوراق العمل"],operations_briefing:["Operations briefing","إحاطة العمليات"],
  deadline_conflicts:["Scheduling conflicts","تعارض المواعيد"],overdue_tasks:["Overdue work","المهام المتأخرة"],
  review_candidates:["Deadline candidates","المواعيد المرشحة"],pending_approvals:["Pending approvals","الاعتمادات المعلقة"],
  notice_periods:["Notice periods","فترات الإخطار"],renewal_review:["Renewal review","مراجعة التجديدات"],reminder_status:["Reminder status","حالة التذكيرات"],
};
export type Employee = keyof typeof registry;

function Portrait({ employee, size }: { employee: Employee; size: number }) {
  const member = registry[employee];
  return member.portrait ? <Image src={member.portrait} width={size} height={size} alt={member.name.ar} /> :
    <span className="lb-staff-initial" style={{maxWidth:size}} aria-hidden>{member.name.ar.split(" ").map(part=>part[0]).join("")}</span>;
}

export function OfficeDirectory({ employee, scoped }: { employee?: Employee; scoped: boolean }) {
  const t = useWords();
  const locale = useWorkspaceLocale();
  const keys = Object.keys(registry) as Employee[];
  if (employee) {
    const member = registry[employee];
    return <div className="lb-page lb-office">
      <Link href="/office" className="lb-textlink">{t(["All specialists","جميع الاختصاصيين"])}<ChevronRight className="lb-arrow" size={14}/></Link>
      <div className="lb-office-profile">
        <section className="lb-panel lb-profile-person">
          <Portrait employee={employee} size={260} />
          <h1>{member.name[locale]}</h1>
          <p>{member.role[locale]}</p>
          {"portrait_status" in member && member.portrait_status === "temporary" && <small>{t(["Temporary portrait","صورة مؤقتة"])}</small>}
        </section>
        <div className="lb-office-notes">
          <section className="lb-panel"><h2>{t(["Responsibilities","المسؤوليات"])}</h2><p>{member.review_responsibilities[locale]}</p>
            <p>{member.personality[locale]}</p><p>{member.limitations[locale]}</p>
            <ul className="lb-capabilities">{member.operations.map(operation=><li key={operation}>{t(capabilityNames[operation])}</li>)}</ul></section>
          <section className="lb-panel"><h2><FileCheck2 size={20}/>{t(["Assignments and review","المهام والمراجعة"])}</h2>
            <p>{t(DEMO_MODE?["Explore a fictional example in this specialist’s workspace.","استكشف مثالًا خياليًا في مساحة عمل هذا الاختصاصي."]:scoped?["Open the authorized workflow to delegate an assignment and inspect its results and source evidence.","افتح مسار العمل المصرح به لإسناد مهمة وفحص نتائجها وأدلتها."]:
              ["Sign in to delegate assignments and inspect authorized results.","سجّل الدخول لإسناد المهام وفحص النتائج المصرح بها."])}</p>
            <Link className="lb-button lb-button-dark" href={DEMO_MODE||scoped?assignments[employee]:"/login?next="+encodeURIComponent(assignments[employee])}>
              {t(DEMO_MODE?["Open sample workspace","افتح مساحة العمل النموذجية"]:scoped?["Open operational workspace","افتح مساحة التشغيل"]:["Sign in to assign work","سجّل الدخول لإسناد العمل"])}<ArrowUpRight size={16} className="lb-arrow" aria-hidden/>
            </Link>
          </section>
        </div>
      </div>
    </div>;
  }
  return <div className="lb-page lb-office">
    <header className="lb-page-head"><div><h1>{t(["Intelligent Law Office","مكتب المحاماة الذكي"])}</h1>
      <p>{t(["Find a specialist and open their authorized legal workflow.","اختر اختصاصيًا وافتح مسار عمله القانوني المصرح به."])}</p></div></header>
    <div className="lb-employee-grid">
      {keys.map(key => <Link href={"/office/"+key} className="lb-employee" key={key}>
        <Portrait employee={key} size={120}/><div><h2>{registry[key].name[locale]}</h2><p>{registry[key].role[locale]}</p></div><ChevronRight size={17} className="lb-arrow" aria-hidden/>
      </Link>)}
    </div>
  </div>;
}
