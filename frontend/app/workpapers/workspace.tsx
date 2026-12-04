"use client";

import { useWorkspaceLocale } from "@/components/workspace-locale";

import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { call, display, download, Shell, titleCase, type Values } from "./shared";

type Field={key:string;label:string;kind:string;required:boolean;options:string[];description?:string;default?:unknown;formula?:Values;restricted:boolean};
type Rule={field:string;operator:string;value:string};
type Query={search:string;sort:{field:string;descending:boolean}[];filters:Rule[];group:string;measure:string;offset:number};
type Saved={title:string;query:Query;order:string[];hidden:string[];widths:Record<string,number>;highlight:string};
type Sheet={id:string;title:string;visibility:string;archived:boolean;columns:Field[];can_write:boolean;is_owner:boolean;
  collaborators:{member_id:string;role:string}[];views:{id:string;payload:Saved}[]};
type Catalog={registers:{id:string;en:string;ar:string;partial:boolean}[];templates:Record<string,Field[]>};
type GridRow={id:string;version?:number;href?:string;data:Values;errors?:Record<string,string>;origin?:Values};
type Snapshot={title:string;fields:[string,string,string][];items:GridRow[];next_offset:number|null;
  summary:{row_count:number;groups:Record<string,number>;amounts:Record<string,{observed_sum:string;observed_average:string;count:number}>;missing_measure:number;definitive_total:boolean}};
type Preview={filename:string;worksheet:string;worksheets:string[];header:Record<string,string>;preview:{row:number;values:Values;formulas:number[]}[]};
type Batch={id:string;payload:{rows:{row:number;cells:Values;errors:Record<string,string>;duplicate:boolean}[]};report?:{results:{row:number;action:string}[]}};
type Decision={row:number;action:string;target?:string;expected?:number;corrections?:Values};
const blankQuery=():Query=>({search:"",sort:[],filters:[],group:"",measure:"",offset:0});
const allKinds=["text","long_text","integer","decimal","currency","percentage","date","datetime","boolean","status","dropdown","multiple",
  "user","entity","contract","matter","proceeding","document","formula"];
const starter=():Field=>({key:"",label:"",kind:"text",required:false,options:[],restricted:false});
function useGate(){
  const sequence=useRef(0);
  return {read:useCallback(()=>sequence.current,[]),advance:useCallback(()=>++sequence.current,[])};
}

export function Workpapers(){
  const [language,setLanguage]=useState(useWorkspaceLocale());
  const [catalog,setCatalog]=useState<Catalog>();
  const [sheets,setSheets]=useState<Sheet[]>([]);
  const [selection,setSelection]=useState<{kind:"sheets"|"registers";id:string}>();
  const [sheet,setSheet]=useState<Sheet>();
  const [grid,setGrid]=useState<Snapshot>();
  const [query,setQuery]=useState<Query>(blankQuery);
  const [view,setView]=useState("overview");
  const [columns,setColumns]=useState<Field[]>([starter()]);
  const [schema,setSchema]=useState<Record<number,string>>({});
  const [order,setOrder]=useState<string[]>([]);
  const [hidden,setHidden]=useState<string[]>([]);
  const [widths,setWidths]=useState<Record<string,number>>({});
  const [highlight,setHighlight]=useState("");
  const [checked,setChecked]=useState<string[]>([]);
  const [editor,setEditor]=useState<{id?:string;version:number;data:Values}>();
  const [cell,setCell]=useState<{id:string;version:number;field:string;value:string}>();
  const [history,setHistory]=useState<GridRow[]>([]);
  const [file,setFile]=useState<{filename:string;base64:string}>();
  const [importPreview,setPreview]=useState<Preview>();
  const [batch,setBatch]=useState<Batch>();
  const [decisions,setDecisions]=useState<Record<number,Decision>>({});
  const [intelligence,setIntelligence]=useState<{dataset:string;result:Snapshot;plan:Query}>();
  const [error,setError]=useState("");
  const [status,setStatus]=useState("");
  const [saving,setSaving]=useState(false);
  const {read,advance}=useGate();
  const t=(en:string,ar:string)=>language==="ar"?ar:en;
  const path=selection?"/"+selection.kind+"/"+selection.id:"";
  const canEdit=selection?.kind==="sheets"&&sheet?.can_write;
  const dataset=selection?.kind==="registers"?catalog?.registers.find(value=>value.id===selection.id):undefined;

  useEffect(()=>{
    const controller=new AbortController();
    Promise.all([call<Catalog>("workpapers","/catalog",undefined,controller.signal),call<Sheet[]>("workpapers","/sheets",undefined,controller.signal)])
      .then(([data,rows])=>{setCatalog(data);setSheets(rows);})
      .catch((reason:Error)=>{if(!controller.signal.aborted)setError(reason.message);});
    return ()=>controller.abort();
  },[]);

  const refresh=useCallback(async(signal?:AbortSignal)=>{
    if(!path||view!=="grid")return;
    const expected=read();
    const [result,details]=await Promise.all([call<Snapshot>("workpapers",path+"/query",query,signal),
      selection?.kind==="sheets"?call<Sheet>("workpapers",path,undefined,signal):Promise.resolve(undefined)]);
    if(expected===read()&&!signal?.aborted){setGrid(result);setSheet(details);}
  },[path,query,read,selection?.kind,view]);

  useEffect(()=>{
    const controller=new AbortController();
    const run=()=>{const expected=read();void refresh(controller.signal).catch((reason:Error)=>{
      if(!controller.signal.aborted&&expected===read()){setGrid(undefined);setSheet(undefined);setEditor(undefined);setError(reason.message);}
    });};
    const scrub=()=>{
      advance();setGrid(undefined);setSheet(undefined);setEditor(undefined);setCell(undefined);setHistory([]);setFile(undefined);setPreview(undefined);
      setBatch(undefined);setIntelligence(undefined);if(document.visibilityState==="visible")run();
    };
    run();const timer=window.setInterval(run,15000);
    document.addEventListener("visibilitychange",scrub);
    return ()=>{controller.abort();window.clearInterval(timer);document.removeEventListener("visibilitychange",scrub);};
  },[advance,read,refresh]);

  async function mutate<D>(target:string,body:unknown,done?:(data:D)=>void,reload=true){
    const expected=read();setSaving(true);setStatus("");setError("");
    try{
      const data=await call<D>("workpapers",target,body);
      if(read()!==expected)return;
      done?.(data);
      if(reload)await refresh();
      if(read()===expected)setStatus(t("Saved","تم الحفظ"));
    }catch(reason){if(read()===expected)setError((reason as Error).message);}
    finally{setSaving(false);}
  }
  function choose(kind:"sheets"|"registers",id:string){
    advance();setView("grid");setSelection({kind,id});setGrid(undefined);setSheet(undefined);setQuery(blankQuery());setOrder([]);setHidden([]);
    setWidths({});setHighlight("");setEditor(undefined);setCell(undefined);setHistory([]);setFile(undefined);setPreview(undefined);setBatch(undefined);
    setChecked([]);setError("");setStatus("");
  }
  function go(next:string){advance();setView(next);setError("");setStatus("");setIntelligence(undefined);}
  function updateCol(index:number,change:Partial<Field>){setColumns(items=>items.map((col,i)=>i===index?{...col,...change}:col));}
  function build(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    const form=Object.fromEntries(new FormData(event.currentTarget));
    let typed:Field[];
    try{
      typed=columns.map((item,i)=>({...item,options:["status","dropdown","multiple"].includes(item.kind)?item.options:[],
        formula:item.kind==="formula"?JSON.parse(schema[i]??"{}"):undefined}));
    }catch{setError(t("Enter a valid structured formula.","أدخل صيغة منظمة صالحة."));return;}
    void mutate<{id:string}>("/sheets",{...form,department:form.department||null,columns:typed},result=>{
      void call<Sheet[]>("workpapers","/sheets").then(setSheets);
      choose("sheets",result.id);
    },false);
  }
  const editable=sheet?.columns.filter(col=>col.kind!=="formula")??[];
  const visible=(grid?.fields??[]).filter(([key])=>!hidden.includes(key)).sort((a,b)=>{
    const x=order.indexOf(a[0]),y=order.indexOf(b[0]);
    return (x<0?999:x)-(y<0?999:y);
  });
  function shift(key:string,direction:number){
    const keys=visible.map(col=>col[0]);
    const previous=keys.indexOf(key),next=previous+direction;
    if(next<0||next>=keys.length)return;
    [keys[previous],keys[next]]=[keys[next],keys[previous]];setOrder(keys);
  }
  function start(row?:GridRow){
    setHistory([]);setEditor({id:row?.id,version:row?.version??0,data:{...row?.data}});
  }
  function save(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    if(!editor)return;
    const body=Object.fromEntries(editable.map(col=>[col.key,editor.data[col.key]??null]));
    void mutate(path+"/rows"+(editor.id?"/"+editor.id:""),{expected:editor.version,data:body},()=>setEditor(undefined));
  }
  function inspect(row:GridRow){
    const expected=read();
    void call<GridRow[]>("workpapers",path+"/rows/"+row.id+"/history").then(result=>{if(expected===read())setHistory(result);})
      .catch(reason=>{if(expected===read())setError(reason.message);});
  }
  function editCell(row:GridRow,key:string){
    const field=editable.find(item=>item.key===key);
    if(!canEdit||!field||!row.version)return;
    if(["long_text","boolean","dropdown","status","multiple"].includes(field.kind)){start(row);return;}
    setCell({id:row.id,version:row.version,field:key,value:display(row.data[key])});
  }
  function editValue(col:Field){
    const value=display(editor?.data[col.key]);
    const set=(next:unknown)=>setEditor(prior=>prior?{...prior,data:{...prior.data,[col.key]:next}}:prior);
    return <label key={col.key}>{col.label}{col.required?" *":""}
      {["dropdown","status","boolean"].includes(col.kind)?<select value={value} required={col.required} onChange={e=>set(e.target.value)}>
        <option value="">{t("Select","اختر")}</option>{(col.kind==="boolean"?["true","false"]:col.options).map(option=><option key={option}>{option}</option>)}</select>:
        col.kind==="long_text"?<Textarea value={value} onChange={e=>set(e.target.value)} required={col.required}/>:
        <Input value={value} type={col.kind==="date"?"date":"text"} onChange={e=>set(e.target.value)} required={col.required} maxLength={col.kind==="text"?260:undefined}/>}
      {col.kind==="currency"&&<small>AED 100.00</small>}
      {["document","proceeding"].includes(col.kind)&&<small>{t("Enter the scoped ID pair separated by /","أدخل المعرّفين وافصل بينهما بـ /")}</small>}
    </label>;
  }
  async function preview(selected?:File){
    if(!selected||selected.size>450000){setError(t("Choose an XLSX under 450 KB.","اختر ملف XLSX دون 450 كيلوبايت."));return;}
    const bytes=new Uint8Array(await selected.arrayBuffer());
    const transfer={filename:selected.name,base64:btoa(Array.from(bytes,byte=>String.fromCharCode(byte)).join(""))};
    setFile(transfer);
    await mutate<Preview>(path+"/import-preview",transfer,setPreview,false);
  }
  function mapImport(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    if(!file)return;
    const f=new FormData(event.currentTarget);
    const mapping=Object.fromEntries(editable.map(col=>[col.key,Number(f.get(col.key))]).filter(([,index])=>index));
    void mutate<Batch>(path+"/imports",{...file,worksheet:f.get("worksheet"),mapping},result=>{
      setBatch(result);
      setDecisions(Object.fromEntries(result.payload.rows.map(row=>[row.row,{row:row.row,action:row.duplicate?"skip":Object.keys(row.errors).length?"review":"create"}])));
    },false);
  }
  function decide(row:number,change:Partial<Decision>){
    setDecisions(items=>({...items,[row]:{...items[row],...change}}));
  }
  function importConfirm(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    if(!batch)return;
    const decisionsList=Object.values(decisions).map(item=>item.action==="update"?item:{...item,target:undefined,expected:undefined});
    void mutate<{results:{row:number;action:string}[]}>(path+"/imports/"+batch.id+"/confirm",{confirm:true,decisions:decisionsList},
      report=>setBatch({...batch,report}));
  }
  function search(event:FormEvent<HTMLFormElement>){
    event.preventDefault();const values=new FormData(event.currentTarget);
    setQuery({...query,search:String(values.get("q")??""),offset:0});
  }
  function advanced(event:FormEvent<HTMLFormElement>){
    event.preventDefault();const v=new FormData(event.currentTarget);
    const field=String(v.get("field")??"");
    setQuery({...query,filters:field?[...query.filters,{field,operator:String(v.get("operator")),value:String(v.get("value")??"")}].slice(0,12):query.filters,
      measure:String(v.get("measure")??""),group:String(v.get("group")??""),offset:0});
  }
  function layout(event:FormEvent<HTMLFormElement>){
    event.preventDefault();const form=new FormData(event.currentTarget);
    void mutate(path+"/views",{title:form.get("title"),query,order,hidden,widths,highlight});
  }
  function applySaved(saved:Saved){
    setQuery(saved.query);setOrder(saved.order);setWidths(saved.widths);setHidden(saved.hidden);setHighlight(saved.highlight);
  }
  function exportFile(format:string){
    void download("workpapers",path+"/export",{query,format,language,columns:visible.map(col=>col[0])},format)
      .catch((reason:Error)=>setError(reason.message));
  }

  return <Shell language={language} change={()=>setLanguage(language==="ar"?"en":"ar")} heading={t("Legal Workpapers","أوراق العمل القانونية")}
    subheading={t("Registers and custom workpapers","السجلات وأوراق العمل المخصصة")} error={error} status={status}>
    <nav className="wp-toolbar" aria-label={t("Workpaper views","طرق عرض أوراق العمل")}>
      {[["overview",t("Overview","نظرة عامة")],["builder",t("Create workpaper","إنشاء ورقة عمل")],["intelligence",t("Register intelligence","تحليل السجلات")]]
      .map(([id,label])=><Button key={id} className="wp-button" aria-pressed={view===id} variant="outline" onClick={()=>go(id)}>{label}</Button>)}
      <Link className="wp-link" href="/corporate">{t("Corporate Affairs","شؤون الشركات")}</Link>
    </nav>
    <div className="wp-layout">
      <aside className="wp-side">
        <h2>{t("Connected registers","السجلات المرتبطة")}</h2>
        {catalog?.registers.map(item=><button key={item.id} aria-current={selection?.id===item.id&&view==="grid"?"page":undefined}
          onClick={()=>choose("registers",item.id)}>{language==="ar"?item.ar:item.en}</button>)}
        <h2>{t("Custom workpapers","أوراق العمل المخصصة")}</h2>
        {sheets.map(item=><button key={item.id} aria-current={selection?.id===item.id&&view==="grid"?"page":undefined}
          onClick={()=>choose("sheets",item.id)}>{item.title}{item.archived?" · "+t("Archived","مؤرشفة"):""}</button>)}
      </aside>
      <div className="wp-main">
        {view==="overview"&&<section className="wp-surface"><h2>{t("Workpapers overview","نظرة عامة على أوراق العمل")}</h2>
          <p>{t("Open a connected register to read its authoritative records, or create a typed table for your team’s own work.",
            "افتح سجلاً مرتبطاً لقراءة بياناته المعتمدة، أو أنشئ جدولاً منظمًا لأعمال فريقك.")}</p>
          <div className="wp-list">{sheets.map(item=><Button key={item.id} className="wp-button" variant="outline" onClick={()=>choose("sheets",item.id)}>{item.title}</Button>)}</div>
        </section>}
        {view==="builder"&&<section className="wp-surface"><h2>{t("Custom workpaper builder","منشئ أوراق العمل")}</h2>
          <label>{t("Start from template","البدء من قالب")}<select onChange={e=>{setSchema({});setColumns(catalog?.templates[e.target.value]??[starter()]);}}>
            <option value="">{t("Blank workpaper","ورقة فارغة")}</option>{Object.keys(catalog?.templates??{}).map(name=><option key={name} value={name}>{titleCase(name)}</option>)}</select></label>
          <form aria-label={t("Workpaper builder","منشئ ورقة العمل")} onSubmit={build} className="wp-form">
            <label>{t("Title","العنوان")}<Input name="title" required/></label>
            <label>{t("Category","الفئة")}<Input name="category"/></label>
            <label>{t("Description","الوصف")}<Input name="description"/></label>
            <label>{t("Visibility","المشاركة")}<select name="visibility">{["private","shared","department","entity","organization"].map(row=><option key={row}>{row}</option>)}</select></label>
            <label>{t("Department ID if scoped","معرف الإدارة عند تقييدها")}<Input name="department"/></label>
            <div className="wp-full">{columns.map((col,i)=><fieldset key={i} className="wp-fieldset"><legend>{t("Column","العمود")} {i+1}</legend>
              <label>{t("Field key","مفتاح الحقل")}<Input value={col.key} pattern="[a-z][a-z0-9_]{0,30}" required onChange={e=>updateCol(i,{key:e.target.value})}/></label>
              <label>{t("Label","التسمية")}<Input value={col.label} required onChange={e=>updateCol(i,{label:e.target.value})}/></label>
              <label>{t("Type","النوع")}<select value={col.kind} onChange={e=>updateCol(i,{kind:e.target.value,default:undefined})}>{allKinds.map(k=><option key={k}>{k}</option>)}</select></label>
              <label>{t("Field description","وصف الحقل")}<Input value={col.description??""} onChange={e=>updateCol(i,{description:e.target.value})}/></label>
              {!["formula","user","entity","contract","matter","proceeding","document"].includes(col.kind)&&<label>{t("Default value","القيمة الافتراضية")}<Input
                value={display(col.default)} onChange={e=>updateCol(i,{default:e.target.value||undefined})}/></label>}
              {["status","dropdown","multiple"].includes(col.kind)&&<label>{t("Options, comma-separated","خيارات مفصولة بفواصل")}<Input
                value={(col.options??[]).join(",")} onChange={e=>updateCol(i,{options:e.target.value.split(",").map(x=>x.trim())})}/></label>}
              {col.kind==="formula"&&<div className="wp-full">
                <div className="wp-form">
                  <label>{t("Operation","العملية")}<select id={"formula-op-"+i} defaultValue="multiply">
                    {["add","subtract","multiply","divide","percent","sum","average","min","max","days"].map(op=><option key={op}>{op}</option>)}</select></label>
                  <label>{t("First field","الحقل الأول")}<select id={"formula-left-"+i}><option value=""/>
                    {columns.filter(f=>f.key&&f.key!==col.key).map(f=><option key={f.key}>{f.key}</option>)}</select></label>
                  <label>{t("Second field or constant","الحقل الثاني أو الثابت")}<Input id={"formula-right-"+i}
                    list={"formula-fields-"+i} placeholder="0.1"/>
                    <datalist id={"formula-fields-"+i}>{columns.filter(f=>f.key&&f.key!==col.key).map(f=><option key={f.key} value={f.key}/>)}</datalist></label>
                  <Button type="button" className="wp-button" variant="outline" onClick={()=>{
                    const input=(name:string)=>(document.getElementById("formula-"+name+"-"+i) as HTMLInputElement|null)?.value??"";
                    const field=input("left"),rhs=input("right");
                    if(!field||!rhs){setError(t("Select two operands.","اختر معاملين."));return;}
                    setSchema({...schema,[i]:JSON.stringify({op:input("op"),args:[{op:"field",name:field},
                      columns.some(f=>f.key===rhs)?{op:"field",name:rhs}:{op:"number",value:rhs}]})});
                  }}>{t("Build formula","إنشاء الصيغة")}</Button>
                </div>
                <label>{t("Structured formula","الصيغة المنظمة")}<Textarea
                  placeholder={'{"op":"multiply","args":[{"op":"field","name":"quantity"},{"op":"number","value":"2"}]}'}
                  value={schema[i]??""} required onChange={e=>setSchema({...schema,[i]:e.target.value})}/></label>
              </div>}
              <label className="wp-check"><input type="checkbox" checked={!!col.required} onChange={e=>updateCol(i,{required:e.target.checked})}/>{t("Required","إلزامي")}</label>
              <label className="wp-check"><input type="checkbox" checked={!!col.restricted} onChange={e=>updateCol(i,{restricted:e.target.checked})}/>{t("Restricted","مقيّد")}</label>
            </fieldset>)}</div>
            <div className="wp-full wp-list"><Button type="button" variant="outline" className="wp-button" disabled={columns.length>=24} onClick={()=>setColumns([...columns,starter()])}>{t("Add column","إضافة عمود")}</Button>
              <Button type="submit" className="wp-button" disabled={saving}>{t("Save workpaper","حفظ ورقة العمل")}</Button></div>
          </form></section>}
        {view==="intelligence"&&<section className="wp-surface"><h2>{t("Register intelligence","تحليل السجلات")}</h2>
          <form className="wp-form" onSubmit={e=>{e.preventDefault();void mutate("/intelligence",{text:new FormData(e.currentTarget).get("text")},setIntelligence,false);}}>
            <label>{t("Read-only register question","استفسار للقراءة فقط")}<Input name="text" required placeholder={t("Which licenses expire in the next 60 days?","ما الرخص التي تنتهي خلال ٦٠ يوماً؟")}/></label>
            <Button type="submit" className="wp-button">{t("Ask ناظر السجلات","اسأل ناظر السجلات")}</Button>
          </form>{intelligence&&<><h3>{intelligence.result.title}</h3><p>{t("Authorized rows","السجلات المخولة")} {intelligence.result.summary.row_count}</p>
            <ul>{intelligence.result.items.map(row=><li key={row.id}>{row.href?<Link className="wp-link" href={row.href}>{display(row.data.title??row.data.reference)}</Link>:display(row.data.title)}</li>)}</ul></>}
        </section>}
        {view==="grid"&&<section className="wp-surface">
          <div className="wp-header"><h2>{dataset?(language==="ar"?dataset.ar:dataset.en):grid?.title??sheet?.title}</h2>
            <div className="wp-list"><Button className="wp-button" variant="outline" onClick={()=>exportFile("xlsx")}>Excel</Button>
              <Button className="wp-button" variant="outline" onClick={()=>exportFile("pdf")}>PDF</Button>
              {canEdit&&<Button className="wp-button" onClick={()=>start()}>{t("Add record","إضافة سجل")}</Button>}</div></div>
          {dataset?.partial&&<p className="wp-muted">{t("Partial source register","سجل مصدر جزئي")}</p>}
          <form className="wp-form" onSubmit={search}><label>{t("Search records","بحث السجلات")}<Input name="q" defaultValue={query.search}/></label>
            <Button type="submit" className="wp-button">{t("Search","بحث")}</Button></form>
          <details><summary>{t("Filters and analytics","التصفية والتحليل")}</summary><form className="wp-form" onSubmit={advanced}>
            <label>{t("Filter field","حقل التصفية")}<select name="field"><option value=""/>{grid?.fields.map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>
            <label>{t("Operator","العامل")}<select name="operator">{["eq","contains","before","after","missing"].map(value=><option key={value}>{value}</option>)}</select></label>
            <label>{t("Value","القيمة")}<Input name="value"/></label>
            <label>{t("Group by","تجميع حسب")}<select name="group"><option value=""/>{grid?.fields.map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>
            <label>{t("Measure","المقياس")}<select name="measure"><option value=""/>{grid?.fields.map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>
            <Button className="wp-button" type="submit">{t("Apply","تطبيق")}</Button>
            <Button className="wp-button" variant="outline" type="button" onClick={()=>setQuery(blankQuery())}>{t("Clear filters","مسح التصفية")}</Button>
          </form><ul>{query.filters.map((rule,i)=><li key={i}>{rule.field} {rule.operator} {rule.value}</li>)}</ul></details>
          <details><summary>{t("Columns and saved views","الأعمدة وطرق العرض")}</summary>
            <div className="wp-list">{grid?.fields.map(([key,label])=><label className="wp-check" key={key}><input type="checkbox" checked={!hidden.includes(key)}
              onChange={()=>setHidden(hidden.includes(key)?hidden.filter(id=>id!==key):[...hidden,key])}/>{label}</label>)}</div>
            <label>{t("Highlight empty cells in","إبراز الخلايا الفارغة في")}<select value={highlight} onChange={e=>setHighlight(e.target.value)}><option value=""/>
              {visible.map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>
            {sheet&&<form className="wp-form" onSubmit={layout}><label>{t("View title","عنوان العرض")}<Input name="title" required/></label>
              <Button type="submit" className="wp-button">{t("Save view","حفظ العرض")}</Button></form>}
            <div className="wp-list">{sheet?.views.map(view=><Button className="wp-button" key={view.id} variant="outline" onClick={()=>applySaved(view.payload)}>{view.payload.title}</Button>)}</div>
          </details>
          {grid&&<><div className="wp-grid" role="region" aria-label={t("Data grid","شبكة البيانات")} tabIndex={0}>
            <table><thead><tr><th aria-label={t("Select row","تحديد السجل")}>✓</th>{visible.map(([key,label])=>
              <th key={key} style={{width:widths[key]??154}}><button className="wp-sort" onClick={e=>{
                const prior=query.sort.find(item=>item.field===key);
                const item={field:key,descending:!prior?.descending&&!!prior};
                setQuery({...query,sort:e.shiftKey?[...query.sort.filter(row=>row.field!==key),item].slice(0,4):[item],offset:0});
              }}>{label}{query.sort.find(item=>item.field===key)?query.sort.find(item=>item.field===key)?.descending?" ↓":" ↑":""}</button>
              <div className="wp-column"><button aria-label={t("Move "+label+" earlier","نقل العمود إلى السابق")} onClick={()=>shift(key,-1)}>‹</button>
                <button aria-label={t("Move "+label+" later","نقل العمود إلى التالي")} onClick={()=>shift(key,1)}>›</button>
                <button aria-label={t("Widen "+label,"توسيع العمود")} onClick={()=>setWidths({...widths,[key]:Math.min(440,(widths[key]??154)+24)})}>+</button>
                <button aria-label={t("Narrow "+label,"تضييق العمود")} onClick={()=>setWidths({...widths,[key]:Math.max(75,(widths[key]??154)-24)})}>−</button></div>
              </th>)}<th>{t("Actions","الإجراءات")}</th></tr></thead>
              <tbody>{grid.items.map((row,index)=><tr key={row.id}>
                <td><input type="checkbox" aria-label={t("Select row","تحديد السجل")+" "+(index+1)} checked={checked.includes(row.id)}
                  onChange={()=>setChecked(checked.includes(row.id)?checked.filter(id=>id!==row.id):[...checked,row.id])}/></td>
                {visible.map(([key],col)=><td key={key} dir="auto" className={highlight===key&&!display(row.data[key])?"wp-highlight":""}>
                  {cell?.id===row.id&&cell.field===key?<Input autoFocus aria-label={t("Editing cell","تحرير الخلية")} value={cell.value}
                    onChange={event=>setCell({...cell,value:event.target.value})} onKeyDown={event=>{
                      if(event.key==="Escape")setCell(undefined);
                      if(event.key==="Enter")void mutate(path+"/rows/"+cell.id,{expected:cell.version,data:{[key]:cell.value}},()=>setCell(undefined));
                    }}/>:<button className="wp-cell" data-cell={index+"-"+col} title={display(row.data[key])} onDoubleClick={()=>editCell(row,key)}
                    onKeyDown={event=>{
                      const offsets:Record<string,[number,number]>={ArrowUp:[-1,0],ArrowDown:[1,0],ArrowLeft:[0,language==="ar"?1:-1],ArrowRight:[0,language==="ar"?-1:1]};
                      const move=offsets[event.key];
                      if(move){event.preventDefault();event.currentTarget.closest("table")?.querySelector<HTMLElement>('[data-cell="'+(index+move[0])+"-"+(col+move[1])+'"]')?.focus();}
                      if(event.key==="Enter")editCell(row,key);
                    }}>{display(row.data[key])||"—"}</button>}
                  {row.errors?.[key]&&<small className="wp-inline-error">{titleCase(row.errors[key])}</small>}</td>)}
                <td>{row.href?<Link className="wp-link" href={row.href}>{t("Open source","فتح المصدر")}</Link>:
                  <><button className="wp-link" onClick={()=>inspect(row)}>{t("History","السجل")}</button>{canEdit&&<button className="wp-link" onClick={()=>start(row)}>{t("Edit","تحرير")}</button>}</>}</td>
              </tr>)}</tbody></table></div>
            {!grid.items.length&&<p className="wp-muted">{t("No visible records","لا توجد سجلات متاحة")}</p>}
            <div className="wp-list">
              <Button className="wp-button" variant="outline" disabled={!checked.length} onClick={()=>void navigator.clipboard.writeText(
                grid.items.filter(row=>checked.includes(row.id)).map(row=>visible.map(([key])=>display(row.data[key])).join("\t")).join("\n")).catch(()=>setError(t("Clipboard unavailable","الحافظة غير متاحة")))}>{t("Copy selected","نسخ المحدد")}</Button>
              {query.offset>0&&<Button className="wp-button" variant="outline" onClick={()=>setQuery({...query,offset:Math.max(0,query.offset-40)})}>{t("Previous","السابق")}</Button>}
              {grid.next_offset!=null&&<Button className="wp-button" variant="outline" onClick={()=>setQuery({...query,offset:grid.next_offset!})}>{t("Next","التالي")}</Button>}
            </div>
            <section className="wp-analytics" aria-label={t("Analytics","التحليلات")}><h3>{t("Authorized summary","ملخص السجلات المخولة")}</h3>
              <p>{t("Visible records","السجلات المتاحة")} {grid.summary.row_count}</p>
              {Object.entries(grid.summary.groups).map(([label,count])=><div className="wp-bar" key={label}><span>{label}</span><meter min="0" max={grid.summary.row_count||1} value={count}/><strong>{count}</strong></div>)}
              {Object.entries(grid.summary.amounts).map(([currency,values])=><p key={currency}>{currency} {values.observed_sum} · {t("Average","المتوسط")} {values.observed_average}</p>)}
              {!!grid.summary.missing_measure&&<p>{t("Some values are unknown. Totals cover measured rows only.","بعض القيم غير معروفة. الإجماليات للقيم المتاحة فقط.")}</p>}
            </section></>}
          {editor&&<form aria-label={t("Record editor","محرر السجل")} className="wp-form wp-editor" onSubmit={save}>
            <h3 className="wp-full">{editor.id?t("Edit record","تحرير سجل"):t("New record","سجل جديد")}</h3>
            {editable.map(editValue)}
            <label className="wp-full">{t("Paste tab-separated row","لصق صف مفصول بعلامة التبويب")}<Textarea onPaste={e=>{
              const line=e.clipboardData.getData("text").split("\n")[0].split("\t");e.preventDefault();
              setEditor({...editor,data:{...editor.data,...Object.fromEntries(editable.slice(0,line.length).map((f,i)=>[f.key,line[i]]))}});
            }}/></label>
            <Button className="wp-button" type="submit" disabled={saving}>{saving?t("Saving…","جارٍ الحفظ…"):t("Save record","حفظ السجل")}</Button>
            <Button className="wp-button" type="button" variant="outline" onClick={()=>setEditor(undefined)}>{t("Cancel","إلغاء")}</Button>
          </form>}
          {!!history.length&&<section className="wp-panel"><h3>{t("Record history","تاريخ السجل")}</h3>{history.map(row=><article className="wp-record" key={row.version}>
            <strong>{t("Version","الإصدار")} {row.version}</strong><dl>{Object.entries(row.data).map(([key,value])=><div key={key}><dt>{key}</dt><dd dir="auto">{display(value)}</dd></div>)}</dl>
            {canEdit&&history[0].version!==row.version&&<Button className="wp-button" variant="outline" onClick={()=>void mutate(
              path+"/rows/"+row.id+"/restore",{expected:history[0].version,version:row.version},()=>setHistory([]))}>{t("Restore as new version","استعادة كإصدار جديد")}</Button>}
          </article>)}</section>}
          {sheet?.is_owner&&<details><summary>{t("Workpaper settings","إعدادات الورقة")}</summary><div className="wp-list">
            <Button className="wp-button" variant="outline" onClick={()=>void mutate<{id:string}>(path+"/duplicate",{},result=>{
              void call<Sheet[]>("workpapers","/sheets").then(setSheets);choose("sheets",result.id);
            },false)}>{t("Duplicate schema","نسخ بنية الورقة")}</Button>
            <Button className="wp-button" variant="outline" onClick={()=>void mutate(path+(sheet.archived?"/restore":"/archive"),{})}>{sheet.archived?t("Restore workpaper","استعادة الورقة"):t("Archive workpaper","أرشفة الورقة")}</Button></div>
            {sheet.visibility==="shared"&&<form className="wp-form" onSubmit={e=>{e.preventDefault();void mutate(path+"/share",Object.fromEntries(new FormData(e.currentTarget)));}}>
              <label>{t("Collaborator ID","معرف المتعاون")}<Input name="user" required/></label>
              <label>{t("Role","الدور")}<select name="role">{["viewer","editor","revoke"].map(role=><option key={role}>{role}</option>)}</select></label>
              <Button className="wp-button" type="submit">{t("Apply access","تطبيق المشاركة")}</Button></form>}
          </details>}
          {canEdit&&<details><summary>{t("Import Excel","استيراد Excel")}</summary><label>{t("Select workbook","اختيار مصنف")}<Input type="file" accept=".xlsx" onChange={e=>void preview(e.target.files?.[0])}/></label>
            {importPreview&&<form aria-label={t("Import mapping","مطابقة أعمدة الاستيراد")} className="wp-form" onSubmit={mapImport}>
              <label>{t("Worksheet","ورقة العمل")}<select name="worksheet" value={importPreview.worksheet} onChange={e=>{
                if(file)void mutate<Preview>(path+"/import-preview",{...file,worksheet:e.target.value},setPreview,false);
              }}>{importPreview.worksheets.map(name=><option key={name}>{name}</option>)}</select></label>
              <div className="wp-full wp-record">{importPreview.preview.map(row=><p key={row.row} dir="auto">#{row.row} {Object.values(row.values).map(display).join(" · ")}</p>)}</div>
              {editable.map(col=><label key={col.key}>{col.label}<select name={col.key}><option value=""/>{Object.entries(importPreview.header).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>)}
              <Button className="wp-button" type="submit">{t("Validate import","التحقق من الاستيراد")}</Button></form>}
            {batch&&<form aria-label={t("Import review","مراجعة الاستيراد")} className="wp-form" onSubmit={importConfirm}>
              {batch.payload.rows.map(row=><article className="wp-record wp-full" key={row.row}><strong>{t("Source row","صف المصدر")} {row.row}</strong>
                <p>{Object.values(row.cells).map(display).join(" · ")}</p>
                {row.duplicate&&<p>{t("Duplicate","مكرر")}</p>}{Object.entries(row.errors).map(([key,value])=><p key={key} className="wp-inline-error">{key} · {value}</p>)}
                <select aria-label={t("Row decision","قرار الصف")+" "+row.row} value={decisions[row.row]?.action??"review"} onChange={e=>decide(row.row,{action:e.target.value})}>
                  {["create","skip","update","review"].map(action=><option key={action}>{action}</option>)}</select>
                {decisions[row.row]?.action==="update"&&<><Input aria-label={t("Target row ID","معرف سجل التحديث")} onChange={e=>decide(row.row,{target:e.target.value})} required/>
                  <Input type="number" aria-label={t("Expected version","الإصدار المتوقع")} onChange={e=>decide(row.row,{expected:Number(e.target.value)})} required/></>}
                {Object.keys(row.errors).map(key=><label key={key}>{t("Correct","تصحيح")} {key}<Input onChange={e=>decide(row.row,{corrections:{...decisions[row.row]?.corrections,[key]:e.target.value}})}/></label>)}
              </article>)}
              {batch.report?<p>{t("Import report","تقرير الاستيراد")} · {batch.report.results.map(row=>row.row+" "+row.action).join(" · ")}</p>:
                <Button className="wp-button" type="submit">{t("Confirm transactional import","تأكيد الاستيراد")}</Button>}
            </form>}</details>}
        </section>}
      </div>
    </div>
  </Shell>;
}
