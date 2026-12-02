# Release synchronization and hosted deployment status

## December 3 authenticated Windows audit

| Boundary | Verified result |
| --- | --- |
| GitHub | Local and remote `release/vercel-integration` matched `b2e0dcfc4ca0d280fbe8ed83a42ecb839b922aa6` at audit start. The change from `fcd0445b9dbaa085afc6a2ea9858bd28e500ef5a` was documentation-only. |
| Vercel Preview | `dpl_5tRW573i5v3KsKxdgnET4trFpNMs` was Ready. The deployment API reported `source: git` and the exact GitHub branch and SHA above. Node 26.x built successfully. The public request redirected to Vercel sign-in. After Vercel authentication was bypassed for the audit request, `/login` returned HTTP 200 and the application session endpoint returned HTTP 401 without an application session. The CLI-created automation bypass was revoked. |
| Vercel production | `dpl_BS5fZVA4Rsq9htUXnubs3AyS3CGN` was Ready on `main` at `20b09eae38e0a5118f2b8d89045fb399484e3ca1`. The production login returned HTTP 200. |
| Fly.io | The provider reported the existing app deployed with one historical release and two 1 GiB Tokyo machines. The audit found HTTPS redirection, Fly Proxy autostart, zero volumes, zero listed secrets, and no configured health checks or worker. The health request timed out. The app is unqualified for this release. |
| Supabase | Authenticated metadata queries confirmed PostgreSQL 17.11, pgvector availability, and a populated legacy database with unverified provenance. This database is excluded from the synthetic evaluation. The existing project's published JWKS advertised ES256, compatible with the backend verifier. |

Reuse the existing Vercel project and protected release branch alias for the frontend. The required Preview variables are pending an isolated backend and database. Confirm the branch alias stays protected and configure the exact alias origin for mutation requests. Keep Node 26.x for qualification because the deployed build succeeded.

The proposed isolated deployment uses a Mumbai Supabase project and separate Singapore Fly apps for a 4 GiB web machine and a 512 MiB worker. Public rates for 30 continuous days are USD 32.24 and 4.69 for the Fly machines. Micro compute is USD 0.01344/hour, or USD 9.68 for 720 hours when incremental to an existing paid organization with its compute credit consumed. A separate Pro organization starts at USD 25 with an included compute credit. Estimated incremental fixed cost is USD 46.60 or USD 61.93 respectively, before traffic, build usage, tax and overages. Singapore is available on Fly and is a candidate for lower database latency than Tokyo. Measure latency on the approved target. [Fly rates](https://docs.fly.io/about/pricing) · [Supabase compute](https://supabase.com/docs/guides/platform/manage-your-usage/compute) · [Vercel plan](https://vercel.com/docs/plans/pro-plan)

### Isolated database and runtime

Use the fixture's order on a confirmed synthetic target, applying `schema.sql`, `phase2a_hybrid_retrieval.sql`, `phase3b_enterprise.sql`, `phase3c_knowledge.sql`, `phase3d_studio.sql`, `phase4a_contracts.sql`, `phase4b_litigation.sql`, `phase4c_mail.sql`, and `phase4d_workpapers_governance.sql`. Use a controlled operator connection with TLS verification and stop on the first SQL error. Pin the bootstrap search path to include `public` and the approved extension schema. Check managed default grants and schema ownership before applying SQL. Record each applied file and its digest. Take a recoverable database backup before adding user records and verify restore to a separate synthetic target before reporting recovery readiness. Phase 3B restricts the legacy tables, and later migrations bind private content to scoped document versions in PostgreSQL.

Use separate non-inheriting runtime and worker logins with only their respective group memberships. The runtime uses `SET LOCAL ROLE` inside scoped transactions. Keep the worker database credential in the worker app's secret store. Run `python -m enterprise.worker --serve` on a single private Fly Machine with restart policy `always`. Use a verified worker lease to test expiry, retry, stale completion, authorization revocation and duplicate scheduling. Keep hosted knowledge sync and external integrations disabled.

Provision authorized evaluation accounts in the isolated Supabase Auth dashboard with provider-managed credentials. Map each immutable Auth user ID and exact HTTPS issuer to the application's user record, then seed only approved synthetic organizations, entities and memberships. Verify the isolated issuer advertises ES256 or RS256 and test each identity through the protected Preview.

Full-stack deployment, hosted login, scoped workflows, E5 resource qualification, worker processing and end-to-end evidence are pending isolated hosting approval and execution. Phase 5A remains at its documented handoff.

## Historical Cloud deployment work

GitHub confirmed the Phase 4C and Phase 4D feature branches and the dated recovery reference. The release branch begins from the tested Phase 4D tip and adds audited configuration examples and state records. Earlier phase history is preserved.

The Vercel deployment is blocked. The Cloud proxy denied the Vercel dashboard and API, and the environment has no Vercel identity. There is no verified project ID, deployment ID, hosted application URL or automatic Preview configuration. The Fly backend and hosted Supabase configuration are also unverified.

The connected local preview uses the actual FastAPI application and scoped synthetic PostgreSQL. Relevant browser and automated evidence is labelled local. The nine existing employee profiles and locally available portrait assets remain preserved. Phase 5A remains at its documented handoff.

## December 3 deployment retry

The selected Cloud instance remained restricted. Requests to the Vercel dashboard and API, Fly Machines API and application health URL, and Supabase Management API returned a proxy CONNECT 403. No Vercel, Fly.io, or Supabase identity was available. GitHub reported a successful GitHub Actions check, an empty deployment list and no commit statuses for `fcd0445b9dbaa085afc6a2ea9858bd28e500ef5a`. GitHub denied access to the webhook listing and did not expose the installation listing to this credential. The native Vercel connection remains unverified.

The owner selected an authorized local Codex session for the next deployment attempt. This Cloud thread has no local executor attached. Use that session with official provider sign-in under `elavukatoo-7058s-projects` and the approved synthetic backend and database settings. Deployment, automatic Git builds, synthetic Supabase migrations, hosted authentication, and hosted browser evidence remain blocked. The retry did not create a project, change a remote service, allocate paid resources, or enable external integrations.

[Validation](deployment-validation.md) · [Configuration prerequisites](environment-variables.md) · [Recovery](rollback-procedure.md) · [Machine-readable status](deployment-status.json)
