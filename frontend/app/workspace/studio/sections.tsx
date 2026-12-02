"use client";

import { useState } from "react";
import characterRegistry from "@/lib/intelligent-office.json";
import type { Activity, Block, Comparison, Locale, Research } from "./data";

export type Translator = (en:string, ar:string)=>string;
export const characters = Object.values(characterRegistry).filter(character=>character.legacy_stages.length);

function ActivityOutput({entry,t}: {entry:Activity;t:Translator}) {
  const output=entry.output as {rows?:Research[]; checks?:{code:string;severity:string}[]; status?:string};
  if(entry.operation==="research"&&Array.isArray(output.rows)){
    return <div className="studio-profile-results">
      {output.rows.length===0&&<p>{t("Insufficient evidence","الأدلة غير كافية")}</p>}
      {output.rows.map(hit=><article key={hit.id}><h4 dir="auto">{hit.document_name}</h4>
        <p dir="auto">{hit.chunk_content}</p><small>{t("Page","صفحة")} {String(hit.passage.page)} · {hit.temporal_status}</small></article>)}
    </div>;
  }
  if(output&&Array.isArray(output.checks)){
    return <ul>{output.checks.map((item,index)=><li key={index}>{item.code.replaceAll("_"," ")} · {item.severity.replaceAll("_"," ")}</li>)}</ul>;
  }
  return <pre dir="auto">{JSON.stringify(entry.output,null,2)}</pre>;
}

export function Office({locale,active,onChoose,items,working,t}:{
  locale:Locale; active:string; onChoose:(id:string)=>void; items:Activity[]; working:string; t:Translator;
}){
  const member=characters.find(item=>item.id===active)??characters[0];
  const list=items.filter(item=>item.character===active);
  return <section className="studio-office" aria-label={t("The Legal Office","المكتب القانوني الذكي")}>
    <h2>{t("The Legal Office","المكتب القانوني الذكي")}</h2>
    <div className="studio-team">
      {characters.map(char=><button type="button" key={char.id} aria-pressed={active===char.id} onClick={()=>onChoose(char.id)}>
        {/* Local portraits need no optimizer or remote transformation. */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={char.portrait??undefined} width={92} height={104} alt=""/>
        <span lang="ar" dir="rtl">{char.name.ar}</span>
        <small>{working===char.id?t("Request active","الطلب قيد المعالجة"):items.some(i=>i.character===char.id&&i.status==="FINDINGS_AVAILABLE")?
          t("Findings available","نتائج متاحة"):t("No assignment","لا مهمة حالية")}</small>
      </button>)}
    </div>
    <div className="studio-profile">
      <h3 lang="ar" dir="rtl">{member.name.ar}</h3>
      <p>{member.role[locale]} · {member.personality[locale]}</p>
      <p className="studio-muted">{member.limitations[locale]}</p>
      {list.length>0&&<details open><summary>{t("Recorded activity","النشاط المسجّل")} ({list.length})</summary>
        {list.map((entry,i)=><details key={i}><summary>{entry.operation.replaceAll("_"," ")} · {entry.method.replaceAll("_"," ")} · {entry.status.replaceAll("_"," ")}</summary>
          <ActivityOutput entry={entry} t={t}/></details>)}
      </details>}
    </div>
  </section>;
}

export function VersionComparison({result,t}: {result:Comparison;t:Translator}) {
  return <section className="studio-comparison" aria-label={t("Version comparison","مقارنة الإصدارات")}>
    <h2>{t("Version comparison","مقارنة الإصدارات")}</h2>
    <p>{t("Application comparison","مقارنة داخل التطبيق")}{result.reordered&&" · "+t("Section order changed","تغيّر ترتيب الأقسام")}</p>
    {result.changes.length===0&&<p>{t("No content changes","لا تغييرات في المحتوى")}</p>}
    {result.changes.map(change=><article key={change.block}>
      <h3>{(change.after??change.before)?.label}</h3>
      <div className="studio-compare-grid">
        <div><h4>{t("Original","الأصل")}</h4><p dir={change.before?.direction}>{change.words.map(([op,old],i)=>op==="equal"?
        <span key={i}>{old}</span>:<del key={i}>{old}</del>)}</p>
        {change.before?.kind==="table"&&<pre>{JSON.stringify(change.before.rows,null,2)}</pre>}</div>
        <div><h4>{t("Revised","المعدّل")}</h4><p dir={change.after?.direction}>{change.words.map(([op,,next],i)=>op==="equal"?
        <span key={i}>{next}</span>:<ins key={i}>{next}</ins>)}</p>
        {change.after?.kind==="table"&&<pre>{JSON.stringify(change.after.rows,null,2)}</pre>}</div>
      </div>
    </article>)}
  </section>;
}

export function ResearchHits({rows,t,onAttach,onOCR}:{
  rows:Research[];t:Translator;onAttach:(item:Research,quote:string,stance:string)=>void;onOCR:(item:Research)=>void;
}){
  const [active,setActive]=useState<number>();
  const [quote,setQuote]=useState("");
  const [stance,setStance]=useState("context");
  return <div className="studio-hits">{rows.map(item=><article key={item.id}>
    <button type="button" aria-expanded={active===item.id} onClick={()=>{setActive(active===item.id?undefined:item.id);setQuote("");}}>{item.document_name}</button>
    <small>{String(item.passage.kind)} · {t("Page","صفحة")} {String(item.passage.page)} · {item.temporal_status}</small>
    {active===item.id&&<>
      <p dir="auto">{item.chunk_content}</p>
      {String(item.passage.extraction).startsWith("ocr")&&<button onClick={()=>onOCR(item)}>{t("Review OCR page","مراجعة صفحة OCR")}</button>}
      <label>{t("Exact passage","الاقتباس الحرفي")}<textarea aria-label={t("Exact passage","الاقتباس الحرفي")} maxLength={1200} value={quote} onChange={e=>setQuote(e.target.value)}/></label>
      <select aria-label={t("Evidence relationship","صلة الدليل")} value={stance} onChange={e=>setStance(e.target.value)}>
        <option value="context">{t("Context","سياق")}</option><option value="supports">{t("Supports","مؤيد")}</option>
        <option value="contrary">{t("Contrary","مخالف")}</option><option value="limiting">{t("Limiting","مقيّد")}</option></select>
      <button type="button" disabled={!quote} onClick={()=>onAttach(item,quote,stance)}>{t("Link to section","ربط بالقسم")}</button>
    </>}
  </article>)}</div>;
}

export function BlockPreview({block,t}: {block:Block;t:Translator}) {
  if(block.kind==="table") return <table dir={block.direction}><tbody>{block.rows.map((row,index)=>
    <tr key={index}>{row.map((cell,i)=><td key={i} dir="auto">{cell}</td>)}</tr>)}</tbody></table>;
  if(block.kind==="page_break") return <p className="studio-muted">{t("Page break","فاصل صفحة")}</p>;
  return <div dir="auto" className="studio-preview-text">{block.runs.length?block.runs.map((r,i)=>
    <span key={i} style={{fontWeight:r.bold?"bold":undefined,fontStyle:r.italic?"italic":undefined,
      textDecoration:r.underline||r.link?"underline":undefined}}>{r.text}</span>):block.text||t("Empty section","قسم فارغ")}</div>;
}
