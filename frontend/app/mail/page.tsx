import { uuid } from "@/lib/enterprise-server";
import { redirect } from "next/navigation";
import { DEMO_MODE } from "@/lib/preview";
import { MailWorkspace } from "./workspace";
import "./mail.css";

export default async function MailPage({searchParams}:{
  searchParams:Promise<Record<string,string|string[]|undefined>>;
}) {
  if (DEMO_MODE) redirect("/");
  const {target_kind:kind,target,mailbox,message,revision,view}=await searchParams;
  const filter=typeof kind==="string"&&typeof target==="string"&&["matter","proceeding","contract"].includes(kind)&&
    /^[0-9a-f-]{36}$/i.test(target)?new URLSearchParams({target_kind:kind,target}).toString():"";
  const selected=typeof mailbox==="string"&&uuid.test(mailbox)&&typeof message==="string"&&uuid.test(message)&&
    typeof revision==="string"&&/^[1-9][0-9]{0,7}$/.test(revision)?
    {mailbox_id:mailbox,message_id:message,revision:Number(revision),thread:"",sender:"",subject:"",received_at:""}:undefined;
  return <MailWorkspace initialOffice={view==="office"} initialTarget={filter} initialMessage={selected}
    initialMailbox={typeof mailbox==="string"&&uuid.test(mailbox)?mailbox:""}/>;
}
