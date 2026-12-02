"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";

export type T = (en:string,ar:string)=>string;
export type Values=Record<string,unknown>;
export const display=(value:unknown):string=>value==null?"":typeof value==="object"?
  ("amount" in value&&"currency" in value?String(value.currency)+" "+String(value.amount):
    Array.isArray(value)?value.map(display).join(", "):JSON.stringify(value)):String(value);
export const titleCase=(value:string)=>value.replaceAll("_"," ").replace(/^./,x=>x.toUpperCase());

export async function call<D>(module:string,path:string,data?:unknown,signal?:AbortSignal):Promise<D>{
  const request=await fetch("/api/enterprise/"+module+path,{cache:"no-store",signal,...(data===undefined?{}:
    {method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(data)})});
  const body=await request.json().catch(()=>null);
  if(!request.ok||body===null)throw new Error(typeof body?.detail==="object"?JSON.stringify(body.detail):body?.detail??"record_unavailable");
  return body as D;
}
export async function download(module:string,path:string,body:unknown,suffix:string){
  const response=await fetch("/api/enterprise/"+module+path,{method:"POST",cache:"no-store",
    headers:{"content-type":"application/json"},body:JSON.stringify(body)});
  const content=response.headers.get("content-type")??"";
  if(!response.ok||!content.startsWith("application/")||content.includes("json"))throw new Error("export_unavailable");
  const url=URL.createObjectURL(await response.blob());
  const link=document.createElement("a");link.href=url;link.download="legal-brain-register."+suffix;link.click();
  window.setTimeout(()=>URL.revokeObjectURL(url),1000);
}

export function Shell({language,change,heading,subheading,children,error,status}:{language:string;change:()=>void;
  heading:string;subheading:string;children:ReactNode;error:string;status:string}){
  return <section className="wp-center" dir={language==="ar"?"rtl":"ltr"} lang={language}>
    <header className="wp-header"><div><h1>{heading}</h1><p>{subheading}</p></div><Button className="wp-button" variant="outline"
      onClick={change}>{language==="ar"?"English":"العربية"}</Button></header>
    {error&&<p className="wp-error" role="alert">{error} {["select_entity_scope","permission_denied"].some(key=>error.includes(key))&&
      <Link href="/foundation">{language==="ar"?"اختيار نطاق العمل":"Select your workspace scope"}</Link>}</p>}
    {status&&<p className="wp-status" role="status">{status}</p>}
    {children}
  </section>;
}
