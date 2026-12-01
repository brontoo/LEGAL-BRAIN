import { redirect } from "next/navigation";
import { DEMO_MODE } from "@/lib/preview";
import { ContractWorkspace } from "./workspace";
import "./contracts.css";

export default function ContractsPage() {
  if (DEMO_MODE) redirect("/");
  return <ContractWorkspace />;
}
