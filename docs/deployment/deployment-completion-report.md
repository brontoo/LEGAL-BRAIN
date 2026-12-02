# Release synchronization and hosted deployment status

## Current hosting decision

The owner designated the existing Mumbai LEGAL-BRAIN Supabase project as the authoritative repository and cancelled replacement database provisioning. The [database inventory and reconciliation](database-configuration.md) records the authenticated catalog, the preservation baseline, and the locally rehearsed additive candidate. A recoverable backup is the next gate. Supabase listed no physical backups and PITR was disabled. The audit applied no hosted migrations, changed no corpus records, and created no Auth accounts. Hosted legal-source integration, permission enforcement, backend operation, worker processing and end-to-end acceptance are pending.

The release branch has a verified Git-triggered protected Preview. Vercel marked `dpl_p1gxvFNPrPhNvmR7Eg35t7zffoBF` Ready at `ff483240e5a1209a16becef65796f7a0d77859ff` on Node 26.x. The Preview responds with a Vercel sign-in redirect for unauthenticated visitors. Required Preview service variables still depend on qualified database roles and backend hosting. The production deployment stays on `main`. [Protected Preview](https://legal-brain-2742at3z0-elavukatoo-7058s-projects.vercel.app)

The existing Fly app currently shows two stopped 1 GiB Tokyo machines with no configured worker, health checks or storage volumes. Its service compatibility and billing readiness are unverified. Separate Singapore web and worker apps let the two processes receive different database credentials and avoid changing the existing service. Estimated 30-day continuous compute is USD 32.24 for a 4 GiB web machine and USD 4.69 for a 512 MiB worker, or USD 36.93 together before usage and tax. No additional Supabase project is required. Backup plan, capacity, and storage costs on the existing project remain to be confirmed. The separate Fly apps require budget approval. [Fly rates](https://docs.fly.io/about/pricing) · [Supabase backups](https://supabase.com/docs/guides/platform/backups)

## December 3 authenticated Windows audit

| Boundary | Verified result |
| --- | --- |
| GitHub | Local and remote `release/vercel-integration` matched `b2e0dcfc4ca0d280fbe8ed83a42ecb839b922aa6` at audit start. The change from `fcd0445b9dbaa085afc6a2ea9858bd28e500ef5a` was documentation-only. |
| Vercel Preview | `dpl_5tRW573i5v3KsKxdgnET4trFpNMs` was Ready. The deployment API reported `source: git` and the exact GitHub branch and SHA above. Node 26.x built successfully. The public request redirected to Vercel sign-in. After Vercel authentication was bypassed for the audit request, `/login` returned HTTP 200 and the application session endpoint returned HTTP 401 without an application session. The CLI-created automation bypass was revoked. |
| Vercel production | `dpl_BS5fZVA4Rsq9htUXnubs3AyS3CGN` was Ready on `main` at `20b09eae38e0a5118f2b8d89045fb399484e3ca1`. The production login returned HTTP 200. |
| Fly.io | The provider reported the existing app deployed with one historical release and two 1 GiB Tokyo machines. The audit found HTTPS redirection, Fly Proxy autostart, zero volumes, zero listed secrets, and no configured health checks or worker. The health request timed out. The app is unqualified for this release. |
| Supabase | Authenticated metadata queries confirmed PostgreSQL 17.11, pgvector availability, and a populated legal corpus. The existing project's published JWKS advertised ES256, compatible with the backend verifier. |

Use the existing protected release branch alias as the Vercel Preview origin after confirming its protection. Keep Node 26.x for qualification. Follow the current preservation and account setup instructions before introducing scoped credentials. Phase 5A remains at its documented handoff.

## Historical Cloud deployment work

GitHub confirmed the Phase 4C and Phase 4D feature branches and the dated recovery reference. The release branch begins from the tested Phase 4D tip and adds audited configuration examples and state records. Earlier phase history is preserved.

The historical Cloud session could not authenticate to Vercel, Fly or Supabase because of its egress restrictions.

The connected local preview uses the actual FastAPI application and scoped synthetic PostgreSQL. Relevant browser and automated evidence is labelled local. The nine existing employee profiles and locally available portrait assets remain preserved. Phase 5A remains at its documented handoff.

## December 3 deployment retry

The selected Cloud instance remained restricted. Requests to the Vercel dashboard and API, Fly Machines API and application health URL, and Supabase Management API returned a proxy CONNECT 403. No Vercel, Fly.io, or Supabase identity was available. GitHub reported a successful GitHub Actions check, an empty deployment list and no commit statuses for `fcd0445b9dbaa085afc6a2ea9858bd28e500ef5a`. GitHub denied access to the webhook listing and did not expose the installation listing to this credential. The native Vercel connection remains unverified.

The owner selected an authenticated local Codex session for the next attempt. The current hosting decision and audit above supersede the Cloud handoff.

[Validation](deployment-validation.md) · [Configuration prerequisites](environment-variables.md) · [Recovery](rollback-procedure.md) · [Machine-readable status](deployment-status.json)
