import { notFound, redirect } from "next/navigation";
import { isModule } from "@/lib/workspace-modules";

/** صفحة المعاينة القديمة — بقيت نسخة مكررة من صفحات الأقسام، فتُحوَّل إليها. */
export default async function Explore({ params }: { params: Promise<{ module: string }> }) {
  const { module } = await params;
  if (!isModule(module) || module === "office") notFound();
  redirect("/" + module);
}
