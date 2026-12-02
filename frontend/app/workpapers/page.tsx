import { redirect } from "next/navigation";
import { DEMO_MODE } from "@/lib/preview";
import { Workpapers } from "./workspace";
import "./workpapers.css";

export default function Page() {
  if (DEMO_MODE) redirect("/");
  return <Workpapers/>;
}
