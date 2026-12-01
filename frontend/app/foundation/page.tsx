import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { DEMO_MODE } from "@/lib/preview";
import { Profile, SCOPE_COOKIE, SESSION_COOKIE, sessionToken, upstreamSession } from "@/lib/enterprise-server";
import { Foundation } from "./workspace";
import "./foundation.css";

export default async function FoundationPage() {
  if (DEMO_MODE) redirect("/");
  const jar = await cookies();
  const token = jar.get(SESSION_COOKIE)?.value ?? "";
  if (!sessionToken.test(token)) redirect("/login");
  const response = await upstreamSession(token).catch(() => null);
  if (!response?.ok) redirect("/login");
  const profile: Profile = await response.json();
  const [organization, entity] = jar.get(SCOPE_COOKIE)?.value.split(".") ?? [];
  return <Foundation profile={profile} selectedOrganization={organization} selectedEntity={entity} />;
}
