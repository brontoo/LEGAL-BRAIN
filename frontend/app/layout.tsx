import type { Metadata } from "next";
import { IBM_Plex_Sans_Arabic, Plus_Jakarta_Sans } from "next/font/google";
import localFont from "next/font/local";
import { AppChrome } from "@/components/app-chrome";
import { WorkspaceLocale } from "@/components/workspace-locale";
import { MotionPreference } from "@/components/motion-preference";
import { DEMO_MODE } from "@/lib/preview";
import { workspaceProfile } from "@/lib/workspace-profile";
import "./globals.css";
import "./preview.css";
import "./premium.css";
import "./hubs.css";
import "./landing.css";
import "./theme.css";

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

/*
 * خطوط الصفحة التعريفية: IBM Plex Sans Arabic للعربية، وPlus Jakarta Sans للاتينية.
 * ⚠️ `next/font/google` يطلب الملفات من Google وقت البناء ثم يستضيفها مع التطبيق،
 *    فلا طلب خارجي وقت التشغيل — لكن البناء نفسه يحتاج اتصالاً بالشبكة.
 *    وتبقى `--font-amiri` و`--font-kufi` كما هما لبقية الصفحات.
 */
const plexArabic = IBM_Plex_Sans_Arabic({
  subsets: ["arabic", "latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-plex-arabic",
  display: "swap",
});

const jakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  variable: "--font-jakarta",
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "LEGAL BRAIN", template: "%s · LEGAL BRAIN" },
  description: "Bilingual professional workspace for corporate legal departments.",
};

export default async function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  const { locale, profile, scope } = await workspaceProfile();
  const dir = locale === "ar" ? "rtl" : "ltr";
  return <html lang={locale} dir={dir}
    className={`${amiri.variable} ${kufi.variable} ${plexArabic.variable} ${jakarta.variable}`}>
    <body data-demo={DEMO_MODE?"true":undefined} className="antialiased">
      <WorkspaceLocale locale={locale}>
        <MotionPreference>
          <AppChrome locale={locale} signedIn={!!profile} name={profile?.name}
            scopeName={scope?.entity?.name} permissions={scope?.organization.permissions??[]}>
            {children}
          </AppChrome>
        </MotionPreference>
      </WorkspaceLocale>
    </body>
  </html>;
}
