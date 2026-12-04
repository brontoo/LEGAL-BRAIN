"use client";

import { createContext, useContext, type ReactNode } from "react";
import { LOCALE_COOKIE, type Locale } from "@/lib/workspace-access";
import type { Words } from "@/lib/workspace-modules";

const Language = createContext<Locale>("ar");

export function WorkspaceLocale({ locale, children }: { locale: Locale; children: ReactNode }) {
  return <Language.Provider value={locale}>{children}</Language.Provider>;
}

export function useWorkspaceLocale() {
  return useContext(Language);
}

export function useWords() {
  const locale = useWorkspaceLocale();
  return (words: Words) => words[locale === "en" ? 0 : 1];
}

export function changeWorkspaceLocale(locale: Locale) {
  document.cookie = `${LOCALE_COOKIE}=${locale}; Max-Age=31536000; Path=/; SameSite=Lax${location.protocol === "https:" ? "; Secure" : ""}`;
  location.reload();
}
