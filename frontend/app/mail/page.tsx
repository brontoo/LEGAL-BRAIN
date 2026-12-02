import { redirect } from "next/navigation";
import { DEMO_MODE } from "@/lib/preview";
import { MailWorkspace } from "./workspace";
import "./mail.css";

export default async function MailPage({searchParams}:{
  searchParams:Promise<Record<string,string|string[]|undefined>>;
}) {
  if (DEMO_MODE) redirect("/");
  const {target_kind:kind,target}=await searchParams;
  const filter=typeof kind==="string"&&typeof target==="string"&&["matter","proceeding","contract"].includes(kind)&&
    /^[0-9a-f-]{36}$/i.test(target)?new URLSearchParams({target_kind:kind,target}).toString():"";
  return <MailWorkspace initialTarget={filter}/>;
}
