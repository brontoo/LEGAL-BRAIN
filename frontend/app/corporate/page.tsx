import { redirect } from "next/navigation";
import { DEMO_MODE } from "@/lib/preview";
import { uuid } from "@/lib/enterprise-server";
import { Corporate } from "./workspace";
import "../workpapers/workpapers.css";

export default async function Page({searchParams}:{searchParams:Promise<Record<string,string|string[]|undefined>>}) {
  if (DEMO_MODE) redirect("/");
  const params=await searchParams;
  const contract=typeof params.contract==="string"&&uuid.test(params.contract)?params.contract:"";
  const matter=typeof params.matter==="string"&&uuid.test(params.matter)?params.matter:"";
  const transaction=typeof params.transaction==="string"&&uuid.test(params.transaction)?params.transaction:"";
  return <Corporate initialOffice={params.view==="office"} contract={contract} matter={matter} initialTransaction={transaction}/>;
}
