import type { Profile } from "./enterprise-server";

export type Locale = "ar" | "en";
export const LOCALE_COOKIE = "lb_locale";

export function resolveScope(profile: Profile, saved = "") {
  const [orgId, entityId, matterId] = saved.split(".");
  const selected = profile.organizations.find(org => org.id === orgId);
  const organization = selected ?? (profile.organizations.length === 1 ? profile.organizations[0] : undefined);
  if (!organization) return undefined;
  const entity = organization.entities.find(row => row.id === entityId) ??
    (organization.entities.length === 1 ? organization.entities[0] : undefined);
  const matter = selected && entityId === entity?.id && matterId ? matterId : undefined;
  return { organization, entity, matter };
}
