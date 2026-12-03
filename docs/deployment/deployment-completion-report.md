# Release synchronization and hosted deployment status

## Current hosting decision

### Protected activation

The stable Vercel release alias is connected to the live Singapore FastAPI service. Git-triggered Preview deployment `dpl_37EeMcJQVTELAdnQdTmWU9DbnoeA` was Ready at `361c58500209129f981353486746180edb49438e` with the branch-only backend URL, exact origin, ingress secret and demo flag. The owner Supabase identity is bound to its evaluation entity with an active advisor membership. [Open the protected Preview](https://legal-brain-git-release-vercel-2ff3b5-elavukatoo-7058s-projects.vercel.app/login)

Singapore Fly web Machine `48ee74dc0e5938` passed HTTPS liveness and rejected an unauthenticated session request. Private worker Machine `683e761c622628` runs `python -m enterprise.worker --serve` with an always restart policy and no public service. A synthetic document integrity job submitted through the authenticated application API completed on the first attempt. A repeated idempotency key returned the same job. The authenticated backend returned scoped results for the Knowledge Hub, Studio, Contracts, Litigation, Mail, Workpapers and Corporate Affairs. The synthetic confidential export matched its version, a cross-organization request was rejected, and logout invalidated the session. [Backend health](https://legal-brain-preview-api.fly.dev/health)

Headless Chrome verified the protected browser sign-in, scope selection, navigation to all eight application areas, and logout. The app issued a Secure, HttpOnly, SameSite=Strict cookie. The hosted registry returned all nine roles, and five hosted original portraits matched their checked-in bytes. Scoped research, outlining, opposing review, language review, internal quality checks, and Corporate Records Officer review returned real office results in the synthetic QA scope. Studio PDF and DOCX review exports passed. The temporary branch share link used for testing was revoked.

The owner approved a USD 40 incremental provisioning cap before variable usage and tax. Current Singapore machine rates total USD 36.93 for 30 continuous days, with one 4 GiB web VM and one 512 MiB worker. One web machine stays warm for sign-in. The legacy Fly service and Vercel production branch were preserved. [Fly pricing](https://docs.fly.io/about/pricing)

## Corpus containment and owner access

The authorized containment closed direct Supabase Data API access to six legacy tables and execution of eight search RPCs for public and general signed-in roles. Live HTTPS probes returned 401 for anonymous callers and 403 for a signed-in identity on all six tables and all eight RPCs. The existing service role returned 200 on six zero-row table probes and seven zero-result RPC probes. The database catalog confirmed retained service-role execution on all eight RPCs, including `archive_overview`. No dependent views or custom corpus triggers were found. Provider request history had limited retention. External clients using generic public credentials require a separately scoped replacement before they can resume corpus access.

Before and after containment and publication, the six original table fingerprints matched. All 25,990 original chunks, their embeddings, two draft revisions, and five valid HNSW indexes were preserved. The read-only cosine search plan used `legal_documents_embedding_idx`.

The owner's Knowledge Hub scope contains two source documents and four provisions, drawn from the existing legal corpus. They cover Commercial Companies Articles 6–7 and Labour Relations Articles 20–21. Each provision preserves its original table-qualified record, exact text, and official reference. The publication covers those provisions and has no independent legal opinion on currency or applicability. [Commercial Companies official text](https://uaelegislation.gov.ae/ar/legislations/1542/download#page=5) · [Labour Relations official text](https://www.uaelegislation.gov.ae/ar/legislations/1541/download#page=14)

Hosted FastAPI verification used a temporary reader with an explicit grant to the two reviewed public documents. Arabic searches for corporate governance and weekly rest returned the original records `public.legal_documents:12658` and `public.legal_documents:14822`. The English keyword search “weekly rest” returned the same labour provision. Browsing returned all four reviewed passages. Grouped document details, exact passage evidence, and citation verification returned HTTP 200. The citation resolved to the original table and record, and the librarian's delegated research returned that same approved authority under the reader's scope. The direct document request returned 404 before the grant and after its revocation. The signed-out session returned 401. The temporary reader was retired.

Vercel recorded the Git-triggered corpus activation commit `1966066f355c615e12428cb90ccdf91e93a280d6` as Ready in deployment `dpl_BCx9ku2sLWawtvvBhNv8HdEj5pmd`. The stable Preview alias resolved to that deployment and redirected anonymous requests to deployment protection. [Protected branch Preview](https://legal-brain-git-release-vercel-2ff3b5-elavukatoo-7058s-projects.vercel.app/login)

The private review queue covers 3,057 proposed source groups across the 25,990 original chunks. Judicial provenance, internal access grants, and confidential sources remain subject to human review. Legacy embedding compatibility with E5 remains unverified. Confidential corpus material was excluded from this public-authority publication and from external model calls.

### Initial build and recovery

The existing Mumbai LEGAL-BRAIN Supabase project is the authoritative repository. A verified TLS PostgreSQL connection produced an EFS-encrypted custom archive and a separate role definitions export. A local encrypted PostgreSQL 17 recovery restored all six public tables and five valid HNSW indexes. The recovered rows matched the source IDs, contents and vectors. Supabase still lists no physical backups and PITR is disabled. Keep the owner-controlled encrypted archive and recovery key outside the workspace. [Database inventory and reconciliation](database-configuration.md)

The additive Phase 3B–4D candidate committed in the private schema as migration `ae35a4ae95117cd26962f2faf9231750ea9292a58897a6a21adc65b765356037`, creating 73 tables including the migration ledger. A post-commit read-only check matched all six table fingerprints and their 25,992 rows. Separate restricted application and worker logins connected with verified TLS. Both lack direct corpus table access. Only the worker can execute the job claim operation. A read-only smoke test of the existing vector RPC found an exact match without returning any legal source contents. Retrieval within the application still requires approved source mappings and verified citations.

The release branch has a verified Git-triggered protected Preview. Vercel marked `dpl_7YuegHJTMAYgJPxQefoPDxtCwcmj` Ready at `a98a5466340cc9aabfb1e6ce7ae7557bc7da9f02` on Node 26.x. The protected branch origin, demo flag and ingress secret are set on `release/vercel-integration`. Configure `BACKEND_URL` after the actual FastAPI endpoint passes HTTPS and access checks. The production deployment stays on `main`. [Protected branch Preview](https://legal-brain-git-release-vercel-2ff3b5-elavukatoo-7058s-projects.vercel.app)

Fly Depot built the real FastAPI image from `a98a5466340cc9aabfb1e6ce7ae7557bc7da9f02` and pushed `registry.fly.io/legal-brain:release-a98a5466340c` with digest `sha256:575cc002d709d16fdeeaa1da000ce859cdfc2da204b2fbc421cca60a0d2bdd35`. The existing Fly app is suspended and still has two stopped 1 GiB Tokyo machines. Backend app credentials and the database CA are staged in Fly. Activation depends on Fly resuming service and approval for qualified machine capacity. Estimated 30-day continuous compute for separate Singapore web and worker apps is USD 36.93 before usage and tax. [Fly rates](https://docs.fly.io/about/pricing)

A separate Depot smoke run loaded the pinned image and passed FastAPI liveness and unauthorized session rejection, verified Arabic and English Tesseract packs, generated PDF, DOCX and XLSX files, and ran 1,024-dimensional E5 inference on synthetic Arabic and English text. Peak process RSS was 2,175 MiB. The existing 1 GiB machines cannot run the measured inference workload. The real one-shot worker also connected from Windows to the hosted PostgreSQL queue with its own verified TLS credential and returned idle. Fly runtime and scheduled job execution remain unverified.

The owner uses the confirmed Supabase Auth email and password after Vercel signs them into the protected Preview. The [owner activation script](../../scripts/activate_hosted_evaluation_owner.sql) records how the scoped membership was created. The stable release alias is the configured sign-in origin.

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
