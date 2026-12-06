"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Bell, Building2, CalendarDays, ChevronDown, ChevronRight, FilePenLine, Files,
  Globe2, House, LibraryBig, LogIn, Mail, Menu, MessagesSquare, PanelLeftClose,
  PanelLeftOpen, Scale, Search, Settings2, Table2, UsersRound, X,
} from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { changeWorkspaceLocale, useWords, useWorkspaceLocale } from "./workspace-locale";
import { DEMO_MODE } from "@/lib/preview";
import { isModule, modules, type ModuleId, type Words } from "@/lib/workspace-modules";

const icons = { Building2, CalendarDays, FilePenLine, Files, LibraryBig, Mail, MessagesSquare, Scale, Table2, UsersRound };
const groups = {
  workspace: ["Workspace", "مساحة العمل"],
  research: ["Legal intelligence", "المعرفة والصياغة"],
  management: ["Legal management", "الإدارة القانونية"],
  operations: ["Operations", "العمليات"],
} satisfies Record<string, Words>;

export function ModuleIcon({ module, size = 18 }: { module: ModuleId; size?: number }) {
  const Icon = icons[modules[module].icon];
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
  const current = activeModule ? modules[activeModule].name : route === "foundation" ? ["Workspace settings","إعدادات مساحة العمل"] as const :
    route === "login" ? ["Sign in","تسجيل الدخول"] as const : route === "credits" ? ["Credits","الإسناد والرخص"] as const : ["Overview","نظرة عامة"] as const;
  const label = words(["Primary navigation", "التنقل الرئيسي"]);
  const login = "/login?next=" + encodeURIComponent(pathname);
  const searchLabel = words(DEMO_MODE ? ["Search sample archive","ابحث في الأرشيف النموذجي"] : ["Search legal sources","ابحث في المراجع القانونية"]);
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
        {Object.entries(groups).map(([group, title])=><section key={group}>
          <h2>{words(title)}</h2>
          {group==="workspace"&&<Link href="/" className="lb-nav-link" title={words(["Overview","نظرة عامة"])}
            aria-current={pathname==="/"?"page":undefined} onClick={()=>setMobile(false)}>
            <House size={18} aria-hidden/><span>{words(["Overview","نظرة عامة"])}</span>
          </Link>}
          {(Object.keys(modules) as ModuleId[]).filter(id=>modules[id].group===group).map(id=>
            <Link key={id} href={"/"+id} prefetch={false} onClick={()=>setMobile(false)} className="lb-nav-link" title={words(modules[id].name)}
              aria-current={activeModule===id?"page":undefined}>
              <ModuleIcon module={id}/><span>{words(modules[id].name)}</span>
            </Link>)}
          {group==="research" && permissions.includes("knowledge.review") &&
            <Link href="/library?view=admin" prefetch={false} className="lb-subnav-link" onClick={()=>setMobile(false)}>
              {words(["Knowledge administration","إدارة المعرفة"])}
            </Link>}
          {group==="operations" && signedIn && [["calendar","Calendar","التقويم"],["my","My tasks","مهامي"],["requests","Internal requests","الطلبات الداخلية"]].map(([key,en,ar])=>
            <Link className="lb-subnav-link" key={key} href={`/operations?view=${key}`} onClick={()=>setMobile(false)}>{words([en,ar])}</Link>)}
        </section>)}
      </nav>
      <div className="lb-aside-footer">
        {!DEMO_MODE && <Link href={signedIn?"/foundation":login} prefetch={false} onClick={()=>setMobile(false)}
          className="lb-nav-link" title={signedIn?words(["Workspace settings","إعدادات مساحة العمل"]):words(["Sign in","تسجيل الدخول"])}>
          {signedIn?<Settings2 size={18}/>:<LogIn size={18}/>}<span>{signedIn?words(["Workspace settings","إعدادات مساحة العمل"]):words(["Sign in","تسجيل الدخول"])}</span>
        </Link>}
        <Link className="lb-credits" href="/credits" onClick={()=>setMobile(false)}>{words(["Credits and licences","الإسناد والرخص"])}</Link>
      </div>
    </aside>
    <div className="lb-body">
      <header className="lb-header">
        <div className="lb-header-location">
          <button type="button" className="lb-icon-button lb-mobile-toggle" ref={drawerToggle} aria-label={label}
            aria-expanded={mobile} aria-controls="workspace-navigation" onClick={()=>setMobile(!mobile)}><Menu size={22}/></button>
          <nav className="lb-breadcrumb" aria-label={words(["Breadcrumb","مسار التنقل"])}>
            <Link href="/">{words(["Workspace","مساحة العمل"])}</Link>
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
          </Link>:<Link className="lb-button lb-button-quiet lb-header-signin" href={login}>{words(["Sign in","تسجيل الدخول"])}</Link>)}
        </div>
      </header>
      <main className="lb-content" id="workspace-content" tabIndex={-1}>{children}</main>
    </div>
  </div>;
}
