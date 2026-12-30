import { OfficeDirectory } from "@/components/office-directory";
import { workspaceProfile } from "@/lib/workspace-profile";

export default async function Office() {
  const { scope } = await workspaceProfile();
  return <OfficeDirectory scoped={!!scope?.entity} />;
}
