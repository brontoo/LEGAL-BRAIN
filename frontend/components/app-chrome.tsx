"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import type { Locale } from "@/lib/workspace-access";
import { DemoNotice } from "./demo-notice";
import { WorkspaceShell } from "./site-nav";

/**
 * إطار التطبيق.
 * ============================================================================
 * ⚠️ الصفحة التعريفية على `/` صفحة تسويقية مستقلة: لها ترويستها و`main` وتذييلها،
 *    فلا تُعرض داخل قائمة مساحة العمل وشريطها العلوي. أمّا بقية المسارات فتبقى
 *    على `WorkspaceShell` نفسه دون أي تغيير في سلوكه.
 *
 * و`usePathname` يعمل هنا لأنه مكوّن عميل، ولا يمسّ أي هوك آخر.
 */
type AppChromeProps = {
  locale: Locale;
  signedIn: boolean;
  name?: string;
  scopeName?: string;
  permissions: string[];
  children: ReactNode;
};

export function AppChrome({ locale, signedIn, name, scopeName, permissions, children }: AppChromeProps) {
  const pathname = usePathname();
  if (pathname === "/") return <>{children}</>;
  return (
    <WorkspaceShell signedIn={signedIn} name={name} scopeName={scopeName} permissions={permissions}>
      <DemoNotice locale={locale} />
      {children}
    </WorkspaceShell>
  );
}
