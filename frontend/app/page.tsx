import type { Metadata } from "next";
import { LandingPage } from "@/components/landing/landing";

export const metadata: Metadata = {
  title: { absolute: "LEGAL BRAIN — مساحة عمل قانونية عربية" },
  description:
    "مساحة عمل قانونية عربية تجمع المساعد والصياغة ومركز المعرفة والعقود والتقاضي والعمليات، مع استشهادات مرتبطة بالمصادر وموافقة بشرية على الإصدار.",
};

export default function Home() {
  return <LandingPage />;
}
