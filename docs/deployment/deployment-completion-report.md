# Release synchronization and hosted deployment status

GitHub confirmed the Phase 4C and Phase 4D feature branches and the dated recovery reference. The release branch begins from the tested Phase 4D tip and adds audited configuration examples and state records. Earlier phase history is preserved.

The Vercel deployment is blocked. The Cloud proxy denied the Vercel dashboard and API, and the environment has no Vercel identity. There is no verified project ID, deployment ID, hosted application URL or automatic Preview configuration. The Fly backend and hosted Supabase configuration are also unverified.

The connected local preview uses the actual FastAPI application and scoped synthetic PostgreSQL. Relevant browser and automated evidence is labelled local. The nine existing employee profiles and locally available portrait assets remain preserved. Phase 5A remains at its documented handoff.

[Validation](deployment-validation.md) · [Configuration prerequisites](environment-variables.md) · [Recovery](rollback-procedure.md) · [Machine-readable status](deployment-status.json)
