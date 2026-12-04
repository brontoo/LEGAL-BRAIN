import { notFound } from "next/navigation";
import { ModulePreview } from "@/components/module-preview";
import { isModule } from "@/lib/workspace-modules";

export default async function Explore({ params }: { params: Promise<{ module: string }> }) {
  const { module } = await params;
  if (!isModule(module) || module === "office") notFound();
  return <ModulePreview module={module} />;
}
