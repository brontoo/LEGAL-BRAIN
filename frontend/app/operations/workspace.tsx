"use client";

import { useWorkspaceLocale } from "@/components/workspace-locale";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { useMatters } from "@/lib/use-members";
import Image from "next/image";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import registry from "@/lib/intelligent-office.json";

type Person={id:string;name:string};
type Origin={module:string;id:string;version:string;matter_id:string|null;title:string;category:string;
  basis:string;status:string;due:string|null;time_of_day:string|null;timezone:string;link:string;
  responsible:string|null;evidence_doc:string|null;evidence_version:string|null;source_event_at:string|null};
type Item={id:string;kind:"task"|"request"|"deadline";title:string;state:string;category:string;priority:string;
  assignee:string|null;reviewer:string|null;owner:string;matter_id:string|null;revision:number;
  due_at:string|null;zone:string;evidence_doc:string|null;evidence_version:string|null;
  origin_module:string|null;origin_id:string|null;origin_version:string|null;recurring:string|null;payload:Record<string,unknown>};
type Agenda={sources:Origin[];items:Item[];more:boolean};
type History={revision:number;operation:string;prior_due:string|null;due_at:string|null;state:string;recorded_at:string};
type ItemDetail={item:Item;history:History[];dependencies:{requires_item:string}[];subtasks:Item[]};
type Notice={id:string;item:string;urgency:string;state:string;due_at:string;title:string};
type Rule={id:string;version:number;label:string;jurisdiction:string;reviewer:string|null;
  document_id:string;version_id:string;calendar:{zone:string;weekend:number[];holidays:string[];source:string}};
type Policies={rules:Rule[];slas:{category:string;version:number;hours:number}[]};
type Briefing={day:string;today:Origin[];confirmed_deadlines:Item[];hearings:Origin[];notice:Origin[];approvals:Origin[];
  overdue:Item[];unassigned:Item[];expiries:Origin[];correspondence:Origin[];candidates:Origin[];
  deadline_review:Item[];failed_jobs:Origin[];failed_reminders:Notice[];conflicts:{person:string;when:string;items:{module:string;id:string;link:string;title:string}[]}[];
  truncated:boolean};
type Translation=(en:string,ar:string)=>string;
type Tab="overview"|"calendar"|"my"|"team"|"requests"|"review"|"obligations"|"notifications"|"briefing"|"office";
type Mode="month"|"week"|"day"|"timeline";
type FormState={type:"task"|"request"|"deadline"|"rules"|"sla";origin?:Origin;parent?:Item};

const headings: Record<Tab,[string,string]> = {
  overview:["Overview","نظرة عامة"],calendar:["Calendar","التقويم"],my:["My tasks","مهامي"],team:["Team tasks","مهام الفريق"],
  requests:["Legal requests","الطلبات القانونية"],review:["Deadline review","مراجعة المواعيد"],obligations:["Upcoming obligations","الالتزامات المقبلة"],
  notifications:["Notifications","الإشعارات"],briefing:["Daily briefing","الإحاطة اليومية"],
  office:["Intelligent Law Office","مكتب المحاماة الذكي"],
};

/** ثلاث تبويبات ظاهرة فقط؛ وما بقيها تحت «المزيد». */
const PRIMARY_TABS: readonly Tab[] = ["overview","calendar","my"];
const categories: Record<string,[string,string]> = {
  contract_review:["Contract review","مراجعة عقد"],drafting:["Legal drafting","صياغة قانونية"],research:["Legal research","بحث قانوني"],
  litigation:["Litigation assistance","دعم التقاضي"],corporate_amendment:["Corporate amendment","تعديل مؤسسي"],employment:["Employment","علاقات العمل"],
  notice:["Notice period or legal notice","فترة إخطار أو إشعار قانوني"],compliance:["Compliance review","مراجعة امتثال"],consultation:["General consultation","استشارة عامة"],
  obligation:["Contractual obligation","التزام تعاقدي"],occurrence:["Recurring obligation","التزام متكرر"],renewal:["Renewal","تجديد"],
  expiry:["Expiry","انتهاء"],contract_expiry:["Contract expiry","انتهاء العقد"],lease_expiry:["Lease expiry","انتهاء الإيجار"],
  termination:["Termination","إنهاء"],workpaper_due:["Workpaper date","موعد ورقة عمل"],deadline:["Deadline","موعد نهائي"],
  hearing:["Hearing","جلسة"],filing:["Filing","إيداع"],judgment:["Judgment","حكم"],enforcement_action:["Enforcement","تنفيذ"],
  approval:["Approval","اعتماد"],failed_job:["Failed job","مهمة معالجة فاشلة"],followup:["Mail follow-up","متابعة مراسلة"],evidence_reference:["Evidence source","مرجع إثبات"],
  internal_task:["Internal task","مهمة داخلية"],license:["Licence","ترخيص"],poa:["Power of attorney","وكالة"],
};
const basis: Record<string,[string,string]> = {
  confirmed_external:["Confirmed legal deadline","موعد قانوني مؤكد"],candidate:["Candidate · legal review","مرشح · مراجعة قانونية"],
  appointment:["Authority appointment","موعد لدى سلطة"],contractual:["Contractual","تعاقدي"],recorded_expiry:["Recorded expiry","انتهاء مسجل"],
  recorded_event:["Recorded event","واقعة مسجلة"],internal_target:["Internal target","هدف داخلي"],work_queue:["Work queue","قائمة العمل"],
  reference:["Evidence reference","مرجع إثبات"],
};
const states: Record<string,[string,string]> = {
  open:["Open","مفتوحة"],triage:["Triage","فرز"],appointed:["Assigned","مسندة"],in_progress:["In progress","قيد العمل"],
  review:["In review","قيد المراجعة"],done:["Done","مكتملة"],closed:["Closed","مغلقة"],rejected:["Rejected","مرفوضة"],
  candidate:["Candidate","مرشح"],confirmed:["Confirmed","مؤكد"],queued:["Queued","في الانتظار"],available:["Available","متاحة"],
  acknowledged:["Acknowledged","تم الإقرار"],failed:["Failed","فشلت"],cancelled:["Cancelled","ملغاة"],
};
const actions: Record<string,[string,string]> = {
  assign:["Assign / reassign","إسناد أو إعادة إسناد"],reschedule:["Reschedule","إعادة الجدولة"],start:["Start","بدء"],
  submit:["Submit for review / acknowledgement","إرسال للمراجعة أو الإقرار"],approve:["Approve completion","اعتماد الإكمال"],
  complete:["Acknowledge completion","الإقرار بالإكمال"],reopen:["Reopen","إعادة فتح"],reject:["Reject","رفض"],
  confirm:["Confirm legal deadline","تأكيد الموعد القانوني"],recalculate:["Recalculate as candidate","إعادة الحساب كمرشح"],
  next:["Create next occurrence","إنشاء الموعد المتكرر التالي"],
};
const requestKinds=["contract_review","drafting","research","litigation","corporate_amendment","employment","notice","compliance","consultation"];
const moduleNames: Record<string,[string,string]> = {operations:["Operations","العمليات"],litigation:["Litigation","التقاضي"],contracts:["Contracts","العقود"],
  mail:["Legal Mail","البريد القانوني"],corporate:["Corporate Affairs","شؤون الشركات"],workpapers:["Workpapers","أوراق العمل"],
  studio:["Drafting Studio","الصياغة"],knowledge:["Knowledge Hub","مركز المعرفة"],approval:["Approvals","الاعتمادات"],jobs:["Jobs","المعالجة"]};
const closed=new Set(["done","closed","rejected"]);
const zoneList=["Asia/Dubai","UTC","Europe/London","America/New_York","Asia/Singapore"];
const endpoint="/api/enterprise/operations";

const word=(book:Record<string,[string,string]>,key:string,t:Translation)=>book[key]?t(...book[key]):key.replaceAll("_"," ");
const iso=(value:Date)=>value.toISOString().slice(0,10);
const dateObj=(text:string)=>new Date(`${text}T12:00:00Z`);
function shiftPeriod(text:string, mode:string, direction:number) {
  if (mode==="month") {
    const day=new Date(text+"T00:00:00Z");
    return new Date(Date.UTC(day.getUTCFullYear(),day.getUTCMonth()+direction,1)).toISOString().slice(0,10);
  }
  return addDays(text,direction*(mode==="week"?7:mode==="day"?1:30));
}

function addDays(text:string, days:number) {
  const date=dateObj(text); date.setUTCDate(date.getUTCDate()+days); return iso(date);
}
function zoneDay(value:string,zone:string) {
  const values=new Intl.DateTimeFormat("en-CA",{timeZone:zone,year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date(value));
  const get=(name:string)=>values.find(value=>value.type===name)?.value;
  return `${get("year")}-${get("month")}-${get("day")}`;
}
function calendarWindow(focus:string,mode:Mode) {
  const day=dateObj(focus);
  const monday=(day.getUTCDay()+6)%7;
  const first=mode==="month"?focus.slice(0,8)+"01":mode==="week"?addDays(focus,-monday):focus;
  const offset=mode==="month"?(dateObj(first).getUTCDay()+6)%7:0;
  const start=addDays(first,-offset);
  const count=mode==="month"?42:mode==="week"?7:mode==="timeline"?30:1;
  return {start,end:addDays(start,count),count};
}
async function call<T>(path:string,data?:unknown,signal?:AbortSignal):Promise<T>{
  const response=await fetch(endpoint+path,{cache:"no-store",signal,...(data===undefined?{}:{
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data),
  })});
  if(!response.ok)throw new Error(String(response.status));
  return response.json() as Promise<T>;
}
const take=(data:FormData,key:string)=>String(data.get(key)??"").trim();
const optional=(data:FormData,key:string)=>take(data,key)||null;
function docRef(data:FormData){
  const document=optional(data,"document"),version=optional(data,"version");
  return document||version?{document,version}:null;
}
function visibleActions(item:Item){
  if(item.kind==="deadline")return item.state==="candidate"?["confirm","recalculate","reject"]:item.state==="confirmed"?["recalculate"]:[];
  if(closed.has(item.state))return item.recurring && item.state==="done"?["next","reopen"]:["reopen"];
  if(item.state==="review")return ["approve","reject"];
  if(item.state==="triage")return ["assign","reschedule"];
  if(item.state==="appointed")return ["start","assign","reschedule"];
  return ["start","assign","reschedule","submit","complete"].filter(value=>item.state!=="in_progress"||value!=="start");
}

export function Operations({office,item,view}:{office:boolean;item?:string;view?:Tab}){
  const [english,setEnglish]=useState(useWorkspaceLocale() === "en");
  const [tab,setTab]=useState<Tab>(office?"office":view??"overview");
  const [mode,setMode]=useState<Mode>("month");
  const [focus,setFocus]=useState(()=>zoneDay(new Date().toISOString(),"Asia/Dubai"));
  const [zone,setZone]=useState("Asia/Dubai");
  const [matter,setMatter]=useState("");
  const matterList=useMatters();
  const [person,setPerson]=useState("");
  const [module,setModule]=useState("");
  const [layout,setLayout]=useState<"list"|"kanban"|"agenda">("list");
  const [data,setData]=useState<Agenda|null>(null);
  const [people,setPeople]=useState<Person[]>([]);
  const [identity,setIdentity]=useState("");
  const [policies,setPolicies]=useState<Policies|null>(null);
  const [notices,setNotices]=useState<Notice[]>([]);
  const [officeBriefing,setOfficeBriefing]=useState<Briefing|null>(null);
  const [briefing,setBriefing]=useState<Briefing|null>(null);
  const [detail,setDetail]=useState<ItemDetail|null>(null);
  const [form,setForm]=useState<FormState|null>(null);
  const [revision,refresh]=useState(0);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [message,setMessage]=useState(false);
  const [itemAction,setItemAction]=useState("");
  const t:Translation=(en,ar)=>english?en:ar;
  const span=useMemo(()=>calendarWindow(focus,mode),[focus,mode]);
  const windowStart=tab==="calendar"?span.start:addDays(focus,-30);
  const windowEnd=tab==="calendar"?span.end:addDays(focus,90);

  useEffect(()=>{
    const controller=new AbortController();
    const params=new URLSearchParams({start:windowStart,end:windowEnd,zone,matter,person,module});
    for(const key of ["matter","person","module"])if(!params.get(key))params.delete(key);
    void call<Agenda>(`/agenda?${params}`,undefined,controller.signal).then(setData)
      .catch(()=>{if(!controller.signal.aborted){setData(null);setError("load");}});
    return ()=>controller.abort();
  },[windowStart,windowEnd,zone,matter,person,module,revision]);

  useEffect(()=>{
    const controller=new AbortController();
    void call<Person[]>(matter?"/people?matter="+encodeURIComponent(matter):"/people",undefined,controller.signal)
      .then(setPeople).catch(()=>{if(!controller.signal.aborted)setPeople([]);});
    void fetch("/api/enterprise/session",{cache:"no-store",signal:controller.signal}).then(async response=>{
      if(response.ok)setIdentity((await response.json() as {user_id:string}).user_id);
    }).catch(()=>undefined);
    return ()=>controller.abort();
  },[matter]);

  useEffect(()=>{
    const controller=new AbortController();
    if(tab==="review"||form?.type==="deadline"||form?.type==="rules"||form?.type==="sla"){
      void call<Policies>("/policies",undefined,controller.signal).then(setPolicies)
        .catch(()=>{if(!controller.signal.aborted){setPolicies(null);setError("load");}});
    }
    if(tab==="notifications")void call<Notice[]>("/notifications",undefined,controller.signal).then(setNotices)
      .catch(()=>{if(!controller.signal.aborted){setNotices([]);setError("load");}});
    if(tab==="overview"||tab==="briefing")void call<Briefing>(`/briefing?day=${focus}&zone=${encodeURIComponent(zone)}`,undefined,controller.signal)
      .then(setBriefing).catch(()=>{if(!controller.signal.aborted){setBriefing(null);setError("load");}});
    return ()=>controller.abort();
  },[tab,form,focus,zone,revision]);

  useEffect(()=>{
    function onVisibility(){
      if(document.visibilityState==="visible"){refresh(value=>value+1);return;}
      setData(null);setPolicies(null);setBriefing(null);setOfficeBriefing(null);setNotices([]);
      setDetail(null);setForm(null);
    }
    const timer=window.setInterval(()=>{
      if(document.visibilityState==="visible")refresh(value=>value+1);
    },30_000);
    document.addEventListener("visibilitychange",onVisibility);
    return ()=>{window.clearInterval(timer);document.removeEventListener("visibilitychange",onVisibility);};
  },[]);

  const detailId=detail?.item.id;
  useEffect(()=>{
    if(!detailId)return;
    const controller=new AbortController();
    const timer=window.setInterval(()=>{
      void call<ItemDetail>(`/items/${detailId}`,undefined,controller.signal)
        .then(result=>setDetail(previous=>previous?.item.id===detailId&&previous.item.revision===result.item.revision?result:previous))
        .catch(()=>{if(!controller.signal.aborted)setDetail(previous=>previous?.item.id===detailId?null:previous);});
    },30_000);
    return ()=>{controller.abort();window.clearInterval(timer);};
  },[detailId]);

  useEffect(()=>{
    if(!item)return;
    const controller=new AbortController();
    void call<ItemDetail>(`/items/${item}`,undefined,controller.signal).then(result=>{
      setDetail(result);
      setItemAction(visibleActions(result.item)[0]??"");
    }).catch(()=>{if(!controller.signal.aborted)setError("load");});
    return ()=>controller.abort();
  },[item]);

  async function perform(fn:()=>Promise<void>){
    setBusy(true);setError("");setMessage(false);
    try{await fn();}
    catch(failure){setError(failure instanceof Error?failure.message:"request");}
    finally{setBusy(false);}
  }
  const personName=(id:string|null)=>people.find(value=>value.id===id)?.name??(id?t("Scoped user","مستخدم في النطاق"):t("Unassigned","غير مسند"));
  const peopleOptions=()=>people.map(entry=><option key={entry.id} value={entry.id}>{entry.name}</option>);
  async function open(item:string){
    const value=await call<ItemDetail>("/items/"+item);
    setDetail(value);setItemAction(visibleActions(value.item)[0]??"");
  }
  function save(event:FormEvent<HTMLFormElement>){
    event.preventDefault(); if(!form)return;
    const values=new FormData(event.currentTarget);
    void perform(async()=>{
      const common={key:crypto.randomUUID(),title:take(values,"title"),
        matter:form.origin?form.origin.matter_id:form.parent?form.parent.matter_id:optional(values,"matter"),
        evidence:docRef(values)};
      if(form.type==="sla"){
        await call("/policies/sla",{category:take(values,"category"),hours:Number(take(values,"hours"))});
      }else if(form.type==="rules"){
        await call("/policies/rules",{label:take(values,"title"),jurisdiction:take(values,"jurisdiction"),
          rule_id:optional(values,"rule_id"),method:take(values,"method"),days:Number(take(values,"days")),
          include_trigger:values.has("include_trigger"),cutoff:take(values,"cutoff"),authority:docRef(values),calendar:{zone:take(values,"zone"),
            weekend:values.getAll("weekend").map(Number),holidays:take(values,"holidays").split(/[,\s]+/).filter(Boolean),source:take(values,"calendar_source")}});
      }else if(form.type==="request"){
        await call("/requests",{...common,category:take(values,"category"),note:take(values,"note")});
      }else if(form.type==="deadline"){
        const [rule,version]=take(values,"rule").split("/");
        await call("/deadlines",{key:common.key,title:common.title,matter:common.matter,
          assignee:optional(values,"assignee"),trigger:take(values,"trigger"),trigger_date:take(values,"trigger_date"),
          jurisdiction:take(values,"jurisdiction"),method:take(values,"method"),days:Number(take(values,"days")),
          include_trigger:values.has("include_trigger"),assumptions:take(values,"note"),zone:take(values,"zone"),
          authority:common.evidence,rule:rule||null,rule_version:version?Number(version):null,
          origin:form.origin?{module:form.origin.module,id:form.origin.id,version:form.origin.version}:null});
      }else{
        await call("/tasks",{...common,assignee:optional(values,"assignee"),reviewer:optional(values,"reviewer"),
          due:optional(values,"due"),zone:take(values,"zone"),note:take(values,"note"),priority:take(values,"priority"),
          approval_required:values.has("approval"),recurring:optional(values,"recurring"),
          parent:form.parent?.id??null,origin:form.origin?{module:form.origin.module,id:form.origin.id,version:form.origin.version}:null});
      }
      setForm(null);setMessage(true);refresh(value=>value+1);
    });
  }

  function action(event:FormEvent<HTMLFormElement>){
    event.preventDefault(); if(!detail)return;
    const fields=new FormData(event.currentTarget);
    void perform(async()=>{
      const result=await call<Item>(`/items/${detail.item.id}/action`,{expected:detail.item.revision,action:itemAction,
        assignee:optional(fields,"assignee"),reviewer:optional(fields,"reviewer"),due:optional(fields,"due"),zone:optional(fields,"zone"),
        trigger_date:optional(fields,"trigger_date"),assumptions:optional(fields,"assumptions")});
      await open(result.id);refresh(value=>value+1);setMessage(true);
    });
  }

  const showSource=(entry:Origin,small=false)=><div className="ops-source" key={entry.module+entry.id+entry.version}>
    <Link href={entry.link} dir="auto">{entry.title}</Link>
    <span className={`ops-basis ops-${entry.basis}`}>{word(basis,entry.basis,t)}</span>
    {!small&&<><span>{word(moduleNames,entry.module,t)} · {word(categories,entry.category,t)}{entry.due&&` · ${entry.due}`}</span>
      {entry.matter_id&&<Link href={`/litigation?matter=${entry.matter_id}`}>{t("Matter","المسألة")}</Link>}
      <Button variant="outline" onClick={()=>setForm({type:"task",origin:entry})}>{t("Link task","ربط مهمة")}</Button>
      {entry.basis==="candidate"&&<Button variant="outline" onClick={()=>setForm({type:"deadline",origin:entry})}>{t("Review deadline","مراجعة الموعد")}</Button>}</>}
  </div>;
  const showItem=(entry:Item)=><div className="ops-source" key={entry.id}>
    <button type="button" dir="auto" onClick={()=>void perform(()=>open(entry.id))}>{entry.title}</button>
    <span className={`ops-basis ops-${entry.kind==="deadline"?(entry.state==="confirmed"?"confirmed_external":"candidate"):"internal_target"}`}>
      {entry.kind==="deadline"?word(basis,entry.state==="confirmed"?"confirmed_external":"candidate",t):word(states,entry.state,t)}
    </span>
    <span>{personName(entry.assignee)}{entry.due_at&&` · ${zoneDay(entry.due_at,zone)}`}</span>
  </div>;
  function briefingPanels(report:Briefing) {
    const groups:[string,string,Origin[]][]=[
      ["Today's confirmed obligations","التزامات اليوم المؤكدة",report.today],["Upcoming hearings","الجلسات المقبلة",report.hearings],
      ["Contractual notice dates","مواعيد الإخطار التعاقدية",report.notice],["Pending approvals","الاعتمادات المعلقة",report.approvals],
      ["Corporate expiries","تواريخ الانتهاء المؤسسية",report.expiries],["Outstanding correspondence","المراسلات المعلقة",report.correspondence],
      ["Source candidates","مواعيد المصادر المرشحة",report.candidates],["Failed document jobs","مهام المستندات الفاشلة",report.failed_jobs],
    ];
    const itemGroups:[string,string,Item[]][]=[["Confirmed legal deadlines","المواعيد القانونية المؤكدة",report.confirmed_deadlines],
      ["Overdue internal tasks","المهام الداخلية المتأخرة",report.overdue],["Unassigned tasks","مهام غير مسندة",report.unassigned],
      ["Deadline review","مراجعة المواعيد",report.deadline_review]];
    return <div className="ops-columns">
      {groups.map(([en,ar,rows])=><section className="ops-panel" key={en}><h2>{t(en,ar)} <small>{rows.length}</small></h2>
        {rows.length?rows.slice(0,12).map(row=>showSource(row)): <p>{t("No scoped records","لا توجد سجلات ضمن النطاق")}</p>}</section>)}
      {itemGroups.map(([en,ar,rows])=><section className="ops-panel" key={en}><h2>{t(en,ar)} <small>{rows.length}</small></h2>
        {rows.length?rows.slice(0,12).map(showItem): <p>{t("No scoped records","لا توجد سجلات ضمن النطاق")}</p>}</section>)}
      <section className="ops-panel"><h2>{t("Failed reminders","التذكيرات المتعثرة")}</h2>
        {report.failed_reminders.length?<ul>{report.failed_reminders.map(notice=><li key={notice.id}>
          <Link href={`/operations?item=${notice.item}`}>{notice.title}</Link></li>)}</ul>:
          <p>{t("No scoped reminder failures","لا توجد تذكيرات متعثرة ضمن النطاق")}</p>}</section>
      <section className="ops-panel"><h2>{t("Shared time slots","تعارض المواعيد")}</h2>
        {report.conflicts.length?report.conflicts.map(slot=><div key={slot.person+slot.when}><strong>{personName(slot.person)} · {new Date(slot.when).toLocaleString(english?"en":"ar",{timeZone:zone})}</strong>
          <ul>{slot.items.map(entry=><li key={entry.module+entry.id}><Link href={entry.link}>{entry.title}</Link></li>)}</ul></div>):
          <p>{t("No overlapping recorded starts","لا توجد بدايات متزامنة مسجلة")}</p>}</section>
    </div>;
  }
  const items=(data?.items??[]).filter(item=>tab==="my"?item.kind==="task"&&item.assignee===identity:
    tab==="team"?item.kind==="task":tab==="requests"?item.kind==="request":tab==="review"?item.kind==="deadline":true);
  const displayItems=layout==="agenda"?[...items].sort((a,b)=>(a.due_at??"~").localeCompare(b.due_at??"~")):items;
  const portrait=registry.deadline_controller;
  const activeRoles=Object.values(registry);
  const cells=Array.from({length:span.count},(_,index)=>addDays(span.start,index));

  return <section className="ops" lang={english?"en":"ar"} dir={english?"ltr":"rtl"}>
    <header className="ops-header"><div><h1>{t("Legal Operations","مركز العمليات القانونية")}</h1>
      <p>{t("Calendar, tasks and source-backed deadlines","التقويم والمهام والمواعيد المرتبطة بالمصادر")}</p></div>
      <Button variant="outline" onClick={()=>setEnglish(!english)}>{t("العربية","English")}</Button></header>
    <nav className="ops-tabs" aria-label={t("Operations sections","أقسام العمليات")}>
      {Object.entries(headings).filter(([key])=>key!=="office"&&PRIMARY_TABS.includes(key as Tab)).map(([key,value])=>
        <button type="button" key={key} aria-current={tab===key?"page":undefined} onClick={()=>{setTab(key as Tab);setError("");setDetail(null);setForm(null);setOfficeBriefing(null);}}>
          {t(...value)}</button>)}
      <details className="lb-more-tabs">
        <summary>{t("More sections","المزيد")}</summary>
        <div className="lb-more-tabs__list">
          {Object.entries(headings).filter(([key])=>key!=="office"&&!PRIMARY_TABS.includes(key as Tab)).map(([key,value])=>
            <button type="button" key={key} aria-current={tab===key?"page":undefined} onClick={()=>{setTab(key as Tab);setError("");setDetail(null);setForm(null);setOfficeBriefing(null);}}>
              {t(...value)}</button>)}
        </div>
      </details>
    </nav>
    <div className="ops-toolbar">
      <label>{t("Focus date","التاريخ")}<Input type="date" value={focus} onChange={event=>event.target.value&&setFocus(event.target.value)}/></label>
      <label>{t("Time zone","المنطقة الزمنية")}<select value={zone} onChange={event=>setZone(event.target.value)}>{zoneList.map(value=><option key={value}>{value}</option>)}</select></label>
      <label>{t("Matter","المسألة")}{matterList?<select onChange={event=>setMatter(event.target.value)}><option value="">{t("Current scope","النطاق الحالي")}</option>{matterList.map(m=><option key={m.id} value={m.id}>{m.title}</option>)}</select>:<Input onBlur={event=>setMatter(event.target.value)} placeholder={t("Current scope","النطاق الحالي")}/>}</label>
      <label>{t("Employee","الموظف")}<select value={person} onChange={event=>setPerson(event.target.value)}><option value="">{t("All scoped","الجميع ضمن النطاق")}</option>{peopleOptions()}</select></label>
      <label>{t("Source module","الوحدة المصدر")}<select value={module} onChange={event=>setModule(event.target.value)}><option value="">{t("All","الكل")}</option>
        {Object.entries(moduleNames).map(([key,value])=><option key={key} value={key}>{t(...value)}</option>)}</select></label>
      <div className="ops-actions"><Button onClick={()=>setForm({type:"task"})}>{t("New task","مهمة جديدة")}</Button>
        <Button variant="outline" onClick={()=>setForm({type:"request"})}>{t("New request","طلب جديد")}</Button>
        <Button variant="outline" onClick={()=>setForm({type:"deadline"})}>{t("New deadline candidate","موعد مرشح جديد")}</Button></div>
    </div>
    {error&&<p className="ops-alert" role="alert">{error==="409"?t("The item changed or a prerequisite is incomplete. Refresh and check the record.","تغير السجل أو لم يكتمل شرط مسبق. حدّث الصفحة وراجع السجل."):
      t("The operation could not be completed in this scope. Check the record, permissions or entered values.","تعذر تنفيذ العملية في هذا النطاق. تحقق من السجل والصلاحيات والقيم المدخلة.")}</p>}
    {message&&<p role="status">{t("Recorded successfully.","تم التسجيل بنجاح.")}</p>}
    {data?.more&&<p role="status">{t("Result limit reached. Narrow the dates or source filters.","تم بلوغ حد النتائج. ضيّق التواريخ أو مرشحات المصدر.")}</p>}
    {form&&<section className="ops-panel ops-editor" aria-label={t("Create operations record","إنشاء سجل عمليات")}>
      <div className="ops-header"><h2>{t("Create record","إنشاء سجل")}</h2><Button variant="outline" onClick={()=>setForm(null)}>{t("Close form","إغلاق النموذج")}</Button></div>
      <form className="ops-form" onSubmit={save}>
        {form.type!=="sla"&&<label>{t("Title","العنوان")}<Input name="title" required maxLength={180} defaultValue={form.origin?.title??""}/></label>}
        {["request","sla"].includes(form.type)&&<label>{t("Request type","نوع الطلب")}<select name="category">{requestKinds.map(key=><option key={key} value={key}>{word(categories,key,t)}</option>)}</select></label>}
        {form.type==="sla"&&<label>{t("Internal target hours","ساعات الهدف الداخلي")}<Input name="hours" type="number" min={1} max={720} required/></label>}
        {!["rules","sla"].includes(form.type)&&<label>{t("Matter ID","معرّف المسألة")}<Input name="matter" defaultValue={form.origin?(form.origin.matter_id??""):form.parent?(form.parent.matter_id??""):matter} readOnly={!!form.origin||!!form.parent}/></label>}
        {["task","deadline"].includes(form.type)&&<label>{t("Responsible person","المسؤول")}<select name="assignee"><option value="">{t("Unassigned","غير مسند")}</option>{peopleOptions()}</select></label>}
        {form.type==="task"&&<>
          <label>{t("Reviewer","المراجع")}<select name="reviewer"><option value="">{t("Unassigned","غير مسند")}</option>{peopleOptions()}</select></label>
          <label>{t("Due local time","وقت الاستحقاق المحلي")}<Input name="due" type="datetime-local"/></label>
          <label>{t("Priority","الأولوية")}<select name="priority"><option value="normal">{t("Normal","عادية")}</option><option value="high">{t("High","عالية")}</option><option value="urgent">{t("Urgent","عاجلة")}</option></select></label>
          <label>{t("Recurrence","التكرار")}<select name="recurring"><option value="">{t("Once","مرة واحدة")}</option><option value="weekly">{t("Weekly","أسبوعياً")}</option><option value="monthly">{t("Monthly","شهرياً")}</option></select></label>
          <label className="ops-check"><input name="approval" type="checkbox"/>{t("Independent approval required","يتطلب اعتماداً مستقلاً")}</label>
        </>}
        {["task","deadline","rules"].includes(form.type)&&<label>{t("Time zone","المنطقة الزمنية")}<select name="zone" defaultValue={zone}>{zoneList.map(value=><option key={value}>{value}</option>)}</select></label>}
        {["deadline","rules"].includes(form.type)&&<label>{t("Jurisdiction","الاختصاص")}<Input name="jurisdiction" maxLength={100} required/></label>}
        {form.type==="deadline"&&<>
          <label>{t("Trigger event","الواقعة المحفزة")}<Input name="trigger" maxLength={400} required/></label>
          <label>{t("Trigger date","تاريخ الواقعة")}<Input name="trigger_date" type="date" required defaultValue={form.origin?.due??focus}/></label>
          <label>{t("Rule version","إصدار القاعدة")}<select name="rule"><option value="">{t("No qualified rule","دون قاعدة مؤهلة")}</option>
            {policies?.rules.map(rule=><option key={rule.id+"/"+rule.version} value={rule.id+"/"+rule.version}>{rule.label} · v{rule.version}</option>)}</select></label>
        </>}
        {(form.type==="deadline"||form.type==="rules")&&<>
          <label>{t("Days","الأيام")}<Input name="days" type="number" min={0} max={366} defaultValue={0} required/></label>
          <label>{t("Calculation method","طريقة الحساب")}<select name="method"><option value="calendar">{t("Calendar days","أيام تقويمية")}</option><option value="business">{t("Reviewed business calendar","تقويم عمل مراجع")}</option></select></label>
          <label className="ops-check"><input name="include_trigger" type="checkbox"/>{t("Include trigger date","احتساب تاريخ الواقعة")}</label>
        </>}
        {form.type==="rules"&&<>
          <label>{t("Existing rule ID for new version","معرّف القاعدة لإصدار جديد")}<Input name="rule_id"/></label>
          <label>{t("Reviewed local cutoff time","وقت الإقفال المحلي المراجع")}<Input name="cutoff" type="time" required/></label>
          <label>{t("Calendar authority or reference","مرجع التقويم")}<Input name="calendar_source" required maxLength={400}/></label>
          <fieldset><legend>{t("Non-business weekdays (Monday = 0)","أيام الإجازة الأسبوعية (الاثنين = ٠)")}</legend>
            {["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].map((key,index)=><label className="ops-check" key={key}><input name="weekend" type="checkbox" value={index}/>{english?key:["الاثنين","الثلاثاء","الأربعاء","الخميس","الجمعة","السبت","الأحد"][index]}</label>)}</fieldset>
          <label>{t("Approved holiday dates","تواريخ العطلات المعتمدة")}<Input name="holidays" placeholder="YYYY-MM-DD"/></label>
        </>}
        {form.type!=="sla"&&<>
          <label>{t("Evidence document ID","معرّف وثيقة الدليل")}<Input name="document" required={form.type==="rules"} defaultValue={form.origin?.evidence_doc??""}/></label>
          <label>{t("Evidence version ID","معرّف إصدار الدليل")}<Input name="version" required={form.type==="rules"} defaultValue={form.origin?.evidence_version??""}/></label>
        </>}
        {["task","request","deadline"].includes(form.type)&&<label className="ops-wide">{form.type==="deadline"?t("Assumptions","الافتراضات"):t("Notes or request details","ملاحظات أو تفاصيل الطلب")}
          <textarea name="note" maxLength={form.type==="deadline"?1000:2000} rows={3} required={form.type!=="task"}/></label>}
        <Button type="submit" disabled={busy}>{t("Save record","حفظ السجل")}</Button>
      </form>
    </section>}
    {tab==="calendar"&&<section className="ops-panel">
      <div className="ops-header"><h2>{t("Unified calendar","التقويم الموحد")}</h2><div className="ops-actions">
        {(Object.entries({month:["Month","شهر"],week:["Week","أسبوع"],day:["Day","يوم"],timeline:["Timeline","خط زمني"]}) as [Mode,[string,string]][])
          .map(([key,value])=><button type="button" key={key} aria-pressed={mode===key} onClick={()=>setMode(key)}>{t(...value)}</button>)}
        <Button variant="outline" onClick={()=>setFocus(shiftPeriod(focus,mode,-1))}>{t("Previous period","الفترة السابقة")}</Button>
        <Button variant="outline" onClick={()=>setFocus(shiftPeriod(focus,mode,1))}>{t("Next period","الفترة التالية")}</Button>
      </div></div>
      <div className={`ops-calendar ops-calendar-${mode}`}>{cells.map(day=>{
        const entries=data?.sources.filter(row=>row.due===day)??[];
        const local=data?.items.filter(row=>row.due_at&&zoneDay(row.due_at,zone)===day)??[];
        if(mode==="timeline"&&!entries.length&&!local.length)return null;
        return <section key={day} data-focus={day===focus} aria-label={day}><button type="button" className="ops-calendar-date" onClick={()=>{setFocus(day);setMode("day");}}>
          {dateObj(day).toLocaleDateString(english?"en":"ar",{day:"numeric",weekday:"short",month:"short",timeZone:"UTC"})}</button>
          {entries.map(row=>showSource(row,mode!=="day"&&mode!=="timeline"))}{local.map(showItem)}
        </section>;
      })}</div>
    </section>}
    {["my","team","requests","review"].includes(tab)&&<section className="ops-panel">
      <div className="ops-header"><h2>{t(...headings[tab])}</h2><div className="ops-actions">
        {(["list","kanban","agenda"] as const).map((value,index)=><button type="button" key={value} aria-pressed={layout===value} onClick={()=>setLayout(value)}>
          {english?["List","Kanban","Agenda"][index]:["قائمة","لوحة","أجندة"][index]}</button>)}
        {tab==="review"&&<Button variant="outline" onClick={()=>setForm({type:"rules"})}>{t("Add rule version","إضافة إصدار قاعدة")}</Button>}
        {tab==="requests"&&<Button variant="outline" onClick={()=>setForm({type:"sla"})}>{t("Set internal SLA target","تحديد هدف خدمة داخلي")}</Button>}
      </div></div>
      {layout==="kanban"?<div className="ops-kanban">{[...new Set(items.map(row=>row.state))].map(state=><section key={state}>
        <h3>{word(states,state,t)}</h3>{items.filter(row=>row.state===state).map(showItem)}</section>)}</div>:displayItems.map(showItem)}
      {!items.length&&<p>{t("No scoped records for this view","لا سجلات ضمن النطاق في هذا العرض")}</p>}
      {tab==="review"&&<details><summary>{t("Rule registry","سجل القواعد")}</summary>
        {(policies?.rules??[]).map(rule=><article className="ops-source" key={rule.id+rule.version}><strong>{rule.label} · v{rule.version}</strong>
          <span dir="auto">{rule.id} · {rule.jurisdiction} · {rule.calendar.source}</span>
          <Link href={`/api/enterprise/documents/${rule.document_id}/versions/${rule.version_id}/content`}>{t("Exact authority version","إصدار المرجع المثبت")}</Link>
          {rule.reviewer?<span>{t("Independently approved","معتمد باستقلالية")}</span>:<Button disabled={busy} onClick={()=>void perform(async()=>{
            await call(`/policies/rules/${rule.id}/${rule.version}/approve`,{});refresh(value=>value+1);setMessage(true);
          })}>{t("Approve rule version","اعتماد إصدار القاعدة")}</Button>}</article>)}</details>}
    </section>}
    {tab==="obligations"&&<section className="ops-panel"><h2>{t(...headings.obligations)}</h2>
      {data?.sources.filter(row=>row.due&&row.due>=focus&&row.basis!=="candidate").map(row=>showSource(row))}
      {data?.items.filter(row=>row.kind==="deadline"&&row.state==="confirmed"&&row.due_at&&zoneDay(row.due_at,zone)>=focus).map(showItem)}
    </section>}
    {tab==="notifications"&&<section className="ops-panel"><h2>{t(...headings.notifications)}</h2>
      {notices.map(row=><article className="ops-source" key={row.id}><button type="button" onClick={()=>void perform(()=>open(row.item))}>{row.title}</button>
        <span>{word(states,row.state,t)} · {new Date(row.due_at).toLocaleString(english?"en":"ar",{timeZone:zone})}</span>
        {["queued","available"].includes(row.state)&&<Button variant="outline" disabled={busy} onClick={()=>void perform(async()=>{
          await call(`/notifications/${row.id}/${row.state==="queued"?"cancel":"acknowledge"}`,{});refresh(value=>value+1);setMessage(true);
        })}>{row.state==="queued"?t("Cancel","إلغاء"):t("Acknowledge","إقرار")}</Button>}</article>)}
      {!notices.length&&<p>{t("No notifications in this scope","لا توجد إشعارات ضمن النطاق")}</p>}</section>}
    {["overview","briefing"].includes(tab)&&<section>
      <h2>{t("Daily legal operations briefing","الإحاطة اليومية للعمليات القانونية")} · {focus}</h2>
      {briefing?briefingPanels(briefing):<p>{t("Loading scoped records…","تحميل السجلات ضمن النطاق…")}</p>}</section>}
    {tab==="office"&&<section className="ops-panel"><h2>{t("Intelligent Law Office","مكتب المحاماة الذكي")}</h2>
      <div className="ops-office-roster">{activeRoles.map(role=><figure key={role.id}>
        {role.portrait&&<Image src={role.portrait} width={62} height={62} alt="" />}
        <figcaption>{role.name[english?"en":"ar"]}</figcaption></figure>)}</div>
      <div className="ops-specialist"><div>{portrait.portrait&&<Image src={portrait.portrait} width={146} height={146} alt={portrait.name.ar}/>}
        <small>{t("Temporary artwork","رسم مؤقت")}</small></div><div><h3>{portrait.name.ar}</h3>
        <p>{portrait.name.en}</p><p>{portrait.review_responsibilities[english?"en":"ar"]}</p>
        <p>{portrait.personality[english?"en":"ar"]} {portrait.limitations[english?"en":"ar"]}</p>
        <Button disabled={busy} onClick={()=>void perform(async()=>setOfficeBriefing(await call<Briefing>(`/briefing?day=${focus}&zone=${encodeURIComponent(zone)}`)))}>
          {t("Run scoped operations briefing","تشغيل إحاطة العمليات ضمن النطاق")}</Button>
      </div></div>{officeBriefing&&briefingPanels(officeBriefing)}
    </section>}
    {detail&&<section className="ops-panel ops-editor" aria-label={t("Item details","تفاصيل السجل")}>
      <div className="ops-header"><h2>{detail.item.title}</h2><Button variant="outline" onClick={()=>setDetail(null)}>{t("Close details","إغلاق التفاصيل")}</Button></div>
      <p>{word(states,detail.item.state,t)} · {personName(detail.item.assignee)} · v{detail.item.revision}</p>
      {detail.item.evidence_doc&&<Link href={`/api/enterprise/documents/${detail.item.evidence_doc}/versions/${detail.item.evidence_version}/content`}>{t("Pinned evidence version","إصدار الدليل المثبت")}</Link>}
      {detail.item.origin_module&&<p dir="auto">{word(moduleNames,detail.item.origin_module,t)} · {detail.item.origin_id} · {detail.item.origin_version}</p>}
      {detail.item.kind==="deadline"&&<p dir="auto">{String(detail.item.payload.trigger??"")} · {String(detail.item.payload.method??"")} · {String(detail.item.payload.assumptions??"")}</p>}
      {visibleActions(detail.item).length>0&&<form className="ops-form" onSubmit={action}>
        <label>{t("Action","الإجراء")}<select value={itemAction} onChange={event=>setItemAction(event.target.value)}>{visibleActions(detail.item).map(value=><option key={value} value={value}>{word(actions,value,t)}</option>)}</select></label>
        {itemAction==="assign"&&<>
          <label>{t("Responsible person","المسؤول")}<select name="assignee" defaultValue={detail.item.assignee??""}><option value="">{t("Unassigned","غير مسند")}</option>{peopleOptions()}</select></label>
          <label>{t("Reviewer","المراجع")}<select name="reviewer" defaultValue={detail.item.reviewer??""}><option value="">{t("Unassigned","غير مسند")}</option>{peopleOptions()}</select></label></>}
        {itemAction==="reschedule"&&<><label>{t("New local date and time","التاريخ والوقت المحلي الجديد")}<Input name="due" type="datetime-local"/></label>
          <label>{t("Time zone","المنطقة الزمنية")}<select name="zone" defaultValue={detail.item.zone}>{zoneList.map(value=><option key={value}>{value}</option>)}</select></label></>}
        {itemAction==="recalculate"&&<><label>{t("Trigger date","تاريخ الواقعة")}<Input name="trigger_date" type="date" required/></label>
          <label>{t("Assumptions","الافتراضات")}<Input name="assumptions" required maxLength={1000}/></label></>}
        <Button type="submit" disabled={busy}>{t("Apply action","تطبيق الإجراء")}</Button>
      </form>}
      {detail.item.kind==="task"&&!closed.has(detail.item.state)&&<>
        <Button variant="outline" onClick={()=>setForm({type:"task",parent:detail.item})}>{t("Add subtask","إضافة مهمة فرعية")}</Button>
        <form className="ops-form" onSubmit={event=>{event.preventDefault();const values=new FormData(event.currentTarget);void perform(async()=>{
          await call(`/items/${detail.item.id}/dependencies`,{expected:detail.item.revision,requires:take(values,"requires")});
          await open(detail.item.id);setMessage(true);
        });}}><label>{t("Prerequisite record","السجل السابق المطلوب")}<select name="requires" required>
          <option value="">{t("Choose task or request","اختر مهمة أو طلباً")}</option>
          {(data?.items??[]).filter(row=>row.kind!=="deadline"&&row.id!==detail.item.id&&row.matter_id===detail.item.matter_id)
            .map(row=><option key={row.id} value={row.id}>{row.title}</option>)}</select></label>
          <Button type="submit" disabled={busy}>{t("Add dependency","إضافة تبعية")}</Button></form>
      </>}
      {detail.subtasks.map(showItem)}
      {!!detail.dependencies.length&&<ul aria-label={t("Dependencies","التبعيات")}>{detail.dependencies.map(entry=><li key={entry.requires_item}>
        <button type="button" onClick={()=>void perform(()=>open(entry.requires_item))}>{(data?.items??[]).find(row=>row.id===entry.requires_item)?.title??entry.requires_item}</button></li>)}</ul>}
      {detail.item.due_at&&!closed.has(detail.item.state)&&(detail.item.kind!=="deadline"||detail.item.state==="confirmed")&&<form className="ops-form"
        onSubmit={event=>{event.preventDefault();const values=new FormData(event.currentTarget);void perform(async()=>{
          await call(`/items/${detail.item.id}/reminders`,{expected:detail.item.revision,offsets:take(values,"offsets").split(",").map(Number),
            recipient:optional(values,"recipient"),urgency:take(values,"urgency")});setMessage(true);refresh(value=>value+1);
        });}}>
        <label>{t("Minutes relative to due date","الدقائق نسبة إلى الاستحقاق")}<Input name="offsets" defaultValue="-1440,-60" required/></label>
        <label>{t("Recipient","المتلقي")}<select name="recipient"><option value="">{t("Assignee or reviewer","المسؤول أو المراجع")}</option>{peopleOptions()}</select></label>
        <label>{t("Delivery class","نوع التنبيه")}<select name="urgency"><option value="reminder">{t("Reminder","تذكير")}</option><option value="escalation">{t("Overdue escalation","تصعيد التأخير")}</option></select></label>
        <Button type="submit" disabled={busy}>{t("Schedule in-app reminders","جدولة تذكيرات داخلية")}</Button>
      </form>}
      <details><summary>{t("History and rescheduling","السجل وإعادة الجدولة")}</summary>
        {detail.history.map(row=><p key={row.revision} dir="auto">v{row.revision} · {word(actions,row.operation,t)} · {row.prior_due??"—"} → {row.due_at??"—"}</p>)}</details>
    </section>}
  </section>;
}
