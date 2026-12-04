"use client";

import { useState } from "react";
import Link from "next/link";
import { LockKeyhole, PanelTop } from "lucide-react";
import { ModuleIcon } from "./site-nav";
import { useWords } from "./workspace-locale";
import { modules, type ModuleId } from "@/lib/workspace-modules";

export function ModulePreview({ module }: { module: ModuleId }) {
  const t = useWords();
  const [view,setView] = useState(0);
  const item = modules[module];
  return <div className="lb-page lb-explore">
    <header className="lb-page-head">
      <span className="lb-module-icon"><ModuleIcon module={module} size={22}/></span>
      <div><h1>{t(item.name)}</h1><p>{t(item.summary)}</p></div>
      <Link className="lb-button lb-button-dark" href={"/login?next="+encodeURIComponent("/"+module)}>{t(["Sign in","تسجيل الدخول"])}</Link>
    </header>
    <div className="lb-explore-grid">
      <section className="lb-panel lb-preview-surface">
        <nav className="lb-view-tabs" aria-label={t(["Module views","عروض الوحدة"])}>
          {item.views.map((title,index)=><button type="button" key={title[0]} aria-pressed={view===index} onClick={()=>setView(index)}>{t(title)}</button>)}
        </nav>
        <div className="lb-preview-empty">
          <PanelTop size={30} aria-hidden/>
          <h2>{item.views[view] && t(item.views[view])}</h2>
          <p>{t(["Sign in to open this view with your authorized workspace records.","سجّل الدخول لفتح هذا العرض بسجلات مساحة العمل المصرح بها."])}</p>
        </div>
      </section>
      <aside className="lb-panel lb-preview-access">
        <LockKeyhole size={20} aria-hidden/>
        <h2>{t(["Workspace access","الوصول إلى مساحة العمل"])}</h2>
        <p>{t(["You can explore module navigation here. Records, document content and workflow actions require a verified session.","يمكنك استكشاف التنقل داخل الوحدة. تتطلب السجلات ومحتويات المستندات وإجراءات العمل جلسة محققة."])}</p>
      </aside>
    </div>
  </div>;
}
