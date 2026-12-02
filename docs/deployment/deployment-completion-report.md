# Release synchronization and hosted deployment status

GitHub confirmed the Phase 4C and Phase 4D feature branches and the dated recovery reference. The release branch begins from the tested Phase 4D tip and adds audited configuration examples and state records. Earlier phase history is preserved.

The Vercel deployment is blocked. The Cloud proxy denied the Vercel dashboard and API, and the environment has no Vercel identity. There is no verified project ID, deployment ID, hosted application URL or automatic Preview configuration. The Fly backend and hosted Supabase configuration are also unverified.

The connected local preview uses the actual FastAPI application and scoped synthetic PostgreSQL. Relevant browser and automated evidence is labelled local. The nine existing employee profiles and locally available portrait assets remain preserved. Phase 5A remains at its documented handoff.

## December 3 deployment retry

The selected Cloud instance remained restricted. Requests to the Vercel dashboard and API, Fly Machines API and application health URL, and Supabase Management API returned a proxy CONNECT 403. No Vercel, Fly.io, or Supabase identity was available. GitHub reported a successful GitHub Actions check, an empty deployment list and no commit statuses for `fcd0445b9dbaa085afc6a2ea9858bd28e500ef5a`. GitHub denied access to the webhook listing and did not expose the installation listing to this credential. The native Vercel connection remains unverified.

The owner selected an authorized local Codex session for the next deployment attempt. This Cloud thread has no local executor attached. Use that session with official provider sign-in under `elavukatoo-7058s-projects` and the approved synthetic backend and database settings. Deployment, automatic Git builds, synthetic Supabase migrations, hosted authentication, and hosted browser evidence remain blocked. The retry did not create a project, change a remote service, allocate paid resources, or enable external integrations.

[Validation](deployment-validation.md) · [Configuration prerequisites](environment-variables.md) · [Recovery](rollback-procedure.md) · [Machine-readable status](deployment-status.json)
