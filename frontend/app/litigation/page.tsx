import { redirect } from "next/navigation";
import { DEMO_MODE } from "@/lib/preview";
import { LitigationWorkspace } from "./workspace";
import "./litigation.css";

export default function LitigationPage() {
  if (DEMO_MODE) redirect("/");
  return <LitigationWorkspace />;
}
