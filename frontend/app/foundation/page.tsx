import { redirect } from "next/navigation";
import { DEMO_MODE } from "@/lib/preview";
import { uuid } from "@/lib/enterprise-server";
import { workspaceProfile } from "@/lib/workspace-profile";
import { Foundation } from "./workspace";
import "./foundation.css";

export default async function FoundationPage({searchParams}: {searchParams: Promise<{document?:string;view?:string}>}) {
  if (DEMO_MODE) redirect("/");
  const {profile,scope} = await workspaceProfile();
  if (!profile) redirect("/login");
  const params = await searchParams;
  return <Foundation key={JSON.stringify([params.document,params.view])} profile={profile} selectedOrganization={scope?.organization.id} selectedEntity={scope?.entity?.id}
    record={typeof params.document==="string" && uuid.test(params.document)?params.document:undefined}
    approvals={params.view==="approvals"} />;
}
