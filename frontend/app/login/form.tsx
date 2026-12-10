"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useWorkspaceLocale } from "@/components/workspace-locale";
import { isModule } from "@/lib/workspace-modules";
import "@/app/foundation/foundation.css";

export default function LoginForm() {
  const [english, setEnglish] = useState(useWorkspaceLocale() === "en");
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);
  const t = (ar: string, en: string) => english ? en : ar;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFailed(false);
    setBusy(true);
    const fields = new FormData(event.currentTarget);
    try {
      const response = await fetch("/api/enterprise/login", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ email: fields.get("email"), password: fields.get("password") }),
      });
      if (!response.ok) throw new Error();
      const {scope_ready} = await response.json();
      const requested = new URL(location.href).searchParams.get("next") ?? "/";
      const destination = new URL(requested, location.origin);
      const allowed = destination.origin === location.origin && (destination.pathname === "/" ||
        destination.pathname === "/foundation" || isModule(destination.pathname.slice(1)));
      window.location.replace(scope_ready && allowed ? destination.pathname + destination.search : "/foundation");
    } catch {
      setFailed(true);
      setBusy(false);
    }
  }

  return (
    <section className="foundation" lang={english ? "en" : "ar"} dir={english ? "ltr" : "rtl"}>
      <div className="foundation-panel">
        <Button variant="outline" onClick={() => setEnglish(!english)}>{t("English", "العربية")}</Button>
        <h1>{t("تسجيل الدخول", "Sign in")}</h1>
        <p>{t("استخدم حسابك في العقل القانوني. لا يلزم تسجيل الدخول للبحث في المصادر العامة.",
          "Use your Legal Brain account. You can search public sources without signing in.")}</p>
        <form onSubmit={submit}>
          <label htmlFor="login-email">{t("البريد الإلكتروني", "Email")}</label>
          <Input id="login-email" name="email" type="email" dir="ltr" autoComplete="username" maxLength={254} required />
          <label htmlFor="login-password">{t("كلمة المرور", "Password")}</label>
          <Input id="login-password" name="password" type="password" autoComplete="current-password" maxLength={1024} required />
          {failed && <p role="alert">{t("تعذّر تسجيل الدخول. تحقّق من بياناتك أو حاول لاحقًا.", "Sign-in failed. Check your credentials or try again later.")}</p>}
          <Button type="submit" disabled={busy}>{t("دخول", "Sign in")}</Button>
        </form>
        <Link href="/library" prefetch={false}>{t("العودة إلى مكتبة التشريعات", "Back to the public library")}</Link>
      </div>
    </section>
  );
}
