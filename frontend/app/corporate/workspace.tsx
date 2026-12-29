"use client";

import { useWorkspaceLocale } from "@/components/workspace-locale";

import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { GitBranch, Landmark } from "lucide-react";
import { LawyerAvatar } from "@/components/lawyer-figure";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import registry from "@/lib/intelligent-office.json";
import { call, display, download, Shell, titleCase, type Values } from "../workpapers/shared";

type RecordRow={id:string;version:number;kind:string;title:string;status:string;effective:string|null;expiry:string|null;
  payload:Values;document_id:string;version_id:string;provenance:Values;related_entity:string|null;transaction_id:string};
type Tx={id:string;revision:number;state:string;kind:string;title:string;owner:string;sensitive:boolean;instructions?:string};
type Detail={transaction:Tx;proposals:RecordRow[];history:{revision:number;state:string;note:string;document_id:string|null;version_id:string|null}[];
  mail:{id:string;mailbox_id:string;message_id:string;message_revision:number;state:string;owner:string}[]};
type Schema={type?:string;enum?:string[];anyOf?:Schema[];default?:unknown;format?:string};
type Catalog={types:string[];forms:string[];transactions:string[];transitions:Record<string,string[]>;fields:Record<string,Record<string,Schema>>};
type Snapshot={as_of:string;entity:string;actor:string;write:boolean;review:boolean;records:RecordRow[];transactions:Tx[];reminders:{record_id:string;version:number;run_at:string;state:string}[]};
type Findings={character:string;visible_count:number;findings:{record:string;version:number;title:string;document:string;source_version:string;issues:string[]}[]};
type Authority={results:{record:RecordRow;limitations:string[]}[];warning?:string};
type Evidence={document:string;version:string;page:number;position:number;quotation:string};
type Extraction={method:string;findings:{field:string;value:string;start:number;end:number}[];document:string;version:string};
type EntitySession={organizations:{entities:{id:string;name:string}[]}[]};
type DocumentRow={id:string;title:string};
type VersionRow={id:string;filename:string;sequence:number};
const kindNames:Record<string,[string,string]>={
  overview:["Entity overview","ملف الكيان"], structure:["Ownership structure","هيكل الملكية"], shareholder:["Shareholder history","تاريخ الشركاء"],
  profile:["Registered entity","الكيان المسجل"], license:["Trade licenses","الرخص التجارية"], appointment:["Management appointments","التعيينات الإدارية"],
  signatory:["Signing authority","صلاحيات التوقيع"], moa:["Memoranda of association","عقود التأسيس"],aoa:["Articles of association","الأنظمة الأساسية"],
  authentication:["Notarization register","سجل التوثيق"],poa:["Powers of attorney","الوكالات"],obligation:["Compliance and renewal","الالتزامات والتجديد"],
  transactions:["Transactions","المعاملات"],drafting:["Corporate resolutions","القرارات المؤسسية"],office:["Intelligent Law Office","مكتب المحاماة الذكي"],
  authority:["Authority review","مراجعة الصلاحيات"],review:["Consistency review","مراجعة الاتساق"],extract:["Document extraction","استخراج بيانات المستند"],
};
const controls:Record<string,string>={
  name_ar:"الاسم العربي",name_en:"الاسم الإنجليزي",legal_form:"الشكل القانوني",trade_name:"الاسم التجاري",internal_reference:"المرجع الداخلي",
  registration_number:"رقم التسجيل",license_number:"رقم الرخصة",address:"العنوان",authority:"الجهة",jurisdiction:"الاختصاص",incorporation:"التأسيس",
  legal_status:"الحالة القانونية",capital_shares:"وحدات رأس المال",person:"الشخص",shareholder_type:"نوع الشريك",percentage:"النسبة",shares:"عدد الأسهم",
  share_class:"فئة الأسهم",nominal_value:"القيمة الاسمية",contribution:"المساهمة",currency:"العملة",acquired:"تاريخ الاكتساب",number:"الرقم",
  license_kind:"نوع الرخصة",activities:"الأنشطة",issue:"تاريخ الإصدار",renewal:"حالة التجديد",position:"المنصب",source_type:"نوع السند",
  appointed:"تاريخ التعيين",restrictions:"القيود",scope:"النطاق",revoked:"ملغاة",joint_with:"الموقع المشترك",delegation:"التفويض",
  authority_type:"نوع الصلاحية",signature_mode:"طريقة التوقيع",transaction_category:"فئة المعاملة",limit:"السقف المالي",principal:"الموكل",
  power_type:"نوع الوكالة",authentication_reference:"مرجع التوثيق",matter:"المسألة",instrument:"نوع الوثيقة",earlier_document:"الوثيقة السابقة",
  earlier_version:"الإصدار السابق",instrument_number:"رقم الوثيقة",authentication_code:"رمز التوثيق",authenticated:"تاريخ التوثيق",kind:"النوع",
  earlier_instrument:"الوثيقة السابقة",basis:"الأساس",owner:"المسؤول",relationship:"العلاقة",details:"التفاصيل"
};
/** ثلاث تبويبات ظاهرة فقط؛ وما بقيها تحت «المزيد». */
const CORPORATE_PRIMARY=["overview","structure","obligation"];
const panels=["overview","structure","shareholder","license","appointment","signatory","moa","aoa","poa","authentication","obligation",
  "transactions","authority","drafting","extract","review","office"];

function useGate(){
  const token=useRef(0);
  return {read:useCallback(()=>token.current,[]),next:useCallback(()=>++token.current,[])};
}

export function Corporate({contract,matter,initialTransaction,initialOffice=false}:{contract:string;matter:string;initialTransaction:string;initialOffice?:boolean}){
  const [language,setLanguage]=useState(useWorkspaceLocale());
  const [tab,setTab]=useState(initialTransaction?"transactions":contract||matter?"authority":initialOffice?"office":"overview");
  const [catalog,setCatalog]=useState<Catalog>();
  const [snapshot,setSnapshot]=useState<Snapshot>();
  const [asof,setAsof]=useState("");
  const [transaction,setTransaction]=useState(initialTransaction);
  const [detail,setDetail]=useState<Detail>();
  const [recordKind,setRecordKind]=useState("profile");
  const [history,setHistory]=useState<RecordRow[]>([]);
  const [findings,setFindings]=useState<Findings>();
  const [extraction,setExtraction]=useState<Extraction>();
  const [authority,setAuthority]=useState<Authority>();
  const [members,setMembers]=useState<Record<string,string>>({});
  const [documents,setDocuments]=useState<DocumentRow[]>([]);
  const [versionChoices,setVersionChoices]=useState<VersionRow[]>([]);
  const [source,setSource]=useState<Evidence>({document:"",version:"",page:1,position:0,quotation:""});
  const [profile,setProfile]=useState<keyof typeof registry>("corporate_records_officer");
  const [created,setCreated]=useState<{document:string;version:string}>();
  const [error,setError]=useState("");
  const [status,setStatus]=useState("");
  const [busy,setBusy]=useState(false);
  const {read,next}=useGate();
  const t=(en:string,ar:string)=>language==="ar"?ar:en;
  const label=(key:string)=>kindNames[key]?t(...kindNames[key]):language==="ar"?controls[key]??titleCase(key):titleCase(key);
  const profileRecord=snapshot?.records.find(row=>row.kind==="profile");
  const fields=catalog?.fields[recordKind]??{};

  useEffect(()=>{
    const stop=new AbortController();
    call<Catalog>("corporate","/catalog",undefined,stop.signal).then(setCatalog).catch(()=>{
      if(!stop.signal.aborted)setError("catalog_unavailable");
    });
    fetch("/api/enterprise/session",{signal:stop.signal,cache:"no-store"}).then(r=>r.json()).then((data:EntitySession)=>{
      if(!stop.signal.aborted)setMembers(Object.fromEntries(data.organizations.flatMap(org=>org.entities.map(row=>[row.id,row.name]))));
    }).catch(()=>{});
    fetch("/api/enterprise/documents",{signal:stop.signal,cache:"no-store"}).then(r=>r.json()).then(data=>{
      if(Array.isArray(data)&&!stop.signal.aborted)setDocuments(data);
    }).catch(()=>{});
    return ()=>stop.abort();
  },[]);

  const refresh=useCallback(async(signal?:AbortSignal)=>{
    const expected=read();
    const [data,tx]=await Promise.all([call<Snapshot>("corporate","/snapshot"+(asof?"?as_of="+asof:""),undefined,signal),
      transaction?call<Detail>("corporate","/transactions/"+transaction,undefined,signal):Promise.resolve(undefined)]);
    if(expected===read()&&!signal?.aborted){setSnapshot(data);setDetail(tx);}
  },[asof,read,transaction]);

  useEffect(()=>{
    const stop=new AbortController();
    const load=()=>{
      const expected=read();
      void refresh(stop.signal).catch((reason:Error)=>{
        if(!stop.signal.aborted&&expected===read()){setSnapshot(undefined);setDetail(undefined);setHistory([]);setFindings(undefined);setError(reason.message);}
      });
    };
    const scrub=()=>{
      next();setSnapshot(undefined);setDetail(undefined);setHistory([]);setFindings(undefined);setExtraction(undefined);setAuthority(undefined);
      if(document.visibilityState==="visible")load();
    };
    load();const interval=window.setInterval(load,15000);
    document.addEventListener("visibilitychange",scrub);
    return ()=>{stop.abort();window.clearInterval(interval);document.removeEventListener("visibilitychange",scrub);};
  },[next,read,refresh]);

  function go(value:string){
    next();setTab(value);setHistory([]);setError("");setStatus("");setAuthority(undefined);setExtraction(undefined);
  }
  function openTx(id:string){go("transactions");setTransaction(id);setDetail(undefined);}
  async function run<D>(path:string,body:unknown,onResult?:(data:D)=>void,reload=true){
    const expected=read();setBusy(true);setError("");setStatus("");
    try{
      const data=await call<D>("corporate",path,body);
      if(expected!==read())return;
      onResult?.(data);
      if(reload)await refresh();
      if(expected===read())setStatus(t("Operation completed","اكتملت العملية"));
    }catch(reason){if(expected===read())setError((reason as Error).message);}
    finally{setBusy(false);}
  }
  function submit(callback:(data:FormData)=>void){
    return (event:FormEvent<HTMLFormElement>)=>{event.preventDefault();callback(new FormData(event.currentTarget));};
  }
  function sourceValue(){
    return source.document&&source.version&&source.quotation?source:null;
  }
  function pickSource(doc:string){
    setSource({...source,document:doc,version:""});setVersionChoices([]);
    if(doc)void fetch("/api/enterprise/documents/"+doc+"/versions",{cache:"no-store"}).then(r=>r.json()).then((data:VersionRow[])=>{
      if(Array.isArray(data))setSource(current=>{if(current.document===doc){setVersionChoices(data);return {...current,version:data[0]?.id??""};}return current;});
    }).catch(()=>{});
  }
  function evidenceFields(){
    return <fieldset className="wp-fieldset wp-full"><legend>{t("Exact source evidence","دليل المصدر الدقيق")}</legend>
      <label>{t("Document","الوثيقة")}<select value={source.document} onChange={e=>pickSource(e.target.value)}><option value=""/>
        {documents.map(item=><option key={item.id} value={item.id}>{item.title}</option>)}</select></label>
      <label>{t("Version","الإصدار")}<select value={source.version} onChange={e=>setSource({...source,version:e.target.value})}><option value=""/>
        {versionChoices.map(item=><option key={item.id} value={item.id}>{item.filename} · {item.sequence}</option>)}</select></label>
      <label>{t("Page","الصفحة")}<Input type="number" min={1} value={source.page} onChange={e=>setSource({...source,page:Number(e.target.value)})}/></label>
      <label>{t("Exact offset","الموضع الدقيق")}<Input type="number" min={0} value={source.position} onChange={e=>setSource({...source,position:Number(e.target.value)})}/></label>
      <label className="wp-full">{t("Literal quotation","الاقتباس الحرفي")}<Input value={source.quotation} onChange={e=>setSource({...source,quotation:e.target.value})}/></label>
    </fieldset>;
  }
  function editFields(){
    return Object.entries(fields).map(([key,source])=>{
      const schema=source.anyOf?.find(x=>x.type!=="null")??source;
      return <label key={key} className={key==="details"?"wp-full":""}>{label(key)}
        {schema.enum?<select name={"fact-"+key} defaultValue={display(source.default)}><option value=""/>
          {schema.enum.map(value=><option key={value}>{value}</option>)}</select>:
          schema.type==="boolean"?<input type="checkbox" name={"fact-"+key} defaultChecked={source.default===true}/>:
          key==="details"?<Textarea name={"fact-"+key} defaultValue={display(source.default)}/>:
          <Input type={schema.type==="integer"?"number":schema.format==="date"?"date":"text"} name={"fact-"+key} defaultValue={display(source.default)}/>}
      </label>;
    });
  }
  function propose(form:FormData){
    const payload:Values={};
    for(const [key,source] of Object.entries(fields)){
      const value=form.get("fact-"+key),schema=source.anyOf?.find(x=>x.type!=="null")??source;
      if(schema.type==="boolean")payload[key]=value==="on";
      else if(value)payload[key]=schema.type==="integer"?Number(value):value;
    }
    const prior=snapshot?.records.find(row=>row.id===form.get("prior")&&row.kind===recordKind);
    void run("/records",{kind:recordKind,title:form.get("title"),transaction,source:sourceValue(),payload,
      id:prior?.id??null,prior_version:prior?.version??null,related_entity:form.get("related")||null,expiry:form.get("expiry")||null});
  }
  function chronology(row:RecordRow){
    void run<RecordRow[]>("/history/"+row.id,undefined,setHistory,false);
  }
  function record(row:RecordRow,showHistory=true){
    const key=row.id+"-"+row.version;
    return <article className="wp-record" key={key}>
      <header className="wp-header"><h3 dir="auto">{row.title}</h3><span className="wp-state">{titleCase(row.status)}</span></header>
      <p>{label(row.kind)} · {t("Version","الإصدار")} {row.version} {row.effective&&" · "+row.effective} {row.expiry&&" → "+row.expiry}</p>
      <dl>{Object.entries(row.payload).filter(([,value])=>value!==null&&value!=="").map(([field,value])=><div key={field}><dt>{label(field)}</dt><dd dir="auto">{display(value)}</dd></div>)}</dl>
      <details><summary>{t("Source and exact version","المصدر والإصدار")}</summary>
        <blockquote dir="auto">{display(row.provenance.quote)}</blockquote>
        <p>{t("Page","الصفحة")} {display(row.provenance.page)} · {titleCase(display(row.provenance.method))}</p>
        <p dir="ltr"><code>{row.document_id} / {row.version_id}</code></p>
        <Link className="wp-link" href={"/api/enterprise/documents/"+row.document_id+"/versions/"+row.version_id+"/content"}>
          {t("Open authorized document","فتح الوثيقة المخولة")}</Link>
        {(row.kind==="moa"||row.kind==="aoa")&&<Link className="wp-link" href="/workspace">{t("Open Drafting Studio","فتح استوديو الصياغة")}</Link>}
      </details>
      <div className="wp-list">
        {showHistory&&<Button className="wp-button" variant="outline" onClick={()=>chronology(row)}>{t("Version history","تاريخ الإصدارات")}</Button>}
        {row.expiry&&row.status==="effective"&&snapshot?.review&&<Button className="wp-button" variant="outline"
          onClick={()=>void run("/reminders/"+row.id+"/"+row.version,{})}>{t("Schedule internal reminder","جدولة تذكير داخلي")}</Button>}
        <Button className="wp-button" variant="outline" onClick={()=>openTx(row.transaction_id)}>{t("Open transaction","فتح المعاملة")}</Button>
      </div>
    </article>;
  }
  function txPanel(){
    const selected=detail?.transaction;
    const transitions=selected?catalog?.transitions[selected.state]??[]:[];
    const canMove=selected&&snapshot?.write;
    return <>
      <h2>{t("Corporate transactions","معاملات الشركات")}</h2>
      <div className="wp-table"><table><thead><tr><th>{t("Transaction","المعاملة")}</th><th>{t("Type","النوع")}</th><th>{t("State","الحالة")}</th></tr></thead>
        <tbody>{snapshot?.transactions.map(item=><tr key={item.id}><td><button className="wp-link" onClick={()=>openTx(item.id)}>{item.title}</button></td>
          <td>{titleCase(item.kind)}</td><td>{titleCase(item.state)}</td></tr>)}</tbody></table></div>
      {snapshot?.write&&<details><summary>{t("New transaction","معاملة جديدة")}</summary><form className="wp-form" aria-label={t("New transaction","معاملة جديدة")}
        onSubmit={submit(v=>void run<{id:string}>("/transactions",{title:v.get("title"),kind:v.get("kind"),instructions:v.get("instructions"),sensitive:v.get("sensitive")==="on"},result=>openTx(result.id),false))}>
        <label>{t("Transaction title","عنوان المعاملة")}<Input name="title" required/></label>
        <label>{t("Transaction type","نوع المعاملة")}<select name="kind" required><option value=""/>{catalog?.transactions.map(k=><option key={k} value={k}>{titleCase(k)}</option>)}</select></label>
        <label>{t("Instructions","التعليمات")}<Textarea name="instructions"/></label>
        <label className="wp-check"><input type="checkbox" name="sensitive"/>{t("Restricted corporate facts","وقائع مؤسسية مقيدة")}</label>
        <Button className="wp-button" type="submit">{t("Create transaction","إنشاء معاملة")}</Button>
      </form></details>}
      {selected&&detail&&<section className="wp-panel">
        <header className="wp-header"><h3>{selected.title}</h3><span className="wp-state">{titleCase(selected.state)} · {selected.revision}</span></header>
        <p dir="auto">{selected.instructions}</p>
        <h3>{t("Transaction history","تاريخ المعاملة")}</h3>
        <ol>{detail.history.map(item=><li key={item.revision}><strong>{titleCase(item.state)}</strong> · {item.note}
          {item.document_id&&<Link className="wp-link" href={"/api/enterprise/documents/"+item.document_id+"/versions/"+item.version_id+"/content"}>{t("Evidence","الدليل")}</Link>}</li>)}</ol>
        <Button className="wp-button" variant="outline" onClick={()=>void download("corporate","/transactions/"+selected.id+"/export",{format:"pdf",language},"pdf")
          .catch(reason=>setError(reason.message))}>{t("Download transaction history","تنزيل تاريخ المعاملة")}</Button>
        <h3>{t("Proposed and retained records","السجلات المقترحة والمحفوظة")}</h3>
        {detail.proposals.map(row=>record(row,false))}
        {canMove&&transitions.length>0&&<details><summary>{t("Record transition","تسجيل انتقال")}</summary><form className="wp-form"
          aria-label={t("Transaction transition","انتقال المعاملة")}
          onSubmit={submit(v=>void run("/transactions/"+selected.id+"/transition",{state:v.get("state"),expected:selected.revision,
            reason:v.get("reason"),effective:v.get("effective")||null,source:sourceValue()}))}>
          <label>{t("Next state","الحالة التالية")}<select name="state" required><option value=""/>{transitions.map(state=><option key={state} value={state}>{titleCase(state)}</option>)}</select></label>
          <label>{t("Decision reason","سبب القرار")}<Input name="reason" required/></label>
          <label>{t("Effective date","تاريخ النفاذ")}<Input name="effective" type="date"/></label>
          {evidenceFields()}<Button className="wp-button" type="submit" disabled={busy}>{t("Save transition","حفظ الانتقال")}</Button>
        </form></details>}
        {canMove&&selected.owner===snapshot?.actor&&["requested","document_review","drafting","returned"].includes(selected.state)&&
          <details><summary>{t("Propose corporate record","اقتراح سجل مؤسسي")}</summary>
            <label>{t("Record category","فئة السجل")}<select value={recordKind} onChange={e=>setRecordKind(e.target.value)}>{catalog?.types.map(k=><option key={k} value={k}>{label(k)}</option>)}</select></label>
            <form key={recordKind} aria-label={t("Corporate record proposal","اقتراح سجل مؤسسي")} className="wp-form" onSubmit={submit(propose)}>
              <label>{t("Record title","عنوان السجل")}<Input name="title" required/></label>
              <label>{t("Supersedes record","يحل محل السجل")}<select name="prior"><option value=""/>
                {snapshot?.records.filter(row=>row.kind===recordKind).map(row=><option key={row.id} value={row.id}>{row.title} · {row.version}</option>)}</select></label>
              {["ownership","license","shareholder"].includes(recordKind)&&<label>{t("Related authorized entity","الكيان المرتبط المخول")}<select name="related"><option value=""/>
                 {Object.entries(members).filter(([id])=>id!==snapshot?.entity).map(([id,name])=><option key={id} value={id}>{name}</option>)}</select></label>}
              <label>{t("Expiry or end of term","تاريخ الانتهاء أو نهاية المدة")}<Input name="expiry" type="date"/></label>
              {editFields()}{evidenceFields()}
              <Button className="wp-button" type="submit" disabled={busy}>{t("Save candidate","حفظ المرشح")}</Button>
            </form></details>}
        <h3>{t("Reviewed correspondence","المراسلات المراجعة")}</h3>
        {detail.mail.map(item=><article className="wp-record" key={item.id}><p dir="ltr">{item.message_id} · {titleCase(item.state)}</p>
          {item.state==="confirmed"&&<Link className="wp-link" href={"/mail?mailbox="+item.mailbox_id+"&message="+item.message_id+"&revision="+item.message_revision}>{t("Open authorized mail","فتح البريد المخول")}</Link>}
          {item.state==="candidate"&&snapshot?.review&&item.owner!==snapshot.actor&&<div className="wp-list">{["confirmed","rejected"].map(decision=><Button key={decision}
            className="wp-button" variant="outline" onClick={()=>void run("/transactions/"+selected.id+"/mail/"+item.id+"/review",{decision})}>{titleCase(decision)}</Button>)}</div>}</article>)}
        {snapshot?.write&&<details><summary>{t("Link correspondence for review","ربط مراسلة للمراجعة")}</summary>
          <form className="wp-form" onSubmit={submit(v=>void run("/transactions/"+selected.id+"/mail",{mailbox:v.get("mailbox"),message:v.get("message"),revision:Number(v.get("revision"))}))}>
            <label>{t("Mailbox ID","معرف الصندوق")}<Input name="mailbox" required/></label>
            <label>{t("Message ID","معرف الرسالة")}<Input name="message" required/></label>
            <label>{t("Message revision","نسخة الرسالة")}<Input type="number" name="revision" min={1} required/></label>
            <Button className="wp-button" type="submit">{t("Propose correspondence link","اقتراح رابط المراسلة")}</Button>
          </form></details>}
      </section>}
    </>;
  }
  function findingsPanel(){
    return findings?<section className="wp-panel" aria-label={t("Inspectable findings","النتائج القابلة للفحص")}>
      <p>{t("Visible records inspected","السجلات المتاحة التي جرى فحصها")} {findings.visible_count}</p>
      {!findings.findings.length&&<p>{t("No candidates in the visible records","لا توجد حالات مرشحة في السجلات المتاحة")}</p>}
      {findings.findings.map(item=><article className="wp-record" key={item.record+item.version}><h3>{item.title}</h3>
        <ul>{item.issues.map(issue=><li key={issue}>{titleCase(issue)}</li>)}</ul>
        <Link className="wp-link" href={"/api/enterprise/documents/"+item.document+"/versions/"+item.source_version+"/content"}>{t("Inspect source","فحص المصدر")}</Link>
        <small>{t("Requires human review","يتطلب مراجعة بشرية")}</small></article>)}
    </section>:null;
  }
  const labels=kindNames[tab]??kindNames.overview;
  return <Shell language={language} change={()=>setLanguage(language==="ar"?"en":"ar")} heading={t("Corporate Affairs","شؤون الشركات")}
    subheading={t("Entity records, governance and registered changes","سجلات الكيانات والحوكمة والتغييرات المسجلة")} error={error} status={status}>
    <div className="wp-toolbar">
      <label>{t("Effective on","نافذ في")}<Input type="date" value={asof||snapshot?.as_of||""} onChange={e=>setAsof(e.target.value)}/></label>
      <Button className="wp-button" variant="outline" onClick={()=>void download("corporate","/export",{format:"pdf",language},"pdf").catch(e=>setError(e.message))}>{t("Governance PDF","تقرير الحوكمة PDF")}</Button>
      <Link className="wp-link" href="/workpapers">{t("Legal Workpapers","أوراق العمل القانونية")}</Link>
      <Link className="wp-link" href="/foundation">{t("Change entity scope","تغيير نطاق الكيان")}</Link>
    </div>
    <div className="wp-layout">
      <aside className="wp-side"><h2>{t("Corporate registers","سجلات الشركات")}</h2>
        {panels.filter(item=>item!=="office"&&CORPORATE_PRIMARY.includes(item)).map(item=><button key={item} aria-current={item===tab?"page":undefined} onClick={()=>go(item)}>{label(item)}</button>)}
        <details className="lb-more-tabs"><summary>{t("More sections","المزيد")}</summary><div className="lb-more-tabs__list">
          {panels.filter(item=>item!=="office"&&!CORPORATE_PRIMARY.includes(item)).map(item=><button key={item} aria-current={item===tab?"page":undefined} onClick={()=>go(item)}>{label(item)}</button>)}
        </div></details>
      </aside>
      <div className="wp-main"><section className="wp-surface">
        {tab==="overview"&&<><h2><Landmark size={18}/>{t("Corporate dashboard","لوحة الشركات")}</h2>
          <div className="wp-list"><span>{t("Effective records","السجلات النافذة")} {snapshot?.records.length??0}</span>
            <span>{t("Visible transactions","المعاملات المتاحة")} {snapshot?.transactions.length??0}</span></div>
          {profileRecord?record(profileRecord):<p className="wp-muted">{t("No visible effective registration profile","لا توجد بيانات تسجيل نافذة متاحة")}</p>}
        </>}
        {tab==="structure"&&<><h2><GitBranch size={18}/>{t("Ownership structure","هيكل الملكية")}</h2>
          <div className="wp-graph"><strong>{profileRecord?.payload.name_en?display(profileRecord.payload[language==="ar"?"name_ar":"name_en"]):members[snapshot?.entity??""]}</strong>
            <ul>{snapshot?.records.filter(row=>row.kind==="ownership").map(row=><li key={row.id}><span>{titleCase(display(row.payload.relationship))}</span>
              <strong>{members[row.related_entity??""]??t("Authorized entity","كيان مخول")}</strong> {row.payload.percentage?display(row.payload.percentage)+"%":""}
              <Button className="wp-button" variant="outline" onClick={()=>chronology(row)}>{t("Versions","الإصدارات")}</Button></li>)}</ul></div>
          <p className="wp-muted">{t("Recorded relationships for the selected effective date.","العلاقات المسجلة في تاريخ النفاذ المحدد.")}</p>
        </>}
        {tab==="transactions"&&txPanel()}
        {tab==="authority"&&<><h2>{t("Authority review","مراجعة الصلاحيات")}</h2>
          {(contract||matter)&&<p>{t("Authorized workflow reference","مرجع سير العمل المخول")} <code dir="ltr">{contract||matter}</code></p>}
          <form className="wp-form" aria-label={t("Authority check","فحص الصلاحية")} onSubmit={submit(v=>void run<Authority>("/authority",{person:v.get("person"),
            as_of:asof||snapshot?.as_of,contract:contract||null,matter:matter||null,category:v.get("category"),amount:v.get("amount")||null,currency:v.get("currency")||null},setAuthority,false))}>
            <label>{t("Person","الشخص")}<Input name="person" required/></label>
            <label>{t("Transaction category","فئة المعاملة")}<Input name="category"/></label>
            <label>{t("Requested amount","المبلغ المطلوب")}<Input name="amount"/></label>
            <label>{t("Currency","العملة")}<select name="currency"><option value=""/>{["AED","USD","EUR","GBP","SAR","OMR","KWD","QAR","BHD","JPY"].map(c=><option key={c}>{c}</option>)}</select></label>
            <Button className="wp-button" type="submit">{t("Review documentary authority","مراجعة الصلاحية الموثقة")}</Button>
          </form>
          {authority&&<><p>{t("Requires human review","يتطلب مراجعة بشرية")} · {authority.warning&&titleCase(authority.warning)}</p>
            {authority.results.map(item=><section key={item.record.id}>{record(item.record)}<ul>{item.limitations.map(limit=><li key={limit}>{titleCase(limit)}</li>)}</ul></section>)}</>}
        </>}
        {tab==="drafting"&&<><h2>{t("Corporate resolution drafting","صياغة القرارات المؤسسية")}</h2>
          <form className="wp-form" aria-label={t("Assemble corporate draft","تجميع مسودة مؤسسية")} onSubmit={submit(v=>void run("/assemble",Object.fromEntries(v),setCreated,false))}>
            <label>{t("Draft title","عنوان المسودة")}<Input name="title" required/></label>
            <label>{t("Template","القالب")}<select name="type">{["board","shareholder","memorandum_amendment","authorization","power_of_attorney","corporate_letter","corporate_undertaking"].map(type=><option key={type} value={type}>{titleCase(type)}</option>)}</select></label>
            <label>{t("Document language","لغة المستند")}<select name="language">{["ar","en","bilingual"].map(value=><option key={value}>{value}</option>)}</select></label>
            <label className="wp-full">{t("Objective","الهدف")}<Textarea name="objective"/></label>
            <Button className="wp-button" type="submit" disabled={busy||!snapshot?.write}>{t("Create Studio draft","إنشاء مسودة في الاستوديو")}</Button>
          </form>
          {created&&<Link className="wp-link" href={"/workspace?litigationDraft="+created.document}>{t("Open created Studio document","فتح المستند في الاستوديو")}</Link>}
        </>}
        {tab==="extract"&&<><h2>{t("Document extraction","استخراج بيانات المستند")}</h2>
          <form className="wp-form" onSubmit={submit(()=>void run<Extraction>("/intelligence/extract",sourceValue(),setExtraction,false))}>
            {evidenceFields()}<Button className="wp-button" type="submit">{t("Extract candidates","استخراج القيم المرشحة")}</Button></form>
          {extraction&&<section className="wp-panel"><p>{titleCase(extraction.method)} · {t("Requires review","يتطلب المراجعة")}</p>
            {extraction.findings.map(item=><article className="wp-record" key={item.start}><strong>{item.field}</strong><p dir="auto">{item.value}</p><small>{item.start}–{item.end}</small></article>)}</section>}
        </>}
        {tab==="review"&&<><h2>{t("Corporate discrepancy review","مراجعة التعارضات المؤسسية")}</h2>
          <Button className="wp-button" disabled={busy} onClick={()=>void run<Findings>("/intelligence/review",undefined,setFindings,false)}>{t("Compare visible corporate records","مقارنة السجلات المؤسسية المتاحة")}</Button>{findingsPanel()}</>}
        {tab==="office"&&<><h2>{t("Intelligent Law Office","مكتب المحاماة الذكي")}</h2>
          <div className="wp-team">{Object.values(registry).filter(member=>member.id!=="deadline_controller").map(member=><button key={member.id} aria-pressed={profile===member.id}
            onClick={()=>setProfile(member.id as keyof typeof registry)}>
            <LawyerAvatar id={member.id} size={57} className="wp-portrait"/>
            <strong>{member.name.ar}</strong></button>)}</div>
          <article className="wp-record"><h3>{registry[profile].name.ar}</h3><p>{registry[profile].name.en}</p>
            <p>{t(registry[profile].personality.en,registry[profile].personality.ar)}</p>
            <p>{t(registry[profile].review_responsibilities.en,registry[profile].review_responsibilities.ar)}</p>
            <small>{t(registry[profile].limitations.en,registry[profile].limitations.ar)}</small></article>
          {profile==="corporate_records_officer"&&<><Button className="wp-button" disabled={busy} onClick={()=>void run<Findings>("/intelligence/review",undefined,setFindings,false)}>
            {busy?t("Reviewing authorized records…","يجري فحص السجلات المخولة…"):t("Assign corporate review to ناظر السجلات","تكليف ناظر السجلات بالمراجعة")}</Button>{findingsPanel()}</>}
        </>}
        {["license","shareholder","appointment","signatory","moa","aoa","poa","authentication","obligation"].includes(tab)&&<>
          <h2>{t(...labels)}</h2>
          {tab==="obligation"&&<Button className="wp-button" onClick={()=>void run<Findings>("/intelligence/review",undefined,setFindings,false)}>{t("Check recorded renewals","فحص التجديدات المسجلة")}</Button>}
          {snapshot?.records.filter(row=>row.kind===tab).map(row=>record(row))}
          {!snapshot?.records.some(row=>row.kind===tab)&&<p className="wp-muted">{t("No visible effective records","لا توجد سجلات نافذة متاحة")}</p>}
          {tab==="obligation"&&<>
            {findingsPanel()}
            {!!snapshot?.reminders.length&&<section className="wp-panel"><h3>{t("Internal reminders","التذكيرات الداخلية")}</h3>
              {snapshot.reminders.map(item=><p key={item.record_id+item.version}>{item.run_at.slice(0,10)} · {titleCase(item.state)}</p>)}</section>}</>}
        </>}
        {!!history.length&&<section className="wp-panel"><h2>{t("Historical versions","الإصدارات التاريخية")}</h2>
          {history.map(row=>record(row,false))}</section>}
      </section></div>
    </div>
  </Shell>;
}
