import { redirect } from "next/navigation";
import { DEMO_MODE } from "@/lib/preview";
import LoginForm from "./form";

export default function Page() {
  if (DEMO_MODE) redirect("/");
  return <LoginForm />;
}
