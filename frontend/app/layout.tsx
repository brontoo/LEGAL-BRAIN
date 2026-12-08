import type { Metadata } from "next";
import localFont from "next/font/local";
import { WorkspaceShell } from "@/components/site-nav";
import { WorkspaceLocale } from "@/components/workspace-locale";
import { MotionPreference } from "@/components/motion-preference";
import { DemoNotice } from "@/components/demo-notice";
import { DEMO_MODE } from "@/lib/preview";
import { workspaceProfile } from "@/lib/workspace-profile";
import "./globals.css";
import "./preview.css";
import "./premium.css";
import "./hubs.css";

const amiri = localFont({
  src: [
    { path: "./fonts/amiri/Amiri-Regular.ttf", weight: "400", style: "normal" },
    { path: "./fonts/amiri/Amiri-Bold.ttf", weight: "700", style: "normal" },
  ],
  variable: "--font-amiri",
  display: "swap",
});

const kufi = localFont({
  src: [{ path: "./fonts/noto-kufi-arabic/NotoKufiArabic-Variable.ttf", weight: "100 900", style: "normal" }],
  variable: "--font-kufi",
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "LEGAL BRAIN", template: "%s · LEGAL BRAIN" },
  description: "Bilingual professional workspace for corporate legal departments.",
};

export default async function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  const { locale, profile, scope } = await workspaceProfile();
  const dir = locale === "ar" ? "rtl" : "ltr";
  return <html lang={locale} dir={dir} className={`${amiri.variable} ${kufi.variable}`}>
    <body data-demo={DEMO_MODE?"true":undefined} className="antialiased">
      <WorkspaceLocale locale={locale}>
        <MotionPreference>
          <WorkspaceShell signedIn={!!profile} name={profile?.name} scopeName={scope?.entity?.name} permissions={scope?.organization.permissions??[]}>
            <DemoNotice locale={locale} />
            {children}
          </WorkspaceShell>
        </MotionPreference>
      </WorkspaceLocale>
    </body>
  </html>;
}
