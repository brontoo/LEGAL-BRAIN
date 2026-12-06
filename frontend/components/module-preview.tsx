"use client";

import { useState } from "react";
import Link from "next/link";
import { LockKeyhole, PanelTop } from "lucide-react";
import { ModuleIcon } from "./site-nav";
import { useWords } from "./workspace-locale";
import { DEMO_MODE } from "@/lib/preview";
import { publicSamples } from "@/lib/public-workspace-samples";
import { modules, type ModuleId } from "@/lib/workspace-modules";

export function ModulePreview({ module, unavailable }: { module: ModuleId; unavailable: boolean }) {
  const t = useWords();
  const [view,setView] = useState(0);
  const item = modules[module];
  const sample = DEMO_MODE ? publicSamples[module]?.[view] : undefined;
  return <div className="lb-page lb-explore">
    <header className="lb-page-head">
      <span className="lb-module-icon"><ModuleIcon module={module} size={22}/></span>
      <div><h1>{t(item.name)}</h1><p>{t(item.summary)}</p></div>
      {!DEMO_MODE && !unavailable && <Link className="lb-button lb-button-dark" href={"/login?next="+encodeURIComponent("/"+module)}>{t(["Open private workspace","افتح مساحة العمل الخاصة"])}</Link>}
      {DEMO_MODE && module==="library" && <Link className="lb-button lb-button-dark" href="/library?view=sample-archive">{t(["Search sample archive","ابحث في الأرشيف النموذجي"])}</Link>}
    </header>
    {!DEMO_MODE && unavailable && <p role="alert">{t(["The private workspace service is unavailable. Please reload later.",
      "خدمة مساحة العمل الخاصة غير متاحة. أعد تحميل الصفحة لاحقاً."])}</p>}
    <div className="lb-explore-grid">
      <section className="lb-panel lb-preview-surface">
        <nav className="lb-view-tabs" aria-label={t(["Module views","عروض الوحدة"])}>
          {item.views.map((title,index)=><button type="button" key={title[0]} aria-pressed={view===index} onClick={()=>setView(index)}>{t(title)}</button>)}
        </nav>
        {sample ? <div key={view} className="lb-panel lb-public-sample">
          <h2>{t(sample[0])}</h2>
          <details><summary>{t(["View sample details","اعرض تفاصيل النموذج"])}</summary><p>{t(sample[1])}</p></details>
        </div> : <div className="lb-preview-empty">
          <PanelTop size={30} aria-hidden/>
          <h2>{item.views[view] && t(item.views[view])}</h2>
          <p>{t(DEMO_MODE?["Open the module from the workspace navigation to try its sample.","افتح الوحدة من قائمة التنقل لتجربة النموذج."]:["This view uses records from your private workspace.","يستخدم هذا العرض سجلات مساحة العمل الخاصة."])}</p>
        </div>}
      </section>
      <aside className="lb-panel lb-preview-access">
        {DEMO_MODE?<PanelTop size={20} aria-hidden/>:<LockKeyhole size={20} aria-hidden/>}
        <h2>{t(DEMO_MODE?["Fictional examples","أمثلة خيالية"]:["Workspace access","الوصول إلى مساحة العمل"])}</h2>
        <p>{t(DEMO_MODE?["Use the tabs to inspect sample records. These examples are read-only.","استخدم علامات التبويب لفحص السجلات النموذجية. الأمثلة للقراءة فقط."]:["You can explore module navigation here. Records, document content and workflow actions require a verified session.","يمكنك استكشاف التنقل داخل الوحدة. تتطلب السجلات ومحتويات المستندات وإجراءات العمل جلسة محققة."])}</p>
      </aside>
    </div>
  </div>;
}
