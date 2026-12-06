import { notFound } from "next/navigation";
import { ModulePreview } from "@/components/module-preview";
import { isModule } from "@/lib/workspace-modules";

export default async function Explore({ params, searchParams }: { params: Promise<{ module: string }>; searchParams: Promise<{ workspace?: string }> }) {
  const { module } = await params;
  if (!isModule(module) || module === "office") notFound();
  const { workspace } = await searchParams;
  return <ModulePreview module={module} unavailable={workspace === "unavailable"} />;
}
