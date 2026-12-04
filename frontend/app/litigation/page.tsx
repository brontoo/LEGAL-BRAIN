import { uuid } from "@/lib/enterprise-server";
import { redirect } from "next/navigation";
import { DEMO_MODE } from "@/lib/preview";
import { LitigationWorkspace } from "./workspace";
import "./litigation.css";

export default async function LitigationPage({searchParams}:{
  searchParams:Promise<Record<string,string|string[]|undefined>>;
}) {
  if (DEMO_MODE) redirect("/");
  const {matter,section,view}=await searchParams;
  const selected=typeof matter==="string"&&uuid.test(matter)?matter:"";
  return <LitigationWorkspace initialOffice={view==="office"} initialSelected={selected} initialProceedings={section==="proceedings"}/>;
}
