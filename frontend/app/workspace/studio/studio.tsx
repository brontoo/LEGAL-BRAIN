"use client";

import { useWorkspaceLocale } from "@/components/workspace-locale";

import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { BookOpen, Check, ChevronsUpDown, Download, FileText, Focus, History, LayoutPanelLeft, PenLine, Plus, Search, ShieldCheck, Users } from "lucide-react";
import { BlockEditor } from "./editor";
import { BlockPreview, characters, Office, ResearchHits, VersionComparison } from "./sections";
import { api, emptyBlock, studio } from "./data";
import { useMembers } from "@/lib/use-members";
import type { Activity, Anchor, Block, Candidate, Catalog, Comparison, Details, Draft, DraftRecord, Intake,
  Language, Locale, OCR, Research, Style, Version, WorkItem } from "./data";
import "./studio.css";

const intakeFields=[
  ["objective","Drafting objective","هدف الصياغة"],["represented","Represented party","الطرف المُمثّل"],
  ["opponent","Opposing party","الطرف المقابل"],["company","Legal entity","الشركة أو الكيان"],
  ["matter_reference","Matter reference","مرجع الملف"],["jurisdiction","Jurisdiction","الاختصاص"],
  ["court","Court or authority","المحكمة أو الجهة"],["stage","Procedural stage","المرحلة الإجرائية"],
  ["relevant_date","Relevant date","التاريخ ذو الصلة"],["amount","Claim or contract amount","قيمة المطالبة أو العقد"],
  ["position","Legal position and relief","الموقف والطلبات"],["facts","Known facts","الوقائع المعلومة"],
  ["disputes","Disputed facts","الوقائع المتنازع عليها"],["instructions","Specific instructions","تعليمات خاصة"],
  ["style","Preferred style","الأسلوب المفضّل"],["registration","Registration details","بيانات التسجيل"],
  ["address","Address","العنوان"],["signatory","Signatory","الموقّع"],
  ["asset_or_property","Property or asset","العقار أو الأصل"],["agreement_reference","Agreement reference","مرجع الاتفاقية"],
];
const intents=[
  ["draft","Draft or rewrite professionally","صياغة أو إعادة كتابة مهنية"],
  ["strengthen","Strengthen argument","تقوية الحجة"],["terminology","Improve legal terminology","تحسين المصطلحات"],
  ["simplify","Simplify","تبسيط"],["expand","Expand reasoning","توسيع التعليل"],
  ["shorten","Shorten","اختصار"],["deduplicate","Remove repetition","حذف التكرار"],
  ["correct","Check inconsistencies","مراجعة التناقضات"],["arabic","Translate into Arabic","ترجمة إلى العربية"],
  ["english","Translate into English","ترجمة إلى الإنجليزية"],["bilingual","Write bilingual text","صياغة ثنائية اللغة"],
];
const ops:Record<string,[string,string]>={research:["Search authorized sources","بحث المصادر المصرّح بها"],
  outline:["Inspect document outline","معاينة الهيكل"],verify:["Verify linked evidence","تحقق الأدلة المرتبطة"],
  opposing_review:["Challenge this draft","مراجعة من منظور الخصم"],language:["Check language","تدقيق اللغة"],
  contract_review:["Analyze contract clauses","تحليل بنود العقد"],
  quality:["Run quality checklist","تشغيل قائمة الجودة"],clause_compare:["Compare clause variant","مقارنة صيغة بند"]};
const reports:Record<string,string>={facts:"inspector", citations:"inspector",review:"inspector",language:"polisher",
  authority:"inspector",claims:"inspector",deadlines:"inspector",rules:"inspector",revision:"drafter",briefing:"sealer"};
type Matter = {id:string; title:string};
type AttachmentDoc = {id:string; title:string; kind:string};
type OCRState = {source:Research; record:OCR; text:string; reason:string};
type Proposal = {text:string; before:string; selection:string; block:string; version:string; session_id?:string; intent:string};
type User = {user_id:string};
type View = "editor" | "office";

const entryEmpty=(category:string):WorkItem=>({category,text:"",status:"candidate"});

/*
 * ============================================================================
 * سطح «استوديو الصياغة» الواحد: النموذج الموجّه هو خطوة البداية داخله.
 * ============================================================================
 *
 * ⚠️ **ولماذا يُرسم المدخل خارج `<section className="studio">`؟**
 * لأن `studio.css` تُصفّر عناصر النموذج بقواعد **غير مطبَّقة في طبقة** (unlayered)
 * مثل `.studio button {…}` و`.studio h3 {…}`، وهي تتقدّم على أدوات Tailwind
 * المطبَّقة في `@layer utilities`. فلو وُضع النموذج داخل `.studio` لَفَقَد زرُّه
 * الأساسي لونه وضاقت عناوين لوحاته. ولذلك يُعرض بين ترويسة الاستوديو وجسمه،
 * فيبقى أول شيء بعد عنوان الصفحة، ويحتفظ بمظهره المشترك (`components/ui`).
 */
export type StudioGeneratedDraft = {text:string; docType:string; facts:string};
/**
 * نتيجة التسليم: `opened` فُتحت المسودّة، `failed` تعذّر، و`cancelled` رفض
 * المحامي التخلّي عن تعديلات غير محفوظة في مسودّةٍ مفتوحة (السؤال نفسه في `open`).
 */
export type StudioHandOff = (generated: StudioGeneratedDraft)=>Promise<"opened"|"failed"|"cancelled">;
export type StudioEntry = (handOff: StudioHandOff, ready: boolean)=>ReactNode;

/*
 * الأنواع الأربعة في النموذج الموجّه تُقابل أنواع الاستوديو المعتمدة.
 * و«إنذار قانوني» يُطابق `notice` بالاسم في الكتالوج، فلا يحتاج مدخلاً هنا.
 */
const guidedTypes:Record<string,string>={
  "لائحة دعوى تجارية":"claim", "إنذار قانوني":"notice",
  "وكالة قانونية خاصة":"power_of_attorney", "مذكرة دفاع":"defence",
};

/**
 * تقسيم نصّ التوليد إلى مقاطع بحجم `Block.text` (٣٨٠٠ حرف) — حدّ الخادم.
 * والقطع عند آخر سطر قبل الحدّ، ثم عند آخر فراغ، وإلا عند الحدّ نفسه.
 */
type ContractPick={id:string;reference:string;title:string;state:string};

function ContractLink({t,document,version,disabled}:{t:(en:string,ar:string)=>string;document:string;version:string;disabled:boolean}) {
  const [items,setItems]=useState<ContractPick[]|null>(null);
  const [query,setQuery]=useState("");
  const [contract,setContract]=useState("");
  const [status,setStatus]=useState<"idle"|"working"|"done"|"failed">("idle");
  const [message,setMessage]=useState("");
  useEffect(()=>{
    let live=true;
    const timer=window.setTimeout(()=>{
      api<{rows:ContractPick[]}>("/api/enterprise/clm/contracts?q="+encodeURIComponent(query))
        .then(data=>{if(live)setItems(data.rows);}).catch(()=>{if(live)setItems([]);});
    },query?300:0);
    return()=>{live=false;window.clearTimeout(timer);};
  },[query]);
  async function link(){
    if(!contract||disabled||status==="working")return;
    setStatus("working");setMessage("");
    try{
      const detail=await api<{revision:number}>("/api/enterprise/clm/contracts/"+contract);
      await api("/api/enterprise/clm/contracts/"+contract+"/versions",
        {revision:detail.revision,document,version,origin:"studio",notes:""});
      setStatus("done");
    }catch(reason){setStatus("failed");setMessage(reason instanceof Error?reason.message:"operation_unavailable");}
  }
  return <details className="studio-export"><summary><FileText size={15}/>{t("Link to a contract","ربط بعقد")}</summary>
    <p>{t("Links this exact saved version as the working version of a contract in contract management.","يربط هذا الإصدار المحفوظ تحديداً بعقد في إدارة العقود كنسخة عمل.")}</p>
    <label>{t("Search contracts","بحث في العقود")}<input value={query} onChange={e=>setQuery(e.target.value)}/></label>
    <label>{t("Contract","العقد")}<select value={contract} onChange={e=>{setContract(e.target.value);setStatus("idle");}}>
      <option value="">{items===null?t("Loading…","جارٍ التحميل…"):t("Choose a contract","اختر عقداً")}</option>
      {items?.map(item=><option key={item.id} value={item.id}>{item.reference} · {item.title}</option>)}</select></label>
    <button disabled={disabled||!contract||status==="working"} onClick={()=>void link()}>
      {status==="working"?t("Working…","قيد التنفيذ…"):t("Link version","ربط الإصدار")}</button>
    {disabled&&<p>{t("Save your edits first, and open the current version.","احفظ تعديلاتك أولاً وافتح الإصدار الحالي.")}</p>}
    {status==="done"&&<p role="status">{t("Linked. Open the contract to continue.","تم الربط. افتح العقد للمتابعة.")} <a href="/contracts">{t("Contracts","العقود")}</a></p>}
    {status==="failed"&&<p role="alert">{t("Could not link","تعذّر الربط")} · {message}</p>}
  </details>;
}

function generatedBlocks(text:string,label:string):Block[]{
  const chunks:string[]=[];
  let rest=text.trim();
  while(rest){
    if(rest.length<=3800){chunks.push(rest);break;}
    let cut=rest.lastIndexOf("\n",3800);
    if(cut<1)cut=rest.lastIndexOf(" ",3800);
    if(cut<1)cut=3800;
    chunks.push(rest.slice(0,cut));
    rest=rest.slice(cut).replace(/^\s+/,"");
  }
  if(!chunks.length)chunks.push("");
  if(chunks.length>40)throw new Error("document_too_large");
  return chunks.map((chunk,index)=>({...emptyBlock(label+(chunks.length>1?" · "+(index+1):""),"auto"),
    text:chunk.trimEnd()}));
}

export function Studio({entry}: {entry?: StudioEntry}) {
  const [locale,setLocale]=useState<Locale>(useWorkspaceLocale());
  const t=(en:string,ar:string)=>locale==="ar"?ar:en;
  const [catalog,setCatalog]=useState<Catalog>();
  const [user,setUser]=useState<User>();
  const [documents,setDocuments]=useState<DraftRecord[]>([]);
  const [details,setDetails]=useState<Details>();
  const [draft,setDraft]=useState<Draft>();
  const [selected,setSelected]=useState("");
  const [selection,setSelection]=useState("");
  const [title,setTitle]=useState("");
  const [type,setType]=useState("defence");
  const [language,setLanguage]=useState<Language>("ar");
  const [newIntake,setNewIntake]=useState<Intake>({});
  const [newOpen,setNewOpen]=useState(false);
  const [view,setView]=useState<View>("editor");
  const [focus,setFocus]=useState(false);
  const [side,setSide]=useState<"research"|"review"|"workpaper">("research");
  const [rightOpen,setRightOpen]=useState(true);
  const [leftOpen,setLeftOpen]=useState(true);
  const [officePanel,setOfficePanel]=useState(false);
  const [member,setMember]=useState("library");
  const [activity,setActivity]=useState<Activity[]>([]);
  const [working,setWorking]=useState("");
  const [operation,setOperation]=useState("research");
  const [query,setQuery]=useState("");
  const [jurisdiction,setJurisdiction]=useState("");
  const [asOf,setAsOf]=useState("");
  const [category,setCategory]=useState("");
  const [hits,setHits]=useState<Research[]>([]);
  const [hasSearch,setHasSearch]=useState(false);
  const [report,setReport]=useState<Activity>();
  const [comparison,setComparison]=useState<Comparison>();
  const [beforeVersion,setBeforeVersion]=useState("");
  const [revisionName,setRevisionName]=useState("");
  const [revisionSummary,setRevisionSummary]=useState("");
  const [feedback,setFeedback]=useState("");
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [intent,setIntent]=useState("draft");
  const [proposal,setProposal]=useState<Proposal>();
  const [editGeneration,setEditGeneration]=useState(false);
  const [reviewer,setReviewer]=useState("");
  const [style,setStyle]=useState<Style|null>();
  const [workItem,setWorkItem]=useState<WorkItem>(entryEmpty("fact"));
  const [note,setNote]=useState("");
  const [attach,setAttach]=useState("");
  const [attachmentDocs,setAttachmentDocs]=useState<AttachmentDoc[]>([]);
  const [attachmentVersions,setAttachmentVersions]=useState<{id:string;sequence:number;filename:string}[]>([]);
  const [matters,setMatters]=useState<Matter[]>([]);
  const [matter,setMatter]=useState("");
  const [ocr,setOCR]=useState<OCRState>();
  const [sectionKey,setSectionKey]=useState(0);
  const [initialFailure,setInitialFailure]=useState("");
  // حجزٌ يمنع تكرار التسليم من النموذج الموجّه أثناء إنشاء المسودّة.
  // مرجعٌ لا حالة: القيمة تُقرأ وتُكتب داخل المعالج بلا حاجة لإعادة رسم،
  // وضغطتان متتاليتان قبل إعادة الرسم كانتا تُنشئان مسودّتين.
  const adopting=useRef(false);
  const epoch=useRef(0);
  const pending=useRef(false);
  const generation=useRef<AbortController|null>(null);
  const current=details?.current;
  const reviewers=useMembers();
  const block=draft?.blocks.find(item=>item.id===selected);
  const dirty=!!draft&&!!current&&JSON.stringify(draft)!==JSON.stringify(current.payload);
  const historical=!!details?.history.length&&details.history[0].id!==current?.id;
  const ready=details?.approvals.some(item=>item.status==="approved"&&!!item.reviewer);

  useEffect(()=>{
    const signal=new AbortController();
    Promise.all([api<Catalog>(studio+"/catalog",undefined,signal.signal),api<DraftRecord[]>(studio+"/documents",undefined,signal.signal),
      api<User>("/api/enterprise/session",undefined,signal.signal)])
      .then(async ([kit,list,me])=>{
        setCatalog(kit);setDocuments(list);setUser(me);
        const params=new URLSearchParams(window.location.search);
        const employee=params.get("office");
        if(employee && ["library","drafter","inspector","polisher","sealer"].includes(employee)) {
          setOfficePanel(true);
          setMember(employee);
        }
        const target=params.get("draft")??params.get("litigationDraft")??params.get("contractDraft");
        if(!target||!list.some(item=>item.id===target))return;
        const value=await api<Details>(studio+"/documents/"+target,undefined,signal.signal);
        setDetails(value);setDraft(value.current.payload);setSelected(value.current.payload.blocks[0]?.id??"");
      })
      .catch((reason:Error)=>{if(!signal.signal.aborted)setInitialFailure(reason.message);});
    api<Matter[]>("/api/enterprise/matters",undefined,signal.signal).then(setMatters).catch(()=>{});
    return ()=>{signal.abort();generation.current?.abort();};
  },[]);

  function clearSensitive(){
    epoch.current+=1;
    generation.current?.abort();
    setDetails(undefined);setDraft(undefined);setProposal(undefined);setActivity([]);setReport(undefined);
    setComparison(undefined);setHits([]);setOCR(undefined);setHasSearch(false);setWorking("");
  }

  useEffect(()=>{
    const doc=details?.document.id, version=current?.id;
    if(!doc||!version) return;
    const ctrl=new AbortController();
    const check=()=>{
      api<Details>(studio+"/documents/"+doc+"?version="+version,undefined,ctrl.signal).catch(()=>{
        if(ctrl.signal.aborted) return;
        epoch.current+=1;generation.current?.abort();
        setDraft(undefined);setDetails(undefined);setProposal(undefined);setHits([]);setActivity([]);
        setReport(undefined);setComparison(undefined);setOCR(undefined);setError("access_changed");
      });
    };
    const timer=window.setInterval(check,10000);
    window.addEventListener("focus",check);
    return ()=>{ctrl.abort();window.clearInterval(timer);window.removeEventListener("focus",check);};
  },[details?.document.id,current?.id]);

  useEffect(()=>{
    if(!hits.length&&!proposal?.session_id&&!ocr)return;
    const ctrl=new AbortController();
    const vet=async()=>{
      const requests=hits.map(hit=>api<{source:{current_version_id:string}}>(
        "/api/enterprise/knowledge/documents/"+hit.document_id,undefined,ctrl.signal).then(row=>{
        if(row.source.current_version_id!==hit.version_id)throw new Error("access_changed");
      }));
      if(ocr)requests.push(api(studio+"/ocr/"+ocr.source.document_id+"/"+ocr.record.page+"?version="+ocr.record.version,
        undefined,ctrl.signal).then(()=>{}));
      if(proposal?.session_id)requests.push(api(studio+"/candidates/"+proposal.session_id,undefined,ctrl.signal).then(()=>{}));
      try {await Promise.all(requests);}
      catch {
        if(ctrl.signal.aborted)return;
        epoch.current+=1;generation.current?.abort();setActivity([]);setHits([]);setOCR(undefined);
        setReport(undefined);setProposal(undefined);setHasSearch(false);setError("access_changed");
      }
    };
    const timer=window.setInterval(()=>{void vet();},10000);
    window.addEventListener("focus",vet);
    document.addEventListener("visibilitychange",vet);
    return ()=>{ctrl.abort();window.clearInterval(timer);window.removeEventListener("focus",vet);
      document.removeEventListener("visibilitychange",vet);};
  },[hits,ocr,proposal?.session_id]);

  function load(value:Details){
    setDetails(value);setDraft(value.current.payload);setSelection("");
    setSelected(value.current.payload.blocks.some(item=>item.id===selected)?selected:value.current.payload.blocks[0]?.id??"");
    setSectionKey(key=>key+1);
    setRevisionName("");setRevisionSummary("");
  }
  function showError(reason: unknown){
    setError(reason instanceof Error?reason.message:"operation_failed");
    if(reason instanceof Error&&["record_unavailable","session_required","permission_denied","401","403","404"].includes(reason.message))
      clearSensitive();
  }
  async function refresh(doc:string,version?:string) {
    const target=studio+"/documents/"+doc+(version?"?version="+version:"");
    const value=await api<Details>(target);
    load(value);
    return value;
  }
  async function open(doc:string,version?:string){
    if(dirty&&!window.confirm(t("Discard your unsaved edits?","تجاهل التعديلات غير المحفوظة؟")))return;
    setError("");setFeedback("");clearSensitive();
    try {await refresh(doc,version);}catch(reason){showError(reason);}
  }
  async function start(){
    setBusy(true);setError("");
    try{
      const result=await api<{document:DraftRecord}>(studio+"/documents",{title,document_type:type,language,
        intake:Object.fromEntries(Object.entries(newIntake).filter(([,value])=>value))});
      clearSensitive();
      await refresh(result.document.id);
      setDocuments(list=>[result.document,...list]);setNewOpen(false);setTitle("");setNewIntake({});
    }catch(reason){showError(reason);}finally{setBusy(false);}
  }
  /*
   * تسليم نصّ التوليد إلى المحرّر — **بالواجهات الموجودة نفسها** التي يستعملها
   * «مستند جديد» و«حفظ الإصدار» أدناه، بلا مسار خادم جديد:
   *   ١) `POST /studio/documents` ينشئ المستند ويُعيد إصداره الأول (قالبه).
   *   ٢) `POST /studio/documents/{id}/versions` يكتب النصّ المولّد مكان القالب.
   * ثم يُحمَّل المستند في المحرّر كما لو فُتح من قائمة المستندات.
   */
  async function adoptGenerated(generated:StudioGeneratedDraft):Promise<"opened"|"failed"|"cancelled">{
    if(!catalog||adopting.current)return "failed";
    // كـ`open` أدناه: لا يُسقط نصّاً كتبه المحامي بلا سؤال.
    if(dirty&&!window.confirm(t("Discard your unsaved edits?","تجاهل التعديلات غير المحفوظة؟")))return "cancelled";
    const kind=catalog.types.find(item=>item.ar===generated.docType)?.id
      ??guidedTypes[generated.docType]??catalog.types[0]?.id;
    if(!kind){setError("template_unavailable");return "failed";}
    adopting.current=true;setError("");setFeedback("");
    try{
      // التقسيم قبل أي كتابة خادم: نصٌّ يتجاوز ٤٠ مقطعاً يُرفض هنا، فلا يبقى
      // مستندٌ منشأ بلا نصّ إذا رفضه الخادم لاحقاً.
      const blocks=generatedBlocks(generated.text,generated.docType);
      const created=await api<{document:DraftRecord;current:Version}>(studio+"/documents",{title:generated.docType,
        document_type:kind,language:"ar",intake:{facts:generated.facts.slice(0,3800)}});
      const next:Draft={...created.current.payload,blocks};
      await api(studio+"/documents/"+created.document.id+"/versions",{base:created.current.id,
        base_digest:created.current.digest,name:t("Generated draft","المسودّة المولّدة"),summary:"",draft:next});
      clearSensitive();
      await refresh(created.document.id);
      // «فتح في المحرّر» يعني عرض المحرّر — لا مكتبٍ قانونيٍّ فُتح قبله.
      setView("editor");
      setDocuments(list=>[created.document,...list]);setNewOpen(false);
      window.requestAnimationFrame(()=>{
        // الحركة تتبع اختيار النظام كما في `MotionPreference` — لا تُفرض.
        const reduce=window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        document.getElementById("studio-body")?.scrollIntoView({behavior:reduce?"auto":"smooth",block:"start"});
      });
      return "opened";
    }catch(reason){showError(reason);return "failed";}finally{adopting.current=false;}
  }

  async function save(value:Draft, candidate?:Candidate, autosave=false){
    if(!details||!current||historical||pending.current)return false;
    const run=epoch.current;
    pending.current=true;setBusy(true);setError("");setFeedback(autosave?"autosaving":"saving");
    try{
      const version=await api<Version>(studio+"/documents/"+details.document.id+"/versions",{
        base:current.id,base_digest:current.digest,name:revisionName||(autosave?"Autosave":"Revision"),summary:revisionSummary,draft:value,candidate});
      const updated=await api<Details>(studio+"/documents/"+details.document.id);
      if(run!==epoch.current)return false;
      setDetails(updated);
      setDraft(currentDraft=>currentDraft===value||candidate||JSON.stringify(currentDraft)===JSON.stringify(value)?
        updated.current.payload:currentDraft);
      if(selected&&!updated.current.payload.blocks.some(item=>item.id===selected))setSelected(updated.current.payload.blocks[0].id);
      setFeedback("saved");setRevisionName("");setRevisionSummary("");
      if(updated.current.id!==version.id)setError("record_conflict");
      return true;
    }catch(reason){showError(reason);return false;}
    finally{pending.current=false;setBusy(false);}
  }
  const saveRef=useRef(save);
  useEffect(()=>{saveRef.current=save;});
  useEffect(()=>{
    if(!draft||!dirty||historical||proposal||editGeneration||busy||error==="record_conflict")return;
    const timer=window.setTimeout(()=>{void saveRef.current(draft,undefined,true);},1800);
    return ()=>window.clearTimeout(timer);
  },[draft,dirty,historical,proposal,editGeneration,busy,error]);

  function update(next:Block){
    setDraft(value=>value?{...value,blocks:value.blocks.map(item=>item.id===next.id?next:item)}:value);
  }
  function move(delta:number){
    setDraft(value=>{
      if(!value||!block)return value;
      const index=value.blocks.findIndex(item=>item.id===block.id);
      if(index+delta<0||index+delta>=value.blocks.length)return value;
      const blocks=[...value.blocks];[blocks[index],blocks[index+delta]]=[blocks[index+delta],blocks[index]];
      return {...value,blocks};
    });
  }
  function appendBlock(){
    const inserted=emptyBlock(t("New section","قسم جديد"),details?.document.language==="ar"?"rtl":"ltr");
    setDraft(value=>value?{...value,blocks:[...value.blocks,inserted]}:value);setSelected(inserted.id);
  }
  function chooseMember(id:string){
    setMember(id);setOperation(characters.find(item=>item.id===id)?.operations[0]??"research");setReport(undefined);
  }
  async function lookup() {
    if(!query.trim())return;
    setError("");setWorking("library");const marker=epoch.current;
    try{
      const params=new URLSearchParams({q:query,jurisdiction,category,limit:"8"});
      if(asOf)params.set("as_of",asOf);
      const result=await api<{rows:Research[];status:string}>("/api/enterprise/knowledge/search?"+params);
      if(marker!==epoch.current)return;
      setHits(result.rows);setHasSearch(true);
      setActivity(items=>[...items,{character:"library",operation:"research",status:"FINDINGS_AVAILABLE",
        method:"SCOPED_RESEARCH",version:current?.id,output:result}].slice(-24));
    }catch(reason){showError(reason);}finally{setWorking("");}
  }
  async function delegate(action=operation){
    if(action==="research"){await lookup();return;}
    if(!current||!details||!draft||dirty)return;
    const reference=action==="verify"?draft.references.find(item=>item.block===selected):undefined;
    if(action==="verify"&&!reference){setError("evidence_required");return;}
    const character=characters.find(person=>person.operations.includes(action))?.id??member;
    const marker=epoch.current;
    setWorking(character);setError("");
    try{
      const result=await api<Activity>(studio+"/office",{character,operation:action,document:details.document.id,
        version:current.id,block:selected||null,query,reference});
      if(marker!==epoch.current)return;
      setActivity(items=>[...items,result].slice(-24));setReport(result);
      if(action==="language"){
        const resultText=result.output as {before:string;after:string;block:string};
        if(resultText.before!==resultText.after)
          setProposal({text:resultText.after,before:resultText.before,block:resultText.block,version:current.id,intent:"whitespace",selection:""});
      }
    }catch(reason){showError(reason);}finally{setWorking("");}
  }

  function linkEvidence(item:Research, quote:string, stance:string){
    if(!block)return;
    const link:Anchor={block:block.id,chunk_id:item.id,version_id:item.version_id,page:Number(item.passage.page),quote,stance,
      reference:String(item.passage.article??item.passage.case_number??item.passage.clause??""),
      claim:selection||quote,as_of:asOf||null,
      transcription_revision:ocr?.source.id===item.id?ocr.record.history[0]?.revision:undefined};
    setDraft(value=>value?{...value,references:[...value.references,link]}:value);
    setSide("review");
  }
  async function openOCR(item:Research){
    try{
      const record=await api<OCR>(studio+"/ocr/"+item.document_id+"/"+item.passage.page+"?version="+item.version_id);
      setOCR({source:item,record,text:record.history[0]?.corrected_text??record.original,reason:""});
    }catch(reason){showError(reason);}
  }
  async function saveOCR(){
    if(!ocr)return;
    try{
      const item=ocr.source;
      await api(studio+"/ocr/"+item.document_id+"/"+item.passage.page,
        {version:item.version_id,base:ocr.record.history[0]?.revision??0,corrected_text:ocr.text,reason:ocr.reason});
      await openOCR(item);
    }catch(reason){showError(reason);}
  }
  async function compareVersions(){
    if(!details||!beforeVersion)return;
    try{
      const output=await api<Comparison>(studio+"/documents/"+details.document.id+"/compare?"+
        new URLSearchParams({before:beforeVersion,after:details.current.id}));setComparison(output);
    }catch(reason){showError(reason);}
  }
  async function exportVersion(format:string,mode:string){
    if(!current||!details)return;
    setError("");
    try{
      const response=await fetch(studio+"/documents/"+details.document.id+"/export",{method:"POST",
        headers:{"content-type":"application/json"},body:JSON.stringify({format,mode,version:current.id,
          comparison_base:["tracked","comparison"].includes(mode)?beforeVersion:null})});
      if(!response.ok) throw new Error((await response.json()).detail??"document_render_failed");
      const file=await response.blob();
      if(!file.size)throw new Error("access_changed");
      const href=URL.createObjectURL(file);const a=document.createElement("a");
      a.href=href;a.download="legal-brain-"+mode+"."+format;a.click();window.setTimeout(()=>URL.revokeObjectURL(href),2000);
    }catch(reason){showError(reason);}
  }
  async function requestApproval(){
    if(!current||!details||dirty||historical)return;
    try{
      const root="/api/enterprise/documents/"+details.document.id+"/versions/"+current.id+"/approvals";
      if(reviewer)await api(studio+"/documents/"+details.document.id+"/share",{reviewer});
      await api(root,{});await refresh(details.document.id);
    }catch(reason){showError(reason);}
  }
  async function decide(id:string,decision:string){
    if(!details)return;
    try{await api("/api/enterprise/approvals/"+id,{decision,reason:decision==="approved"?"verified":"insufficient_evidence"});
      await refresh(details.document.id);
    }catch(reason){showError(reason);}
  }
  async function loadStyle(){
    try{setStyle(await api<Style|null>(studio+"/style"));}catch(reason){setError(String(reason));}
  }
  async function updateStyle(enabled:boolean,structure:string){
    try{setStyle(await api<Style>(studio+"/style",{base:style?.revision??0,enabled,structure,
      prose:style?.settings.prose??"continuous",register_style:style?.settings.register_style??"formal",
      paragraph_target:style?.settings.paragraph_target??80,bilingual_order:style?.settings.bilingual_order??"ar_first"}));}
    catch(reason){setError(String(reason));}
  }

  async function generateProposal(){
    if(!block||!current||!details||dirty||block.locked||historical)return;
    setEditGeneration(true);setWorking("drafter");setError("");setProposal(undefined);
    const ctl=new AbortController();generation.current=ctl;
    const slot=epoch.current;
    const exact=selection&&block.text.split(selection).length===2?selection:"";
    try{
      const response=await fetch("/api/generate",{method:"POST",headers:{"content-type":"application/json"},signal:ctl.signal,
        body:JSON.stringify({prompt:"Studio section request",studio:{document:details.document.id,version:current.id,
          block:block.id,selection:exact,intent}})});
      if(!response.ok||!response.body)throw new Error("generation_unavailable");
      const stream=response.body.getReader();const decoder=new TextDecoder();let buffer="";let done=false;
      while(true){
        const part=await stream.read();
        if(part.done)break;
        buffer+=decoder.decode(part.value,{stream:true});
        let separator:number;
        while((separator=buffer.indexOf("\n\n"))!==-1){
          const frame=buffer.slice(0,separator);buffer=buffer.slice(separator+2);
          if(!frame.startsWith("data: ")||slot!==epoch.current)continue;
          const event=JSON.parse(frame.slice(6)) as {type:string;stage?:string;report?:unknown;document?:string;session_id?:string};
          if(event.type==="stage"){
            const role=characters.find(char=>(char.legacy_stages as string[]).includes(event.stage??""));
            setWorking(role?.id??(event.stage==="review"?"inspector":event.stage==="redraft"?"drafter":""));
          }
          if(reports[event.type]&&event.report!==undefined){
            const data=event.report as {failed?:boolean;built?:boolean;status?:string};
            const status=data?.failed||data?.built===false?"NOT_COMPLETED":"FINDINGS_AVAILABLE";
            setActivity(items=>[...items,{character:reports[event.type],operation:event.type,status,
              method:event.type==="review"?"INDEPENDENT_REVIEW_REPORT":"ENGINE_REPORT",version:current.id,output:event.report}].slice(-24));
          }
          if(event.type==="done"&&event.document&&event.session_id){
            done=true;
            if(event.document.length>3800)throw new Error("proposal_too_large");
            setProposal({text:event.document,before:exact||block.text,selection:exact,block:block.id,version:current.id,
              session_id:event.session_id,intent});
            setActivity(items=>[...items,{character:"drafter",operation:"section_candidate",status:"FINDINGS_AVAILABLE",
              method:"MODEL_CANDIDATE",version:current.id,output:{section:block.label,text:event.document}}].slice(-24));
          }
          if(event.type==="error")throw new Error("generation_unavailable");
        }
      }
      if(!done&&!ctl.signal.aborted)throw new Error("generation_incomplete");
    }catch(reason){if(!ctl.signal.aborted)showError(reason);}
    finally{setEditGeneration(false);setWorking("");}
  }
  async function acceptProposal(){
    if(!draft||!proposal||!current||proposal.version!==current.id||dirty)return;
    const target=draft.blocks.find(item=>item.id===proposal.block);
    if(!target||target.locked)return;
    const text=proposal.selection?target.text.replace(proposal.selection,proposal.text):proposal.text;
    const changed={...draft,blocks:draft.blocks.map(item=>item.id===target.id?{...item,text,runs:[]}:item)};
    const candidate=proposal.session_id?{session_id:proposal.session_id,text:proposal.text,block:target.id,selection:proposal.selection}:undefined;
    if(await save(changed,candidate)){
      setProposal(undefined);
      setSectionKey(key=>key+1);
      setFeedback("accepted");
    }
  }

  async function openAttachments(){
    try{
      const records=await api<AttachmentDoc[]>("/api/enterprise/documents");
      setAttachmentDocs(records.filter(item=>item.kind!=="draft"));
    }catch(reason){showError(reason);}
  }
  async function chooseAttachment(id:string){
    setAttach(id);setAttachmentVersions([]);
    if(id)try{setAttachmentVersions(await api("/api/enterprise/documents/"+id+"/versions"));}catch(reason){showError(reason);}
  }
  function updateIntake(key:string,value:string){
    const data=key==="relevant_date"&&!value?null:value;
    setDraft(currentDraft=>currentDraft?{...currentDraft,intake:{...currentDraft.intake,[key]:data}}:currentDraft);
  }
  const intakeControls=(value:Intake,onEdit:(key:string,value:string)=>void)=> <div className="studio-intake-grid">
    {intakeFields.map(([key,en,ar])=><label key={key}>{t(en,ar)}
      {["facts","disputes","instructions","position","objective"].includes(key)?
        <textarea value={value[key]??""} maxLength={3800} onChange={e=>onEdit(key,e.target.value)}/>:
        <input type={key==="relevant_date"?"date":"text"} maxLength={160} value={value[key]??""} onChange={e=>onEdit(key,e.target.value)}/>}
    </label>)}
  </div>;
  const officeContent=<Office locale={locale} active={member} onChoose={chooseMember} items={activity} working={working} t={t}/>;
  const officeControls=<div className="studio-task">
    <label>{t("Delegate an operation","إسناد عملية")}<select value={operation} onChange={e=>setOperation(e.target.value)}>
      {characters.find(char=>char.id===member)?.operations.map(op=><option key={op} value={op}>{t(...ops[op])}</option>)}
    </select></label>
    {operation==="research"&&<input value={query} aria-label={t("Research query","استعلام البحث")} placeholder={t("Search text, article or case","نص أو مادة أو قضية")} onChange={e=>setQuery(e.target.value)}/>}
    {operation==="clause_compare"&&<select aria-label={t("Clause variant","صيغة البند")} value={query} onChange={e=>setQuery(e.target.value)}>
      <option value="">{t("Choose clause","اختر بنداً")}</option>{catalog?.clauses.map(item=><option key={item.id} value={item.id}>{item.id}</option>)}</select>}
    <button className="studio-primary" disabled={!!working||(operation==="research"?!query.trim():!current||dirty)} onClick={()=>void delegate()}>
      {t("Assign task","إسناد المهمة")}</button>
    {report&&<details><summary>{t("Inspect findings","معاينة النتائج")}</summary><pre>{JSON.stringify(report.output,null,2)}</pre></details>}
  </div>;

  return <>
    {/*
      الترويسة في جذر `.studio` أولاً، ثم خطوة البداية الموجّهة **خارجه** (شرح
      السبب عند `StudioEntry` أعلاه)، ثم جسم الاستوديو — فيبقى المدخل أول شيء
      بعد عنوان الصفحة، ويحتفظ النموذج بأدوات `components/ui` كما هي.
    */}
    <div className="studio" style={{minHeight:0}} dir={locale==="ar"?"rtl":"ltr"} lang={locale}>
      <header className="studio-top">
        <div className="studio-title"><FileText size={24}/><div><h1>{t("Drafting Studio","استوديو الصياغة")}</h1>
          {details && <span>{details.document.title} · {t("Version","الإصدار")} {current?.sequence}</span>}</div></div>
        <nav aria-label={t("Workspace view","عرض مساحة العمل")}>
          <button aria-pressed={view==="editor"} onClick={()=>setView("editor")}><PenLine size={15}/>{t("Editor","المحرّر")}</button>
          <button aria-pressed={view==="office"} onClick={()=>{setView("office");setFocus(false);}}><Users size={15}/>{t("Legal Office","المكتب القانوني")}</button>
          <button onClick={()=>setLocale(locale==="ar"?"en":"ar")}>{locale==="ar"?"English":"العربية"}</button>
        </nav>
      </header>
    </div>
    {entry&&<div className="p-4 font-sans sm:p-6 lg:p-8" hidden={focus}>
      {entry(adoptGenerated,!!catalog&&!initialFailure)}
    </div>}
    <section id="studio-body" className={"studio "+(focus?"studio-focus":"")} dir={locale==="ar"?"rtl":"ltr"} lang={locale}>
    {error&&<p role="alert" className="studio-error">{error==="record_conflict"?t("A newer version exists or this action requires a current verified draft.","يوجد إصدار أحدث أو تتطلب العملية مسودّة حالية مستوفية للتحقق."):
      error==="access_changed"?t("Access changed. The document was cleared.","تغيّر الوصول وأُزيل المستند من العرض."):t("Operation unavailable","تعذّرت العملية")+" · "+error}
      <button onClick={()=>setError("")}>{t("Dismiss","إغلاق")}</button></p>}
    {initialFailure&&<p role="alert" className="studio-error">{t("Choose an authorized organization and legal entity to use the Studio.","اختر مؤسسة وكياناً قانونياً مخوّلين لاستخدام الاستوديو.")} <a href="/foundation">{t("Workspace settings","إعدادات المساحة")}</a></p>}
    <div className="studio-command">
      <button className="studio-primary" disabled={!catalog} onClick={()=>setNewOpen(!newOpen)}><Plus size={15}/>{t("New document","مستند جديد")}</button>
      <label className="studio-document-select">{t("Documents","المستندات")}<select aria-label={t("Documents","المستندات")} value={details?.document.id??""} onChange={e=>{if(e.target.value)void open(e.target.value);}}>
        <option value="">{t("Choose a draft","اختر مسودّة")}</option>{documents.map(doc=><option key={doc.id} value={doc.id}>{doc.title}</option>)}</select></label>
      {details&&<>
        <span role="status" className="studio-save-state">{historical?t("Historical version","إصدار تاريخي"):
          busy?t("Saving…","جارٍ الحفظ…"):dirty?t("Unsaved changes","تغييرات غير محفوظة"):
          feedback==="accepted"?t("Proposal accepted as a new version","قُبل المقترح كإصدار جديد"):<><Check size={14}/>{t("Saved","محفوظ")}</>}</span>
        <button disabled={!draft||busy||!dirty||historical} onClick={()=>{if(draft)void save(draft);}}>{t("Save version","حفظ الإصدار")}</button>
        <button aria-pressed={focus} onClick={()=>{setView("editor");setFocus(!focus);}}><Focus size={15}/>{t("Focus","تركيز")}</button>
      </>}
    </div>
    {newOpen&&<section className="studio-new">
      <h2>{t("New drafting assignment","تكليف صياغة جديد")}</h2>
      <div className="studio-intake-grid">
        <label>{t("Document title","عنوان المستند")}<input value={title} maxLength={160} onChange={e=>setTitle(e.target.value)}/></label>
        <label>{t("Document type","نوع المستند")}<select aria-label={t("Document type","نوع المستند")} value={type} onChange={e=>setType(e.target.value)}>
          {catalog?.types.map(item=><option key={item.id} value={item.id}>{item[locale]}</option>)}</select></label>
        <label>{t("Document language","لغة المستند")}<select aria-label={t("Document language","لغة المستند")} value={language} onChange={e=>setLanguage(e.target.value as Language)}>
          <option value="ar">العربية</option><option value="en">English</option><option value="bilingual">{t("Bilingual","ثنائي اللغة")}</option></select></label>
        <label>{t("Matter (current workspace scope)","الملف (نطاق العمل الحالي)")}<select value={matter} onChange={e=>setMatter(e.target.value)}>
          <option value="">{t("Keep current scope","الإبقاء على النطاق الحالي")}</option>{matters.map(item=><option key={item.id} value={item.id}>{item.title}</option>)}</select></label>
        {matter&&<button onClick={async()=>{
          try{await api("/api/enterprise/selection",{matter,retain_scope:true});window.location.reload();}catch(reason){showError(reason);}
        }}>{t("Switch to selected matter","انتقل إلى نطاق الملف المختار")}</button>}
      </div>
      <details><summary>{t("Assignment details","تفاصيل التكليف")}</summary>{intakeControls(newIntake,(key,value)=>setNewIntake(prior=>({...prior,[key]:value})))}</details>
      <button className="studio-primary" disabled={!title.trim()||busy||!!matter} onClick={()=>void start()}>{t("Create draft","إنشاء مسودّة")}</button>
    </section>}
    {view==="office"?<div className="studio-office-view">{officeContent}{officeControls}
      {hasSearch&&<ResearchHits rows={hits} t={t} onAttach={linkEvidence} onOCR={item=>void openOCR(item)}/>}</div>:!draft||!details?
      <div className="studio-empty"><FileText size={34}/><h2>{t("Open a draft or start an assignment","افتح مسودّة أو ابدأ تكليفاً")}</h2>
        <p>{t("Use the same workspace for writing, source verification and version review.","اكتب وتحقق من المصادر وراجع الإصدارات في مساحة واحدة.")}</p></div>:
    <div className={"studio-layout"+(!leftOpen?" no-left":"")+(!rightOpen?" no-right":"")}>
      {!focus&&leftOpen&&<aside className="studio-left">
        <div className="studio-panel-heading"><h2>{t("Outline","هيكل المستند")}</h2>
          <button aria-label={t("Collapse outline","طيّ الهيكل")} onClick={()=>setLeftOpen(false)}><LayoutPanelLeft size={15}/></button></div>
        <ol>{draft.blocks.map(item=><li key={item.id}><button dir={item.direction} aria-current={selected===item.id?"true":undefined}
          onClick={()=>{setSelected(item.id);setSelection("");}}>{item.label||t("Untitled section","قسم بلا عنوان")}{item.locked?" · ◇":""}</button></li>)}</ol>
        <button disabled={draft.blocks.length>=40||historical} onClick={appendBlock}><Plus size={14}/>{t("Add section","إضافة قسم")}</button>
        <details><summary><History size={15}/>{t("Version history","سجل الإصدارات")}</summary>
          {details.history.map(item=><button key={item.id} onClick={()=>void open(details.document.id,item.id)}>
            v{item.sequence} · {item.name}{item.summary?" · "+item.summary:""}</button>)}
          <label>{t("Version to compare","الإصدار للمقارنة")}<select aria-label={t("Version to compare","الإصدار للمقارنة")} value={beforeVersion} onChange={e=>setBeforeVersion(e.target.value)}>
            <option value="">{t("Choose version","اختر إصداراً")}</option>
            {details.history.filter(item=>item.id!==current?.id).map(item=><option key={item.id} value={item.id}>v{item.sequence} · {item.name}</option>)}</select></label>
          <button disabled={!beforeVersion} onClick={()=>void compareVersions()}>{t("Compare versions","مقارنة الإصدارات")}</button>
          {historical&&<button onClick={()=>void open(details.document.id)}>{t("Open latest","فتح الأحدث")}</button>}
        </details>
        <details><summary>{t("Version name and summary","اسم الإصدار وملخصه")}</summary>
          <input aria-label={t("Version name","اسم الإصدار")} value={revisionName} maxLength={100} onChange={e=>setRevisionName(e.target.value)}/>
          <input aria-label={t("Change summary","ملخص التغييرات")} value={revisionSummary} maxLength={160} onChange={e=>setRevisionSummary(e.target.value)}/></details>
        <details><summary>{t("Authorized attachments","المرفقات المصرّح بها")}</summary>
          <button onClick={()=>void openAttachments()}>{t("Browse matter and archive documents","استعراض مستندات الملف والأرشيف")}</button>
          <select aria-label={t("Attachment document","مستند المرفق")} value={attach} onChange={e=>void chooseAttachment(e.target.value)}>
            <option value="">{t("Choose document","اختر مستنداً")}</option>{attachmentDocs.map(item=><option key={item.id} value={item.id}>{item.title}</option>)}</select>
          {attachmentVersions[0]&&<button disabled={historical||draft.attachments.some(item=>item.document===attach)} onClick={()=>{
            setDraft({...draft,attachments:[...draft.attachments,{document:attach,version:attachmentVersions[0].id}]});
          }}>{t("Attach current version","إرفاق الإصدار الحالي")}</button>}
          {draft.attachments.map(item=><a key={item.version} href={"/api/enterprise/documents/"+item.document+"/versions/"+item.version+"/content"}>{attachmentDocs.find(doc=>doc.id===item.document)?.title??item.version}</a>)}
        </details>
        <details><summary>{t("Writing preferences","تفضيلات الصياغة")}</summary>
          <button onClick={()=>void loadStyle()}>{t("Load profile","تحميل الملف الشخصي")}</button>
          {style!==undefined&&<><small>{style?.enabled?t("Active","نشط"):t("Inactive","غير نشط")}</small>
            <button onClick={()=>void updateStyle(true,"compact")}>{t("Use compact format","استخدام التنسيق الموجز")}</button>
            <button onClick={()=>void updateStyle(true,"standard")}>{t("Use standard format","استخدام التنسيق المعتاد")}</button>
            <button onClick={()=>void updateStyle(false,"standard")}>{t("Revoke preferences","إلغاء التفضيلات")}</button>
            {ready&&current&&<button onClick={async()=>{
              try{setStyle(await api<Style>(studio+"/style/promote",{document:details.document.id,version:current.id,
                base:style?.revision??0}));}catch(reason){showError(reason);}
            }}>{t("Learn formatting from this approved version","استخلاص تنسيق الإصدار المعتمد")}</button>}</>}
        </details>
      </aside>}
      <div className="studio-center">
        <div className="studio-documentbar">
          {!focus&&!leftOpen&&<button onClick={()=>setLeftOpen(true)}>{t("Show outline","إظهار الهيكل")}</button>}
          {!focus&&!rightOpen&&<button onClick={()=>setRightOpen(true)}>{t("Show research and review","إظهار البحث والمراجعة")}</button>}
          <span>{t("A4 editing canvas","مساحة تحرير بنمط A4")}</span>
          {!focus&&<button aria-expanded={officePanel} onClick={()=>setOfficePanel(!officePanel)}><Users size={15}/>{t("Team activity","نشاط الفريق")}</button>}
        </div>
        {comparison&&<><button onClick={()=>setComparison(undefined)}>{t("Close comparison","إغلاق المقارنة")}</button><VersionComparison result={comparison} t={t}/></>}
        {!focus&&officePanel&&<>{officeContent}{officeControls}</>}
        <article className="studio-paper" aria-label={t("Editable document","المستند القابل للتحرير")}>
          <div className="studio-paper-caption"><span>LEGAL BRAIN</span><span>{ready&& !dirty?t("Human approved","اعتماد بشري"):t("Internal draft","مسودّة داخلية")}</span></div>
          <h2 dir={details.document.language==="ar"?"rtl":"ltr"}>{details.document.title}</h2>
          {draft.blocks.map(item=><section key={item.id} className={item.id===selected?"studio-block selected":"studio-block"} dir={item.direction}>
            {item.id===selected&&!historical?<>
              <input className="studio-section-title" aria-label={t("Section title","عنوان القسم")} value={item.label} maxLength={160}
                disabled={item.locked} onChange={e=>update({...item,label:e.target.value})}/>
              <BlockEditor key={item.id+":"+sectionKey+":"+locale} block={item} onChange={update} onMove={move} onSelection={setSelection} t={t}/>
            </>:<><button className="studio-section-title" onClick={()=>{setSelected(item.id);setSelection("");}}>{item.label||t("Section","قسم")}</button>
              <BlockPreview block={item} t={t}/></>}
            {draft.references.filter(ref=>ref.block===item.id).length>0&&<small className="studio-citation">{t("Evidence links","روابط أدلة")}: {draft.references.filter(ref=>ref.block===item.id).length}</small>}
          </section>)}
        </article>
      </div>
      {!focus&&rightOpen&&<aside className="studio-right">
        <div className="studio-panel-heading"><h2>{t("Research and review","البحث والمراجعة")}</h2><button aria-label={t("Collapse review panel","طيّ لوحة المراجعة")} onClick={()=>setRightOpen(false)}><ChevronsUpDown size={16}/></button></div>
        <div className="studio-tabs">
          <button aria-pressed={side==="research"} onClick={()=>setSide("research")}><BookOpen size={14}/>{t("Research","البحث")}</button>
          <button aria-pressed={side==="review"} onClick={()=>setSide("review")}><ShieldCheck size={14}/>{t("Review","المراجعة")}</button>
          <button aria-pressed={side==="workpaper"} onClick={()=>setSide("workpaper")}>{t("Case work","عمل الملف")}</button>
        </div>
        {side==="research"&&<>
          <label>{t("Research query","استعلام البحث")}<input value={query} onChange={e=>setQuery(e.target.value)} placeholder={t("Text, article or case reference","نص أو مرجع مادة أو قضية")}/></label>
          <label>{t("Category","الفئة")}<select value={category} onChange={e=>setCategory(e.target.value)}><option value="">{t("All","الكل")}</option>
            {["legislation","judicial","memorandum","contract","commentary"].map(item=><option key={item}>{item}</option>)}</select></label>
          <label>{t("Jurisdiction filter","تصفية الاختصاص")}<select value={jurisdiction} onChange={e=>setJurisdiction(e.target.value)}>
            <option value="">{t("Any jurisdiction","كل الاختصاصات")}</option>
            {["uae_federal","dubai","abu_dhabi","difc","adgm","unknown"].map(item=><option key={item}>{item}</option>)}</select></label>
          <label>{t("As of","في تاريخ")}<input type="date" value={asOf} onChange={e=>setAsOf(e.target.value)}/></label>
          <button className="studio-primary" disabled={!query.trim()||!!working} onClick={()=>void lookup()}><Search size={15}/>{t("Search","بحث")}</button>
          {hasSearch&&<p role="status">{hits.length?t(hits.length+" authorized passages",hits.length+" مقاطع مصرح بها"):t("Insufficient evidence","الأدلة غير كافية")}</p>}
          <ResearchHits rows={hits} t={t} onAttach={linkEvidence} onOCR={item=>void openOCR(item)}/>
        </>}
        {side==="review"&&<>
          <h3>{t("Evidence and findings","الأدلة والنتائج")}</h3>
          {dirty&&<p className="studio-muted">{t("Save to reverify changed evidence.","احفظ لإعادة التحقق من الأدلة المتغيّرة.")}</p>}
          {draft.references.map((ref,i)=><details key={ref.chunk_id+":"+i}><summary>{ref.reference||ref.quote.slice(0,38)}</summary>
            <p dir="auto">{ref.quote}</p>
            {current?.findings[i]&&!dirty&&<dl>{Object.entries(current.findings[i].dimensions).map(([key,value])=><div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl>}
            {!historical&&<button onClick={()=>setDraft({...draft,references:draft.references.filter((_,index)=>index!==i)})}>{t("Remove reference","إزالة المرجع")}</button>}
          </details>)}
          <div className="studio-format">
            <button disabled={dirty||!!working} onClick={()=>void delegate("opposing_review")}>{t("Challenge draft","مراجعة من منظور الخصم")}</button>
            <button disabled={dirty||!!working} onClick={()=>void delegate("quality")}>{t("Quality check","فحص الجودة")}</button>
            {catalog?.types.some(item=>item.id===details.document.document_type&&item.group==="contract")&&
              <button disabled={dirty||!!working} onClick={()=>void delegate("contract_review")}>{t("Contract consistency","اتساق العقد")}</button>}
          </div>
          {report&&<details open><summary>{t("Review findings","نتائج المراجعة")}</summary><pre dir="auto">{JSON.stringify(report.output,null,2)}</pre></details>}
          <details><summary>{t("Propose section or selection edit","اقتراح تعديل القسم أو التحديد")}</summary>
            {selection&&<p className="studio-muted" dir="auto">{selection}</p>}
            <select aria-label={t("Editing operation","عملية التحرير")} value={intent} onChange={e=>setIntent(e.target.value)}>
              {intents.map(([id,en,ar])=><option key={id} value={id}>{t(en,ar)}</option>)}</select>
            <button disabled={dirty||editGeneration||!block||block.locked||historical} onClick={()=>void generateProposal()}>{t("Request proposal","طلب مقترح")}</button>
            {editGeneration&&<button onClick={()=>generation.current?.abort()}>{t("Cancel request","إلغاء الطلب")}</button>}
          </details>
          {proposal&&<section className="studio-proposal">
            <h3>{t("Proposed change","التعديل المقترح")}</h3><p>{proposal.intent} · {t("Requires review","يتطلب المراجعة")}</p>
            <h4>{t("Original","الأصل")}</h4><p dir="auto">{proposal.before}</p>
            <h4>{t("Proposed","المقترح")}</h4><p dir="auto">{proposal.text}</p>
            <p>{t("Affected references will be rechecked on save.","تُعاد مراجعة المراجع المتأثرة عند الحفظ.")}</p>
            <button disabled={dirty||busy||historical} onClick={()=>void acceptProposal()}>{t("Accept proposal","قبول المقترح")}</button>
            <button onClick={()=>{setProposal(undefined);setFeedback("rejected");}}>{t("Reject proposal","رفض المقترح")}</button>
          </section>}
          <details><summary>{t("Comments and internal notes","التعليقات والملاحظات الداخلية")}</summary>
            {draft.notes.filter(item=>item.block===selected).map((item,i)=><p dir="auto" key={i}>{item.text}</p>)}
            <textarea aria-label={t("Reviewer note","ملاحظة المراجع")} value={note} maxLength={3800} onChange={e=>setNote(e.target.value)}/>
            <button disabled={!note.trim()||!selected||historical} onClick={()=>{setDraft({...draft,notes:[...draft.notes,{block:selected,text:note,kind:"internal_review"}]});setNote("");}}>{t("Add note","إضافة ملاحظة")}</button>
          </details>
          <details className="studio-export"><summary><Download size={15}/>{t("Human approval and export","الاعتماد البشري والتصدير")}</summary>
            <p>{ready?t("This exact version was approved by an authorized reviewer.","اعتمد مراجع مخوّل هذا الإصدار تحديداً."):t("Human approval required","يلزم اعتماد بشري")}</p>
            <label>{t("Authorized reviewer","المراجع المخوّل")}{reviewers?<select value={reviewer} onChange={e=>setReviewer(e.target.value)}>
              <option value="">{t("Choose a person","اختر شخصاً")}</option>
              {reviewers.filter(item=>item.user_id!==user?.user_id).map(item=><option key={item.user_id} value={item.user_id}>{item.display_name||item.user_id}</option>)}</select>:
              <input value={reviewer} onChange={e=>setReviewer(e.target.value)}/>}</label>
            <button disabled={dirty||!current?.hard_ready||historical} onClick={()=>void requestApproval()}>{t("Request human review","طلب مراجعة بشرية")}</button>
            {details.approvals.filter(item=>item.status==="pending"&&item.requester!==user?.user_id&&!historical).map(item=><div key={item.id}>
              <button onClick={()=>void decide(item.id,"approved")}>{t("Approve exact version","اعتماد الإصدار المحدد")}</button>
              <button onClick={()=>void decide(item.id,"changes_requested")}>{t("Request changes","طلب تعديلات")}</button></div>)}
            <div className="studio-format">
              {["docx","pdf"].map(format=><button key={format} disabled={dirty} onClick={()=>void exportVersion(format,"review")}>{t("Review","مراجعة")} {format.toUpperCase()}</button>)}
              {["docx","pdf","xlsx"].map(format=><button key={"clean"+format} disabled={dirty||historical||!ready} onClick={()=>void exportVersion(format,"clean")}>{t("Clean","نهائي")} {format.toUpperCase()}</button>)}
              <button disabled={dirty} onClick={()=>void exportVersion("docx","annotated")}>{t("With notes","مع الملاحظات")}</button>
              <button disabled={dirty} onClick={()=>void exportVersion("pdf","evidence")}>{t("Evidence appendix","ملحق الأدلة")}</button>
              <button disabled={dirty||!beforeVersion} onClick={()=>void exportVersion("pdf","comparison")}>{t("Comparison PDF","مقارنة PDF")}</button>
              <button disabled={dirty||!beforeVersion} onClick={()=>void exportVersion("docx","tracked")}>{t("Track Changes proof of concept","نموذج تعقّب التغييرات")}</button>
            </div>
          </details>
          {current&&<ContractLink t={t} document={details.document.id} version={current.id} disabled={dirty||historical}/>}
        </>}
        {side==="workpaper"&&<>
          <details><summary>{t("Assignment intake","مدخلات التكليف")}</summary>{intakeControls(draft.intake,updateIntake)}</details>
          {details.chronology.map((item,i)=><p key={i} dir="auto">{item.date} · {item.text} · {t("Candidate","مرشّح")}</p>)}
          <h3>{t("Facts, claims and strategy","الوقائع والطلبات والاستراتيجية")}</h3>
          {draft.workpaper.map((item,i)=><article className="studio-work-item" key={i}>
            <small>{item.category} · {item.status}</small><p dir="auto">{item.text}</p>
            {item.category==="strategy"&&!historical&&<div className="studio-format">
              {["accepted","rejected"].map(status=><button key={status} onClick={()=>setDraft({...draft,
                workpaper:draft.workpaper.map((record,index)=>index===i?{...record,status}:record)})}>{status==="accepted"?t("Accept","قبول"):t("Reject","رفض")}</button>)}
              {[-1,1].map(delta=><button key={delta} disabled={!draft.workpaper[i+delta]} onClick={()=>{
                const entries=[...draft.workpaper];[entries[i],entries[i+delta]]=[entries[i+delta],entries[i]];
                setDraft({...draft,workpaper:entries});
              }}>{delta===-1?t("Move up","نقل لأعلى"):t("Move down","نقل لأسفل")}</button>)}
            </div>}
          </article>)}
          <label>{t("Entry type","نوع القيد")}<select value={workItem.category} onChange={e=>setWorkItem(entryEmpty(e.target.value))}>
            {["chronology","fact","claim","strategy","research"].map(value=><option key={value}>{value}</option>)}</select></label>
          <label>{t("Review status","حالة المراجعة")}<select value={workItem.status} onChange={e=>setWorkItem({...workItem,status:e.target.value})}>
            {["candidate","confirmed","own_assertion","opposing_allegation","admitted","disputed","unsupported","inferred","clarify"].map(value=><option key={value}>{value}</option>)}</select></label>
          <label>{t("Entry","القيد")}<textarea value={workItem.text} maxLength={1200} onChange={e=>setWorkItem({...workItem,text:e.target.value})}/></label>
          {([["party","Party","الطرف"],["amount_or_relief","Amount or relief","القيمة أو الطلب"],["legal_basis","Legal basis","الأساس القانوني"],["issue","Issue","المسألة"],["burden_or_risk","Burden or risk","العبء أو الخطر"],["alternative","Alternative","البديل"]] as const).map(([key,en,ar])=>
          <label key={key}>{t(en,ar)}<input value={workItem[key]??""} maxLength={160} onChange={e=>setWorkItem({...workItem,[key]:e.target.value})}/></label>)}
          <label>{t("Event date","تاريخ الواقعة")}<input type="date" value={workItem.date??""}
            onChange={e=>setWorkItem({...workItem,date:e.target.value||null})}/></label>
          <button disabled={!workItem.text.trim()||historical||draft.workpaper.length>=32} onClick={()=>{setDraft({...draft,
            workpaper:[...draft.workpaper,{...workItem,evidence_block:
            draft.references.some(ref=>ref.block===selected)?selected:undefined}]});setWorkItem(entryEmpty(workItem.category));}}>{t("Add entry","إضافة قيد")}</button>
        </>}
      </aside>}
    </div>}
    {ocr&&<section className="studio-ocr" role="dialog" aria-modal="false" aria-label={t("OCR transcription review","مراجعة النص الممسوح")}>
      <div className="studio-panel-heading"><h2>{t("OCR transcription review","مراجعة النص الممسوح")}</h2>
        <button onClick={()=>setOCR(undefined)}>{t("Close","إغلاق")}</button></div>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img alt={t("Original page","الصفحة الأصلية")} src={studio+"/ocr/"+ocr.source.document_id+"/"+ocr.record.page+"/image?version="+ocr.record.version}/>
      <div className="studio-compare-grid"><div><h3>{t("Original extraction","النص المستخرج الأصلي")}</h3><pre dir="auto">{ocr.record.original}</pre></div>
        <label>{t("Human-reviewed transcription","النص المنسوخ بعد المراجعة البشرية")}<textarea dir="auto" value={ocr.text} onChange={e=>setOCR({...ocr,text:e.target.value})}/></label></div>
      <label>{t("Correction reason","سبب التصحيح")}<input value={ocr.reason} maxLength={240} onChange={e=>setOCR({...ocr,reason:e.target.value})}/></label>
      <button disabled={!ocr.reason.trim()||!ocr.text.trim()} onClick={()=>void saveOCR()}>{t("Save reviewed transcription","حفظ النص المراجع")}</button>
      <details><summary>{t("Transcription history","سجل مراجعة النص")}</summary>
        {ocr.record.history.map(row=><div key={row.revision}><strong>v{row.revision} · {row.reason}</strong><pre dir="auto">{row.corrected_text}</pre></div>)}</details>
    </section>}
    </section>
  </>;
}
