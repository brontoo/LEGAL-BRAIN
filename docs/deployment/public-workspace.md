# Connected production workspace and isolated sample mode

The production homepage opens directly without a mandatory initial sign-in screen. Signed-out visitors may inspect module navigation and staff profiles; protected records, model calls and writes require a verified session and entity scope. Production must never serve fictional sample responses.

Production and the exact primary origin select the connected workspace. Local and Preview builds default to connected mode as well. An isolated non-production build may explicitly select `LEGAL_BRAIN_WORKSPACE_MODE=public-demo`; the former `NEXT_PUBLIC_LEGAL_BRAIN_DEMO=true` flag remains a non-production compatibility input. Never add demo mode to production as a fallback.

Set `LEGAL_BRAIN_WORKSPACE_MODE=protected`, `BACKEND_URL`, the exact `LEGAL_BRAIN_APP_ORIGIN`, and the existing server-only `LEGAL_BRAIN_INGRESS_KEY` in the existing Vercel project. Rebuild for the selected environment. Do not disable backend identity, scoped authorization or database RLS. Verify the public homepage, real login, actual scoped results, and anonymous denial. A successful build or /health result does not prove legal search, generation, or live Drive access.

For an isolated local fictional build only, run the existing `scripts/smoke_public_workspace.py` with the explicit demo mode. The connected production release requires separate authenticated functional acceptance with the real authorized corpus and configured model provider. The model and Drive integrations are not activated by this frontend change.

Keep the existing production deployment as rollback evidence; never point the primary domain at a sample build.
