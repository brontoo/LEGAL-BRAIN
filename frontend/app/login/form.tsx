"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useWorkspaceLocale } from "@/components/workspace-locale";
import { isModule } from "@/lib/workspace-modules";
import { ACCOUNT_HINT, emailLooksValid, loginProblem, type LoginProblem } from "@/lib/login-feedback";
import "@/app/foundation/foundation.css";

export default function LoginForm() {
  const [english, setEnglish] = useState(useWorkspaceLocale() === "en");
  const [problem, setProblem] = useState<LoginProblem | null>(null);
  const [busy, setBusy] = useState(false);
  const t = (ar: string, en: string) => english ? en : ar;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setProblem(null);
    const fields = new FormData(event.currentTarget);
    const email = String(fields.get("email") ?? "").trim();
    const password = String(fields.get("password") ?? "");
    if (!email) {
      setProblem("missing_email");
      return;
    }
    if (!emailLooksValid(email)) {
      setProblem("malformed_email");
      return;
    }
    setBusy(true);
    try {
      const response = await fetch("/api/enterprise/login", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      if (!response.ok) {
        setProblem(loginProblem(response.status));
        setBusy(false);
        return;
      }
      const {scope_ready} = await response.json();
      const requested = new URL(location.href).searchParams.get("next") ?? "/";
      const destination = new URL(requested, location.origin);
      const allowed = destination.origin === location.origin && (destination.pathname === "/" ||
        destination.pathname === "/foundation" || isModule(destination.pathname.slice(1)));
      window.location.replace(scope_ready && allowed ? destination.pathname + destination.search : "/foundation");
    } catch {
      setProblem("service");
      setBusy(false);
    }
  }

  const message = problem === "missing_email" ? t("اكتب البريد الإلكتروني الأول.", "Enter your email first.")
    : problem === "malformed_email" ? t("اكتب البريد الإلكتروني كامل، مثال: name@gmail.com — مش اسم المستخدم.",
      "Enter the full email address, e.g. name@gmail.com, not a username.")
    : problem === "credentials" ? t("البريد الإلكتروني أو كلمة المرور غير صحيحة. جرّب تاني.",
      "That email or password is not correct. Try again.")
    : problem === "rate" ? t("محاولات دخول كثيرة. استنى دقيقة وجرّب تاني.",
      "Too many attempts. Wait a minute and try again.")
    : problem === "service" ? t("تعذّر الوصول للخدمة دلوقتي. جرّب بعد شوية.",
      "The service is unavailable right now. Try again shortly.")
    : "";

  return (
    <section className="foundation" lang={english ? "en" : "ar"} dir={english ? "ltr" : "rtl"}>
      <div className="foundation-panel">
        <Button variant="outline" onClick={() => setEnglish(!english)}>{t("English", "العربية")}</Button>
        <h1>{t("تسجيل الدخول", "Sign in")}</h1>
        <p>{t("استخدم حسابك في العقل القانوني. لا يلزم تسجيل الدخول للبحث في المصادر العامة.",
          "Use your Legal Brain account. You can search public sources without signing in.")}</p>
        <form onSubmit={submit}>
          <label htmlFor="login-email">{t("البريد الإلكتروني", "Email")}</label>
          <Input id="login-email" name="email" type="text" inputMode="email" dir="ltr" autoComplete="username"
            autoCapitalize="none" autoCorrect="off" spellCheck={false} maxLength={254} />
          <label htmlFor="login-password">{t("كلمة المرور", "Password")}</label>
          <Input id="login-password" name="password" type="password" autoComplete="current-password" maxLength={1024} />
          {message && <p role="alert">{message}</p>}
          {(problem === "credentials" || problem === "malformed_email") &&
            <p className="foundation-hint">{t(`الحساب المسجّل هنا: ${ACCOUNT_HINT}`, `The account registered here: ${ACCOUNT_HINT}`)}</p>}
          <Button type="submit" disabled={busy}>{t("دخول", "Sign in")}</Button>
        </form>
        <Link href="/library" prefetch={false}>{t("العودة إلى مكتبة التشريعات", "Back to the public library")}</Link>
      </div>
    </section>
  );
}
