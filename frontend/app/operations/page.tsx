import { redirect } from "next/navigation";
import { uuid } from "@/lib/enterprise-server";
import { DEMO_MODE } from "@/lib/preview";
import { Operations } from "./workspace";
import "./workspace.css";

export default async function OperationsPage({searchParams}: {searchParams: Promise<{office?:string;item?:string;view?:string}>}) {
  if (DEMO_MODE) redirect("/");
  const params=await searchParams;
  return <Operations key={JSON.stringify([params.view,params.office,params.item])} view={["calendar","my","requests","notifications"].includes(params.view??"")?params.view as "calendar"|"my"|"requests"|"notifications":undefined} office={params.office==="deadline_controller"} item={typeof params.item==="string"&&uuid.test(params.item)?params.item:undefined}/>;
}
