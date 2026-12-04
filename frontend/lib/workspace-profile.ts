import { cache } from "react";
import { cookies } from "next/headers";
import { DEMO_MODE } from "./preview";
import { SCOPE_COOKIE, SESSION_COOKIE, sessionToken, upstreamSession, type Profile } from "./enterprise-server";
import { LOCALE_COOKIE, resolveScope, type Locale } from "./workspace-access";

export const workspaceProfile = cache(async () => {
  const jar = await cookies();
  const locale: Locale = jar.get(LOCALE_COOKIE)?.value === "en" ? "en" : "ar";
  const token = jar.get(SESSION_COOKIE)?.value ?? "";
  let profile: Profile | undefined;
  if (!DEMO_MODE && sessionToken.test(token)) {
    const response = await upstreamSession(token).catch(() => null);
    if (response?.ok) profile = await response.json();
  }
  const scope = profile ? resolveScope(profile, jar.get(SCOPE_COOKIE)?.value) : undefined;
  return { locale, profile, scope };
});
