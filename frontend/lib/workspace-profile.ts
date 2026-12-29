import { cache } from "react";
import { cookies } from "next/headers";
import { DEMO_MODE } from "./preview";
import { SCOPE_COOKIE, SESSION_COOKIE, sessionToken, upstreamSession, type Profile } from "./enterprise-server";
import { LOCALE_COOKIE, resolveScope, type Locale } from "./workspace-access";
import { readSession, rememberSession } from "./session-cache";

export const workspaceProfile = cache(async () => {
  const jar = await cookies();
  const locale: Locale = jar.get(LOCALE_COOKIE)?.value === "en" ? "en" : "ar";
  const token = jar.get(SESSION_COOKIE)?.value ?? "";
  let profile: Profile | undefined;
  if (!DEMO_MODE && sessionToken.test(token)) {
    // The proxy already verified this token; reuse its answer for a minute
    // instead of paying another ~6s round trip on every page render.
    const cached = readSession(token);
    if (cached) profile = cached;
    else {
      const response = await upstreamSession(token).catch(() => null);
      if (response?.ok) {
        const fresh = (await response.json()) as Profile;
        profile = fresh;
        rememberSession(token, fresh);
      }
    }
  }
  const scope = profile ? resolveScope(profile, jar.get(SCOPE_COOKIE)?.value) : undefined;
  return { locale, profile, scope };
});
