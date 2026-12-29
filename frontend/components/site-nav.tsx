"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Bell, Building2, CalendarDays, ChevronDown, ChevronRight, FilePenLine, Files,
  Globe2, House, LibraryBig, Mail, Menu, MessagesSquare, PanelLeftClose,
  PanelLeftOpen, Scale, Search, Settings2, Table2, UsersRound, X,
} from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { changeWorkspaceLocale, useWords, useWorkspaceLocale } from "./workspace-locale";
import { DEMO_MODE } from "@/lib/preview";
import { hubForModule, hubs, isModule, modules, type HubId, type ModuleId, type Words } from "@/lib/workspace-modules";

const icons = { Building2, CalendarDays, FilePenLine, Files, LibraryBig, Mail, MessagesSquare, Scale, Table2, UsersRound };

/** Contextual operations links only while the operations hub is open. */
const operationViews = [
  { key: "calendar", label: ["Calendar", "التقويم"] },
  { key: "my", label: ["My tasks", "مهامي"] },
  { key: "requests", label: ["Internal requests", "الطلبات الداخلية"] },
] as const satisfies readonly { key: string; label: Words }[];

export function ModuleIcon({ module, size = 18 }: { module: ModuleId; size?: number }) {
  const Icon = icons[modules[module].icon];
  return <Icon size={size} aria-hidden />;
}

/** Hub icons are declared once in the module map and resolved here. */
export function HubIcon({ hub, size = 20 }: { hub: HubId; size?: number }) {
  const meta = hubs.find(item => item.id === hub);
  const Icon = icons[(meta?.icon ?? "MessagesSquare") as keyof typeof icons];
  return <Icon size={size} aria-hidden />;
}

type ShellProps = {
  children: ReactNode;
  signedIn: boolean;
  scopeName?: string;
  name?: string;
  permissions: string[];
};

export function WorkspaceShell({ children, signedIn, scopeName, name, permissions }: ShellProps) {
  const pathname = usePathname();
  const [compact, setCompact] = useState(false);
  const [mobile, setMobile] = useState(false);
  const drawerToggle = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!mobile) return;
    function close(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      setMobile(false);
      drawerToggle.current?.focus();
    }
    document.addEventListener("keydown", close);
    return () => document.removeEventListener("keydown", close);
  }, [mobile]);
  const locale = useWorkspaceLocale();
  const words = useWords();
  const route = pathname.split("/")[1];
  const viewed = route==="explore" ? pathname.split("/")[2] : route;
  const activeModule = isModule(viewed) ? viewed : undefined;
  const activeHub = activeModule ? hubForModule(activeModule) : undefined;
  useEffect(() => {
    if (activeModule && !DEMO_MODE) {
      try { window.localStorage.setItem("lb-last-module", activeModule); } catch { /* storage unavailable */ }
    }
  }, [activeModule]);
  const activeHubMeta = activeHub ? hubs.find(hub => hub.id === activeHub) : undefined;
  const current: Words = activeModule ? modules[activeModule].name :
    route === "foundation" ? ["Workspace settings","إعدادات مساحة العمل"] as const :
    route === "login" ? ["Sign in","تسجيل الدخول"] as const :
    route === "credits" ? ["Credits","الإسناد والرخص"] as const : ["Overview","نظرة عامة"] as const;
  const label = words(["Primary navigation", "التنقل الرئيسي"]);
  const searchLabel = words(DEMO_MODE ? ["Search sample archive","ابحث في الأرشيف النموذجي"] : ["Search legal sources","ابحث في المراجع القانونية"]);
  const overview = words(["Overview","نظرة عامة"]);
  const hubListLabel = words(["Work hubs","محاور العمل"]);

  return <div className="lb-frame" data-compact={compact} data-mobile={mobile}>
    <a href="#workspace-content" className="lb-skip">{words(["Skip to content","انتقل إلى المحتوى"])}</a>
    {mobile && <button type="button" className="lb-overlay" aria-label={words(["Close navigation","أغلق التنقل"])} onClick={()=>setMobile(false)}/>}
    <aside className="lb-sidebar" id="workspace-navigation" aria-label={label}>
      <div className="lb-brand">
        <Link href="/" onClick={()=>setMobile(false)} aria-label="LEGAL BRAIN">
          <span className="lb-mark"><Scale size={21} aria-hidden /></span>
          <span className="lb-brand-name" dir="ltr">LEGAL <b>BRAIN</b></span>
        </Link>
        <button type="button" className="lb-icon-button lb-desktop-toggle" onClick={()=>setCompact(!compact)}
          aria-label={compact?words(["Expand navigation","وسّع التنقل"]):words(["Collapse navigation","اطوِ التنقل"])}
          aria-controls="workspace-navigation" aria-expanded={!compact}>
          {compact?<PanelLeftOpen size={17}/>:<PanelLeftClose size={17}/>}
        </button>
        <button type="button" className="lb-icon-button lb-mobile-toggle" onClick={()=>setMobile(false)}
          aria-label={words(["Close navigation","أغلق التنقل"])}><X size={19}/></button>
      </div>
      <nav className="lb-nav" aria-label={label}>
        <Link href="/" className="lb-nav-link lb-nav-home" aria-label={overview}
          aria-current={pathname==="/"?"page":undefined} onClick={()=>setMobile(false)}>
          <House size={18} aria-hidden/><span>{overview}</span>
        </Link>
        <ul className="lb-hub-list" aria-label={hubListLabel}>
          {hubs.map(hub=>{
            const active = activeHub===hub.id;
            const first = hub.modules[0];
            return <li key={hub.id} className="lb-hub">
              <Link href={"/"+first} prefetch={false} onClick={()=>setMobile(false)}
                className={active?"lb-hub-link lb-hub-link-active":"lb-hub-link"} aria-label={words(hub.name)}
                aria-describedby={`hub-desc-${hub.id}`} aria-current={pathname===`/${first}`?"page":undefined}
                title={`${words(hub.name)} — ${words(hub.description)}`}>
                <span className="lb-hub-icon"><HubIcon hub={hub.id} size={19}/></span>
                <span className="lb-hub-copy">
                  <span className="lb-hub-name">{words(hub.name)}</span>
                  <span className="lb-hub-desc" id={`hub-desc-${hub.id}`}>{words(hub.description)}</span>
                </span>
              </Link>
              {active && <div className="lb-hub-sub">
                <span className="lb-hub-subtitle">{words(["In this hub","داخل المحور"])}</span>
                {(hub.modules as readonly ModuleId[]).map(id=><Link key={id} href={"/"+id} prefetch={false} onClick={()=>setMobile(false)}
                  className="lb-hub-sublink" aria-current={activeModule===id?"page":undefined}>
                  <ModuleIcon module={id} size={16}/><span>{words(modules[id].name)}</span>
                </Link>)}
                {hub.id==="work" && <Link href="/workspace?tab=assistant" prefetch={false} onClick={()=>setMobile(false)}
                  className="lb-hub-sublink">
                  <MessagesSquare size={16}/><span>{words(["Assistant","المساعد"])}</span>
                </Link>}
                {hub.id==="research" && permissions.includes("knowledge.review") &&
                  <Link href="/library?view=admin" prefetch={false} onClick={()=>setMobile(false)} className="lb-hub-sublink lb-hub-sublink-quiet">
                    <Settings2 size={15} aria-hidden/><span>{words(["Knowledge administration","إدارة المعرفة"])}</span>
                  </Link>}
                {hub.id==="operations" && signedIn && <>
                  <span className="lb-hub-subtitle">{words(["Shortcuts","اختصارات"])}</span>
                  {operationViews.map(item=><Link key={item.key} href={`/operations?view=${item.key}`} prefetch={false}
                    onClick={()=>setMobile(false)} className="lb-hub-sublink lb-hub-sublink-quiet">
                    <span className="lb-hub-dot" aria-hidden /><span>{words(item.label)}</span>
                  </Link>)}
                </>}
              </div>}
            </li>;
          })}
        </ul>
      </nav>
      <div className="lb-aside-footer">
        {!DEMO_MODE && signedIn && <Link href="/foundation" prefetch={false} onClick={()=>setMobile(false)}
          className="lb-nav-link" title={words(["Workspace settings","إعدادات مساحة العمل"])}
          aria-label={words(["Workspace settings","إعدادات مساحة العمل"])}>
          <Settings2 size={18}/><span>{words(["Workspace settings","إعدادات مساحة العمل"])}</span>
        </Link>}
        <Link href="/office" prefetch={false} onClick={()=>setMobile(false)}
          className="lb-nav-link" title={words(["The team","الفريق"])}
          aria-label={words(["The team","الفريق"])}>
          <UsersRound size={18}/><span>{words(["The team","الفريق"])}</span>
        </Link>
        <Link className="lb-credits" href="/credits" onClick={()=>setMobile(false)}
          aria-label={words(["Credits and licences","الإسناد والرخص"])}>{words(["Credits and licences","الإسناد والرخص"])}</Link>
      </div>
    </aside>
    <div className="lb-body">
      <header className="lb-header">
        <div className="lb-header-location">
          <button type="button" className="lb-icon-button lb-mobile-toggle" ref={drawerToggle} aria-label={label}
            aria-expanded={mobile} aria-controls="workspace-navigation" onClick={()=>setMobile(!mobile)}><Menu size={22}/></button>
          <nav className="lb-breadcrumb" aria-label={words(["Breadcrumb","مسار التنقل"])}>
            <Link href="/">{words(["Workspace","مساحة العمل"])}</Link>
            {activeHubMeta && <>
              <ChevronRight size={14} aria-hidden className="lb-arrow"/>
              <Link href={"/"+activeHubMeta.modules[0]} prefetch={false}>{words(activeHubMeta.name)}</Link>
            </>}
            <ChevronRight size={14} aria-hidden className="lb-arrow"/>
            <span aria-current="page">{words(current)}</span>
          </nav>
        </div>
        <div className="lb-header-tools">
          <Link href={DEMO_MODE?"/library?view=sample-archive":"/library?focus=search"} className="lb-header-search" prefetch={false} aria-label={searchLabel}>
            <Search size={18} aria-hidden/><span>{searchLabel}</span>
          </Link>
          <button type="button" className="lb-icon-button lb-language-button" aria-label={locale==="ar"?"Switch to English":"التبديل إلى العربية"}
            onClick={()=>changeWorkspaceLocale(locale==="ar"?"en":"ar")}><Globe2 size={18} aria-hidden/><span>{locale==="ar"?"EN":"ع"}</span></button>
          {signedIn && <Link href="/operations?view=notifications" prefetch={false} className="lb-icon-button" aria-label={words(["Notifications","الإشعارات"])}><Bell size={19} aria-hidden/></Link>}
          {!DEMO_MODE && (signedIn?<Link href="/foundation" className="lb-identity" title={scopeName ?? words(["Choose scope","اختر النطاق"])}>
            <span className="lb-avatar" aria-hidden>{name?.trim().slice(0,2) || "LB"}</span><span className="lb-scope-name" dir="auto">{scopeName ?? words(["Choose scope","اختر النطاق"])}</span><ChevronDown size={13} aria-hidden/>
          </Link>:null)}
        </div>
      </header>
      <main className="lb-content" id="workspace-content" tabIndex={-1}>{children}</main>
    </div>
  </div>;
}
