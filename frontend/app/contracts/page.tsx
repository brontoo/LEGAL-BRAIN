import { uuid } from "@/lib/enterprise-server";
import { redirect } from "next/navigation";
import { DEMO_MODE } from "@/lib/preview";
import { ContractWorkspace } from "./workspace";
import "./contracts.css";

export default async function ContractsPage({searchParams}:{
  searchParams:Promise<Record<string,string|string[]|undefined>>;
}) {
  if (DEMO_MODE) redirect("/");
  const {contract,view}=await searchParams;
  const selected=typeof contract==="string"&&uuid.test(contract)?contract:"";
  return <ContractWorkspace initialOffice={view==="office"} initialSelected={selected}/>;
}
