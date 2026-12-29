import { redirect } from "next/navigation";
import { DEMO_MODE } from "@/lib/preview";
import { FilesIndex } from "./files-index";
import "./files.css";

export default function FilesPage() {
  if (DEMO_MODE) redirect("/");
  return <FilesIndex />;
}
