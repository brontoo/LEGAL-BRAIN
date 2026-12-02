"use client";

import { useEffect, useState } from "react";
import { EditorContent, useEditor, useEditorState } from "@tiptap/react";
import type { JSONContent } from "@tiptap/core";
import StarterKit from "@tiptap/starter-kit";
import { Bold, Italic, Underline, Undo2, Redo2, Link2, Lock, Unlock, Search, ArrowUp, ArrowDown } from "lucide-react";
import type { Block, Run } from "./data";

type Translator = (en: string, ar: string) => string;

function content(block: Block): JSONContent {
  const runs = block.runs.length ? block.runs : [{text: block.text}];
  const paragraphs: JSONContent[] = [{type:"paragraph",content:[]}];
  for (const item of runs) {
    const run = item as Run;
    const marks = [
      run.bold ? {type:"bold"} : null, run.italic ? {type:"italic"} : null,
      run.underline ? {type:"underline"} : null, run.link ? {type:"link", attrs:{href:run.link}} : null,
    ].filter((mark) => mark !== null);
    const lines = item.text.split("\n");
    lines.forEach((line,index) => {
      if (index) paragraphs.push({type:"paragraph",content:[]});
      if (line) paragraphs.at(-1)?.content?.push({type:"text",text:line,marks});
    });
  }
  return {type:"doc",content:paragraphs};
}

function inline(node: JSONContent) {
  const next: Run[] = [];
  for (const [index, paragraph] of (node.content ?? []).entries()) {
    if (index) next.push({text:"\n",bold:false,italic:false,underline:false,link:null});
    for (const part of paragraph.content ?? []) {
      const marks = part.marks ?? [];
      next.push({text:part.text ?? (part.type === "hardBreak" ? "\n" : ""),bold:marks.some(m=>m.type==="bold"),
        italic:marks.some(m=>m.type==="italic"),underline:marks.some(m=>m.type==="underline"),
        link:marks.find((mark)=>mark.type==="link")?.attrs?.href ?? null});
    }
  }
  return next;
}

export function BlockEditor({block,onChange,onMove,onSelection,t}: {
  block: Block; onChange: (value: Block)=>void; onMove: (delta:number)=>void; onSelection:(value:string)=>void; t: Translator;
}) {
  const [find,setFind] = useState("");
  const [replace,setReplace] = useState("");
  const [link,setLink] = useState("");
  const [showFind,setShowFind] = useState(false);
  const [showLink,setShowLink] = useState(false);
  const editor = useEditor({
    immediatelyRender:false,
    extensions:[StarterKit.configure({link:{openOnClick:false,autolink:false,linkOnPaste:false},
      blockquote:false,code:false,codeBlock:false,heading:false,horizontalRule:false,bulletList:false,
      orderedList:false,listItem:false,listKeymap:false,strike:false,trailingNode:false})],
    content:content(block),
    editable:!block.locked,
    editorProps:{attributes:{"class":"studio-prose","aria-label":t("Section text","نص القسم"),"role":"textbox","aria-multiline":"true"},
      clipboardTextSerializer: (slice)=>slice.content.textBetween(0,slice.content.size,"\n")},
    onSelectionUpdate({editor:current}){
      const {from,to}=current.state.selection;
      onSelection(current.state.doc.textBetween(from,to,"\n"));
    },
    onUpdate({editor: current}){
      const runs=inline(current.getJSON());
      const text=runs.map(run=>run.text).join("");
      if (text.length>3800 || runs.length>80) {
        current.commands.setContent(content(block),{emitUpdate:false});
        return;
      }
      onChange({...block,text,runs});
    },
  });
  const marks = useEditorState({editor,selector:({editor:current})=>({
    bold:current?.isActive("bold"),italic:current?.isActive("italic"),underline:current?.isActive("underline"),
    undo:current?.can().undo(),redo:current?.can().redo(),
  })});
  useEffect(()=>{
    if (!editor) return;
    editor.setEditable(!block.locked,false);
    if (inline(editor.getJSON()).map(run=>run.text).join("") !== block.text) {
      editor.commands.setContent(content(block),{emitUpdate:false});
    }
  },[editor,block]);

  function field<K extends keyof Block>(key: K, value: Block[K]) {
    onChange({...block,[key]:value});
  }
  function kind(value: Block["kind"]) {
    if ((value==="table"||value==="page_break") && block.text && !window.confirm(t("Replace this section's text?","استبدال نص هذا القسم؟"))) return;
    onChange({...block,kind:value,text:(value==="table"||value==="page_break")?"":block.text,
      runs:(value==="table"||value==="page_break")?[]:block.runs,rows:value==="table"?[["",""],["",""]]:[]});
  }
  return <>
    <div className="studio-format" aria-label={t("Section formatting","تنسيق القسم")}>
      <button type="button" title={t("Bold","عريض")} aria-label={t("Bold","عريض")} aria-pressed={!!marks?.bold}
        disabled={block.locked} onClick={()=>editor?.chain().focus().toggleBold().run()}><Bold size={15}/></button>
      <button type="button" aria-label={t("Italic","مائل")} aria-pressed={!!marks?.italic}
        disabled={block.locked} onClick={()=>editor?.chain().focus().toggleItalic().run()}><Italic size={15}/></button>
      <button type="button" aria-label={t("Underline","تسطير")} aria-pressed={!!marks?.underline}
        disabled={block.locked} onClick={()=>editor?.chain().focus().toggleUnderline().run()}><Underline size={15}/></button>
      <button type="button" aria-label={t("Hyperlink","رابط")} disabled={block.locked}
        onClick={()=>setShowLink(!showLink)}><Link2 size={15}/></button>
      <button type="button" aria-label={t("Undo","تراجع")} disabled={!marks?.undo || block.locked}
        onClick={()=>editor?.chain().focus().undo().run()}><Undo2 size={15}/></button>
      <button type="button" aria-label={t("Redo","إعادة")} disabled={!marks?.redo || block.locked}
        onClick={()=>editor?.chain().focus().redo().run()}><Redo2 size={15}/></button>
      <button type="button" aria-label={t("Find and replace","بحث واستبدال")} disabled={block.locked}
        onClick={()=>setShowFind(!showFind)}><Search size={15}/></button>
      <button type="button" aria-label={block.locked?t("Unlock section","فتح القسم"):t("Lock section","قفل القسم")}
        onClick={()=>field("locked",!block.locked)}>{block.locked?<Lock size={15}/>:<Unlock size={15}/>}</button>
      <button type="button" aria-label={t("Move section up","نقل القسم لأعلى")} onClick={()=>onMove(-1)}><ArrowUp size={15}/></button>
      <button type="button" aria-label={t("Move section down","نقل القسم لأسفل")} onClick={()=>onMove(1)}><ArrowDown size={15}/></button>
    </div>
    <div className="studio-format">
      <select aria-label={t("Block type","نوع القسم")} value={block.kind} disabled={block.locked}
        onChange={e=>kind(e.target.value as Block["kind"])}>
        {(["paragraph","heading","number","bullet","table","page_break"] as const).map((k,i)=><option key={k} value={k}>{t(
          ["Paragraph","Heading","Numbered","Bulleted","Table","Page break"][i],["فقرة","عنوان","مرقّم","تعداد","جدول","فاصل صفحة"][i])}</option>)}
      </select>
      <select aria-label={t("Paragraph direction","اتجاه الفقرة")} disabled={block.locked} value={block.direction}
        onChange={e=>field("direction",e.target.value as Block["direction"])}><option value="auto">{t("Auto","تلقائي")}</option><option value="rtl">RTL</option><option value="ltr">LTR</option></select>
      <select aria-label={t("Font family","الخط")} disabled={block.locked} value={block.font}
        onChange={e=>field("font",e.target.value as Block["font"])}><option value="serif">Amiri</option><option value="sans">Noto Kufi</option></select>
      <select aria-label={t("Font size","حجم الخط")} disabled={block.locked} value={block.size}
        onChange={e=>field("size",Number(e.target.value))}>{[10,11,12,13,14,16,18,20,22].map(size=><option key={size} value={size}>{size} pt</option>)}</select>
      <select aria-label={t("Alignment","المحاذاة")} disabled={block.locked} value={block.align} onChange={e=>field("align",e.target.value as Block["align"])}>
        <option value="start">{t("Start","بداية")}</option><option value="center">{t("Center","وسط")}</option>
        <option value="end">{t("End","نهاية")}</option><option value="justify">{t("Justify","ضبط")}</option></select>
      <select aria-label={t("Indent and numbering level","المسافة ومستوى الترقيم")} disabled={block.locked} value={block.indent}
        onChange={e=>field("indent",Number(e.target.value))}>{[0,1,2,3].map(i=><option key={i} value={i}>{t("Indent","مسافة")} {i}</option>)}</select>
      <select aria-label={t("Line spacing","تباعد الأسطر")} disabled={block.locked} value={block.spacing}
        onChange={e=>field("spacing",e.target.value as Block["spacing"])}><option value="single">1.0</option><option value="one_and_half">1.5</option><option value="double">2.0</option></select>
    </div>
    {showFind&&<div className="studio-format">
      <input aria-label={t("Find","بحث")} value={find} onChange={e=>setFind(e.target.value)}/>
      <input aria-label={t("Replacement","النص البديل")} value={replace} onChange={e=>setReplace(e.target.value)}/>
      <button disabled={!find||block.locked} onClick={()=> {
        const runs=inline(editor?.getJSON()??{}).map(run=>({...run,text:run.text.split(find).join(replace)}));
        const text=runs.map(run=>run.text).join("");
        if (text.length<=3800) { const next={...block,text,runs};editor?.commands.setContent(content(next)); }
      }}>{t("Replace matches in section","استبدال التطابقات في القسم")}</button>
    </div>}
    {showLink&&<div className="studio-format">
      <label>{t("HTTPS address","عنوان HTTPS")} <input value={link} onChange={e=>setLink(e.target.value)} type="url"/></label>
      <button disabled={!link.startsWith("https://")||block.locked} onClick={()=>{editor?.chain().focus().setLink({href:link}).run();setShowLink(false);}}>{t("Apply link","إضافة الرابط")}</button>
      <button disabled={block.locked} onClick={()=>{editor?.chain().focus().unsetLink().run();setShowLink(false);}}>{t("Remove link","إزالة الرابط")}</button>
    </div>}
    {block.kind==="table"?<div className="studio-table-edit">
      <table dir={block.direction}><tbody>{block.rows.map((row,y)=><tr key={y}>{row.map((cell,x)=><td key={x}>
        <input dir="auto" aria-label={t("Table cell","خلية الجدول")+" "+(y+1)+", "+(x+1)} disabled={block.locked} value={cell} maxLength={180}
          onChange={e=>field("rows",block.rows.map((line,i)=>i===y?line.map((value,j)=>j===x?e.target.value:value):line))}/>
      </td>)}</tr>)}</tbody></table>
      <div className="studio-format">
        <button disabled={block.locked||block.rows.length>=20} onClick={()=>field("rows",[...block.rows,block.rows[0].map(()=>"")])}>{t("Add row","إضافة صف")}</button>
        <button disabled={block.locked||block.rows[0].length>=6} onClick={()=>field("rows",block.rows.map(row=>[...row,""]))}>{t("Add column","إضافة عمود")}</button>
      </div>
    </div>:block.kind==="page_break"?<p>{t("Page break in exported document","فاصل صفحة في المستند المصدّر")}</p>:
      <div dir={block.direction} className={block.font==="sans"?"studio-kufi":""} style={{
        fontSize:block.size+"pt",textAlign:block.align,marginInlineStart:block.indent*12,
        lineHeight:{single:1.4,one_and_half:1.75,double:2.1}[block.spacing],
      }}><EditorContent editor={editor}/></div>}
  </>;
}
