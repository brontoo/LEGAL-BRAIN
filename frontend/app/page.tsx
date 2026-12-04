import { workspaceProfile } from "@/lib/workspace-profile";
import { WorkspaceHome } from "@/components/workspace-home";
import { DEMO_MODE } from "@/lib/preview";

export default async function Home() {
  const { profile, scope } = await workspaceProfile();
  return <WorkspaceHome signedIn={!!profile} scoped={!DEMO_MODE && !!scope?.entity} name={profile?.name} />;
}
