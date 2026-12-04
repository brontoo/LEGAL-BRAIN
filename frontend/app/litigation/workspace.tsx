"use client";

import { useWorkspaceLocale } from "@/components/workspace-locale";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { BriefcaseBusiness, FileText, GitBranch, Landmark, Scale, UsersRound } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import portraits from "@/lib/intelligent-office.json";
import { arabic, field, options, recordFields, sections, type Field } from "./forms";

const root="/api/enterprise/litigation";
type Values=Record<string,string>;
type Translate=(en:string,ar:string)=>string;
type Matter={matter_id:string;title:string;category:string;reference:string;state:string;revision:number;profile?:Values};
type Proceeding={id:string;parent_id:string|null;reference:string;state:string;level:string;forum:string;revision:number;profile:Values};
type Finding={text:string;labels:string[];offset:number};
type Evidence={document:string;version:string;page:number;start:number;quote:string;sha256:string};
type RecordRow={id:string;matter_id:string;kind:string;status:string;proceeding_id:string|null;related_id:string|null;
  document_id:string|null;version_id:string|null;contract_id:string|null;created_by:string;anchor:Evidence|null;
  payload:Record<string,unknown> & {title?:string;findings?:Finding[];result?:{date?:string;reason?:string}}};
type Details={matter:Matter;proceedings:Proceeding[];entries:RecordRow[];
  history:{id:string;code:string;prior?:string;outcome?:string;reason:string;created_at:string}[];
  reminders:{entry_id:string;run_at:string;state:string}[];
  permissions:Record<string,boolean>;actor:string;finance:Record<string,Record<string,string>>};
type List={items:(Matter & {proceeding_id?:string;case_reference?:string;forum?:string;level?:string;proceeding_state?:string})[];next_offset:number|null};
type Dashboard={matter_states:Record<string,number>;proceeding_levels:Record<string,number>;hearings:RecordRow[];
  deadlines:RecordRow[];finance:Details["finance"];complete:boolean};
type Catalog={categories:string[];levels:string[];forums:string[];source_required:string[];studio_types:string[];
  matter_states:Record<string,string[]>;proceeding_states:Record<string,string[]>};
type Section=(typeof sections)[number][0];
const text=(value:unknown)=>value==null?"":String(value);
const buttonClass="lit-button";
const financialKinds=["exposure","fee","recovery","settlement"];
const proceedingKinds=["filing","judgment","hearing","expert","expert_report","appeal_ground","enforcement_action","recovery"];
const evidenceFields=[field("document","Document ID","معرف الوثيقة"),field("version","Version ID","معرف النسخة"),
  field("page","Page","الصفحة","number"),field("start","Start offset (zero-based)","بداية الاقتباس (من صفر)","number"),
  field("printed_page","Printed page label","ترقيم الصفحة المطبوع"),field("bundle_page","Bundle page label","ترقيم صفحة الحافظة"),
  field("quote","Exact quotation","الاقتباس الحرفي","textarea")];

function useGeneration(){
  const current=useRef(0);
  const advance=useCallback(()=>++current.current,[]);
  const generation=useCallback(()=>current.current,[]);
  return {advance,generation};
}

async function request<T>(route:string,value?:unknown,signal?:AbortSignal):Promise<T>{
  const response=await fetch(root+route,{cache:"no-store",signal,...(value===undefined?{}:{
    method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(value)})});
  const body=await response.json().catch(()=>null);
  if(!response.ok||body===null)throw new Error(body?.detail??"record_unavailable");
  return body as T;
}

function Form({fields,title,t,label,onSubmit,children,submit}:{fields:Field[];title:string;t:Translate;label:(v:string)=>string;
  onSubmit:(values:Values)=>Promise<void>;children?:ReactNode;submit?:string}){
  const [busy,setBusy]=useState(false);
  async function save(event:FormEvent<HTMLFormElement>){
    event.preventDefault();const data=Object.fromEntries(new FormData(event.currentTarget).entries()) as Values;
    setBusy(true);try{await onSubmit(data);}finally{setBusy(false);}
  }
  return <form aria-label={title} className="lit-form" onSubmit={save}>
    {fields.map(item=><label key={item.id} className={item.type==="textarea"?"lit-wide":item.type==="checkbox"?"lit-check":""}>
      <span>{t(item.en,item.ar)}</span>
      {item.options?<select name={item.id} required={item.required} defaultValue={item.required?"":undefined}>
        <option value="">{t("Select","اختيار")}</option>{item.options.map(choice=><option key={choice} value={choice}>{label(choice)}</option>)}
      </select>:item.type==="textarea"?<Textarea name={item.id} maxLength={4000} required={item.required}/>:
        <Input name={item.id} type={item.type??"text"} required={item.required} min={["page","order"].includes(item.id)?1:undefined}
          maxLength={item.id==="title"?160:undefined}/>}
    </label>)}
    {children}
    <div className="lit-wide"><Button className={buttonClass} disabled={busy} type="submit">{busy?t("Saving…","جارٍ الحفظ…"):submit??t("Save record","حفظ السجل")}</Button></div>
  </form>;
}

function RowList({rows,empty,render}:{rows:RecordRow[];empty:string;render:(row:RecordRow)=>ReactNode}){
  return rows.length?<div className="lit-record-list">{rows.map(render)}</div>:<p className="lit-empty">{empty}</p>;
}

export function LitigationWorkspace({initialSelected="",initialProceedings=false,initialOffice=false}:{initialSelected?:string;initialProceedings?:boolean;initialOffice?:boolean}){
  const [language,setLanguage]=useState<"ar"|"en">(useWorkspaceLocale());
  const [view,setView]=useState(initialSelected?"detail":initialOffice?"office":"dashboard");
  const [section,setSection]=useState<Section>(initialProceedings?"proceedings":"overview");
  const [catalog,setCatalog]=useState<Catalog>();
  const [dashboard,setDashboard]=useState<Dashboard>();
  const [register,setRegister]=useState<List>();
  const [detail,setDetail]=useState<Details>();
  const [active,setActive]=useState(initialSelected);
  const [recordType,setRecordType]=useState("");
  const [profile,setProfile]=useState<keyof typeof portraits>("litigation_strategist");
  const [filter,setFilter]=useState("offset=0");
  const [mode,setMode]=useState<"matter"|"proceeding">("matter");
  const [error,setError]=useState("");
  const [message,setMessage]=useState("");
  const [evidence,setEvidence]=useState<{anchor:Evidence;title:string;text:string;entry:string}>();
  const [running,setRunning]=useState(false);
  const [focus,setFocus]=useState(false);
  const {advance, generation}=useGeneration();
  const t:Translate=(en,ar)=>language==="en"?en:ar;
  const label=(value:string)=>language==="ar"?arabic[value]??value:value.replaceAll("_"," ").replace(/^./,c=>c.toUpperCase());
  const path="/matters/"+active;
  const labels=sections.find(item=>item[0]===section)??sections[0];

  const loadDetail=useCallback(async(id:string,expected:number)=>{
    const value=await request<Details>("/matters/"+id);
    if(expected===generation()){
      setDetail(value);
      setEvidence(preview=>preview&&value.entries.some(row=>row.id===preview.entry)?preview:undefined);
    }
  },[generation]);

  useEffect(()=>{
    const abort=new AbortController();
    request<Catalog>("/catalog",undefined,abort.signal).then(setCatalog).catch(e=>{if(!abort.signal.aborted)setError(e.message);});
    request<Dashboard>("/dashboard",undefined,abort.signal).then(setDashboard).catch(e=>{if(!abort.signal.aborted)setError(e.message);});
    return ()=>abort.abort();
  },[]);

  useEffect(()=>{
    if(view!=="register")return;
    const abort=new AbortController();
    request<List>("/matters?"+filter+"&view="+mode,undefined,abort.signal).then(setRegister)
      .catch(e=>{if(!abort.signal.aborted){setRegister(undefined);setError(e.message);}});
    return ()=>abort.abort();
  },[view,filter,mode]);

  useEffect(()=>{
    if(!active||view!=="detail")return;
    const reload=()=>{const expected=generation();void loadDetail(active,expected)
      .catch(e=>{if(expected===generation()){setDetail(undefined);setEvidence(undefined);setError(e.message);}});};
    const scrub=()=>{advance();setDetail(undefined);setEvidence(undefined);if(document.visibilityState==="visible")reload();};
    if(initialSelected)reload();
    const poll=window.setInterval(reload,15000);
    document.addEventListener("visibilitychange",scrub);
    return ()=>{window.clearInterval(poll);document.removeEventListener("visibilitychange",scrub);};
  },[active,view,loadDetail,advance,generation,initialSelected]);

  function changeView(next:string){
    advance();setView(next);setActive("");setEvidence(undefined);setDetail(undefined);setError("");setMessage("");
    if(next==="dashboard")void request<Dashboard>("/dashboard").then(setDashboard).catch(e=>setError(e.message));
  }

  async function open(id:string,target:Section="overview"){
    const expected=advance();setActive(id);setView("detail");setDetail(undefined);setEvidence(undefined);
    setSection(target);setRecordType("");setError("");setMessage("");
    try{await loadDetail(id,expected);}catch(e){if(expected===generation())setError((e as Error).message);}
  }

  async function submit(route:string,payload:unknown,next?: (result:RecordRow & Matter)=>void){
    const expected=generation();setError("");setMessage("");
    try{
      const result=await request<RecordRow & Matter>(route,payload);
      if(expected!==generation())return;
      if(next){next(result);return;}
      await loadDetail(active,expected);
      if(expected===generation())setMessage(t("Record saved","تم حفظ السجل"));
    }catch(e){if(expected===generation())setError((e as Error).message);}
  }

  function form(title:string,fields:Field[],fn:(values:Values)=>Promise<void>,submitLabel?:string,children?:ReactNode){
    return <Form key={title} title={title} fields={fields} t={t} label={label} onSubmit={fn} submit={submitLabel}>{children}</Form>;
  }

  function inputSource(v:Values){
    return v.document||v.version||v.quote?{document:v.document,version:v.version,page:Number(v.page||1),printed_page:v.printed_page||"",bundle_page:v.bundle_page||"",start:Number(v.start||0),quote:v.quote}:undefined;
  }

  function writeEntry(values:Values,kind:string){
    const keys=recordFields[kind]??[];
    const payload:Record<string,unknown>={title:values.title,details:values.details};
    for(const item of keys){const value=values[item.id];if(value)payload[item.id]=item.type==="number"?Number(value):item.type==="checkbox"?true:value;}
    if(kind==="deadline"){
      payload.rule={trigger_date:values.trigger_date||null,trigger_event:values.trigger_event,units:values.units,offset:Number(values.offset),
        timezone:values.timezone||"Asia/Dubai",weekend:(values.weekend||"").split(",").filter(Boolean).map(Number),
        holidays:(values.holidays||"").split(",").map(v=>v.trim()).filter(Boolean),calendar_confirmed:values.calendar_confirmed==="on",conditional:values.conditional==="on"};
      for(const name of ["trigger_date","trigger_event","units","offset","timezone","weekend","holidays","calendar_confirmed","conditional"])delete payload[name];
    }
    return submit(path+"/entries",{kind,payload,source:inputSource(values),proceeding:values.proceeding||null,related:values.related||null});
  }

  function amountTable(finance:Details["finance"]){
    const cells=Object.entries(finance).flatMap(([curr,buckets])=>Object.entries(buckets).map(([code,value])=>({curr,code,value})));
    return cells.length?<table><thead><tr><th>{t("Basis","الأساس")}</th><th>{t("Amount","المبلغ")}</th></tr></thead>
      <tbody>{cells.map(({curr,code,value})=><tr key={curr+code}><td>{code.split(".").map(label).join(" · ")}</td><td dir="ltr">{curr} {value}</td></tr>)}</tbody></table>:
      <p className="lit-empty">{t("No confirmed amounts available","لا تتوفر مبالغ مؤكدة")}</p>;
  }

  function sourceLink(row:RecordRow){
    const expected=generation();setError("");
    void request<{anchor:Evidence;title:string;text:string;entry:string}>(path+"/evidence/"+row.id).then(data=>{
      if(expected===generation())setEvidence(data);
    }).catch(e=>{if(expected===generation()){setEvidence(undefined);setError(e.message);}});
  }

  function cards(row:RecordRow){
    const descriptors=recordFields[row.kind]??[];
    const data=descriptors.filter(f=>row.payload[f.id]!==undefined&&row.payload[f.id]!==null&&row.payload[f.id]!=="");
    return <article className="lit-record" key={row.id}>
      <header><h3 dir="auto">{row.payload.title??label(row.kind)}</h3><span className="lit-state">{label(row.status)}</span></header>
      <small>{label(row.kind)}{row.proceeding_id&&" · "+(detail?.proceedings.find(item=>item.id===row.proceeding_id)?.reference??"")}</small>
      {text(row.payload.details)&&<p dir="auto">{text(row.payload.details)}</p>}
      {data.length>0&&<dl className="lit-metadata">{data.map(f=><div key={f.id}><dt>{t(f.en,f.ar)}</dt><dd dir="auto">{f.options?label(text(row.payload[f.id])):text(row.payload[f.id])}</dd></div>)}</dl>}
      {row.payload.result&&<p><strong>{row.payload.result.date??t("Requires clarification","بحاجة إلى توضيح")}</strong></p>}
      {row.anchor&&<div className="lit-source"><blockquote dir="auto">{row.anchor.quote}</blockquote>
        <Button variant="outline" className={buttonClass} onClick={()=>sourceLink(row)}>{t("Open source page","فتح صفحة المصدر")} {row.anchor.page}</Button>
      </div>}
      {row.payload.findings&&<ol className="lit-findings">{row.payload.findings.map(item=><li key={item.offset}><small>{item.labels.map(label).join(", ")} · {t("Offset","الموضع")} {item.offset}</small><div dir="auto">{item.text}</div></li>)}</ol>}
      {row.kind==="draft"&&row.document_id&&<Link className={buttonClass} href={"/workspace?litigationDraft="+row.document_id}>{t("Open Drafting Studio","فتح استوديو الصياغة")}</Link>}
      {row.kind==="contract_link"&&<Link className={buttonClass} href="/contracts">{t("Open Contracts","فتح العقود")}</Link>}
      {detail?.permissions.review&&["candidate","clarify"].includes(row.status)&&!["draft","opponent_analysis","judgment_analysis","contract_link","attachment"].includes(row.kind)&&
        <details><summary>{t("Record review","تسجيل المراجعة")}</summary>
          {form(t("Review","مراجعة")+" "+(row.payload.title??row.id),[
            options("decision","Decision","القرار",["confirmed","rejected","clarify"],true),field("reason","Reason","السبب","text",true)],
          v=>submit(path+"/entries/"+row.id+"/review",v),t("Save decision","حفظ القرار"))}</details>}
    </article>;
  }

  function transition(record:Matter|Proceeding,isProceeding:boolean){
    const targets=(isProceeding?catalog?.proceeding_states:catalog?.matter_states)?.[record.state]??[];
    if(!detail?.permissions.manage||!targets.length)return null;
    const id=isProceeding?(record as Proceeding).id:null;
    return <details><summary>{t("Change status","تغيير الحالة")}</summary>
      {form(t("Status change","تغيير الحالة")+" "+record.reference,[
        options("target","Target status","الحالة الجديدة",targets,true),
        field("effective","Effective date","تاريخ السريان","date",true),field("reason","Reason","السبب","text",true)],
      v=>submit(path+(id?"/proceedings/"+id:"")+"/state",{...v,record:v.record||null,expected:record.revision}),undefined,
      <label>{t("Confirmed supporting record","السجل المؤيد المؤكد")}<select name="record"><option value="">{t("Select when needed","اختر عند الحاجة")}</option>
        {detail.entries.filter(item=>item.status==="confirmed"&&item.proceeding_id===id).map(item=><option key={item.id} value={item.id}>{item.payload.title}</option>)}
      </select></label>)}</details>;
  }

  function proceedingTree(){
    if(!detail)return null;
    const branch=(parent:string|null):ReactNode=>detail.proceedings.filter(p=>p.parent_id===parent).map(p=><li key={p.id}>
      <article className="lit-record"><header><h3>{p.reference}</h3><span className="lit-state">{label(p.state)}</span></header>
        <p>{label(p.level)} · {label(p.forum)} {p.profile.circuit&&" · "+p.profile.circuit}</p>{transition(p,true)} <Link className={buttonClass} href={"/mail?target_kind=proceeding&target="+p.id}>{t("Correspondence","المراسلات")}</Link></article>
      {detail.proceedings.some(child=>child.parent_id===p.id)&&<ul>{branch(p.id)}</ul>}</li>);
    return <><ul className="lit-tree">{branch(null)}</ul>
      {!detail.proceedings.length&&<p className="lit-empty">{t("No visible proceedings","لا توجد إجراءات متاحة")}</p>}
      {detail.permissions.manage&&<details><summary>{t("Register proceeding","تسجيل إجراء")}</summary>
        {form(t("Proceeding registration","تسجيل إجراء"),[
          field("reference","Case reference","مرجع القضية","text",true),options("level","Judicial level","درجة التقاضي",catalog?.levels??[],true),
          options("forum","Forum","الجهة",catalog?.forums??[],true),field("year","Case year","سنة القضية","number"),
          field("registered","Registration date","تاريخ القيد","date"),field("circuit","Circuit","الدائرة"),
          field("jurisdiction","Jurisdiction","الاختصاص"),field("applicable_law","Applicable law","القانون الواجب التطبيق"),
          field("position","Procedural position","المركز الإجرائي"),field("restricted","Restrict this proceeding","تقييد هذا الإجراء","checkbox"),
          field("viewer","Additional authorized member ID","معرف عضو مخول إضافي")],
          v=>submit(path+"/proceedings",{...v,parent:v.parent||null,viewer:v.viewer||null,year:v.year?Number(v.year):null,registered:v.registered||null,restricted:v.restricted==="on"}),undefined,
          <label>{t("Parent proceeding","الإجراء الأصلي")}<select name="parent"><option value="">{t("None","بدون")}</option>
            {detail.proceedings.map(p=><option key={p.id} value={p.id}>{p.reference}</option>)}</select></label>)}</details>}
    </>;
  }

  function fileForm(){
    return <details><summary>{t("Upload supporting document","رفع مستند مؤيد")}</summary>
      <form aria-label={t("Upload supporting document","رفع مستند مؤيد")} onSubmit={event=>{
        event.preventDefault();const file=new FormData(event.currentTarget).get("file");
        if(!(file instanceof File)||file.size>400000){setError("invalid_attachment_size");return;}
        void file.arrayBuffer().then(buffer=>{const bytes=new Uint8Array(buffer);let value="";
          for(const byte of bytes)value+=String.fromCharCode(byte);
          const mime=file.type||(/\.docx$/i.test(file.name)?"application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            /\.pdf$/i.test(file.name)?"application/pdf":"text/plain");
          return submit(path+"/attachments",{filename:file.name,mime,base64:btoa(value)});
        });
      }} className="lit-form"><label>{t("Authorized synthetic file","ملف اصطناعي مصرح")}<Input name="file" type="file" accept=".txt,.pdf,.docx" required/></label>
      <Button className={buttonClass} type="submit">{t("Upload","رفع")}</Button></form>
    </details>;
  }

  function analyzeForm(){
    if(!detail?.permissions.manage)return null;
    return form(t("Delegate source analysis","تفويض تحليل المصدر"),[options("purpose","Analysis","التحليل",["opponent_analysis","judgment_analysis"],true)],
      async v=>{setRunning(true);try{await submit(path+"/analysis",v);}finally{setRunning(false);}},t("Assign analysis to أبو الدفوع","تكليف أبو الدفوع بالتحليل"),
      <label>{t("Source record","سجل المصدر")}<select name="evidence" required><option value="">{t("Select","اختر")}</option>
        {detail.entries.filter(row=>["evidence","judgment"].includes(row.kind)&&row.anchor).map(row=><option key={row.id} value={row.id}>{row.payload.title}</option>)}</select></label>);
  }

  function office(){
    const person=portraits[profile];
    const results=detail?.entries.filter(row=>["opponent_analysis","judgment_analysis"].includes(row.kind))??[];
    return <><div className="lit-team">{Object.values(portraits).filter(member=>!["mail_courier","corporate_records_officer","deadline_controller"].includes(member.id)).map(member=><button key={member.id} type="button"
      aria-pressed={member.id===profile} onClick={()=>setProfile(member.id as keyof typeof portraits)}>
      {member.portrait?<div aria-hidden="true" className="lit-portrait" style={{backgroundImage:"url("+member.portrait+")"}}/>:
        <div className="lit-portrait lit-placeholder"><Scale aria-hidden="true" size={22}/><small>{t("Temporary portrait","صورة مؤقتة")}</small></div>}
      <strong>{member.name.ar}</strong></button>)}</div>
      <article className="lit-record"><h3>{person.name.ar}</h3><p>{t(person.name.en,person.role.ar)}</p>
        <p>{t(person.personality.en,person.personality.ar)}</p><p>{t(person.review_responsibilities.en,person.review_responsibilities.ar)}</p>
        <small>{t(person.limitations.en,person.limitations.ar)}</small></article>
      {profile==="litigation_strategist"&&detail&&<>
        {running&&<p role="status">{t("Analyzing the selected source","جارٍ تحليل المصدر المحدد")}</p>}
        {analyzeForm()}
        <RowList rows={results} empty={t("No delegated findings on this matter","لا توجد نتائج مفوضة لهذه المسألة")} render={cards}/>
      </>}
    </>;
  }

  function detailContent(){
    if(!detail)return null;
    const slots=labels[3] as readonly string[];
    let rows=detail.entries.filter(row=>slots.includes(row.kind));
    if(section==="chronology"||section==="hearings")rows=rows.sort((a,b)=>text(a.payload.date??"9999").localeCompare(text(b.payload.date??"9999")));
    if(section==="strategy")rows=rows.sort((a,b)=>Number(a.payload.order??1000)-Number(b.payload.order??1000));
    const addable=slots.filter(kind=>!["draft","contract_link","opponent_analysis","judgment_analysis"].includes(kind)&&
        (!financialKinds.includes(kind)||detail.permissions.finance));
    const current=addable.includes(recordType)?recordType:addable[0];
    const extras=recordFields[current]??[];
    return <>
      {section==="overview"&&<><div className="lit-overview">{[["description","Dispute","النزاع"],["represented","Represented party","الطرف الممثل"],
        ["opponent","Opposing party","الخصم"],["requested_outcome","Requested outcome","النتيجة المطلوبة"]].map(([id,en,ar])=>
        <article key={id} className="lit-record"><h3>{t(en,ar)}</h3><p dir="auto">{detail.matter.profile?.[id]||t("Unrecorded","غير مسجل")}</p></article>)}</div>
        {transition(detail.matter,false)}<Link className={buttonClass} href={"/corporate?matter="+detail.matter.matter_id}>{t("Recorded representation","التمثيل المسجّل")}</Link><Link className={buttonClass} href={"/mail?target_kind=matter&target="+detail.matter.matter_id}>{t("Correspondence","المراسلات")}</Link><h3>{t("Activity history","سجل النشاط")}</h3><ol className="lit-history">{detail.history.map(item=>
          <li key={item.id}><time dir="ltr">{item.created_at.slice(0,10)}</time> <strong>{item.outcome?label(item.outcome):item.code}</strong>
            {item.reason&&<p dir="auto">{item.reason}</p>}</li>)}</ol></>}
      {section==="proceedings"&&proceedingTree()}
      {section==="office"&&office()}
      {section==="analysis"&&analyzeForm()}
      {section==="evidence"&&detail.permissions.manage&&fileForm()}
      {section==="evidence"&&detail.entries.some(row=>row.kind==="attachment")&&
        <details><summary>{t("Uploaded files and identifiers","الملفات المرفوعة ومعرفاتها")}</summary>
          {detail.entries.filter(row=>row.kind==="attachment").map(row=><article className="lit-record" key={row.id}>
            <strong>{row.payload.title}</strong><p dir="ltr">{row.document_id} · {row.version_id}</p></article>)}</details>}
      {section==="pleadings"&&detail.permissions.manage&&<details><summary>{t("Start Studio draft","بدء مسودة في الاستوديو")}</summary>
        {form(t("Start Studio draft","بدء مسودة في الاستوديو"),[field("title","Title","العنوان","text",true),
          options("document_type","Document type","نوع المستند",catalog?.studio_types??[],true),
          options("language","Language","اللغة",["ar","en","bilingual"],true),field("objective","Drafting objective","هدف الصياغة","textarea")],
          v=>submit(path+"/draft",{...v,proceeding:v.proceeding||null}),t("Create draft","إنشاء مسودة"),
          <label>{t("Proceeding","الإجراء")}<select name="proceeding"><option value="">{t("Matter level","على مستوى المسألة")}</option>
          {detail.proceedings.map(p=><option key={p.id} value={p.id}>{p.reference}</option>)}</select></label>)}</details>}
      {section==="contracts"&&detail.permissions.manage&&<details><summary>{t("Link executed contract","ربط عقد منفذ")}</summary>
        {form(t("Link executed contract","ربط عقد منفذ"),[field("contract","Contract ID","معرف العقد","text",true),
          field("version","Executed CLM version ID","معرّف النسخة المنفذة","text",true),field("reason","Relationship","العلاقة","text",true)],
          v=>submit(path+"/contract",v))}</details>}
      {section==="appeals"&&<p className="lit-note">{t("Create appeal or cassation instances in Proceedings and select the parent case.","أنشئ إجراء الاستئناف أو النقض من قسم الإجراءات وحدد القضية الأصلية.")}</p>}
      {section==="deadlines"&&detail.reminders.length>0&&<div className="lit-record"><h3>{t("Internal reminders","التذكيرات الداخلية")}</h3>
        <ul>{detail.reminders.map(r=><li key={r.entry_id}>{r.run_at.slice(0,10)} · {label(r.state)}</li>)}</ul></div>}
      {section==="finances"&&amountTable(detail.finance)}
      {!!slots.length&&<RowList rows={rows} empty={t("No visible records","لا توجد سجلات متاحة")} render={cards}/>}
      {current&&detail.permissions.manage&&<details><summary>{t("Add record","إضافة سجل")}</summary>
        {addable.length>1&&<label>{t("Record type","نوع السجل")}<select value={current} onChange={e=>setRecordType(e.target.value)}>
          {addable.map(kind=><option key={kind} value={kind}>{label(kind)}</option>)}</select></label>}
        {form(t("Add","إضافة")+" "+label(current),[field("title","Title","العنوان","text",true),field("details","Details","التفاصيل","textarea"),
          ...extras,...evidenceFields.map(f=>catalog?.source_required.includes(current)&&!["printed_page","bundle_page"].includes(f.id)?{...f,required:true}:f)],
          v=>writeEntry(v,current),undefined,<>
          <label>{t("Proceeding","الإجراء")}<select name="proceeding" required={proceedingKinds.includes(current)}><option value="">{t("Select","اختيار")}</option>
            {detail.proceedings.map(p=><option key={p.id} value={p.id}>{p.reference}</option>)}</select></label>
          <label>{t("Related record","السجل المرتبط")}<select name="related"><option value="">{t("None","بدون")}</option>
            {detail.entries.map(row=><option key={row.id} value={row.id}>{row.payload.title??label(row.kind)}</option>)}</select></label></>)}</details>}
    </>;
  }

  return <section className="litigation" lang={language} dir={language==="ar"?"rtl":"ltr"}>
    <header className="lit-heading"><div><h1><Landmark size={23} aria-hidden="true"/> {t("Litigation Center","مركز التقاضي")}</h1>
      <p>{t("Matters, proceedings and enforcement","المسائل والإجراءات والتنفيذ")}</p></div>
      <div className="lit-switch"><Link className={buttonClass+" lit-home"} href="/">{t("Home","الرئيسية")}</Link>
      <Button variant="outline" className={buttonClass} onClick={()=>setLanguage(language==="ar"?"en":"ar")}>{t("العربية","English")}</Button></div></header>
    <nav className="lit-nav" aria-label={t("Litigation navigation","التنقل في التقاضي")}>{[
      ["dashboard","Dashboard","لوحة المتابعة",Landmark],["register","Register","السجل",FileText],["intake","New matter","مسألة جديدة",BriefcaseBusiness],
      ["office","Intelligent Law Office","مكتب المحاماة الذكي",UsersRound],
    ].map(([key,en,ar,Icon])=>{const IconView=Icon as typeof Landmark;return <Button key={text(key)} className={buttonClass} variant="outline"
      aria-current={view===key?"page":undefined} onClick={()=>changeView(text(key))}><IconView size={16}/>{t(text(en),text(ar))}</Button>;})}</nav>
    {error&&<p className="lit-alert" role="alert">{t("Could not complete the request.","تعذر إكمال الطلب.")} <span dir="ltr">{error.replaceAll("_"," ")}</span></p>}
    {message&&<p className="lit-message" role="status">{message}</p>}
    <div className="lit-main">
      {view==="dashboard"&&<><h2>{t("Litigation dashboard","لوحة التقاضي")}</h2>
        {dashboard&&<><div className="lit-stats">{Object.entries(dashboard.matter_states).filter(([,value])=>value>0).map(([key,value])=>
          <article key={key}><strong>{value}</strong><span>{label(key)}</span></article>)}</div>
          {!dashboard.complete&&<p>{t("Reporting reached the result limit.","بلغ التقرير الحد الأقصى للنتائج.")}</p>}
          <div className="lit-overview"><article className="lit-record"><h3>{t("Confirmed hearings","الجلسات المؤكدة")}</h3>
            {dashboard.hearings.map(item=><p key={item.id}><button className="lit-text-button" onClick={()=>void open(item.matter_id,"hearings")}>{item.payload.title}</button> · {text(item.payload.date)}</p>)}</article>
            <article className="lit-record"><h3>{t("Lawyer-confirmed deadlines","المواعيد المؤكدة من المحامي")}</h3>
              {dashboard.deadlines.map(item=><p key={item.id}><button className="lit-text-button" onClick={()=>void open(item.matter_id,"deadlines")}>{item.payload.title}</button> · {item.payload.result?.date}</p>)}</article></div>
          <h3>{t("Confirmed financial records","السجلات المالية المؤكدة")}</h3>{amountTable(dashboard.finance)}</>}</>}
      {view==="register"&&<><header className="lit-subheading"><h2>{t("Litigation register","سجل التقاضي")}</h2>
        <div><a className={buttonClass} href={root+"/export"}>CSV</a> <a className={buttonClass} href={root+"/export?fmt=xlsx"}>Excel</a></div></header>
        <div className="lit-switch"><Button variant="outline" className={buttonClass} aria-pressed={mode==="matter"} onClick={()=>setMode("matter")}>{t("Matters","المسائل")}</Button>
          <Button variant="outline" className={buttonClass} aria-pressed={mode==="proceeding"} onClick={()=>setMode("proceeding")}>{t("Proceedings","الإجراءات")}</Button></div>
        {form(t("Filter register","تصفية السجل"),[field("q","Search by matter","البحث بالمسألة"),
          options("category","Category","الفئة",catalog?.categories??[]),options("state","Matter status","حالة المسألة",Object.keys(catalog?.matter_states??{})),
          options("forum","Forum","الجهة",catalog?.forums??[]),options("order","Sort","الترتيب",["recent","title","reference"])],
        async v=>{setFilter(new URLSearchParams({...v,order:v.order||"recent",offset:"0"}).toString());},t("Apply filters","تطبيق الفلاتر"))}
        <div className="lit-scroll"><table><thead><tr><th>{t("Reference","المرجع")}</th><th>{t("Matter","المسألة")}</th><th>{t("Category","الفئة")}</th>
          <th>{t("Status","الحالة")}</th>{mode==="proceeding"&&<th>{t("Court / case","المحكمة / القضية")}</th>}</tr></thead>
          <tbody>{register?.items.map(row=><tr key={row.proceeding_id??row.matter_id}><td dir="ltr">{row.reference}</td>
            <td><button className="lit-text-button" onClick={()=>void open(row.matter_id,mode==="proceeding"?"proceedings":"overview")}>{row.title}</button></td>
            <td>{label(row.category)}</td><td>{label(row.proceeding_state??row.state)}</td>
            {mode==="proceeding"&&<td>{label(row.forum??"")} · {row.case_reference}</td>}</tr>)}</tbody></table></div>
          {register?.items.length===0&&<p className="lit-empty">{t("No matching records","لا توجد سجلات مطابقة")}</p>}
          <div className="lit-switch">{Number(new URLSearchParams(filter).get("offset"))>0&&<Button className={buttonClass}
            onClick={()=>{const p=new URLSearchParams(filter);p.set("offset",String(Math.max(0,Number(p.get("offset"))-30)));setFilter(p.toString());}}>{t("Previous","السابق")}</Button>}
          {register?.next_offset!=null&&<Button className={buttonClass}
            onClick={()=>{const p=new URLSearchParams(filter);p.set("offset",String(register.next_offset));setFilter(p.toString());}}>{t("Next","التالي")}</Button>}</div></>}
      {view==="intake"&&<><h2>{t("New matter intake","استلام مسألة جديدة")}</h2>
        {form(t("Matter intake","استلام مسألة"),[field("title","Matter title","عنوان المسألة","text",true),
          options("category","Category","الفئة",catalog?.categories??[],true),field("department","Requesting department","القسم الطالب"),
          field("represented","Represented party","الطرف الممثل"),field("opponent","Opposing party","الخصم"),
          field("trigger_date","Relevant date","التاريخ المعني","date"),options("urgency","Urgency","الأولوية",["routine","urgent","critical"]),
          options("confidentiality","Confidentiality","السرية",["matter_scope","assigned_only"]),
          field("shared_matter","Existing matter ID, if applicable","معرف المسألة القائمة إن وجدت"),
          field("advisor","Advisor member ID, if assigned","معرف المحامي إن تم تعيينه"),
          field("description","Dispute description","وصف النزاع","textarea",true),field("requested_outcome","Requested outcome","النتيجة المطلوبة","textarea")],
        async v=>{await submit("/matters",{...v,urgency:v.urgency||"routine",confidentiality:v.confidentiality||"matter_scope",
          shared_matter:v.shared_matter||null,advisor:v.advisor||null,trigger_date:v.trigger_date||null},row=>{void open(row.matter_id);});},t("Create matter","إنشاء المسألة"))}</>}
      {view==="office"&&<><h2>{t("Intelligent Law Office","مكتب المحاماة الذكي")}</h2>{office()}</>}
      {view==="detail"&&detail&&<><header className="lit-subheading"><div><p className="lit-reference" dir="ltr">{detail.matter.reference}</p>
        <h2 dir="auto">{detail.matter.title}</h2><span className="lit-state">{label(detail.matter.state)}</span></div>
        <Button variant="outline" className={buttonClass} aria-pressed={focus} onClick={()=>setFocus(!focus)}>{focus?t("Show matter sections","عرض أقسام المسألة"):t("Focus mode","وضع التركيز")}</Button></header>
        <div className={focus?"lit-detail lit-focused":"lit-detail"}>
          {!focus&&<nav className="lit-side" aria-label={t("Matter sections","أقسام المسألة")}>{sections.map(([key,en,ar])=>
            <button type="button" key={key} aria-current={section===key?"page":undefined} onClick={()=>{advance();setSection(key);setRecordType("");setEvidence(undefined);setError("");setMessage("");}}>
              {key==="proceedings"&&<GitBranch size={13}/>} {t(en,ar)}</button>)}</nav>}
          <section className="lit-pane"><h3 className="lit-pane-title">{t(labels[1],labels[2])}</h3>
            {evidence&&<section className="lit-evidence" aria-label={t("Evidence preview","معاينة الدليل")}><header><strong dir="auto">{evidence.title}</strong>
              <Button className={buttonClass} variant="outline" onClick={()=>setEvidence(undefined)}>{t("Close preview","إغلاق المعاينة")}</Button></header>
              <p><span>{t("Page","الصفحة")} {evidence.anchor.page} · </span><code dir="ltr">{evidence.anchor.sha256}</code></p>
              <p className="lit-source-page" dir="auto">{Array.from(evidence.text).slice(0,evidence.anchor.start).join("")}<mark>{evidence.anchor.quote}</mark>{Array.from(evidence.text).slice(evidence.anchor.start+Array.from(evidence.anchor.quote).length).join("")}</p>
              </section>}
            {detailContent()}</section>
        </div></>}
    </div>
  </section>;
}
