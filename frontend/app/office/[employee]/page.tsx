import { notFound } from "next/navigation";
import { OfficeDirectory, type Employee } from "@/components/office-directory";
import registry from "@/lib/intelligent-office.json";
import { workspaceProfile } from "@/lib/workspace-profile";

export default async function EmployeeProfile({ params }: { params: Promise<{ employee: string }> }) {
  const { employee } = await params;
  if (!Object.hasOwn(registry, employee)) notFound();
  const { scope } = await workspaceProfile();
  return <OfficeDirectory employee={employee as Employee} scoped={!!scope?.entity}/>;
}
