"use client";

import { useWorkspaceLocale } from "@/components/workspace-locale";

import { useEffect, useState } from "react";
import { useMembers } from "@/lib/use-members";
import Link from "next/link";
import { ArrowLeft, BriefcaseBusiness, CalendarDays, Check, ClipboardList, Download, FileText, GitCompare, LayoutList,
  Search, ShieldCheck, Users } from "lucide-react";
import registry from "@/lib/intelligent-office.json";
import { api, studio as studioBase } from "@/app/workspace/studio/data";
import { VersionComparison } from "@/app/workspace/studio/sections";
import type { Comparison } from "@/app/workspace/studio/data";

type Lang = "en" | "ar";
type RecordValue = Record<string,unknown>;
type Row = {id:string; reference:string; title:string; category:string; department:string; state:string; risk:string;
  advisor:string; counterparty:string; expiry:string|null; notice_date:string|null; finance?:RecordValue};
type Contract = Row & {revision:number; owner_id:string; terms:RecordValue; financial_terms:RecordValue|null;
  working_version:string|null; approved_version:string|null; executed_version:string|null; counterparty_id:string|null};
type Version = {id:string; document_id:string; version_id:string; origin:string; digest:string; filename:string;
  mime_type:string; sequence:number; notes:string; received_on:string|null; sent_on:string|null};
type Entry = {id:string; status:string; kind:string; revision:number; payload:RecordValue; created_at:string};
type Detail = {contract:Contract; versions:Version[]; entries:Entry[]; events:RecordValue[]; approvals:RecordValue[];
  reminders:RecordValue[]; execution:RecordValue|null; permissions:{can_manage:boolean;can_approve:boolean;can_execute:boolean}};
type Intake = {id:string;status:string;revision:number;requester:string;advisor?:string;payload:RecordValue};
type Party = {id:string;name:string;payload:RecordValue;merged_into:string|null};
type Catalog = {categories:Record<string,string>;category_fields:Record<string,string[]>;departments:string[];
  request_types:string[];transitions:Record<string,string[]>;approval_policies:Record<string,Record<string,number>>};
type Dashboard={metrics:Record<string,number>;grouped:Record<string,RecordValue[]>;inbox:RecordValue[];as_of:string};
type FieldSpec = {choices?:{value:string;label:string}[];key:string;en:string;ar:string;type?:"text"|"date"|"number"|"textarea"|"member";options?:string[];required?:boolean;initial?:string};
type Translate = (en:string,ar:string)=>string;

const endpoint="/api/enterprise/clm";
const clean=(key:string)=>key.replaceAll("_"," ").replace(/^./,x=>x.toUpperCase());
const str=(value:unknown)=>value==null?"":String(value);
const states:Record<string,string>={intake:"الاستلام",drafting:"الصياغة",legal_review:"المراجعة القانونية",negotiation:"التفاوض",internal_approval:"الاعتماد الداخلي",
  pending_execution:"بانتظار التسجيل",executed:"موقّع ومؤكد",active:"ساري",renewal_review:"مراجعة التجديد",renewed:"مجدّد",expired:"منتهي",
  terminated:"مفسوخ",closeout:"الإقفال",archived:"مؤرشف",cancelled:"ملغى",rejected:"مرفوض",suspended:"معلّق",disputed:"متنازع عليه",
  submitted:"مقدّم",converted:"محول",clarification:"توضيح",returned:"معاد",candidate:"مرشّح",confirmed:"مؤكّد",scheduled:"مجدول",
  completed:"مكتمل",low:"منخفض",medium:"متوسط",high:"مرتفع",pending:"معلّق",available:"متاح",waived:"معفى",superseded:"مستبدل",
  nda:"عدم إفصاح",referral:"إحالة",brokerage:"وساطة",office_lease:"إيجار مكتبي",retail_lease:"إيجار تجزئة",service:"خدمات",
  sales:"المبيعات",marketing:"التسويق",finance:"المالية",procurement:"المشتريات",legal:"القانونية",leasing:"التأجير",
  human_resources:"الموارد البشرية",property_management:"إدارة الممتلكات",commercial:"تجاري",settlement:"تسوية",
  standard:"اعتيادي",financial:"مالي",escalated:"تصعيدي",approve:"اعتماد",approved:"معتمد",draft:"صياغة",
};
// تسميات عربية للمفاتيح التقنية (أنواع الحقول والأحداث والمصادر) حتى لا يظهر snake_case إنجليزي في الواجهة العربية.
const labels:Record<string,string>={
  contract:"العقد",contracts:"العقود",category:"النوع",department:"الإدارة",risk:"المخاطر",state:"الحالة",status:"الحالة",
  title:"العنوان",reference:"المرجع",counterparty:"الطرف المقابل",advisor:"المستشار",owner:"المسؤول",owner_id:"المسؤول",
  effective:"تاريخ النفاذ",commencement:"تاريخ البدء",expiry:"تاريخ الانتهاء",notice_date:"تاريخ الإخطار",
  governing_law:"القانون الحاكم",jurisdiction:"الاختصاص",represented_party:"الطرف الممثّل",external_reference:"المرجع الخارجي",
  nominal_value:"القيمة الاسمية",currency:"العملة",tax_treatment:"المعاملة الضريبية",payment_terms:"شروط الدفع",
  term:"المدة",duration:"المدة",rent:"الأجرة",deposit:"التأمين",premises:"العقار",property:"العقار",purpose:"الغرض",
  fee:"المقابل",commission:"العمولة",scope:"النطاق",services:"الخدمات",confidentiality:"السرية",
  notice_period:"مدة الإخطار",renewal:"التجديد",termination:"الإنهاء",payment:"الدفع",amount:"المبلغ",
  nda:"عدم إفصاح",origin:"المصدر",uploaded:"مرفوع",studio:"الاستوديو",imported:"مستورد",generated:"مولَّد",
  created:"أُنشئ",updated:"حُدّث",id:"المعرّف",created_at:"تاريخ الإنشاء",updated_at:"تاريخ التحديث",actor:"المنفّذ",
  code:"الرمز",kind:"النوع",revision:"رقم التعديل",payload:"التفاصيل",filename:"اسم الملف",digest:"البصمة",
  version:"الإصدار",version_id:"معرّف الإصدار",document_id:"معرّف المستند",sequence:"التسلسل",notes:"الملاحظات",note:"ملاحظة",
  summary:"الملخص",reason:"السبب",decision:"القرار",action:"الإجراء",priority:"الأولوية",normal:"عادي",urgent:"عاجل",
  due:"تاريخ الاستحقاق",legal_date:"التاريخ القانوني",trigger:"المحرّك",condition:"الشرط",description:"الوصف",
  obligated:"الطرف الملزم",beneficiary:"المستفيد",recurrence:"التكرار",none:"بلا",monthly:"شهري",annual:"سنوي",
  wet:"توقيع حي",electronic_reported:"توقيع إلكتروني مُبلَّغ",imported_unknown:"مستورد غير معروف",
  assign:"إسناد",clarify:"طلب توضيح",return:"إعادة",received:"وارد",sent:"صادر",internal:"داخلي",open:"مفتوح",accepted:"مقبول",
  rejected:"مرفوض",corporate:"شركة",individual:"فرد",reader:"قارئ",reviewer:"مراجع",finance:"المالية",
  findings:"النتائج",report:"التقرير",clauses:"البنود",clause:"البند",quote:"الاقتباس",section:"القسم",
  language:"اللغة",instructions:"التعليمات",en:"الإنجليزية",ar:"العربية",bilingual:"ثنائي اللغة",
  executed_on:"تاريخ التوقيع",execution_date:"تاريخ التوقيع",method:"طريقة التوقيع",signatory:"الموقّع",capacity:"الصفة",
  authority_evidence:"دليل الصلاحية",evidence_note:"ملاحظة الدليل",approved:"معتمد",pending:"معلّق",
};
const arLabel=(key:string)=>labels[key]??states[key]??clean(key);
const boolWords=(value:boolean,lang:"en"|"ar")=>lang==="ar"?(value?"نعم":"لا"):(value?"Yes":"No");
const money=["AED","USD","EUR","GBP","SAR","OMR","KWD","QAR","BHD","JPY"];
const f=(key:string,en:string,ar:string,type?:FieldSpec["type"],initial?:string):FieldSpec=>({key,en,ar,type,initial});
const options=(key:string,en:string,ar:string,values:string[],initial?:string):FieldSpec=>({key,en,ar,options:values,initial});
const u=(s:Record<string,string>,key:string)=>s[key]||null;

function Form({fields,label,t,name,submit,disabled=false}:{fields:FieldSpec[];label:string;t:Translate;
  name:string;submit:(values:Record<string,string>)=>Promise<void>;disabled?:boolean}) {
  const [values,setValues]=useState<Record<string,string>>({});
  const [waiting,setWaiting]=useState(false);
  const [error,setError]=useState("");
  const members=useMembers(fields.some(field=>field.type==="member"));
  return <form aria-label={name} className="clm-form" onSubmit={async event=>{
    event.preventDefault();setWaiting(true);setError("");
    const selected=Object.fromEntries(fields.map(field=>[field.key,values[field.key]??field.initial??""]));
    try{await submit(selected);}catch(reason){setError(reason instanceof Error?reason.message:"operation_unavailable");}finally{setWaiting(false);}
  }}>
    <div className="clm-form-grid">{fields.map(field=>{
      const title=t(field.en,field.ar);
      const value=values[field.key]??field.initial??"";
      return <label key={field.key}><span>{title}</span>
        {field.options?<select aria-label={title} value={value} required={field.required}
          onChange={e=>setValues({...values,[field.key]:e.target.value})}><option value="">{t("Choose","اختر")}</option>
          {field.options.map(item=><option key={item} value={item}>{t(clean(item),arLabel(item))}</option>)}</select>:
         field.choices&&field.choices.length?<select aria-label={title} value={value} required={field.required}
           onChange={e=>setValues({...values,[field.key]:e.target.value})}><option value="">{t("Choose","اختر")}</option>
           {field.choices.map(item=><option key={item.value} value={item.value}>{item.label}</option>)}</select>:
         field.type==="member"&&members?<select aria-label={title} value={value} required={field.required}
           onChange={e=>setValues({...values,[field.key]:e.target.value})}><option value="">{t("Choose a person","اختر شخصاً")}</option>
           {members.map(item=><option key={item.user_id} value={item.user_id}>{item.display_name||item.user_id}</option>)}</select>:
         field.type==="textarea"?<textarea aria-label={title} value={value} required={field.required}
           onChange={e=>setValues({...values,[field.key]:e.target.value})}/>:
         <input aria-label={title} type={field.type||"text"} value={value} required={field.required}
          onChange={e=>setValues({...values,[field.key]:e.target.value})}/>}
      </label>;
    })}</div>
    {error&&<p role="alert" className="clm-error">{t("Action could not be completed","تعذّر إتمام الإجراء")} · {error}</p>}
    <button type="submit" className="clm-primary" disabled={waiting||disabled}>{waiting?t("Working…","قيد التنفيذ…"):label}</button>
  </form>;
}

type StudioPick={id:string;title:string;document_type:string;language?:string};

function StudioPicker({t,initial,submit}:{t:Translate;initial?:string;
  submit:(values:{document:string;version:string;notes:string})=>Promise<void>}) {
  const [items,setItems]=useState<StudioPick[]|null>(null);
  const [loadError,setLoadError]=useState("");
  const [doc,setDoc]=useState(initial??"");
  const [notes,setNotes]=useState("");
  const [waiting,setWaiting]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{let live=true;
    api<StudioPick[]>(studioBase+"/documents").then(rows=>{if(live)setItems(rows);})
      .catch(reason=>{if(live)setLoadError(reason instanceof Error?reason.message:"operation_unavailable");});
    return()=>{live=false;};},[]);
  return <form aria-label="Pick Studio document" className="clm-form" onSubmit={async event=>{
    event.preventDefault();if(!doc)return;setWaiting(true);setError("");
    try{
      const details=await api<{current:{id:string}}>(studioBase+"/documents/"+doc);
      await submit({document:doc,version:details.current.id,notes});
    }catch(reason){setError(reason instanceof Error?reason.message:"operation_unavailable");}finally{setWaiting(false);}
  }}>
    <div className="clm-form-grid">
      <label><span>{t("Studio document","مستند الاستوديو")}</span>
        <select aria-label={t("Studio document","مستند الاستوديو")} value={doc} required onChange={e=>setDoc(e.target.value)}>
          <option value="">{items===null&&!loadError?t("Loading…","جارٍ التحميل…"):t("Choose a document","اختر مستنداً")}</option>
          {items?.map(item=><option key={item.id} value={item.id}>{item.title} · {item.document_type}</option>)}
        </select></label>
      <label><span>{t("Notes","الملاحظات")}</span>
        <input aria-label={t("Notes","الملاحظات")} value={notes} onChange={e=>setNotes(e.target.value)}/></label>
    </div>
    <p>{t("The latest saved version of the chosen document is linked.","يُربط آخر إصدار محفوظ من المستند المختار.")}</p>
    {loadError&&<p role="alert" className="clm-error">{t("Could not load Studio documents","تعذّر تحميل مستندات الاستوديو")} · {loadError}</p>}
    {error&&<p role="alert" className="clm-error">{t("Action could not be completed","تعذّر إتمام الإجراء")} · {error}</p>}
    <button type="submit" className="clm-primary" disabled={waiting||!doc}>{waiting?t("Working…","قيد التنفيذ…"):t("Link revision","ربط الإصدار")}</button>
  </form>;
}

function Facts({data,lang,depth=0}:{data:unknown;lang:"en"|"ar";depth?:number}) {
  if (data==null||data==="") return <span>—</span>;
  if (typeof data==="boolean") return <span>{boolWords(data,lang)}</span>;
  if (typeof data!=="object") return <span dir="auto">{String(data)}</span>;
  const entries:[string,unknown][]=Array.isArray(data)?data.map((v,i)=>[String(i+1),v]):Object.entries(data as RecordValue);
  if (!entries.length) return <span>{lang==="ar"?"لا توجد بيانات":"No data"}</span>;
  return <dl className="clm-facts" data-depth={depth}>{entries.map(([k,v])=><div key={k}>
    <dt>{Array.isArray(data)?"#"+k:lang==="ar"?arLabel(k):clean(k)}</dt><dd><Facts data={v} lang={lang} depth={depth+1}/></dd></div>)}</dl>;
}

function Data({data,lang}:{data:unknown;lang:"en"|"ar"}) {
  return <div className="clm-data-view">
    <Facts data={data} lang={lang}/>
    <details className="clm-tech"><summary>{lang==="ar"?"تفاصيل تقنية":"Technical details"}</summary>
      <pre className="clm-data" dir="ltr">{JSON.stringify(data,null,2)}</pre></details>
  </div>;
}

function Badge({value,lang}:{value:string;lang:Lang}) {
  return <span data-value={value} className="clm-badge">{lang==="ar"?arLabel(value):clean(value)}</span>;
}

/** ثلاث تبويبات ظاهرة فقط؛ وما بقيها تحت «المزيد». */
const CONTRACT_PRIMARY=["overview","documents","obligation"];
const tabList=[
  ["overview","Overview","نظرة عامة"],["documents","Documents and versions","المستندات والإصدارات"],
  ["negotiation","Negotiation","التفاوض"],["review","Legal review","المراجعة القانونية"],
  ["approvals","Approvals","الاعتمادات"],["obligation","Obligations","الالتزامات"],
  ["financial","Financial schedule","الجدول المالي"],["date","Renewal and notices","التجديد والإخطارات"],
  ["relationships","Relationships","العلاقات"],["execution","Execution","تسجيل التوقيع"],["audit","Audit history","سجل التدقيق"],
] as const;

export function ContractWorkspace({initialSelected="",initialOffice=false}:{initialSelected?:string;initialOffice?:boolean}){
  const lang:Lang=useWorkspaceLocale()==="en"?"en":"ar";
  const t:Translate=(en,ar)=>lang==="ar"?ar:en;
  const lbl=(key:string)=>lang==="ar"?arLabel(key):clean(key);
  const [screen,setScreen]=useState(initialSelected?"detail":initialOffice?"office":"dashboard");
  const [kit,setKit]=useState<Catalog>();
  const [rows,setRows]=useState<Row[]>([]);
  const filterMembers=useMembers();
  const [dash,setDash]=useState<Dashboard>();
  const [me,setMe]=useState<{user_id:string;can_manage:boolean}>();
  const [requests,setRequests]=useState<Intake[]>([]);
  const [parties,setParties]=useState<Party[]>([]);
  const [detail,setDetail]=useState<Detail>();
  const [active,setActive]=useState<string|undefined>(initialSelected||undefined);
  const [tab,setTab]=useState<string>("overview");
  const [view,setView]=useState("table");
  const [filters,setFilters]=useState<Record<string,string>>({});
  const [query,setQuery]=useState("");
  const [page,setPage]=useState(1);
  const [next,setNext]=useState(false);
  const [error,setError]=useState("");
  const [status,setStatus]=useState("");
  const [profile,setProfile]=useState<keyof typeof registry>("contract_counsel");
  const [office,setOffice]=useState(false);
  const [comparison,setComparison]=useState<Comparison>();
  const [showColumns,setShowColumns]=useState(false);
  const [columns,setColumns]=useState({finance:true,date:true,risk:true});
  const [file,setFile]=useState<File>();
  const [analysisVersion,setAnalysisVersion]=useState("");
  const [activity,setActivity]=useState<{entry:string;report:unknown;character:string;activity:string}>();
  const [working,setWorking]=useState(false);
  const [cp,setCp]=useState("");
  const d=detail?.contract;
  const member=registry[profile];
  const canManage=detail?.permissions.can_manage;
  const catOptions=Object.keys(kit?.categories??{});
  const pathname=(id:string)=>endpoint+"/contracts/"+id;
  const itemPath=d?pathname(d.id):"";
  const authenticated=!!me;

  function clearContract(){
    setDetail(undefined);setComparison(undefined);setActivity(undefined);setActive(undefined);
  }

  useEffect(()=>{
    const ctrl=new AbortController();
    Promise.all([api<Catalog>(endpoint+"/catalog",undefined,ctrl.signal),api<{user_id:string;can_manage:boolean}>(endpoint+"/identity",undefined,ctrl.signal)])
      .then(([catalog,identity])=>{setKit(catalog);setMe(identity);})
      .catch((reason:Error)=>{if(!ctrl.signal.aborted)setError(reason.message);});
    return ()=>ctrl.abort();
  },[]);

  useEffect(()=>{
    if(!authenticated)return;
    const ctrl=new AbortController();
    const options=new URLSearchParams({...Object.fromEntries(Object.entries(filters).filter(([,value])=>value)),page:String(page),q:query});
    api<{rows:Row[];next:boolean}>(endpoint+"/contracts?"+options,undefined,ctrl.signal).then(value=>{setRows(value.rows);setNext(value.next);})
      .catch((reason:Error)=>{if(!ctrl.signal.aborted){setRows([]);setError(reason.message);}});
    return ()=>ctrl.abort();
  },[authenticated,page,filters,query]);

  useEffect(()=>{
    if(!authenticated)return;
    const ctrl=new AbortController();
    api<Dashboard>(endpoint+"/dashboard",undefined,ctrl.signal).then(setDash).catch((reason:Error)=>{if(!ctrl.signal.aborted){setDash(undefined);setError(reason.message);}});
    if(screen==="requests")api<Intake[]>(endpoint+"/requests",undefined,ctrl.signal).then(setRequests).catch((reason:Error)=>{if(!ctrl.signal.aborted)setError(reason.message);});
    if(me?.can_manage&&(screen==="requests"||screen==="counterparties"||screen==="detail"))
      api<Party[]>(endpoint+"/counterparties",undefined,ctrl.signal).then(setParties).catch((reason:Error)=>{if(!ctrl.signal.aborted)setError(reason.message);});
    return ()=>ctrl.abort();
  },[authenticated,screen,me?.can_manage]);

  useEffect(()=>{
    if(!active)return;
    const ctrl=new AbortController();
    function refreshVisible(){
      api<Detail>(endpoint+"/contracts/"+active,undefined,ctrl.signal).then(value=>{
        setDetail(value);
        setAnalysisVersion(prior=>value.versions.some(item=>item.id===prior)?
          prior:value.contract.working_version??value.contract.executed_version??"");
        setActivity(prior=>prior&&value.entries.some(row=>row.id===prior.entry)?prior:undefined);
        setComparison(undefined);
      }).catch(()=>{if(!ctrl.signal.aborted){setDetail(undefined);setActive(undefined);setActivity(undefined);setComparison(undefined);setScreen("register");setError("access_changed");}});
    }
    refreshVisible();
    const timer=window.setInterval(refreshVisible,15000);
    window.addEventListener("focus",refreshVisible);
    return ()=>{window.clearInterval(timer);window.removeEventListener("focus",refreshVisible);ctrl.abort();};
  },[active]);

  async function reload(id:string){
    const value=await api<Detail>(pathname(id));
    setDetail(prior=>prior?.contract.id===id?value:prior);
    setAnalysisVersion(prior=>value.versions.some(item=>item.id===prior)?prior:value.contract.working_version??value.contract.executed_version??"");
  }

  function open(id:string){
    clearContract();setError("");setStatus("");setScreen("detail");setTab("overview");setActive(id);
  }

  async function action(path:string,body:unknown,success?:string){
    if(!d)return;
    await api(itemPath+path,body);
    await reload(d.id);
    setStatus(success??t("Change recorded","تم تسجيل التغيير"));
  }

  async function intakeAction(item:Intake,operation:string,values:Record<string,string>={}){
    const result=await api<{contract?:string}>(endpoint+"/requests/"+item.id+"/action",
      {action:operation,revision:item.revision,note:values.note??"",advisor:u(values,"advisor"),priority:u(values,"priority"),counterparty:cp||null});
    setRequests(await api<Intake[]>(endpoint+"/requests"));
    if(result.contract)await open(result.contract);
  }

  async function attachment(selected?:File){
    if(!selected||selected.size>400000)throw new Error("select_file_up_to_400_kb");
    const content=new Uint8Array(await selected.arrayBuffer());
    let plain="";
    for(const byte of content)plain+=String.fromCharCode(byte);
    const suffix=selected.name.split(".").at(-1)?.toLowerCase();
    const mime={docx:"application/vnd.openxmlformats-officedocument.wordprocessingml.document",pdf:"application/pdf",txt:"text/plain"}[suffix??""];
    if(!mime)throw new Error("choose_pdf_docx_or_text");
    return {filename:selected.name,mime,base64:btoa(plain)};
  }

  function navigate(key:string){clearContract();setScreen(key);setError("");setStatus("");}
  function filter(key:string,value:string){setFilters(previous=>({...previous,[key]:value}));setPage(1);}
  function guarded(fun:()=>Promise<void>){
    return async()=>{setError("");try{await fun();}catch(reason){setError(reason instanceof Error?reason.message:"action_unavailable");}};
  }

  async function analyze(operation:"review"|"extract"){
    if(!d||!analysisVersion)return;
    setWorking(true);setStatus("");setError("");
    try{
      const result=await api<{entry:string;report:unknown;character:string;activity:string}>(itemPath+"/analysis",
        {revision:d.revision,version:analysisVersion,language:lang,operation});
      setActivity(result);await reload(d.id);
      setStatus(t("Findings available for human review","النتائج متاحة للمراجعة البشرية"));
    }catch(reason){setError(reason instanceof Error?reason.message:"analysis_unavailable");}finally{setWorking(false);}
  }

  const officePanel=<section className="clm-office" aria-label={t("Intelligent Legal Office","المكتب القانوني الذكي")}>
    <h2>{t("Intelligent Legal Office","المكتب القانوني الذكي")}</h2>
    <div className="clm-team">{Object.values(registry).filter(person=>!["litigation_strategist","mail_courier","corporate_records_officer","deadline_controller"].includes(person.id)).map(person=><button key={person.id}
      aria-pressed={profile===person.id} onClick={()=>setProfile(person.id as keyof typeof registry)}>
      {person.portrait?
        // eslint-disable-next-line @next/next/no-img-element
        <img src={person.portrait} alt="" width="72" height="78"/>:
        <span className="clm-portrait"><BriefcaseBusiness size={25}/><small>{t("Temporary portrait","صورة مؤقتة")}</small></span>}
      <strong lang="ar">{person.name.ar}</strong>
      {person.id==="contract_counsel"&&<small>{working?t("Assigned","مُسندة"):activity?t("Findings available","النتائج متاحة"):t("Available","متاح")}</small>}
    </button>)}</div>
    <section className="clm-profile" aria-label={t("Employee profile","ملف الموظف")}>
      <h3>{member.name.ar}</h3><p>{member.role[lang]} · {member.personality[lang]}</p><p>{member.limitations[lang]}</p>
      {profile==="contract_counsel"&&<><p lang="ar" dir="rtl">«العقد لا ينتهي عند التوقيع، بل يبدأ العمل الحقيقي بعده.»</p>
        {d&&<div className="clm-actions">
          <select aria-label={t("Delegation source version","الإصدار للمهمة")} value={analysisVersion} onChange={e=>setAnalysisVersion(e.target.value)}>
            <option value="">{t("Choose version","اختر إصداراً")}</option>{detail?.versions.map(v=><option key={v.id} value={v.id}>{v.filename} · {v.origin}</option>)}</select>
          <button disabled={!canManage||!analysisVersion||working} className="clm-primary" onClick={()=>void analyze("extract")}>{t("Assign extraction","إسناد الاستخراج")}</button>
          <button disabled={!canManage||!analysisVersion||working} onClick={()=>void analyze("review")}>{t("Assign clause review","إسناد مراجعة البنود")}</button>
        </div>}
        {activity&&<details open><summary>{t("Inspect actual findings","معاينة النتائج الفعلية")}</summary><Data lang={lang} data={activity.report}/></details>}
      </>}
    </section>
  </section>;

  function contractRegister(){
    return <section className="clm-surface">
      <div className="clm-surface-title"><div><h2>{t("Contract register","سجل العقود")}</h2>
        <p>{t("Search agreements and follow their current lifecycle stage.","ابحث عن الاتفاقيات وتابع مرحلة كل عقد.")}</p></div>
        <div className="clm-actions">
          <button aria-pressed={view==="table"} onClick={()=>setView("table")}><LayoutList size={15}/>{t("Table","جدول")}</button>
          <button aria-pressed={view==="board"} onClick={()=>setView("board")}>{t("Lifecycle board","لوحة المراحل")}</button>
          <a className="clm-button" href={endpoint+"/export?format=csv"}><Download size={14}/>CSV</a>
          <a className="clm-button" href={endpoint+"/export?format=xlsx"}>Excel</a>
          <button onClick={()=>setShowColumns(!showColumns)} aria-expanded={showColumns}>{t("Columns","الأعمدة")}</button>
        </div></div>
      {showColumns&&<div className="clm-actions">{Object.entries(columns).map(([key,checked])=><label key={key}>
        <input type="checkbox" checked={checked} onChange={e=>setColumns({...columns,[key]:e.target.checked})}/>{lbl(key)}</label>)}</div>}
      <div className="clm-filters">
        <label><Search size={15}/><input aria-label={t("Search contracts","بحث العقود")} placeholder={t("Reference, title or counterparty","المرجع أو العنوان أو الطرف")} value={query} onChange={e=>{setQuery(e.target.value);setPage(1);}}/></label>
        {[
          ["state","Lifecycle","المرحلة",Object.keys(kit?.transitions??{})],["category","Type","النوع",catOptions],
          ["department","Department","الإدارة",kit?.departments??[]],["risk","Risk","المخاطر",["pending","low","medium","high"]],
          ["renewal","Renewal","التجديد",["fixed","indefinite","automatic","optional","agreement"]],
          ["sort","Sort","الترتيب",["recent","title","expiry","lifecycle"]],
        ].map(([key,en,ar,items])=><select key={String(key)} aria-label={t(String(en),String(ar))} value={filters[String(key)]??""}
          onChange={e=>filter(String(key),e.target.value)}><option value="">{t(String(en),String(ar))}</option>
          {(items as string[]).map(option=><option key={option} value={option}>{lbl(option)}</option>)}</select>)}
        <details><summary>{t("More filters","مرشحات أخرى")}</summary>
          <div className="clm-filters"><label>{t("Expiry from","الانتهاء من")}<input type="date" onChange={e=>filter("expiry_from",e.target.value)}/></label>
          <label>{t("Expiry to","الانتهاء إلى")}<input type="date" onChange={e=>filter("expiry_to",e.target.value)}/></label>
          <label>{t("Advisor","المستشار")}{filterMembers?<select onChange={e=>filter("advisor",e.target.value)}><option value="">{t("All","الكل")}</option>{filterMembers.map(m=><option key={m.user_id} value={m.user_id}>{m.display_name||m.user_id}</option>)}</select>:<input onBlur={e=>filter("advisor",e.target.value)}/>}</label></div>
        </details>
      </div>
      {view==="board"?<div className="clm-board">
        {Object.keys(kit?.transitions??{}).filter(key=>rows.some(row=>row.state===key)).map(state=><section key={state}>
          <h3><Badge value={state} lang={lang}/></h3>
          {rows.filter(row=>row.state===state).map(row=><button key={row.id} onClick={()=>void open(row.id)}>
            <strong>{row.title}</strong><span>{row.reference}</span><small>{row.counterparty}</small>
          </button>)}</section>)}
      </div>:<div className="clm-table-wrap"><table><thead><tr>
        <th>{t("Reference and contract","المرجع والعقد")}</th><th>{t("Counterparty","الطرف المقابل")}</th>
        <th>{t("Department","الإدارة")}</th><th>{t("Lifecycle","المرحلة")}</th>
        {columns.risk&&<th>{t("Risk","المخاطر")}</th>}{columns.date&&<th>{t("Expiry / notice","الانتهاء / الإخطار")}</th>}
        {columns.finance&&<th>{t("Nominal value","القيمة الاسمية")}</th>}
      </tr></thead><tbody>{rows.map(row=><tr key={row.id}>
        <td><button className="clm-text-button" onClick={()=>void open(row.id)}>{row.title}</button><small>{row.reference} · {lbl(row.category)}</small></td>
        <td>{row.counterparty||"—"}</td><td>{lbl(row.department)}</td><td><Badge value={row.state} lang={lang}/></td>
        {columns.risk&&<td><Badge value={row.risk} lang={lang}/></td>}{columns.date&&<td>{row.expiry||"—"}<small>{row.notice_date}</small></td>}
        {columns.finance&&<td dir="ltr">{[row.finance?.currency,row.finance?.nominal_value].filter(Boolean).join(" ")||"—"}</td>}
      </tr>)}</tbody></table></div>}
      {!rows.length&&<p className="clm-empty">{t("No contracts match this view.","لا توجد عقود تطابق هذا العرض.")}</p>}
      <footer className="clm-actions"><button disabled={page===1} onClick={()=>setPage(page-1)}>{t("Previous","السابق")}</button>
      <span>{t("Page","الصفحة")} {page}</span><button disabled={!next} onClick={()=>setPage(page+1)}>{t("Next","التالي")}</button></footer>
    </section>;
  }

  function requestScreen(){
    const fields=[
      {...f("title","Request title","عنوان الطلب"),required:true}, {...options("category","Contract type","نوع العقد",catOptions,"nda"),required:true},
      options("department","Requesting department","الإدارة الطالبة",kit?.departments??[],"legal"),
      options("request_kind","Request kind","نوع الطلب",kit?.request_types??[],"draft"),
      f("proposed_party","Proposed counterparty","الطرف المقترح"),f("desired_date","Requested completion","تاريخ الإنجاز المطلوب","date"),
      options("priority","Priority","الأولوية",["low","normal","urgent"],"normal"),
      {...f("objective","Business objective","الهدف التجاري","textarea"),required:true},
      f("commercial_terms","Commercial terms","الشروط التجارية","textarea"),f("instructions","Instructions","تعليمات","textarea"),
    ];
    return <div className="clm-stack">{me?.can_manage&&<section className="clm-surface">
      <h2>{t("New contract","عقد جديد")}</h2>
      <p>{t("Creates the contract at once. No request or approval steps.","ينشئ العقد فوراً بلا خطوات طلب أو قبول.")}</p>
      <Form t={t} name="Quick contract" label={t("Create contract","إنشاء العقد")} fields={[
        {...f("title","Contract title","عنوان العقد"),required:true},
        {...options("category","Contract type","نوع العقد",catOptions,"service"),required:true},
        f("counterparty","Counterparty name","اسم الطرف الآخر"),
        {...f("objective","What is it for?","ما الغرض منه؟","textarea"),required:true}]}
        submit={async values=>{
          const made=await api<{id:string}>(endpoint+"/contracts/quick",{title:values.title,category:values.category||"service",
            counterparty:values.counterparty||"",objective:values.objective});
          await open(made.id);
        }}/></section>}<section className="clm-surface">
      <h2>{t("New contract request","طلب عقد جديد")}</h2>
      <Form fields={fields} label={t("Submit request","إرسال الطلب")} name={t("Contract intake","استلام العقد")} t={t} submit={async values=>{
        await api(endpoint+"/requests",{...values,desired_date:u(values,"desired_date")});
        setRequests(await api<Intake[]>(endpoint+"/requests"));setStatus(t("Request submitted","تم إرسال الطلب"));
      }}/></section><section className="clm-surface"><h2>{t("Intake queue","طلبات العقود")}</h2>
      {requests.map(item=><article className="clm-item" key={item.id}>
        <div className="clm-surface-title"><div><h3>{str(item.payload.title)}</h3><p>{str(item.payload.objective)}</p></div><Badge value={item.status} lang={lang}/></div>
        {!["converted","cancelled"].includes(item.status)&&<div className="clm-actions">
          {me?.can_manage&&item.status!=="intake"&&<button onClick={guarded(()=>intakeAction(item,"accept"))}>{t("Accept intake","قبول الطلب")}</button>}
          {me?.can_manage&&item.status==="intake"&&<><select aria-label={t("Confirmed counterparty","الطرف المؤكّد")} value={cp} onChange={e=>setCp(e.target.value)}>
            <option value="">{t("Choose counterparty","اختر الطرف المقابل")}</option>{parties.filter(p=>!p.merged_into).map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select>
            <button className="clm-primary" onClick={guarded(()=>intakeAction(item,"convert"))}>{t("Convert to contract","تحويل إلى عقد")}</button></>}
          <button onClick={guarded(()=>intakeAction(item,"cancel"))}>{t("Cancel","إلغاء")}</button>
        </div>}
        {me?.can_manage&&!["converted","cancelled"].includes(item.status)&&<details><summary>{t("Assign or request clarification","إسناد أو طلب توضيح")}</summary>
          <Form t={t} name="Request action" label={t("Record action","تسجيل الإجراء")} fields={[
            options("action","Action","الإجراء",["assign","clarify","return"],"assign"),f("advisor","Advisor","المستشار","member"),
            options("priority","Priority","الأولوية",["low","normal","urgent"]),f("note","Message","الرسالة","textarea")]}
            submit={values=>intakeAction(item,values.action,values)}/>
        </details>}
      </article>)}
      </section></div>;
  }

  function partyScreen(){
    return <section className="clm-surface"><h2>{t("Counterparties","الأطراف المقابلة")}</h2>
      <Form t={t} name={t("New counterparty","طرف مقابل جديد")} label={t("Add counterparty","إضافة طرف مقابل")} fields={[
        {...f("name","Legal name","الاسم القانوني"),required:true},options("kind","Type","النوع",["corporate","individual"],"corporate"),
        f("registration","Registration","التسجيل"),f("jurisdiction","Jurisdiction","الاختصاص"),f("contact","Contact","الاتصال"),
        f("representative","Representative","الممثل"),f("capacity","Claimed capacity","الصفة المدعاة")]}
        submit={async values=>{
          const {representative,capacity,...data}=values;
          await api(endpoint+"/counterparties",{...data,representatives:representative&&capacity?
            [{name:representative,capacity,role:"representative"}]:[]});setParties(await api<Party[]>(endpoint+"/counterparties"));
        }}/>
      {parties.map(p=><article className="clm-item" key={p.id}><h3>{p.name}</h3><small>{str(p.payload.kind)} · {str(p.payload.jurisdiction)}</small>
        <details><summary>{t("Record details","تفاصيل السجل")}</summary><Data lang={lang} data={{...p.payload,id:p.id,merged_into:p.merged_into}}/></details>
        {!p.merged_into&&<details><summary>{t("Reconcile confirmed duplicate","تسوية تكرار مؤكد")}</summary><Form name="Reconcile" t={t}
          fields={[{...f("target","Canonical counterparty","الطرف الأصلي"),choices:parties.filter(x=>x.id!==p.id&&!x.merged_into).map(x=>({value:x.id,label:x.name}))},f("reason","Reason","السبب")]}
          label={t("Reconcile","تسوية")} submit={async value=>{await api(endpoint+"/counterparties/"+p.id+"/reconcile",value);setParties(await api<Party[]>(endpoint+"/counterparties"));}}/></details>}
      </article>)}
    </section>;
  }

  function detailScreen(){
    if(!d||!detail)return <p className="clm-empty">{t("Loading contract…","جارِ تحميل العقد…")}</p>;
    const versions=detail.versions;
    const workingVersion=versions.find(v=>v.id===d.working_version);
    const approvedVersion=versions.find(v=>v.id===d.approved_version);
    const executedVersion=versions.find(v=>v.id===d.executed_version);
    const originOptions=versions.map(item=>item.id);
    const selectVersion=(key:string,en:string,ar:string,initial?:string)=>options(key,en,ar,originOptions,initial);
    const warnings=["request","cancelled","archived","closeout","terminated","rejected"];
    const mayEdit=!warnings.includes(d.state)&&canManage;
    const corporateAuthority="/corporate?contract="+d.id;
    const relatedMail="/mail?target_kind=contract&target="+d.id;
    const studioLink=workingVersion?.origin==="studio"?"/workspace?contractDraft="+workingVersion.document_id:null;
    const renderVersion=(v:Version)=>{
      return <article className="clm-item" key={v.id}>
        <div className="clm-surface-title"><div><strong>{v.filename} · v{v.sequence}</strong><p>{lbl(v.origin)} · {v.digest.slice(0,12)}</p></div>
          <div className="clm-actions">{v.id===d.working_version&&<Badge value="working" lang={lang}/>}
            {v.id===d.approved_version&&<Badge value="approved" lang={lang}/>}
            {v.id===d.executed_version&&<Badge value="executed" lang={lang}/>}
            {v.origin==="studio"?<Link className="clm-button" href={"/workspace?contractDraft="+v.document_id}>{t("Open Studio","فتح الاستوديو")}</Link>:
              <a className="clm-button" href={"/api/enterprise/documents/"+v.document_id+"/versions/"+v.version_id+"/content"}>{t("Private download","تنزيل خاص")}</a>}
          </div>
        </div>
        <small>{v.id} · {v.received_on||v.sent_on||t("Internal","داخلي")}</small>
        {v.notes&&<p dir="auto">{v.notes}</p>}
      </article>;
    };

    function entryForm(kind:"obligation"|"financial"|"date"|"termination"|"renewal") {
      const specification=[selectVersion("version","Source version","الإصدار المصدر",d?.executed_version??d?.working_version??""),
        f("section","Page or Studio section ID","رقم الصفحة أو القسم"),f("quote","Exact clause quotation","الاقتباس الحرفي","textarea")];
      const extras:FieldSpec[]=kind==="obligation"?[
        options("kind","Obligation type","نوع الالتزام",["payment","deliverable","reporting","insurance","guarantee","confidentiality","maintenance",
          "performance","handover","notice","renewal","return","submission","survival"],"deliverable"),
        f("description","Obligation","الالتزام"),f("obligated","Obligated party","الطرف الملزم"),f("beneficiary","Beneficiary","المستفيد"),
        f("owner","Internal owner","المسؤول الداخلي","member",me?.user_id),
        f("due","Due date","تاريخ الاستحقاق","date"),options("recurrence","Recurrence","التكرار",["none","monthly","annual"],"none"),
        f("trigger","Trigger","الشرط المحرّك"),f("condition","Condition","الشرط"),
      ]:kind==="financial"?[
        options("kind","Schedule type","نوع الجدول",["fixed","installment","rent","fee","commission","revenue","deposit","retention","guarantee","penalty","tax","milestone"],"fee"),
        options("currency","Currency","العملة",money,"AED"),f("basis","Decimal basis","أساس القيمة"),f("percentage","Percentage","النسبة"),
        f("escalation","Escalation percentage","نسبة الزيادة",undefined,"0"),f("periods","Periods","الفترات","number","1"),
        f("condition","Payment condition","شرط الدفع"),f("due","Due date","تاريخ الاستحقاق","date"),
      ]:kind==="date"?[
        options("purpose","Purpose","الغرض",["renewal_decision","notice","expiry","termination","cure","grace","survival","obligation"],"notice"),
        options("basis","Source classification","تصنيف المصدر",["contract","internal","statutory_unverified"],"contract"),
        f("trigger_date","Trigger date","التاريخ المحرّك","date"),f("trigger_event","Trigger event","الحدث المحرّك",undefined,"Contract expiry"),
        options("units","Calendar basis","أساس التقويم",["calendar_days","business_days","months"],"calendar_days"),
        f("offset","Signed offset","الإزاحة الموجبة أو السالبة","number","-30"),
        options("calendar_confirmed","Calendar confirmed","التقويم مؤكّد",["no","yes"],"no"),
        f("weekend","Weekend day indexes (Monday = 0)","أرقام عطلة الأسبوع (الاثنين = 0)"),
        f("holidays","Holiday dates, comma separated","العطلات، تواريخ مفصولة بفواصل"),
        options("timezone","Time zone","المنطقة الزمنية",["Asia/Dubai","UTC"],"Asia/Dubai"),
        options("end_of_month","Month end","نهاية الشهر",["no","yes"],"no"),
        options("conditional","Unconfirmed condition","شرط غير مؤكّد",["no","yes"],"no"),
      ]:[f("legal_date","Event date","تاريخ الحدث","date"),f("note","Decision basis","أساس القرار","textarea")];
      return <details><summary>{t("Add "+clean(kind).toLowerCase()+" candidate","إضافة قيد مرشّح")}</summary>
        <Form name={kind+" candidate"} t={t} label={t("Save candidate","حفظ المرشّح")} fields={[...specification,...extras]} submit={async v=>{
          const target=versions.find(item=>item.id===v.version);
          if(!target||!d)throw new Error("version_required");
          const source={version:v.version,section:v.section,quote:v.quote,method:target.origin==="studio"?"studio_section":"text_original"};
          let typed:RecordValue;
          if(kind==="obligation")typed={kind:v.kind,description:v.description,obligated:v.obligated,beneficiary:v.beneficiary,
             owner:u(v,"owner"),due:u(v,"due"),recurrence:v.recurrence,trigger:v.trigger,condition:v.condition};
          else if(kind==="financial")typed={kind:v.kind,currency:v.currency,basis:v.basis,percentage:u(v,"percentage"),escalation:v.escalation,
             periods:Number(v.periods),condition:v.condition,due:u(v,"due")};
          else if(kind==="date")typed={purpose:v.purpose,basis:v.basis,rule:{trigger_date:u(v,"trigger_date"),trigger_event:v.trigger_event,
             units:v.units,offset:Number(v.offset),timezone:v.timezone,end_of_month:v.end_of_month==="yes",conditional:v.conditional==="yes",
             calendar_confirmed:v.calendar_confirmed==="yes",
             weekend:v.weekend?v.weekend.split(",").map(Number):[],holidays:v.holidays?v.holidays.split(",").map(x=>x.trim()):[]}};
          else typed={legal_date:v.legal_date,note:v.note};
          await action("/entries",{revision:d.revision,kind,[kind]:{...typed,source}});
        }}/>
      </details>;
    }

    function entryList(kinds:string[],label:string){
      const matching=detail?.entries.filter(item=>kinds.includes(item.kind))??[];
      return <div className="clm-list">
        {matching.length===0&&<p className="clm-empty">{t("No records in this section.","لا توجد قيود في هذا القسم.")}</p>}
        {matching.map(item=>{
          const title=str(item.payload.description||item.payload.title||item.payload.purpose||item.payload.kind||item.payload.relation||label);
          const decisions=item.status==="candidate"?["confirm","reject"]:item.status==="open"?["complete","cancel"]:
            ["confirmed","scheduled","disputed"].includes(item.status)?["schedule","complete","dispute","waive","supersede","cancel"]:[];
          return <article className="clm-item" key={item.id}>
            <div className="clm-surface-title"><div><strong>{lbl(title)}</strong><small>{str(item.payload.due||item.payload.legal_date)}</small></div>
              <Badge value={item.status} lang={lang}/></div>
            <details><summary>{t("Evidence and record details","الأدلة وتفاصيل القيد")}</summary><Data lang={lang} data={item.payload}/></details>
            {mayEdit&&decisions.length>0&&<details><summary>{t("Human decision","قرار بشري")}</summary>
              <Form t={t} name="Entry decision" label={t("Record decision","تسجيل القرار")} fields={[
                options("action","Action","الإجراء",decisions,decisions[0]),{...f("reason","Reason","السبب"),required:true},
                ...(item.kind==="review"?[options("risk","Risk classification","تصنيف المخاطر",["low","medium","high"],"medium")]:[]),
                f("completion_evidence","Completion evidence","دليل الإنجاز","textarea"),f("replacement","Replacement entry ID","معرّف البديل")]}
                submit={async values=>{await action("/entry-decision",{entry:item.id,revision:item.revision,...values,
                  replacement:u(values,"replacement"),risk:u(values,"risk")});}}/>
            </details>}
          </article>;
        })}
      </div>;
    }

    return <div className="clm-stack">
      <header className="clm-surface clm-contract-head"><button onClick={()=>navigate("register")}><ArrowLeft size={15}/>{t("Back to register","العودة للسجل")}</button>
        <div className="clm-surface-title"><div><small>{d.reference} · {lbl(d.category)}</small><h2>{d.title}</h2></div><div className="clm-actions">
          <Link className="clm-button" href={corporateAuthority}>{t("Recorded signing authority","صلاحية التوقيع المسجلة")}</Link><Link className="clm-button" href={relatedMail}>{t("Correspondence","المراسلات")}</Link>{studioLink&&<Link className="clm-button" href={studioLink}>{t("Open Drafting Studio","فتح استوديو الصياغة")}</Link>}
          <button aria-expanded={office} onClick={()=>setOffice(!office)}><Users size={15}/>{t("Office panel","لوحة المكتب")}</button>
          <Badge value={d.state} lang={lang}/></div></div>
        <nav className="clm-tabs" aria-label={t("Contract sections","أقسام العقد")}>
          {tabList.filter(([key])=>CONTRACT_PRIMARY.includes(key)).map(([key,en,ar])=>
            <button key={key} aria-pressed={tab===key} onClick={()=>setTab(key)}>{t(en,ar)}</button>)}
          <details className="lb-more-tabs"><summary>{t("More sections","المزيد")}</summary><div className="lb-more-tabs__list">
            {tabList.filter(([key])=>!CONTRACT_PRIMARY.includes(key)).map(([key,en,ar])=>
              <button key={key} aria-pressed={tab===key} onClick={()=>setTab(key)}>{t(en,ar)}</button>)}
          </div></details>
        </nav>
      </header>
      {office&&officePanel}
      <section className="clm-surface" key={d.id+tab}>
        <h2>{t(tabList.find(item=>item[0]===tab)?.[1]??"",tabList.find(item=>item[0]===tab)?.[2]??"")}</h2>
        {tab==="overview"&&<>
          <dl className="clm-summary">{[
            ["Category","النوع",lbl(d.category)],["Department","الإدارة",lbl(d.department)],
            ["Represented party","الطرف الممثّل",d.terms.represented_party],["Counterparty","الطرف المقابل",parties.find(p=>p.id===d.counterparty_id)?.name],
            ["Governing law","القانون الحاكم",d.terms.governing_law],["Jurisdiction","الاختصاص",d.terms.jurisdiction],
            ["Effective","النفاذ",d.terms.effective],["Commencement","البدء",d.terms.commencement],["Expiry","الانتهاء",d.terms.expiry],
            ["Nominal value","القيمة الاسمية",[d.financial_terms?.currency,d.financial_terms?.nominal_value].filter(Boolean).join(" ")],
            ["Working version","نسخة العمل",workingVersion?.filename],["Approved version","النسخة المعتمدة",approvedVersion?.filename],
            ["Executed version","النسخة الموقعة",executedVersion?.filename],["Risk","المخاطر",lbl(d.risk)],["Owner","المسؤول",d.owner_id],
          ].map(([en,ar,value])=><div key={str(en)}><dt>{t(str(en),str(ar))}</dt><dd dir="auto">{str(value)||"—"}</dd></div>)}</dl>
          {canManage&&!!kit?.transitions[d.state]?.length&&<details open><summary>{t("Lifecycle action","إجراء المرحلة")}</summary>
            <Form t={t} name="Lifecycle transition" label={t("Apply transition","تنفيذ الانتقال")} fields={[
              {...options("state","Next state","الحالة التالية",kit.transitions[d.state]),required:true},{...f("reason","Reason","السبب"),required:true}]}
              submit={v=>action("/state",{...v,revision:d.revision})}/>
          </details>}
          {mayEdit&&<details><summary>{t("Edit contract terms","تعديل الشروط")}</summary><Form t={t} name="Contract terms"
            label={t("Save terms","حفظ الشروط")} fields={[
              f("external_reference","External reference","المرجع الخارجي",undefined,str(d.terms.external_reference)),
              f("represented_party","Represented party","الطرف الممثّل",undefined,str(d.terms.represented_party)),
              f("governing_law","Governing law","القانون الحاكم",undefined,str(d.terms.governing_law)),
              f("jurisdiction","Jurisdiction","الاختصاص",undefined,str(d.terms.jurisdiction)),
              f("effective","Effective date","تاريخ النفاذ","date",str(d.terms.effective)),
              f("commencement","Commencement date","تاريخ البدء","date",str(d.terms.commencement)),
              f("expiry","Expiry date","تاريخ الانتهاء","date",str(d.terms.expiry)),
              options("renewal","Renewal mechanism","آلية التجديد",["fixed","indefinite","automatic","optional","agreement","unknown"],str(d.terms.renewal)||"unknown"),
              options("approval_policy","Approval policy","سياسة الاعتماد",Object.keys(kit?.approval_policies??{}),str(d.terms.approval_policy)||"standard"),
              options("currency","Currency","العملة",money,str(d.financial_terms?.currency)),
              options("basis","Value basis","أساس القيمة",["fixed","recurring","variable","contingent","nonmonetary","unknown"],str(d.financial_terms?.basis)||"unknown"),
              f("nominal_value","Nominal value","القيمة الاسمية",undefined,str(d.financial_terms?.nominal_value)),
              f("tax_treatment","Tax treatment","المعاملة الضريبية",undefined,str(d.financial_terms?.tax_treatment)),
              ...((kit?.category_fields[kit.categories[d.category]]??[]).map(key=>f("category_"+key,clean(key),arLabel(key)))),
            ]} submit={async values=>{
              const category=Object.entries(values).filter(([key,value])=>key.startsWith("category_")&&value);
              const terms=Object.fromEntries(Object.entries(values).filter(([key])=>!key.startsWith("category_")));
              for(const key of ["effective","commencement","expiry","currency","nominal_value"]){
                if(!terms[key])delete terms[key];
              }
              await action("/terms",{revision:d.revision,terms:{...terms,category_fields:Object.fromEntries(category.map(([k,v])=>[k.slice(9),v]))}});
            }}/></details>}
          {canManage&&<details><summary>{t("Grant contract participation","منح صلاحية المشاركة")}</summary><Form t={t} name="Participant"
            label={t("Add participant","إضافة مشارك")} fields={[
              f("user","Authorized user","المستخدم المخوّل","member"),options("role","Participation role","دور المشارك",["reader","reviewer","finance"],"reviewer")]}
              submit={v=>action("/participants",{...v,revision:d.revision})}/></details>}
        </>}
        {tab==="documents"&&<>
          <div className="clm-actions">{studioLink&&<Link className="clm-button clm-primary" href={studioLink}><FileText size={15}/>{t("Open Drafting Studio","فتح استوديو الصياغة")}</Link>}</div>
          {mayEdit&&<details open={!versions.length}><summary>{t("Create Studio contract draft","إنشاء مسودّة في الاستوديو")}</summary>
            <Form t={t} name="Studio draft" label={t("Create draft","إنشاء مسودّة")} fields={[
              options("language","Document language","لغة المستند",["en","ar","bilingual"],lang),f("instructions","Drafting instructions","تعليمات الصياغة","textarea")]}
              submit={v=>action("/draft",{...v,revision:d.revision})}/>
          </details>}
          {mayEdit&&<details><summary>{t("Upload revised version","رفع نسخة معدّلة")}</summary>
            <label className="clm-file">{t("Working document","مستند العمل")}<input type="file" accept=".pdf,.docx,.txt" onChange={e=>setFile(e.target.files?.[0])}/></label>
            <Form t={t} name="Version upload" label={t("Attach uploaded version","ربط النسخة المرفوعة")} fields={[
              options("origin","Version origin","مصدر النسخة",["counterparty","internal"],"counterparty"),
              f("received_on","Received date","تاريخ الاستلام","date"),f("sent_on","Dispatch date","تاريخ الإرسال","date"),f("notes","Notes","الملاحظات")]}
              submit={async v=>action("/versions",{...v,revision:d.revision,upload:await attachment(file),
                received_on:u(v,"received_on"),sent_on:u(v,"sent_on")})}/>
          </details>}
          {mayEdit&&<details><summary>{t("Link exact Studio revision","ربط إصدار الاستوديو المحدد")}</summary>
            <StudioPicker t={t} initial={workingVersion?.document_id}
              submit={v=>action("/versions",{...v,revision:d.revision,origin:"studio"})}/>
          </details>}
          {versions.map(renderVersion)}
        </>}
        {tab==="negotiation"&&<>
          <div className="clm-actions"><GitCompare size={16}/><h3>{t("Version comparison","مقارنة النسخ")}</h3></div>
          <Form t={t} name="Version comparison" label={t("Compare versions","مقارنة النسخ")} fields={[
            selectVersion("before","Before version","النسخة الأصلية",versions[1]?.id),
            selectVersion("after","After version","النسخة المعدلة",versions[0]?.id)]}
            submit={async v=>{setComparison(await api<Comparison>(itemPath+"/compare?"+new URLSearchParams(v)));}}/>
          {comparison&&<VersionComparison result={comparison} t={t}/>}
          {mayEdit&&<details><summary>{t("Record negotiation round or correspondence","تسجيل جولة تفاوض أو مراسلة")}</summary>
            <Form t={t} name="Negotiation round" label={t("Record negotiation","تسجيل التفاوض")} fields={[
              options("record_kind","Record type","نوع القيد",["round","correspondence"],"round"),
              {...f("title","Round title","عنوان الجولة"),required:true},options("direction","Direction","الاتجاه",["received","sent","internal"],"internal"),
              f("received_on","Received on","تاريخ الاستلام","date"),f("sent_on","Sent on","تاريخ الإرسال","date"),
              f("summary","Summary","الملخص","textarea"),f("positions","Clause positions","مواقف البنود","textarea"),
              options("decision","Decision","القرار",["open","accepted","rejected"],"open"),f("correspondence_reference","Correspondence reference","مرجع المراسلة"),
              selectVersion("version","Associated version","الإصدار المرتبط",d.working_version??"")]}
              submit={async v=>{
                const {record_kind,version,...record}=v;
                await action("/entries",{revision:d.revision,kind:record_kind,version:version||null,
                  [record_kind]:{...record,received_on:u(v,"received_on"),sent_on:u(v,"sent_on"),correspondence_reference:u(v,"correspondence_reference")}});
              }}/>
          </details>}
          {entryList(["round","correspondence"],"Negotiation")}
        </>}
        {tab==="review"&&<>
          <p>{t("Deterministic clause findings and extracted values remain candidates until reviewed.","تظل نتائج البنود والقيم المستخرجة مرشّحات حتى مراجعتها.")}</p>
          <div className="clm-actions"><select aria-label={t("Review version","إصدار المراجعة")} value={analysisVersion} onChange={e=>setAnalysisVersion(e.target.value)}>
            <option value="">{t("Choose version","اختر إصداراً")}</option>{versions.map(v=><option key={v.id} value={v.id}>{v.filename} · {v.origin}</option>)}</select>
            <button className="clm-primary" disabled={!canManage||!analysisVersion||working} onClick={()=>void analyze("review")}>{t("Run legal review","تشغيل المراجعة القانونية")}</button>
            <button disabled={!canManage||!analysisVersion||working} onClick={()=>void analyze("extract")}>{t("Extract candidates","استخراج المرشحات")}</button>
          </div>
          {activity&&<details open><summary>{t("Inspect actual findings","معاينة النتائج الفعلية")}</summary><Data lang={lang} data={activity.report}/></details>}
          {entryList(["review"],"Clause review")}
        </>}
        {tab==="approvals"&&<>
          <p>{t("Approval applies to the exact working version. Execution is recorded separately.","ينطبق الاعتماد على نسخة العمل المحددة. يسجل التوقيع منفصلاً.")}</p>
          {detail.approvals.map(item=><article className="clm-item" key={str(item.id)}>
            <div className="clm-surface-title"><strong>{lbl(str(item.action).replace("clm.",""))}</strong><Badge value={str(item.status)} lang={lang}/></div>
            <small>{str(item.version_id)} · {str(item.decided_at||item.created_at)}</small>
            {detail.permissions.can_approve&&item.requester!==me?.user_id&&item.status==="pending"&&d.state==="internal_approval"&&
              <button onClick={guarded(()=>action("/approval",{revision:d.revision,stage:str(item.action).replace("clm.",""),decision:"approved"}))}>
                {t("Approve exact version","اعتماد النسخة المحددة")}</button>}
          </article>)}
          {detail.permissions.can_approve&&d.state==="internal_approval"&&<Form t={t} name="Approval stage" label={t("Record approval action","تسجيل إجراء الاعتماد")}
            fields={[options("stage","Approval stage","مرحلة الاعتماد",Object.keys(kit?.approval_policies[str(d.terms.approval_policy)]??{"legal":1}),"legal"),
              options("decision","Decision","القرار",canManage?["request","approved","rejected","changes_requested"]:["approved","rejected","changes_requested"],
                canManage?"request":"approved")]}
            submit={v=>action("/approval",{...v,revision:d.revision})}/>}
        </>}
        {tab==="obligation"&&<>{mayEdit&&entryForm("obligation")}{entryList(["obligation"],"Obligation")}</>}
        {tab==="financial"&&<>{mayEdit&&entryForm("financial")}{entryList(["financial"],"Financial schedule")}</>}
        {tab==="date"&&<>{mayEdit&&<>{entryForm("date")}{entryForm("renewal")}{entryForm("termination")}</>}
          {entryList(["date","renewal","termination"],"Renewal or notice")}
          <h3>{t("Internal reminders","التذكيرات الداخلية")}</h3>{detail.reminders.map(r=><p key={str(r.id)}>{str(r.occurrence)} · <Badge value={str(r.state)} lang={lang}/></p>)}
        </>}
        {tab==="relationships"&&<>
          {mayEdit&&<Form t={t} name="Related agreement" label={t("Add relationship candidate","إضافة علاقة مرشحة")} fields={[
            {...f("target","Related contract","العقد المرتبط"),choices:rows.filter(x=>x.id!==active).map(x=>({value:x.id,label:x.reference+" · "+x.title}))},options("relation","Relationship","العلاقة",
              ["parent","amendment","addendum","extension","renewal","statement_of_work","side_letter","guarantee","settlement","undertaking","superseding"],"amendment"),
            f("effective","Effective date","تاريخ النفاذ","date"),f("note","Explanation","التوضيح","textarea")]}
            submit={v=>action("/entries",{revision:d.revision,kind:"relationship",relationship:{...v,effective:u(v,"effective")}})}/>}
          {entryList(["relationship"],"Relationship")}</>}
        {tab==="execution"&&<>
          <p>{t("Record evidence of existing signatures. Dates of signature, effectiveness and commencement may differ.",
            "سجّل دليل التوقيعات القائمة. قد تختلف تواريخ التوقيع والنفاذ والبدء.")}</p>
          {detail.execution&&<article className="clm-item"><h3>{t("Execution evidence","دليل التوقيع")}</h3><Data lang={lang} data={detail.execution}/></article>}
          {!detail.execution&&canManage&&d.state==="pending_execution"&&<>
            <label className="clm-file">{t("Signed original","الأصل الموقّع")}<input type="file" accept=".pdf,.docx,.txt" onChange={e=>setFile(e.target.files?.[0])}/></label>
            <Form t={t} name="Register executed contract" label={t("Register signed document","تسجيل المستند الموقّع")} fields={[
              f("execution_date","Signing date","تاريخ التوقيع","date"),options("method","Signature method","طريقة التوقيع",["wet","electronic_reported","imported_unknown"],"wet"),
              f("signatory","Signatory","الموقّع"),f("capacity","Claimed capacity","الصفة المدعاة"),f("authority_evidence","Authority evidence","دليل الصلاحية"),
              f("evidence_note","Note","الملاحظة","textarea")]}
              submit={async v=>action("/execution",{...v,revision:d.revision,signed:await attachment(file)})}/>
          </>}
          {detail.execution&&detail.permissions.can_execute&&detail.execution.registered_by!==me?.user_id&&!detail.execution.confirmed_by&&
            <Form t={t} name="Confirm execution" label={t("Confirm execution evidence","تأكيد دليل التوقيع")} fields={[
              f("review_note","Review note","ملاحظة المراجعة"),options("difference_reviewed","Differences reviewed","تم فحص الاختلافات",["no","yes"],"no")]}
              submit={v=>action("/execution/confirm",{revision:d.revision,review_note:v.review_note,difference_reviewed:v.difference_reviewed==="yes"})}/>}
        </>}
        {tab==="audit"&&<div className="clm-list">{detail.events.map((e,index)=>
          <article key={index} className="clm-item"><strong>{lbl(str(e.code))}</strong><small>{str(e.created_at)} · {str(e.actor)}</small>
            <p>{[e.from_state,e.to_state].filter(Boolean).map(str).map(lbl).join(" → ")}</p></article>)}</div>}
      </section>
    </div>;
  }

  return <section className="clm" dir={lang==="ar"?"rtl":"ltr"} lang={lang}>
    <header className="clm-header"><div className="clm-brand"><BriefcaseBusiness size={24}/><div>
      <h1>{t("Contract management","إدارة العقود")}</h1>
      <p>{t("Requests, agreements and ongoing commitments","الطلبات والاتفاقيات والالتزامات المستمرة")}</p></div></div>
    </header>
    <nav className="clm-nav" aria-label={t("Contract workspace","مساحة العقود")}>
      {[
        ["dashboard","Dashboard","لوحة العقود",BriefcaseBusiness],["register","Register","السجل",LayoutList],
        ["requests","Requests","الطلبات",ClipboardList],["counterparties","Counterparties","الأطراف",Users],
        ["inbox","Approval inbox","قائمة الاعتماد",ShieldCheck],["office","Legal Office","المكتب القانوني",Users],
        ["settings","Templates","القوالب",FileText],
      ].filter(item=>item[0]!=="counterparties"||me?.can_manage).map(([key,en,ar,Icon])=>{
        const Symbol=Icon as typeof Users;
        return <button key={String(key)} aria-pressed={screen===key} onClick={()=>navigate(String(key))}><Symbol size={15}/>{t(String(en),String(ar))}</button>;
      })}
    </nav>
    {error&&<p role="alert" className="clm-error">{t("Operation unavailable","تعذّر الإجراء")} · {error}<button onClick={()=>setError("")}>{t("Dismiss","إغلاق")}</button></p>}
    {status&&<p className="clm-status" role="status"><Check size={16}/>{status}</p>}
    <div className="clm-main">
      {screen==="dashboard"&&<div className="clm-stack">
        <section className="clm-surface"><div className="clm-surface-title"><div><h2>{t("Contract dashboard","لوحة متابعة العقود")}</h2>
          <p>{t("Authorized portfolio · 30-day outlook","المحفظة المصرّح بها · أفق ٣٠ يوماً")}{dash?" · "+dash.as_of:""}</p></div>
          <button className="clm-primary" onClick={()=>navigate("requests")}>{t("New request","طلب جديد")}</button></div>
          {dash&&(dash.metrics.contracts??0)===0&&<div className="clm-empty clm-empty-card">
            <p>{t("No contracts yet. Start with a new request and it will appear here with its stage, deadlines and approvals.","لا توجد عقود بعد. ابدأ بطلب جديد ليظهر هنا مع مرحلته ومواعيده واعتماداته.")}</p>
            <button className="clm-primary" onClick={()=>navigate("requests")}>{t("Create the first request","أنشئ أول طلب")}</button></div>}
          {dash&&(dash.metrics.contracts??0)>0&&<dl className="clm-metrics">{[
            ["contracts","Contracts","العقود"],["active","Active","السارية"],["under_review","Under review","قيد المراجعة"],
            ["pending_approvals_visible","Pending approvals","اعتمادات معلقة"],["pending_execution","Awaiting execution","بانتظار التسجيل"],
            ["expiring","Expiring soon","قريبة الانتهاء"],["notice_deadlines","Notice deadlines","مواعيد الإخطار"],
            ["overdue_obligations","Overdue obligations","التزامات متأخرة"],
          ].filter(([key])=>["contracts","active","under_review"].includes(key)||(dash.metrics[key]??0)>0)
            .map(([key,en,ar])=><div key={key}><dt>{t(en,ar)}</dt><dd>{dash.metrics[key]??0}</dd></div>)}</dl>}
        </section>
        <div className="clm-dash-grid"><section className="clm-surface"><h2>{t("Contracts by stage","العقود حسب المرحلة")}</h2>
          {dash?.grouped.state.map(group=><p className="clm-metric-row" key={str(group.key)}><Badge value={str(group.key)} lang={lang}/><strong>{str(group.count)}</strong></p>)}
          {!!dash&&!dash.grouped.state.length&&<p className="clm-empty">{t("No contracts in any stage yet.","لا توجد عقود في أي مرحلة بعد.")}</p>}
        </section><section className="clm-surface"><h2>{t("Portfolio by currency","المحفظة حسب العملة")}</h2>
          {dash?.grouped.portfolio.map(group=><p className="clm-metric-row" key={str(group.currency)}><span>{str(group.currency)}</span><strong>{str(group.nominal_value)}</strong></p>)}
          {!!dash&&!dash.grouped.portfolio.length&&<p className="clm-empty">{t("No authorized nominal values.","لا توجد قيم اسمية مصرّح بها.")}</p>}
        </section><section className="clm-surface"><h2><CalendarDays size={16}/> {t("Renewal and notice outlook","متابعة التجديد والإخطارات")}</h2>
          <p>{t("Upcoming renewal decisions","قرارات التجديد القادمة")} <strong>{dash?.metrics.upcoming_renewal_decisions??0}</strong></p>
          <p>{t("Outstanding contract reviews","مراجعات العقود المعلّقة")} <strong>{dash?.metrics.outstanding_reviews??0}</strong></p>
        </section></div>
      </div>}
      {screen==="register"&&contractRegister()}
      {screen==="requests"&&requestScreen()}
      {screen==="counterparties"&&partyScreen()}
      {screen==="detail"&&detailScreen()}
      {screen==="office"&&officePanel}
      {screen==="inbox"&&<section className="clm-surface"><h2>{t("Approval inbox","قائمة الاعتماد")}</h2>
        {dash?.inbox.map(item=><article className="clm-item" key={str(item.id)}>
          <button className="clm-text-button" onClick={()=>{open(str(item.contract_id));setTab("approvals");}}>{str(item.title)}</button>
          <small>{lbl(str(item.action).replace("clm.",""))} · {str(item.created_at)}</small></article>)}
        {!!dash&&!dash.inbox.length&&<p className="clm-empty">{t("No visible pending approvals.","لا توجد طلبات اعتماد معلقة مرئية.")}</p>}</section>}
      {screen==="settings"&&<section className="clm-surface"><h2>{t("Contract templates and settings","قوالب العقود والإعدادات")}</h2>
        <p>{t("Synthetic templates and approval policies","القوالب وسياسات الاعتماد التجريبية")}</p>
        <div className="clm-dash-grid">{Object.entries(kit?.approval_policies??{}).map(([key,steps])=><article className="clm-item" key={key}>
          <h3>{lbl(key)}</h3><ol>{Object.entries(steps).sort((a,b)=>a[1]-b[1]).map(([step,order])=>
            <li key={step}>{order} · {lbl(step)}</li>)}</ol></article>)}</div>
        <dl className="clm-summary">{Object.entries(kit?.categories??{}).map(([key,template])=><div key={key}>
          <dt>{lbl(key)}</dt><dd>{t("Studio template","قالب الاستوديو")} · {lbl(template)}</dd></div>)}</dl>
      </section>}
    </div>
  </section>;
}
