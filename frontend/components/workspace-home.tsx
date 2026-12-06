"use client";

import Image from "next/image";
import Link from "next/link";
import { ArrowUpRight, CalendarDays, ChevronRight, CircleHelp, FileText, ShieldCheck } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { ModuleIcon } from "./site-nav";
import { useWords, useWorkspaceLocale } from "./workspace-locale";
import { modules, type ModuleId } from "@/lib/workspace-modules";
import { DEMO_MODE } from "@/lib/preview";
import registry from "@/lib/intelligent-office.json";

type Document = { id: string; title: string; kind: string; created_at: string };
type Source = { id: string; module: string; title: string; due: string | null; link: string };
type Briefing = { hearings: Source[]; notice: Source[]; expiries: Source[]; approvals: Source[] };
type HomeData = { documents: Document[] | null; briefing: Briefing | null };

const actions = ["chat", "workspace", "library", "operations"] as const;
const preferences = ["contracts", "litigation", "corporate", "mail", "workpapers"] as const;
const staff = Object.values(registry);

async function read<T>(path: string, signal: AbortSignal): Promise<T | null> {
  try {
    const response = await fetch(path, { cache: "no-store", signal });
    return response.ok ? await response.json() as T : null;
  } catch {
    return null;
  }
}

export function WorkspaceHome({ signedIn, scoped, name }: { signedIn: boolean; scoped: boolean; name?: string }) {
  const locale = useWorkspaceLocale();
  const t = useWords();
  const [data, setData] = useState<HomeData>();
  const day = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Dubai", year:"numeric", month:"2-digit", day:"2-digit" }).format(new Date());
  const headline = new Intl.DateTimeFormat(locale==="en"?"en-GB":"ar-AE", { timeZone: "Asia/Dubai", weekday:"long", day:"numeric", month:"long" }).format(new Date());

  useEffect(() => {
    if (!scoped) return;
    let request: AbortController | undefined;
    const load = () => {
      request?.abort();
      if (document.visibilityState !== "visible") { setData(undefined); return; }
      const controller = new AbortController();
      request = controller;
      Promise.all([
        read<Document[]>("/api/enterprise/documents", controller.signal),
        read<Briefing>(`/api/enterprise/operations/briefing?day=${day}&zone=Asia%2FDubai`, controller.signal),
      ]).then(([documents, briefing]) => { if (!controller.signal.aborted) setData({documents, briefing}); });
    };
    load();
    const timer = window.setInterval(load, 30_000);
    document.addEventListener("visibilitychange", load);
    return () => { request?.abort(); window.clearInterval(timer); document.removeEventListener("visibilitychange", load); };
  }, [scoped, day]);

  const appointments = data?.briefing ? [...data.briefing.hearings, ...data.briefing.notice, ...data.briefing.expiries]
    .sort((a,b)=>(a.due??"~").localeCompare(b.due??"~")).slice(0,4) : [];
  const reviews = data?.briefing?.approvals.slice(0,3) ?? [];
  const label = (id: ModuleId) => t(modules[id].name);
  const empty = !signedIn ? t(["Sign in to see your authorized records.","سجّل الدخول للاطلاع على سجلاتك المصرح بها."]) :
    !scoped ? t(["Choose an authorized entity to see records.","اختر كيانًا مصرحًا به لعرض السجلات."]) :
    !data ? t(["Loading your workspace…","جارٍ تحميل مساحة العمل…"]) : undefined;
  const next = (href: string, children: ReactNode) => <Link className="lb-textlink" href={href}>{children}<ChevronRight className="lb-arrow" size={15} aria-hidden /></Link>;

  return <div className="lb-home">
    <section className="lb-hero">
      <div className="lb-hero-copy">
        <time dateTime={day}>{headline}</time>
        <h1>{t(["Legal workspace","مساحة العمل القانونية"])}</h1>
        <p>{signedIn && name ? <><bdi>{name}</bdi><span aria-hidden> · </span></> : null}{t(["Research, draft and manage your legal work.","ابحث وصُغ المستندات وأدر أعمالك القانونية."])}</p>
        <Link href="/chat" className="lb-button lb-button-cream"><ModuleIcon module="chat" size={16}/>{t(["Open Legal Assistant","افتح المساعد القانوني"])}<ChevronRight className="lb-arrow" size={15} aria-hidden /></Link>
      </div>
    </section>
    <section className="lb-quick-section" aria-labelledby="quick-actions">
      <div className="lb-section-title"><h2 id="quick-actions">{t(["Start working","ابدأ العمل"])}</h2>{next("/office", t(["Meet the legal office","تعرّف على المكتب القانوني"]))}</div>
      <div className="lb-quick-grid">
        {actions.map(id=><Link key={id} prefetch={false} href={"/"+id} className="lb-quick-link">
          <span className="lb-module-icon"><ModuleIcon module={id}/></span>
          <div><strong>{label(id)}</strong><p>{t(modules[id].summary)}</p></div>
          <ArrowUpRight size={16} className="lb-arrow lb-quick-arrow" aria-hidden/>
        </Link>)}
      </div>
    </section>
    <div className="lb-home-grid">
      <div className="lb-home-main">
        {DEMO_MODE ? <section className="lb-panel"><div className="lb-section-title"><h2>{t(["Explore sample work","استكشف أمثلة العمل"])}</h2></div>
          <ul className="lb-register">{(["library", "workspace", "operations"] as const).map(id=><li key={id}><Link href={"/"+id}>{label(id)}</Link></li>)}</ul>
        </section> : <>
        <section className="lb-panel">
          <div className="lb-section-title"><h2><FileText size={18}/>{t(["Recent documents","المستندات الأخيرة"])}</h2>{next("/foundation",t(["Open records","افتح السجلات"]))}</div>
          {data?.documents?.length ? <ul className="lb-register">{data.documents.slice(0,5).map(row=><li key={row.id}>
            <Link dir="auto" href={row.kind==="draft"?`/workspace?draft=${row.id}`:`/foundation?document=${row.id}`}>{row.title}</Link>
            <time dir="ltr" dateTime={row.created_at}>{row.created_at.slice(0,10)}</time>
          </li>)}</ul> : <p className="lb-empty">{empty ?? (data?.documents===null?t(["Documents are unavailable in this scope.","المستندات غير متاحة في هذا النطاق."]):t(["No recent documents in this scope.","لا مستندات حديثة في هذا النطاق."]))}</p>}
        </section>
        <section className="lb-panel">
          <div className="lb-section-title"><h2><CalendarDays size={18}/>{t(["Upcoming obligations","الالتزامات المقبلة"])}</h2>{next("/operations?view=calendar",t(["Open calendar","افتح التقويم"]))}</div>
          {appointments.length ? <ul className="lb-register">{appointments.map(row=><li key={row.module+row.id}>
            <Link dir="auto" href={row.link}>{row.title}</Link>{row.due&&<time dir="ltr" dateTime={row.due}>{row.due}</time>}
          </li>)}</ul> : <p className="lb-empty">{empty ?? (data?.briefing===null?t(["The briefing is unavailable in this scope.","الإحاطة غير متاحة في هذا النطاق."]):t(["No upcoming obligations in this briefing.","لا التزامات مقبلة في هذه الإحاطة."]))}</p>}
        </section>
        <section className="lb-panel">
          <div className="lb-section-title"><h2><ShieldCheck size={18}/>{t(["Pending reviews","المراجعات المعلقة"])}</h2>{next("/foundation?view=approvals",t(["Open approvals","افتح الاعتمادات"]))}</div>
          {reviews.length ? <ul className="lb-register">{reviews.map(row=><li key={row.id}><Link dir="auto" href={row.link}>{row.title}</Link></li>)}</ul> :
            <p className="lb-empty">{empty ?? (data?.briefing===null?t(["The review queue is unavailable in this scope.","قائمة المراجعات غير متاحة في هذا النطاق."]):t(["No pending reviews in this briefing.","لا مراجعات معلقة في هذه الإحاطة."]))}</p>}
        </section>
        </>}
      </div>
      <aside className="lb-home-side">
        <section className="lb-panel lb-team-panel">
          <div className="lb-section-title"><h2>{t(["Intelligent Law Office","مكتب المحاماة الذكي"])}</h2></div>
          <div className="lb-home-portraits">{staff.slice(0,5).map(person=><Link href={"/office/"+person.id} key={person.id} aria-label={person.name[locale]}>
            {person.portrait && <Image src={person.portrait} width={46} height={46} alt=""/>}
          </Link>)}</div>
          <p>{t(["Ten specialists for research, drafting, reviews and legal operations.","عشرة اختصاصيين للبحث والصياغة والمراجعة والعمليات القانونية."])}</p>
          {next("/office",t(["Browse the team","تصفّح الفريق"]))}
        </section>
        <section className="lb-panel lb-shortcuts">
          <div className="lb-section-title"><h2>{t(["Legal management","الإدارة القانونية"])}</h2></div>
          {preferences.map(id=><Link key={id} href={"/"+id} prefetch={false}><ModuleIcon module={id} size={17}/><span>{label(id)}</span><ChevronRight size={14} className="lb-arrow"/></Link>)}
        </section>
        {!DEMO_MODE && !scoped&&<div className="lb-access-note"><CircleHelp size={18} aria-hidden/><div>
          <strong>{t(signedIn?["Scope required","يلزم تحديد النطاق"]:["Direct workspace access","دخول مباشر إلى مساحة العمل"])}</strong>
          <p>{t(signedIn?["Choose an authorized entity to load your work.","اختر كيانًا مصرحًا به لتحميل أعمالك."]:["Explore the modules. Sign in when you need protected records.","استكشف الوحدات. سجّل الدخول عند الحاجة إلى السجلات المحمية."])}</p>
          {next(signedIn?"/foundation":"/login",t(signedIn?["Choose scope","اختر نطاقًا"]:["Sign in","سجّل الدخول"]))}
        </div></div>}
      </aside>
    </div>
  </div>;
}
