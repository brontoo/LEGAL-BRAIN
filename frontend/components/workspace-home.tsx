"use client";

import Image from "next/image";
import { LawyerAvatar } from "@/components/lawyer-figure";
import Link from "next/link";
import { ArrowUpRight, CalendarDays, ChevronRight, CircleHelp, FileText, ShieldCheck } from "lucide-react";
import { useEffect, useState, useSyncExternalStore, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { HubIcon, ModuleIcon } from "./site-nav";
import { useWords, useWorkspaceLocale } from "./workspace-locale";
import { hubs, modules, type ModuleId } from "@/lib/workspace-modules";
import { DEMO_MODE } from "@/lib/preview";
import registry from "@/lib/intelligent-office.json";

type Document = { id: string; title: string; kind: string; created_at: string };
type Source = { id: string; module: string; title: string; due: string | null; link: string };
type Briefing = { hearings: Source[]; notice: Source[]; expiries: Source[]; approvals: Source[] };
type HomeData = { documents: Document[] | null; briefing: Briefing | null };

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
    .sort((a,b)=>(a.due??"~").localeCompare(b.due??"~")).slice(0,3) : [];
  const reviews = data?.briefing?.approvals.slice(0,3) ?? [];
  const label = (id: ModuleId) => t(modules[id].name);
  const next = (href: string, children: ReactNode) =>
    <Link className="lb-textlink" href={href}>{children}<ChevronRight className="lb-arrow" size={15} aria-hidden /></Link>;

  let desk: ReactNode;
  if (DEMO_MODE) {
    desk = <div className="lb-desk-samples">
      <p>{t(["Public samples are read-only. Open a hub to inspect its example.","الأمثلة العامة للقراءة فقط. افتح محوراً لفحص نموذجه."])}</p>
      {(["library", "workspace", "operations"] as const).map(id =>
        <Link key={id} prefetch={false} href={"/"+id} className="lb-textlink">{label(id)}<ChevronRight size={14} className="lb-arrow" aria-hidden /></Link>)}
    </div>;
  } else if (!signedIn) {
    desk = <div className="lb-desk-state">
      <CircleHelp size={20} aria-hidden />
      <div>
        <p>{t(["Sign in to see recent documents, upcoming obligations and pending reviews.","سجّل الدخول لعرض المستندات الأخيرة والالتزامات المقبلة والمراجعات المعلقة."])}</p>
        <Link href="/login" className="lb-textlink">{t(["Sign in","تسجيل الدخول"])}<ChevronRight size={14} className="lb-arrow" aria-hidden /></Link>
      </div>
    </div>;
  } else if (!scoped) {
    desk = <div className="lb-desk-state">
      <CircleHelp size={20} aria-hidden />
      <div>
        <p>{t(["Choose an authorized entity to see your records.","اختر كياناً مصرحاً به لعرض سجلاتك."])}</p>
        {next("/foundation", t(["Choose scope","اختر نطاقاً"]))}
      </div>
    </div>;
  } else if (!data) {
    desk = <p className="lb-desk-empty" role="status">{t(["Loading your workspace…","جارٍ تحميل مساحة العمل…"])}</p>;
  } else {
    desk = <div className="lb-desk-grid">
      <div className="lb-desk-col">
        <h3><FileText size={17} aria-hidden />{t(["Recent documents","المستندات الأخيرة"])}</h3>
        {data.documents?.length ? <ul className="lb-register">{data.documents.slice(0,3).map(row=><li key={row.id}>
          <Link dir="auto" href={row.kind==="draft"?`/workspace?draft=${row.id}`:`/foundation?document=${row.id}`}>{row.title}</Link>
          <time dir="ltr" dateTime={row.created_at}>{row.created_at.slice(0,10)}</time>
        </li>)}</ul> : <p className="lb-desk-empty">{data.documents===null
          ? t(["Documents are unavailable in this scope.","المستندات غير متاحة في هذا النطاق."])
          : t(["No recent documents in this scope.","لا مستندات حديثة في هذا النطاق."])}</p>}
        <div className="lb-desk-more">{next("/foundation", t(["Open records","افتح السجلات"]))}</div>
      </div>
      <div className="lb-desk-col">
        <h3><CalendarDays size={17} aria-hidden />{t(["Upcoming obligations","الالتزامات المقبلة"])}</h3>
        {appointments.length ? <ul className="lb-register">{appointments.map(row=><li key={row.module+row.id}>
          <Link dir="auto" href={row.link}>{row.title}</Link>{row.due&&<time dir="ltr" dateTime={row.due}>{row.due}</time>}
        </li>)}</ul> : <p className="lb-desk-empty">{data.briefing===null
          ? t(["The briefing is unavailable in this scope.","الإحاطة غير متاحة في هذا النطاق."])
          : t(["No upcoming obligations in this briefing.","لا التزامات مقبلة في هذه الإحاطة."])}</p>}
        <div className="lb-desk-more">{next("/operations?view=calendar", t(["Open calendar","افتح التقويم"]))}</div>
      </div>
      <div className="lb-desk-col">
        <h3><ShieldCheck size={17} aria-hidden />{t(["Pending reviews","المراجعات المعلقة"])}</h3>
        {reviews.length ? <ul className="lb-register">{reviews.map(row=><li key={row.id}>
          <Link dir="auto" href={row.link}>{row.title}</Link>
        </li>)}</ul> : <p className="lb-desk-empty">{data.briefing===null
          ? t(["The review queue is unavailable in this scope.","قائمة المراجعات غير متاحة في هذا النطاق."])
          : t(["No pending reviews in this briefing.","لا مراجعات معلقة في هذه الإحاطة."])}</p>}
        <div className="lb-desk-more">{next("/foundation?view=approvals", t(["Open approvals","افتح الاعتمادات"]))}</div>
      </div>
    </div>;
  }

  const router = useRouter();
  const lastModule = useSyncExternalStore(
    () => () => {},
    () => { try { return window.localStorage.getItem("lb-last-module") ?? ""; } catch { return ""; } },
    () => "",
  );
  const [start, setStart] = useState("");
  const goStart = () => {
    const text = start.trim();
    if (!text) return;
    router.push("/workspace?start=" + encodeURIComponent(text.slice(0, 1500)));
  };

  return <div className="lb-home lb-home-v2">
    <section className="lb-welcome" aria-labelledby="welcome-title">
      <div className="lb-welcome-copy">
        <p className="lb-welcome-meta">
          <time dateTime={day}>{headline}</time>
          {signedIn && name && <><span aria-hidden>·</span><bdi>{name}</bdi></>}
        </p>
        <h1 id="welcome-title">{t(["Your legal work, in one place.","كل عملك القانوني، في مكان واحد."])}</h1>
        <p className="lb-welcome-lead">{t(["Start with a question, draft a document, or follow up on what needs you today.","ابدأ بسؤال، أو صُغ مستنداً، أو تابع ما ينتظرك اليوم."])}</p>
        {!DEMO_MODE && signedIn && <form
          aria-label={t(["Start a draft","ابدأ مسودة"])}
          onSubmit={(event) => { event.preventDefault(); goStart(); }}
          style={{ display: "grid", gap: "0.5rem", margin: "1rem 0" }}
        >
          <label htmlFor="home-start" style={{ fontWeight: 600 }}>{t(["What do you want to draft?","ماذا تريد أن تصيغ؟"])}</label>
          <textarea
            id="home-start"
            value={start}
            onChange={(event) => setStart(event.target.value)}
            onKeyDown={(event) => { if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) goStart(); }}
            rows={3}
            dir="auto"
            placeholder={t(["e.g. an office lease in Dubai between Ahmed and Company X, AED 120,000 a year","مثال: عقد إيجار مكتب في دبي بين أحمد وشركة س بـ 120 ألف درهم سنوياً"])}
            style={{ width: "100%", padding: "0.75rem", border: "1px solid currentColor", borderRadius: "0.5rem", background: "transparent", color: "inherit" }}
          />
          <button type="submit" className="lb-button lb-button-dark" disabled={!start.trim()} style={{ justifySelf: "start" }}>
            {t(["Start","ابدأ"])}
          </button>
        </form>}
        {!DEMO_MODE && signedIn && lastModule && lastModule !== "workspace" && lastModule in modules && <p>
          <Link href={"/" + lastModule} className="lb-button lb-button-quiet">
            {t(["Continue where you left off: ","تابع من حيث توقفت: "])}{t(modules[lastModule as ModuleId].name)}
          </Link>
        </p>}
        <div className="lb-welcome-actions">
          <Link href="/chat" className="lb-button lb-button-dark">
            <ModuleIcon module="chat" size={17} />{t(["Start with the assistant","ابدأ بالمساعد"])}
          </Link>
          <Link href="/workspace" className="lb-button lb-button-quiet">
            <ModuleIcon module="workspace" size={17} />{t(["Drafting studio","استوديو الصياغة"])}
          </Link>
        </div>
      </div>
      <div className="lb-welcome-figure" aria-hidden="true">
        <Image src="/workspace-library.webp" alt="" fill sizes="(max-width: 760px) 100vw, 340px" />
      </div>
    </section>

    <section className="lb-hubs" aria-labelledby="hubs-title">
      <div className="lb-hubs-head">
        <h2 id="hubs-title">{t(["Four hubs","أربعة محاور"])}</h2>
        <p>{t(["Each hub gathers only what belongs to it.","كل محور يجمع ما يخصه فقط."])}</p>
      </div>
      <div className="lb-hub-grid">
        {hubs.map(hub=><Link key={hub.id} href={"/"+hub.modules[0]} prefetch={false} className="lb-hub-card">
          <span className="lb-hub-card-icon"><HubIcon hub={hub.id} size={22} /></span>
          <span className="lb-hub-card-copy">
            <span className="lb-hub-card-name">{t(hub.name)}</span>
            <span className="lb-hub-card-desc">{t(hub.description)}</span>
          </span>
          <ArrowUpRight size={17} className="lb-arrow lb-hub-card-arrow" aria-hidden />
        </Link>)}
      </div>
    </section>

    <section className="lb-desk" aria-labelledby="desk-title">
      <div className="lb-desk-head">
        <h2 id="desk-title">{t(["What needs you","ما يحتاج انتباهك"])}</h2>
        <p>{t(["Due, recent and awaiting review.","المستحق والحديث وما ينتظر المراجعة."])}</p>
      </div>
      {desk}
    </section>

    <footer className="lb-home-footer">
      <div className="lb-office-strip">
        <div className="lb-home-portraits">
          {staff.slice(0,5).map(person=><Link href={"/office/"+person.id} key={person.id}
            aria-label={person.name[locale]} title={person.name[locale]}>
            <LawyerAvatar id={person.id} size={34} />
          </Link>)}
        </div>
        <p>{t(["Ten specialists for research, drafting, review and legal operations.","عشرة اختصاصيين للبحث والصياغة والمراجعة والعمليات القانونية."])}</p>
        {next("/office", t(["Meet the office","تعرّف على المكتب"]))}
      </div>
    </footer>
  </div>;
}
