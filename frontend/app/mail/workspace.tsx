"use client";

import { useWorkspaceLocale } from "@/components/workspace-locale";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Inbox, MailCheck, Paperclip, UsersRound } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import members from "@/lib/intelligent-office.json";

type Words=(en:string,ar:string)=>string;
type Values=Record<string,string>;
type Field={name:string;label:string;type?:string;choices?:string[];required?:boolean;initial?:string};
type Mailbox={id:string;label:string;address:string;provider:string;owner:boolean;can_operate:boolean;can_review:boolean};
type Message={mailbox_id:string;message_id:string;revision:number;thread:string;sender:string;subject:string;received_at:string};
type Finding={id:string;kind:string;state:string;actor:string;reviewer?:string;review_reason?:string;
  target_kind?:string;target_matter?:string;target_contract?:string;target_proceeding?:string;
  payload:{title?:string;due?:string;reason?:string;notes?:string;date_basis?:string;source_digest?:string;
    categories?:string[];actions?:{excerpt:string;start:number}[];date_candidates?:{date:string;start:number;quote:string}[]}};
type FileRow={id:string;filename:string;state:string;digest:string};
type Draft={id:string;author:string;digest:string;state:string;simulated_at?:string;envelope:{subject:string;body:string;
  sender:string;recipients:string[];language:string;attachments:{id:string;digest:string}[]}};
type Detail={message:Message&{body:string;digest:string;recipients:string[]};attachments:FileRow[];records:Finding[];
  drafts:Draft[];actor:string;permissions:{operate:boolean;review:boolean}};
type Register={items:Message[];next_offset:number|null};
type Briefing={date:string;received:Message[];followups:(Message & {id:string;payload:Finding["payload"]})[];complete:boolean};
type Grant={member_id:string;role:string};

const base="/api/enterprise/mail";
const sampleDomain="example.invalid";
const pretty:Record<string,string>={
  gmail:"Gmail",graph:"Microsoft Graph",reader:"قارئ",operator:"مشغّل",reviewer:"مراجع",revoke:"إلغاء المنح",
  candidate:"مرشّح",confirmed:"مؤكد",rejected:"مرفوض",completed:"مكتمل",quarantined:"محجوز",released:"مُفرج عنه",
  blocked:"محظور",draft:"مسودة",pending:"بانتظار المراجعة",approved:"معتمد",queued:"في طابور المحاكاة",
  simulated:"تمت المحاكاة",cancelled:"ملغى",superseded:"مستبدل",analysis:"تحليل",followup:"متابعة",link:"ربط",
  litigation:"تقاضٍ",contract:"عقد",settlement:"تسوية",payment:"دفعة",general:"عام",matter:"مسألة",proceeding:"إجراء",
  acknowledge:"تأكيد الاستلام",request_documents:"طلب مستندات",follow_up:"متابعة",en:"الإنجليزية",ar:"العربية",bilingual:"ثنائي اللغة"
};
const messagePath=(row:Message)=>"/mailboxes/"+row.mailbox_id+"/messages/"+row.message_id+"/"+row.revision;
const api=async<T,>(path:string,value?:unknown,signal?:AbortSignal)=>{
  const response=await fetch(base+path,{cache:"no-store",signal,...(value===undefined?{}:{
    method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(value)})});
  const data=await response.json().catch(()=>null);
  if(!response.ok||data===null)throw new Error(data?.detail??"record_unavailable");
  return data as T;
};

function Form({title,fields,action,t,label,children,submit}:{title:string;fields:Field[];action:(values:Values)=>Promise<void>;
  t:Words;label:(value:string)=>string;children?:ReactNode;submit?:string}){
  const [busy,setBusy]=useState(false);
  async function send(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    const values=Object.fromEntries(new FormData(event.currentTarget)) as Values;
    setBusy(true);
    try{await action(values);}finally{setBusy(false);}
  }
  return <form className="mail-form" aria-label={title} onSubmit={send}>
    {fields.map(field=><label key={field.name} className={field.type==="textarea"?"mail-wide":undefined}>
      <span>{field.label}</span>
      {field.choices?<select name={field.name} defaultValue={field.initial??""} required={field.required}>
        <option value="">{t("Select","اختر")}</option>
        {field.choices.map(choice=><option key={choice} value={choice}>{label(choice)}</option>)}
      </select>:field.type==="textarea"?<Textarea name={field.name} defaultValue={field.initial} required={field.required}/>:(
        <Input type={field.type??"text"} name={field.name} defaultValue={field.initial} required={field.required}/>)}
    </label>)}
    {children}
    <div className="mail-wide"><Button type="submit" disabled={busy} className="mail-button">{busy?t("Working…","جارٍ التنفيذ…"):submit??t("Save","حفظ")}</Button></div>
  </form>;
}

function useGeneration(){
  const tracker=useRef(0);
  return {advance:useCallback(()=>++tracker.current,[]),generation:useCallback(()=>tracker.current,[])};
}

export function MailWorkspace({initialTarget,initialMessage,initialMailbox,initialOffice=false}:{initialTarget:string;initialMessage?:Message;initialMailbox?:string;initialOffice?:boolean}){
  const [language,setLanguage]=useState<"ar"|"en">(useWorkspaceLocale());
  const [view,setView]=useState(initialMessage?"detail":initialOffice?"office":"register");
  const [boxes,setBoxes]=useState<Mailbox[]>([]);
  const [selectedBox,setSelectedBox]=useState(initialMailbox??"");
  const [list,setList]=useState<Register>();
  const [detail,setDetail]=useState<Detail>();
  const [selected,setSelected]=useState<Message|undefined>(initialMessage);
  const [filter,setFilter]=useState("");
  const [offset,setOffset]=useState(0);
  const [thread,setThread]=useState("");
  const [target,setTarget]=useState(initialTarget);
  const [brief,setBrief]=useState<Briefing>();
  const [day,setDay]=useState("");
  const [grants,setGrants]=useState<Grant[]>([]);
  const [file,setFile]=useState<{id:string;name:string;text:string}>();
  const [replyText,setTemplate]=useState("");
  const [draftBase,setDraftBase]=useState<Draft>();
  const [profile,setProfile]=useState<keyof typeof members>("mail_courier");
  const [delegating,setDelegating]=useState(false);
  const [notice,setNotice]=useState("");
  const [error,setError]=useState("");
  const {advance,generation}=useGeneration();
  const t:Words=(en,ar)=>language==="en"?en:ar;
  const label=(v:string)=>v==="gmail"||v==="graph"?pretty[v]:language==="ar"?pretty[v]??v:v.replaceAll("_"," ").replace(/^./,s=>s.toUpperCase());
  const box=boxes.find(row=>row.id===selectedBox);
  const activeMailbox=boxes.find(row=>row.id===detail?.message.mailbox_id);
  const path=selected?messagePath(selected):"";
  const writePending=t("Saved","تم الحفظ");

  const load=useCallback(async(signal?:AbortSignal)=>{
    const mine=generation();
    const mailboxRows=await api<Mailbox[]>("/mailboxes",undefined,signal);
    if(signal?.aborted||mine!==generation())return;
    setBoxes(mailboxRows);
    if(view==="register"){
      const query=new URLSearchParams(target);
      query.set("q",filter);
      query.set("thread",thread);
      query.set("offset",String(offset));
      if(selectedBox)query.set("mailbox",selectedBox);
      const data=await api<Register>("/register?"+query,undefined,signal);
      if(!signal?.aborted&&mine===generation())setList(data);
    }else if(view==="briefing"){
      const data=await api<Briefing>("/briefing"+(day?"?day="+encodeURIComponent(day):""),undefined,signal);
      if(!signal?.aborted&&mine===generation())setBrief(data);
    }else if(view==="mailboxes"){
      const owner=mailboxRows.some(item=>item.id===selectedBox&&item.owner);
      const data=owner?await api<Grant[]>("/mailboxes/"+selectedBox+"/grants",undefined,signal):[];
      if(!signal?.aborted&&mine===generation())setGrants(data);
    }else if(selected&&(view==="detail"||view==="office")){
      if(!mailboxRows.some(row=>row.id===selected.mailbox_id))throw new Error("record_unavailable");
      const next=await api<Detail>(messagePath(selected),undefined,signal);
      if(!signal?.aborted&&mine===generation()){
        setDetail(next);
        setFile(current=>current&&next.attachments.some(item=>item.id===current.id&&item.state==="released")?current:undefined);
      }
    }
  },[day,filter,generation,offset,selected,selectedBox,target,thread,view]);

  useEffect(()=>{
    const abort=new AbortController();
    const refresh=()=>{
      const mine=generation();
      void load(abort.signal).catch((reason:Error)=>{
        if(!abort.signal.aborted&&mine===generation()){
          setDetail(undefined);setList(undefined);setBrief(undefined);setGrants([]);setFile(undefined);
          setError(reason.message);
        }
      });
    };
    const hidden=()=>{
      advance();setDetail(undefined);setList(undefined);setBrief(undefined);setGrants([]);setFile(undefined);
      setDraftBase(undefined);setTemplate("");
      if(document.visibilityState==="visible")refresh();
    };
    refresh();
    const interval=window.setInterval(refresh,15000);
    document.addEventListener("visibilitychange",hidden);
    return ()=>{abort.abort();window.clearInterval(interval);document.removeEventListener("visibilitychange",hidden);};
  },[advance,generation,load]);

  function navigate(next:string){
    advance();setView(next);setNotice("");setError("");setFile(undefined);
    if(next!=="office"&&next!=="detail"){setSelected(undefined);setDetail(undefined);setDraftBase(undefined);setTemplate("");}
  }

  function open(row:Message){
    advance();setSelected(row);setDetail(undefined);setView("detail");setError("");setNotice("");
    setFile(undefined);setDraftBase(undefined);setTemplate("");
  }

  async function change<T>(url:string,value:unknown={},done?:(data:T)=>void,confirmation=writePending){
    const mine=generation();
    setError("");setNotice("");
    try{
      const data=await api<T>(url,value);
      if(mine!==generation())return;
      done?.(data);
      await load();
      if(mine===generation()&&confirmation)setNotice(confirmation);
    }catch(e){if(mine===generation())setError((e as Error).message);}
  }

  function fields(name:string,en:string,ar:string,extra:Partial<Field>={}):Field{
    return {name,label:t(en,ar),...extra};
  }

  const reasonField=fields("reason","Review reason","سبب المراجعة",{required:true});
  const decisionField=fields("decision","Decision","القرار",{choices:["confirmed","rejected"],required:true});
  const review=(url:string,title:string,digest?:string)=><Form title={title} fields={[decisionField,reasonField]} t={t} label={label}
    action={v=>change(url,{...v,...(digest?{digest}:{})})} submit={t("Record decision","تسجيل القرار")}/>;

  function listItems(rows:Message[]){
    return rows.length?<div className="mail-table"><table>
      <thead><tr><th>{t("Subject","الموضوع")}</th><th>{t("Sender","المرسل")}</th><th>{t("Received","الاستلام")}</th></tr></thead>
      <tbody>{rows.map(row=><tr key={row.message_id}>
        <td><button className="mail-link" dir="auto" onClick={()=>open(row)}>{row.subject}</button></td>
        <td dir="ltr">{row.sender??"—"}</td><td dir="ltr">{row.received_at.slice(0,10)}</td>
      </tr>)}</tbody></table></div>:<p className="mail-muted">{t("No visible messages","لا توجد رسائل متاحة")}</p>;
  }

  function showFile(item:FileRow){
    const mine=generation();
    void api<{text:string}>(path+"/attachments/"+item.id).then(value=>{
      if(mine===generation())setFile({id:item.id,name:item.filename,text:value.text});
    }).catch((e:Error)=>{if(mine===generation()){setFile(undefined);setError(e.message);}});
  }

  function recordCard(item:Finding){
    const targetId=item.target_contract??item.target_proceeding??item.target_matter;
    const payload=item.payload;
    return <article className="mail-record" key={item.id}>
      <header><h3 dir="auto">{payload.title??(item.target_kind?label(item.target_kind):label(item.kind))}</h3><span>{label(item.state)}</span></header>
      {targetId&&<p dir="ltr"><code>{targetId}</code></p>}
      {item.state==="confirmed"&&targetId&&<Link className="mail-link" href={item.target_kind==="contract"?"/contracts?contract="+targetId:
       item.target_kind==="proceeding"?"/litigation?section=proceedings&matter="+item.target_matter:"/foundation"}>{t("Open related workspace","فتح مساحة العمل المرتبطة")}</Link>}
      {payload.due&&<p>{t("Due","الاستحقاق")} <time dir="ltr">{payload.due}</time> · {payload.date_basis==="internal"?t("Internal date","موعد داخلي"):t("Mentioned in correspondence","ورد في المراسلة")}</p>}
      {payload.reason&&<p dir="auto">{payload.reason}</p>}
      {payload.notes&&<p dir="auto">{payload.notes}</p>}
      {payload.categories&&<p>{payload.categories.map(label).join(" · ")}</p>}
      {payload.actions&&<ul className="mail-findings">{payload.actions.map(action=><li dir="auto" key={action.start}>{action.excerpt}</li>)}</ul>}
      {payload.date_candidates&&<ul className="mail-findings">{payload.date_candidates.map(hit=><li key={hit.start}>
        <strong dir="ltr">{hit.date}</strong> · {t("Source offset","موضع المصدر")} {hit.start}</li>)}</ul>}
      {item.review_reason&&<p dir="auto">{item.review_reason}</p>}
      {payload.source_digest&&<details><summary>{t("Source version details","تفاصيل نسخة المصدر")}</summary><code dir="ltr">{payload.source_digest}</code></details>}
      {detail?.permissions.review&&item.actor!==detail.actor&&item.state==="candidate"&&<details>
        <summary>{t("Review record","مراجعة السجل")}</summary>{review(path+"/records/"+item.id+"/review",t("Review record","مراجعة السجل"))}</details>}
      {detail?.permissions.operate&&item.kind==="followup"&&item.state==="confirmed"&&<Button className="mail-button" variant="outline"
        onClick={()=>void change(path+"/records/"+item.id+"/complete")}>{t("Complete follow-up","إتمام المتابعة")}</Button>}
    </article>;
  }

  async function delegate(){
    setDelegating(true);
    try{await change(path+"/analyze",{},undefined,t("Findings available for review","النتائج متاحة للمراجعة"));}
    finally{setDelegating(false);}
  }

  function office(){
    const person=members[profile];
    return <div className="mail-office">
      <div className="mail-team">{Object.values(members).filter(member=>!["corporate_records_officer","deadline_controller"].includes(member.id)).map(member=><button key={member.id} type="button" aria-pressed={member.id===profile}
        onClick={()=>setProfile(member.id as keyof typeof members)}>
        {member.portrait?<span className="mail-portrait" style={{backgroundImage:"url("+member.portrait+")"}} aria-hidden="true"/>:
          <span className="mail-portrait placeholder"><MailCheck size={22}/><small>{t("Temporary portrait","صورة مؤقتة")}</small></span>}
        <strong>{member.name.ar}</strong></button>)}</div>
      <article className="mail-record"><h3>{person.name.ar}</h3><p>{t(person.name.en,person.role.ar)}</p>
        <p>{t(person.personality.en,person.personality.ar)}</p><p>{t(person.review_responsibilities.en,person.review_responsibilities.ar)}</p>
        <small>{t(person.limitations.en,person.limitations.ar)}</small></article>
      {profile==="mail_courier"&&detail&&<>
        {detail.permissions.operate&&<Button className="mail-button" disabled={delegating} onClick={()=>void delegate()}>
          {delegating?t("Analyzing selected correspondence…","جارٍ تحليل المراسلة…"):t("Assign analysis to ساعي البريد","تكليف ساعي البريد بالتحليل")}</Button>}
        <div className="mail-records">{detail.records.filter(item=>item.kind==="analysis").map(recordCard)}</div>
      </>}
    </div>;
  }

  function draftCard(draft:Draft){
    const action=(next:string)=>change(path+"/drafts/"+draft.id+"/"+next,{digest:draft.digest,decision:"confirmed",reason:"Synthetic mailbox workflow"});
    return <article className="mail-record" key={draft.id}>
      <header><h3 dir="auto">{draft.envelope.subject}</h3><span>{label(draft.state)}</span></header>
      <p dir="ltr">{draft.envelope.sender} → {draft.envelope.recipients.join(", ")}</p>
      <p dir="auto" className="mail-body">{draft.envelope.body}</p>
      {draft.envelope.attachments.length>0&&<ul className="mail-findings">{draft.envelope.attachments.map(item=><li key={item.id} dir="ltr">{item.digest}</li>)}</ul>}
      <details><summary>{t("Approval digest","بصمة الاعتماد")}</summary><code dir="ltr">{draft.digest}</code></details>
      {draft.simulated_at&&<p>{t("Local simulation receipt","إيصال محاكاة محلي")} · <time dir="ltr">{new Date(draft.simulated_at).toLocaleString(language==="en"?"en-GB":"ar-AE",{timeZone:"Asia/Dubai"})}</time></p>}
      {detail?.permissions.review&&detail.actor!==draft.author&&draft.state==="pending"&&
       review(path+"/drafts/"+draft.id+"/decide",t("Review outbound draft","مراجعة المسودة"),draft.digest)}
      {detail?.permissions.operate&&detail.actor===draft.author&&<div className="mail-actions">
        {draft.state==="draft"&&<Button className="mail-button" onClick={()=>void action("request")}>{t("Request approval","طلب الاعتماد")}</Button>}
        {draft.state==="approved"&&<Button className="mail-button" onClick={()=>void action("queue")}>{t("Queue simulation","إدراج للمحاكاة")}</Button>}
        {["draft","pending","approved","queued"].includes(draft.state)&&<Button variant="outline" className="mail-button" onClick={()=>void action("cancel")}>{t("Cancel","إلغاء")}</Button>}
        {["draft","pending","approved","queued","rejected","cancelled"].includes(draft.state)&&<Button variant="outline" className="mail-button"
          onClick={()=>{setDraftBase(draft);setTemplate(draft.envelope.body);}}>{t("Create revised version","إنشاء نسخة منقحة")}</Button>}
      </div>}
    </article>;
  }

  function detailPane(){
    if(!detail)return null;
    const msg=detail.message;
    return <>
      <section className="mail-surface">
        <header className="mail-heading"><div><h2 dir="auto">{msg.subject}</h2><p dir="ltr">{msg.sender} → {msg.recipients.join(", ")}</p></div>
        <span>{t("Version","النسخة")} {msg.revision}</span></header>
        <p dir="auto" className="mail-body">{msg.body}</p>
        <div className="mail-actions">
          <Button className="mail-button" variant="outline" onClick={()=>{setThread(msg.thread);setSelectedBox(msg.mailbox_id);setTarget("");setOffset(0);navigate("register");}}>
            {t("View thread","عرض المحادثة")}</Button>
          <Button className="mail-button" variant="outline" onClick={()=>navigate("office")}><UsersRound size={16}/>{t("Intelligent Law Office","مكتب المحاماة الذكي")}</Button>
        </div>
      </section>
      <section className="mail-surface">
        <h2><Paperclip size={16}/>{t("Attachments","المرفقات")}</h2>
        {detail.attachments.map(item=><div className="mail-record" key={item.id}>
          <header><strong dir="auto">{item.filename}</strong><span>{label(item.state)}</span></header>
          {item.state==="released"&&<Button className="mail-button" variant="outline" onClick={()=>showFile(item)}>{t("Preview text","معاينة النص")}</Button>}
          {item.state==="released"&&detail.permissions.review&&<Button className="mail-button" variant="outline"
            onClick={()=>void change(path+"/attachments/"+item.id+"/review",{decision:"rejected",reason:"Release withdrawn by reviewer"})}>
            {t("Withdraw preview access","سحب حق المعاينة")}</Button>}
          {item.state==="quarantined"&&detail.permissions.review&&<details><summary>{t("Review attachment","مراجعة المرفق")}</summary>
            {review(path+"/attachments/"+item.id+"/review",t("Release review","مراجعة الإفراج"))}</details>}
        </div>)}
        {!detail.attachments.length&&<p className="mail-muted">{t("No attachments","لا توجد مرفقات")}</p>}
        {file&&<div className="mail-record"><header><h3>{file.name}</h3><Button className="mail-button" variant="outline" onClick={()=>setFile(undefined)}>{t("Close preview","إغلاق المعاينة")}</Button></header><p dir="auto" className="mail-body">{file.text}</p></div>}
      </section>
      <section className="mail-surface"><h2>{t("Follow-ups and links","المتابعات والروابط")}</h2>
        <div className="mail-records">{detail.records.map(recordCard)}</div>
        {detail.permissions.operate&&<>
          <details><summary>{t("Add follow-up","إضافة متابعة")}</summary>
            <Form title={t("Follow-up","متابعة")} fields={[fields("title","Action","الإجراء",{required:true}),
              fields("due","Due date","تاريخ الاستحقاق",{type:"date"}),fields("notes","Notes","ملاحظات",{type:"textarea"})]}
              t={t} label={label} action={v=>change(path+"/followup",{...v,due:v.due||null})}/></details>
          <details><summary>{t("Propose case or contract link","اقتراح ربط بقضية أو عقد")}</summary>
            <Form title={t("Propose link","اقتراح ربط")} fields={[fields("kind","Target type","نوع الهدف",{choices:["matter","proceeding","contract"],required:true}),
              fields("target","Target ID","معرّف الهدف",{required:true}),fields("matter","Matter ID for a proceeding","معرّف المسألة للإجراء"),reasonField]}
              t={t} label={label} action={v=>change(path+"/link",{...v,matter:v.matter||null})}/></details>
        </>}
      </section>
      <section className="mail-surface"><h2>{t("Reply drafts and approval","مسودات الرد والاعتماد")}</h2>
        <p className="mail-muted">{t("Approved drafts can be simulated locally. Recipients use "+sampleDomain+".",
          "المسودات المعتمدة تُحاكى محلياً. المستلمون ضمن النطاق "+sampleDomain+".")}</p>
        {detail.permissions.operate&&<details open={draftBase?true:undefined}><summary>{t("Prepare reply","إعداد رد")}</summary>
          <Form title={t("Reply template","قالب الرد")} fields={[fields("language","Template language","لغة القالب",{choices:["ar","en","bilingual"],required:true}),
            fields("purpose","Purpose","الغرض",{choices:["acknowledge","request_documents","follow_up"],required:true})]} t={t} label={label}
            action={v=>change<{body:string}>("/template",v,result=>setTemplate(result.body),"")} submit={t("Load template","تحميل القالب")}/>
          <Form key={(draftBase?.id??"new")+replyText} title={t("Reply editor","محرر الرد")} t={t} label={label}
            fields={[fields("recipients","Recipients (comma-separated)","المستلمون (بفواصل)",{required:true,initial:draftBase?.envelope.recipients.join(", ")??msg.sender}),
              fields("subject","Reply subject","موضوع الرد",{required:true,initial:draftBase?.envelope.subject??"Re: "+msg.subject}),
              fields("language","Reply language","لغة الرد",{choices:["ar","en","bilingual"],initial:draftBase?.envelope.language??language,required:true}),
              fields("body","Reply body","نص الرد",{type:"textarea",initial:replyText,required:true})]}
            action={v=>change(path+"/drafts",{recipients:v.recipients.split(",").map(x=>x.trim()).filter(Boolean),subject:v.subject,
              body:v.body,language:v.language,attachments:detail.attachments.filter(a=>v["attachment-"+a.id]).map(a=>a.id),
              supersedes:draftBase?.id??null},()=>{setDraftBase(undefined);setTemplate("");})}
            submit={t("Save immutable draft","حفظ نسخة المسودة")}>
            {detail.attachments.filter(a=>a.state==="released").map(item=><label key={item.id} className="mail-check">
              <input type="checkbox" name={"attachment-"+item.id} defaultChecked={draftBase?.envelope.attachments.some(a=>a.id===item.id)}/>{item.filename}</label>)}
          </Form>
        </details>}
        <div className="mail-records">{detail.drafts.map(draftCard)}</div>
      </section>
    </>;
  }

  async function sync(){
    if(!box)return;
    await change<{changed:number;more:boolean}>("/mailboxes/"+box.id+"/sync",{},result=>{
      setNotice(t("Versions applied","النسخ المطبقة")+" "+result.changed+(result.more?t(" · More available"," · توجد دفعات أخرى"):""));
    },"");
  }

  return <section className="mail-center" lang={language} dir={language==="ar"?"rtl":"ltr"}>
    <header className="mail-heading"><div><h1><Inbox size={22}/>{t("Legal Mail Center","مركز البريد القانوني")}</h1>
      <p>{t("Synthetic correspondence workspace","مساحة عمل للمراسلات الاصطناعية")}</p></div>
      <div className="mail-actions"><Link href="/" className="mail-home">{t("Home","الرئيسية")}</Link>
        <Button className="mail-button" variant="outline" onClick={()=>setLanguage(language==="en"?"ar":"en")}>{t("العربية","English")}</Button></div></header>
    <nav className="mail-nav" aria-label={t("Mail navigation","التنقل في البريد")}>
      {[["register","Correspondence register","سجل المراسلات"],["briefing","Daily briefing","الإحاطة اليومية"]].map(([key,en,ar])=>
        <Button className="mail-button" key={key} variant="outline" aria-current={view===key?"page":undefined} onClick={()=>navigate(key)}>{t(en,ar)}</Button>)}
      <details className="lb-more-tabs"><summary>{t("More sections","المزيد")}</summary><div className="lb-more-tabs__list">
        {[["mailboxes","Mailboxes","صناديق البريد"]].map(([key,en,ar])=>
          <Button className="mail-button" key={key} variant="outline" aria-current={view===key?"page":undefined} onClick={()=>navigate(key)}>{t(en,ar)}</Button>)}
      </div></details>
    </nav>
    {error&&<p className="mail-alert" role="alert">{t("Request unavailable.","تعذر إتمام الطلب.")} <span dir="ltr">{error.replaceAll("_"," ")}</span>
      {error==="select_entity_scope_for_mail"&&<Link className="mail-link" href="/foundation">{t("Select an entity scope","اختيار نطاق الكيان")}</Link>}</p>}
    {notice&&<p className="mail-status" role="status">{notice}</p>}
    <div className="mail-main">
     {view==="register"&&<section className="mail-surface"><h2>{t("Correspondence register","سجل المراسلات")}</h2>
       <form className="mail-filters" onSubmit={e=>{e.preventDefault();setFilter(String(new FormData(e.currentTarget).get("q")??""));setOffset(0);}}>
         <label>{t("Search correspondence","بحث المراسلات")}<Input name="q" defaultValue={filter}/></label>
         <label>{t("Mailbox","صندوق البريد")}<select value={selectedBox} onChange={e=>{setSelectedBox(e.target.value);setOffset(0);}}>
           <option value="">{t("All visible mailboxes","كل الصناديق المتاحة")}</option>{boxes.map(row=><option key={row.id} value={row.id}>{row.label}</option>)}</select></label>
         <Button variant="outline" className="mail-button" type="submit">{t("Search","بحث")}</Button>
       </form>
       {(thread||target)&&<Button className="mail-button" variant="outline" onClick={()=>{setThread("");setTarget("");setOffset(0);}}>
         {target?t("Clear confirmed target filter","إلغاء تصفية الرابط المؤكد"):t("Clear thread filter","إلغاء تصفية المحادثة")}</Button>}
       {list&&listItems(list.items)}
       <div className="mail-actions">
         {offset>0&&<Button className="mail-button" variant="outline" onClick={()=>setOffset(Math.max(0,offset-30))}>{t("Previous","السابق")}</Button>}
         {list?.next_offset!=null&&<Button className="mail-button" variant="outline" onClick={()=>setOffset(list.next_offset!)}>{t("Next","التالي")}</Button>}
       </div>
     </section>}
     {view==="briefing"&&<section className="mail-surface"><h2>{t("Daily legal briefing","الإحاطة القانونية اليومية")}</h2>
       <label>{t("Briefing date","تاريخ الإحاطة")}<Input type="date" value={day||brief?.date||""} onChange={e=>setDay(e.target.value)}/></label>
       {brief&&<><h3>{t("Received on this date","المستلم في هذا اليوم")}</h3>{listItems(brief.received)}
         <h3>{t("Confirmed follow-ups due","المتابعات المؤكدة المستحقة")}</h3>
         {!brief.followups.length&&<p className="mail-muted">{t("No confirmed follow-ups due","لا توجد متابعات مؤكدة مستحقة")}</p>}
         {brief.followups.map(row=><article className="mail-record" key={row.id}><button className="mail-link" onClick={()=>open(row)}>{row.payload.title}</button><p dir="ltr">{row.payload.due}</p></article>)}
         {!brief.complete&&<p className="mail-muted">{t("Briefing reached its result limit.","بلغت الإحاطة الحد الأقصى للنتائج.")}</p>}</>}
     </section>}
     {view==="mailboxes"&&<section className="mail-surface"><h2>{t("Mailbox consent and access","الموافقة على صندوق البريد والوصول")}</h2>
       <label>{t("Mailbox","صندوق البريد")}<select value={selectedBox} onChange={e=>{setSelectedBox(e.target.value);setGrants([]);}}>
         <option value="">{t("Select","اختر")}</option>{boxes.map(row=><option key={row.id} value={row.id}>{row.label}</option>)}</select></label>
       {box&&<article className="mail-record"><header><h3>{box.label}</h3><span>{label(box.provider)}</span></header><p dir="ltr">{box.address}</p>
         {box.owner&&<><div className="mail-actions"><Button className="mail-button" onClick={()=>void sync()}>{t("Sync next batch","مزامنة الدفعة التالية")}</Button></div>
         <h3>{t("Mailbox grants","صلاحيات الصندوق")}</h3>
         <ul className="mail-findings">{grants.map(row=><li key={row.member_id}><code dir="ltr">{row.member_id}</code> · {label(row.role)}</li>)}</ul>
         <Form title={t("Manage access","إدارة الوصول")} fields={[fields("member","Member ID","معرف العضو",{required:true}),
           fields("role","Mailbox role","دور الصندوق",{choices:["reader","operator","reviewer","revoke"],required:true})]}
           t={t} label={label} action={v=>change("/mailboxes/"+box.id+"/grants",v)}/>
         <details><summary>{t("Revoke mailbox consent","إلغاء الموافقة على الصندوق")}</summary>
           <Button className="mail-button" variant="outline" onClick={()=>void change("/mailboxes/"+box.id+"/revoke",{},()=>setSelectedBox(""))}>{t("Confirm revocation","تأكيد الإلغاء")}</Button></details></>}
       </article>}
       <details><summary>{t("Create synthetic mailbox","إنشاء صندوق اصطناعي")}</summary>
         <Form title={t("Create synthetic mailbox","إنشاء صندوق اصطناعي")} fields={[fields("provider","Provider","الموفر",{choices:["gmail","graph"],required:true}),
           fields("label","Mailbox name","اسم الصندوق",{required:true}),fields("address","Synthetic email address","عنوان اصطناعي",{type:"email",required:true}),
           fields("consent","Consent reference","مرجع الموافقة",{required:true})]} t={t} label={label}
           action={v=>change<{id:string}>("/mailboxes",v,outcome=>setSelectedBox(outcome.id))}/></details>
     </section>}
     {view==="detail"&&detailPane()}
     {view==="office"&&<section className="mail-surface"><header className="mail-heading"><h2>{t("Intelligent Law Office","مكتب المحاماة الذكي")}</h2>
       {detail&&<Button variant="outline" className="mail-button" onClick={()=>navigate("detail")}>{t("Back to correspondence","العودة إلى المراسلة")}</Button>}</header>
       {activeMailbox&&<p dir="auto">{detail?.message.subject} · {activeMailbox.label}</p>}{office()}</section>}
    </div>
  </section>;
}
