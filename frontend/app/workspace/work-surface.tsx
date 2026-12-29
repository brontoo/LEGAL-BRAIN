"use client";

import { useState } from "react";
import { useWords } from "@/components/workspace-locale";
import Chat from "@/app/chat/chat";
import StudioWork from "./studio-page";

/**
 * تبويبا «اعمل»: الصياغة والمساعد في صفحة واحدة.
 * ============================================================================
 * ⚠️ **ولا يُفكّ أحدهما عند التبديل**: يُركَّب التبويب أول مرة يُفتح ثم يبقى
 *    مركَّباً ومخفياً. السبب أنّ محادثة المساعد تعيش في ذاكرة الصفحة (لا في
 *    الخادم)، وفكُّها عند التبديل يمحو المحاورة الجارية؛ وكذلك الاستوديو يحمل
 *    مسودّةً قيد الكتابة. الإخفاء بـ `hidden` يحفظ الحال، والتركيب المتأخر
 *    يمنع تحميل الاثنين معاً لمن جاء ليبحث فقط.
 */
type Tab = "studio" | "assistant";

export function WorkSurface({ initialTab }: { initialTab: Tab }) {
  const t = useWords();
  const [tab, setTab] = useState<Tab>(initialTab);
  const [mounted, setMounted] = useState<Record<Tab, boolean>>({
    studio: initialTab === "studio",
    assistant: initialTab === "assistant",
  });
  const tabs: { id: Tab; label: readonly [string, string] }[] = [
    { id: "studio", label: ["Drafting", "الصياغة"] },
    { id: "assistant", label: ["Assistant", "المساعد"] },
  ];
  function choose(next: Tab) {
    setTab(next);
    setMounted(prev => (prev[next] ? prev : { ...prev, [next]: true }));
  }
  return <>
    <nav className="lb-worktabs" aria-label={t(["Work sections", "أقسام العمل"])}>
      {tabs.map(item => <button key={item.id} type="button" aria-current={tab === item.id ? "page" : undefined}
        onClick={() => choose(item.id)}>{t(item.label)}</button>)}
    </nav>
    <div hidden={tab !== "studio"}>{mounted.studio && <StudioWork />}</div>
    <div hidden={tab !== "assistant"}>{mounted.assistant && <Chat embedded />}</div>
  </>;
}
