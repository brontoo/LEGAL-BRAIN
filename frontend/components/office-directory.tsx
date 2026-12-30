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
  state?: "working" | "waiting" | "blocked" | "stale" | "idle";
  task?: string | null; since?: string | null; next_step?: string;
};

const stateWords: Record<string, readonly [string, string]> = {
  working: ["Working now", "يعمل الآن"],
  waiting: ["Waiting for you", "ينتظر موافقتك"],
  blocked: ["Behind", "متأخر"],
  stale: ["State not updated", "بيانات قديمة"],
  idle: ["Nothing open", "لا عمل مفتوح"],
};

const stepWords: Record<string, readonly [string, string]> = {
  approve: ["Approve or reject", "اعتماد أو رفض"],
  confirm_dates: ["Confirm the dates", "تأكيد المواعيد"],
  review_contract: ["Review the contract", "مراجعة العقد"],
  review_case: ["Review the case", "مراجعة الملف"],
  review_mail: ["Review the correspondence", "مراجعة المراسلة"],
  review_records: ["Review the records", "مراجعة السجلات"],
  open_sources: ["Open the sources", "فتح المصادر"],
  open_draft: ["Open the draft", "فتح المسودة"],
  open: ["Open the workflow", "افتح مسار العمل"],
};

const shorten = (text: string, size = 58) => (text.length > size ? text.slice(0, size) + "…" : text);

/** حالة العمل الحقيقية لكل اختصاصي — تأتي من قاعدة البيانات، ولا تُختلق. */
function useWorkStatus(detailed: boolean) {
  const [work, setWork] = useState<Record<string, AgentStatus>>({});
  const [loaded, setLoaded] = useState(DEMO_MODE);
  useEffect(() => {
    if (DEMO_MODE) return;
    const controller = new AbortController();
    fetch("/api/enterprise/office/status", { cache: "no-store", signal: controller.signal })
      .then(response => (response.ok ? response.json() : null))
      .then((payload: { agents?: AgentStatus[]; detailed?: boolean } | null) => {
        if (!payload?.agents) return;
        const canSee = detailed && Boolean(payload.detailed);
        // The shared anonymous identity gets state and counts only: titles and
        // samples are the owner's work, so they are dropped before they render.
        setWork(Object.fromEntries(payload.agents.map(item => [item.agent, canSee ? item
          : { ...item, task: null, samples: [] }])));
      })
      .catch(() => { /* no session: the directory stands on its own */ })
      .finally(() => setLoaded(true));
    return () => controller.abort();
  }, [detailed]);
  return { work, loaded };
}

export function OfficeDirectory({ employee, scoped }: { employee?: Employee; scoped: boolean }) {
  const t = useWords();
  const locale = useWorkspaceLocale();
  const keys = Object.keys(registry) as Employee[];
  const { work, loaded } = useWorkStatus(scoped);
  const [selected, setSelected] = useState<Employee | null>(null);
  const [focus, setFocus] = useState(false);
  const open = Object.values(work).reduce((total, item) => total + item.active, 0);
  const busy = keys.filter(key => work[key]);
  const shown = focus ? busy : keys;
  const waiting = Object.values(work).reduce((total, item) => total + (item.state === "waiting" ? item.active : 0), 0);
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
    <p className="lb-office-enter">
      <Link className="lb-office-focus" href="/office-3d">{t(["Walk the office", "جولة في المكتب"])}</Link>
    </p>
    {!loaded && <p className="lb-office-load">{t(["Reading the office state…", "جارٍ قراءة حالة المكتب…"])}</p>}
    {open > 0 && <div className="lb-office-strip">
      <p className="lb-office-load">
        {t([`${open} open work items across the office.`, `${open} عملاً مفتوحاً في المكتب.`])}
        {waiting > 0 && <b>{t([` · ${waiting} waiting for you`, ` · ${waiting} بانتظار موافقتك`])}</b>}
      </p>
      <button type="button" className="lb-office-focus" aria-pressed={focus} onClick={() => setFocus(!focus)}>
        {t(["Only working specialists", "الموظفون العاملون فقط"])}
      </button>
    </div>}
    <div className="lb-employee-grid">
      {shown.map(key => <button type="button" className="lb-employee" key={key}
        aria-label={registry[key].name[locale]} onClick={() => setSelected(key)}>
        <Portrait employee={key} size={120}/>
        <div><h2>{registry[key].name[locale]}</h2><p>{registry[key].role[locale]}</p>
          {work[key] && <div className="lb-employee-work">
            <span className="lb-state" data-state={work[key].state}>
              {!!work[key].active && <em>{`${work[key].active} · `}</em>}
              {t(stateWords[work[key].state ?? "idle"])}
            </span>
            {work[key].task && <small dir="auto" title={work[key].task}>{shorten(work[key].task)}</small>}
          </div>}
        </div><ChevronRight size={17} className="lb-arrow" aria-hidden/>
      </button>)}
    </div>
    {selected && <>
      <button type="button" className="lb-drawer-scrim" aria-label={t(["Close","إغلاق"])} onClick={() => setSelected(null)}/>
      <aside className="lb-drawer" role="dialog" aria-label={registry[selected].name[locale]}>
        <button type="button" className="lb-drawer-close" aria-label={t(["Close","إغلاق"])} onClick={() => setSelected(null)}>×</button>
        <Portrait employee={selected} size={96}/>
        <h2>{registry[selected].name[locale]}</h2>
        <p>{registry[selected].role[locale]}</p>
        {work[selected] ? <>
          <span className="lb-state" data-state={work[selected].state}>{t(stateWords[work[selected].state ?? "idle"])}</span>
          <dl className="lb-drawer-facts">
            <div><dt>{t(["Current task","المهمة الحالية"])}</dt><dd dir="auto">{work[selected].task ?? "—"}</dd></div>
            <div><dt>{t(["Open items","الأعمال المفتوحة"])}</dt><dd>{work[selected].active}</dd></div>
            {!!work[selected].blocked && <div><dt>{t(["Overdue","متأخر"])}</dt><dd>{work[selected].blocked}</dd></div>}
            <div><dt>{t(["Last update","آخر تحديث"])}</dt>
              <dd>{work[selected].since ? work[selected].since.slice(0, 16).replace("T", " ") : "—"}</dd></div>
            <div><dt>{t(["Next step","الخطوة التالية"])}</dt>
              <dd>{t(stepWords[work[selected].next_step ?? "open"])}</dd></div>
          </dl>
          {work[selected].samples.length > 1 && <ul className="lb-drawer-list">
            {work[selected].samples.slice(1).map(title => <li key={title} dir="auto">{title}</li>)}
          </ul>}
          <Link className="lb-button lb-button-dark" href={work[selected].link}>
            {t(stepWords[work[selected].next_step ?? "open"])}<ArrowUpRight size={16} className="lb-arrow" aria-hidden/>
          </Link>
        </> : <p>{t(["No open work for this specialist right now.","لا عمل مفتوحاً لهذا الاختصاصي الآن."])}</p>}
        <Link className="lb-textlink" href={"/office/"+selected}>{t(["Specialist page","صفحة الاختصاصي"])}</Link>
      </aside>
    </>}
  </div>;
}
