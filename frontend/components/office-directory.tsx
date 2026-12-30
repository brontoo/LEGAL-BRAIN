"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowUpRight, ChevronRight, FileCheck2 } from "lucide-react";
import { DEMO_MODE } from "@/lib/preview";
import registry from "@/lib/intelligent-office.json";
import { useWords, useWorkspaceLocale } from "./workspace-locale";
import { LawyerAvatar } from "./lawyer-figure";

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
  return <LawyerAvatar id={employee} size={size} className="lb-staff-portrait" />;
}

type AgentStatus = {
  agent: string; active: number; next_due: string | null; samples: string[]; link: string;
  blocked?: number; stale?: boolean; last_update?: string | null;
};

/** حالة العمل الحقيقية لكل اختصاصي — تأتي من قاعدة البيانات، ولا تُختلق. */
function useWorkStatus() {
  const [work, setWork] = useState<Record<string, AgentStatus>>({});
  useEffect(() => {
    if (DEMO_MODE) return;
    const controller = new AbortController();
    fetch("/api/enterprise/office/status", { cache: "no-store", signal: controller.signal })
      .then(response => (response.ok ? response.json() : null))
      .then((payload: { agents?: AgentStatus[] } | null) => {
        if (!payload?.agents) return;
        setWork(Object.fromEntries(payload.agents.map(item => [item.agent, item])));
      })
      .catch(() => { /* no session: the directory stands on its own */ });
    return () => controller.abort();
  }, []);
  return work;
}

export function OfficeDirectory({ employee, scoped }: { employee?: Employee; scoped: boolean }) {
  const t = useWords();
  const locale = useWorkspaceLocale();
  const keys = Object.keys(registry) as Employee[];
  const work = useWorkStatus();
  const open = Object.values(work).reduce((total, item) => total + item.active, 0);
  if (employee) {
    const member = registry[employee];
    return <div className="lb-page lb-office">
      <Link href="/office" className="lb-textlink">{t(["All specialists","جميع الاختصاصيين"])}<ChevronRight className="lb-arrow" size={14}/></Link>
      <div className="lb-office-profile">
        <section className="lb-panel lb-profile-person">
          <Portrait employee={employee} size={260} />
          <h1>{member.name[locale]}</h1>
          <p>{member.role[locale]}</p>
        </section>
        <div className="lb-office-notes">
          <section className="lb-panel"><h2>{t(["Responsibilities","المسؤوليات"])}</h2><p>{member.review_responsibilities[locale]}</p>
            <p>{member.personality[locale]}</p><p>{member.limitations[locale]}</p>
            <ul className="lb-capabilities">{member.operations.map(operation=><li key={operation}>{t(capabilityNames[operation])}</li>)}</ul></section>
          <section className="lb-panel"><h2><FileCheck2 size={20}/>{t(["Assignments and review","المهام والمراجعة"])}</h2>
            <p>{t(DEMO_MODE?["Explore a fictional example in this specialist’s workspace.","استكشف مثالًا خياليًا في مساحة عمل هذا الاختصاصي."]:scoped?["Open the authorized workflow to delegate an assignment and inspect its results and source evidence.","افتح مسار العمل المصرح به لإسناد مهمة وفحص نتائجها وأدلتها."]:
              ["Delegation and results are available in the private workspace.","تتوفر المهام والنتائج في مساحة العمل الخاصة."])}</p>
            <Link className="lb-button lb-button-dark" href={DEMO_MODE||scoped?assignments[employee]:"/login?next="+encodeURIComponent(assignments[employee])}>
              {t(DEMO_MODE?["Open sample workspace","افتح مساحة العمل النموذجية"]:scoped?["Open operational workspace","افتح مساحة التشغيل"]:["Open private workspace","افتح مساحة العمل الخاصة"])}<ArrowUpRight size={16} className="lb-arrow" aria-hidden/>
            </Link>
          </section>
        </div>
      </div>
    </div>;
  }
  return <div className="lb-page lb-office">
    <header className="lb-page-head"><div><h1>{t(["Intelligent Law Office","مكتب المحاماة الذكي"])}</h1>
      <p>{t(["Find a specialist and open their authorized legal workflow.","اختر اختصاصيًا وافتح مسار عمله القانوني المصرح به."])}</p></div></header>
    {open > 0 && <p className="lb-office-load">
      {t([`${open} open work items across the office.`, `${open} عملاً مفتوحاً في المكتب.`])}
    </p>}
    <div className="lb-employee-grid">
      {keys.map(key => <Link href={"/office/"+key} className="lb-employee" key={key}>
        <Portrait employee={key} size={120}/><div><h2>{registry[key].name[locale]}</h2><p>{registry[key].role[locale]}</p>
          {work[key] && <div className="lb-employee-work">
            <span>{t([`${work[key].active} open`, `${work[key].active} عمل مفتوح`])}
              {!!work[key].blocked && t([` · ${work[key].blocked} overdue`, ` · ${work[key].blocked} متأخر`])}
              {work[key].stale && t([" · stale", " · بيانات قديمة"])}
            </span>
            {work[key].samples.slice(0, 2).map(title => <small key={title} dir="auto" title={title}>
              {title.length > 58 ? title.slice(0, 58) + "…" : title}
            </small>)}
          </div>}
        </div><ChevronRight size={17} className="lb-arrow" aria-hidden/>
      </Link>)}
    </div>
  </div>;
}
