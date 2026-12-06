"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export type ArchiveFamily = {connector:string; label:string; family:string};
type ArchiveHit = {source_id:string; title:string; document_type:string|null};
type ArchiveResult = {rows:ArchiveHit[]; next:string|null};
type Original = {source_table:string; source_id:string; title:string; text:string; truncated:boolean};

const names: Record<string,[string,string]> = {
  legal_documents:["Legislation and case law","التشريعات والأحكام"],
  legal_drafts:["Historical drafting","الصياغات السابقة"],
  legal_contracts:["Contracts","العقود"],
  legal_notices:["Notices","الإخطارات"],
  legal_poa:["Powers of attorney","الوكالات"],
};

export function OwnedArchive({families,english}:{families:ArchiveFamily[];english:boolean}) {
  const t = (en:string,ar:string) => english?en:ar;
  const [selected, setSelected] = useState(0);
  const [term, setTerm] = useState("");
  const [search, setSearch] = useState({term:"", after:"0"});
  const [result, setResult] = useState<ArchiveResult>();
  const [record, setRecord] = useState<string>();
  const [original, setOriginal] = useState<Original>();
  const [error, setError] = useState(false);
  const scope = families[selected] ?? families[0];
  const endpoint = "/api/enterprise/knowledge/owned-archive/" + scope.connector + "/" + scope.family;

  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({q:search.term,after:search.after});
    async function load() {
      try {
        const response = await fetch(endpoint+"?"+params,{signal:controller.signal,cache:"no-store"});
        if (!response.ok) throw new Error();
        const data:ArchiveResult = await response.json();
        if (!controller.signal.aborted) setResult(data);
      } catch {
        if (!controller.signal.aborted) {setResult(undefined);setError(true);}
      }
    }
    function refresh() {
      if (document.hidden) {
        setResult(undefined);
        setRecord(undefined);
        setOriginal(undefined);
      } else void load();
    }
    refresh();
    document.addEventListener("visibilitychange",refresh);
    return () => {controller.abort();document.removeEventListener("visibilitychange",refresh);};
  }, [endpoint,search]);

  useEffect(() => {
    if (!record) return;
    const controller = new AbortController();
    fetch(endpoint+"/"+record,{signal:controller.signal,cache:"no-store"}).then(async response=>{
      if (!response.ok) throw new Error();
      const data:Original = await response.json();
      if (!controller.signal.aborted) setOriginal(data);
    }).catch(()=>{if(!controller.signal.aborted){setOriginal(undefined);setError(true);}});
    return ()=>controller.abort();
  }, [endpoint,record]);

  function run(term:string,after="0") {
    setRecord(undefined);setOriginal(undefined);setResult(undefined);setError(false);
    setSearch({term,after});
  }

  return <section className="lb-panel" aria-label={t("Original private archive","الأرشيف الخاص الأصلي")}>
    <h2>{t("Original private archive","الأرشيف الخاص الأصلي")}</h2>
    <p>{t("Original records are available for private reading. Verify their authority before relying on them.",
      "السجلات الأصلية للقراءة الخاصة. تحقّق من حجيتها قبل الاعتماد عليها.")}</p>
    <form className="kh-filters" onSubmit={(event:FormEvent)=>{event.preventDefault();run(term);}}>
      <label>{t("Collection","المجموعة")}<select value={selected} onChange={event=>{setSelected(Number(event.target.value));run(term);}}>
        {families.map((entry,index)=><option value={index} key={entry.connector+entry.family}>
          {entry.label} · {names[entry.family]?.[english?0:1] ?? entry.family}
        </option>)}</select></label>
      <label className="kh-query">{t("Search originals","ابحث في السجلات الأصلية")}<Input value={term} maxLength={400} onChange={event=>setTerm(event.target.value)}/></label>
      <Button type="submit">{t("Search","بحث")}</Button>
    </form>
    {error && <p role="alert">{t("The original archive is unavailable or access has changed.","الأرشيف الأصلي غير متاح أو تغيّر الإذن.")}</p>}
    {result?.rows.length===0 && <p role="status">{t("No matching records","لا توجد سجلات مطابقة")}</p>}
    <ul className="lb-register">{result?.rows.map(row=><li key={row.source_id}>
      <button type="button" className="lb-textlink" dir="auto" onClick={()=>{setError(false);setOriginal(undefined);setRecord(row.source_id);}}>{row.title}</button>
      <bdi>{row.source_id}</bdi>
    </li>)}</ul>
    {result?.next&&<Button variant="outline" onClick={()=>run(search.term,result.next!)}>{t("Next page","الصفحة التالية")}</Button>}
    {original&&<article className="lb-panel">
      <h3 dir="auto">{original.title}</h3><bdi>{original.source_table}:{original.source_id}</bdi>
      <p dir="auto" className="whitespace-pre-wrap">{original.text}</p>
      {original.truncated && <p>{t("Excerpt of a longer original record.","مقتطف من سجل أصلي أطول.")}</p>}
    </article>}
  </section>;
}
