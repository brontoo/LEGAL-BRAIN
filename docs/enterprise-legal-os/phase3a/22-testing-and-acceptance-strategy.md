# Testing and acceptance strategy

## Git and earlier phases

At start local branch `work` had no tracked, staged or untracked changes. HEAD `57e6cb941241e6c8e2070d7249f307f0d8cd4607` matched remote `main`. Remote inventory had ten heads. A read-only fetch of `new` retrieved the previously unavailable objects without checking it out or updating a tracked branch. The three remote-only commits on `new` (`15c02db`, `41b1a25`, `4ed33af`) touch Octopus deployment configuration. Main has 14 commits outside that branch. The Fly, preview and improved-loop tips are ancestors. No merge or push occurred.

| Phase | Included commit | Verified boundary and prior evidence |
|---|---|---|
| Legal Skills | `89e5f7f` | Five packaged applicability-filtered skills; option off by default. [Report](../../skills-phase1-report.md) |
| Stabilization | `94d7107`, `8b1a188` | Compatibility, production token guard and offline bilingual coverage; proof scope remains engineering. [Report](../../skills-phase1-5-report.md) |
| Hybrid retrieval | `8aecd97` | Default-off search and rollback SQL tracked; configured live schema remains unknown. [Report](../../phase2a-completion-report.md) |
| Clause intelligence | `a481462` | Default-off bounded text analysis, source spans and model assistance policy. [Report](../../phase2b-completion-report.md) |
| Semantic role | `81f34ab` | Default-off role v2 and distinct bilingual benchmarks. [Report](../../phase2c-completion-report.md) |
| Precision and independent review | `058f5a5` | Precision inside role v2, revised evaluation integrity and unresolved live gates. Historical 1,584 means that run only. [Report](../../phase2d-completion-report.md) |
| Preview | `2b46532` via `8a723b2` | Isolated demo flags and browser fixture paths. [Report](../../platform-live-preview.md) |

## Current executions

| Check | Command and scope | Result |
|---|---|---|
| Python offline regression | Repository root, `TMPDIR=/var/tmp python3.12 -m unittest discover -s tests -t . -v` with approved temporary path outside sandbox Git markers | **PASS** 1,584 ran in 12.191 s. Unit logic plus fake FastAPI/model/storage paths where harness uses stubs. Zero failures and skips reported. |
| Installed-stack full discovery | Current phase avoided invoking vendor-dependent office imports as part of full discovery. Prior onboarding run at this SHA recorded two failures with project Python, one for Swarmmy proposal calls on import and one for stub Pydantic's missing ConfigDict during smart_office import. | **NOT_RUN in Phase 3A** for full installed environment. The above system Python run is fresh. |
| Phase 2D isolated HTTP | `PYTHONPATH=. .venv/bin/python scripts/phase2d_http_validation.py --output "$result_dir/results.json"` with a new temporary directory | **PASS** real FastAPI/Pydantic transport, 32 feature configurations, 100 serial checks and 40 concurrent requests (37 HTTP 200, 3 expected 429). Harness reports no actual model or DB calls. Fixture review parse messages exercised handling paths. p95 10.84 ms applies only to this local run. |
| Frontend lint and contract | In frontend, `npm run lint` and `node app/workspace/generate-inputs.check.mjs` | **PASS**, 45/45 input contracts. Node reported module-type warning. |
| Frontend builds | In frontend, `NEXT_TELEMETRY_DISABLED=1 NEXT_PUBLIC_LEGAL_BRAIN_DEMO=true npm run build`, repeated with flag false for ordinary mode | **PASS** both full production builds and TypeScript. |
| Isolated demo browser | Start built demo with `NEXT_PUBLIC_LEGAL_BRAIN_DEMO=true BACKEND_URL=http://127.0.0.1:4011 npm run start -- --hostname 127.0.0.1 --port 4012`. From root run `python3.12 scripts/validate_platform_preview.py --url http://127.0.0.1:4012 --output "$smoke_dir/results" --local-canary`. | **PASS** 10 route/viewport checks and refreshes, fixed chat/draft/library interactions, 30 denied fixture operations, two fixed responses, filters and zero upstream calls. Initial 4010 start failed because onboarding demo already occupied the port; validation used 4012. |
| Ordinary browser UX | Start ordinary build via `NEXT_PUBLIC_LEGAL_BRAIN_DEMO=false npm run start -- --hostname 127.0.0.1 --port 4013`. From root run `python3.12 scripts/smoke_frontend_acceptance.py --base-url http://127.0.0.1:4013`. | **PASS** Arabic/RTL, local fonts, preference hydration, panels, mobile controls and draft/revision UX. Browser intercepts use fictional upstream responses. |
| Real integrations and independent judgments | Live Gemini/Supabase/E5, private Drive, Gmail/Graph, deployed ingress/disaster drill, native Word interoperability, bilingual lawyer study, enterprise WCAG | **BLOCKED / NOT_RUN**. Require separately approved credentials, fixtures, deployments, rights, policy or independent reviewers. |
| Database execution | Source review of schema, forward and rollback migrations and policy | **NOT_RUN**, zero database migrations or live records touched. |

Other commands were nonmutating Git worktree and ref inspection (`status`, `rev-parse`, `log`, `ls-remote`, `merge-base`, `show`, `diff`, `ls-files`), with the single no-write-FETCH_HEAD fetch noted above. Research commands are in [the source index](23-research-evidence-and-source-index.md). Deliverables were authored using shell and Python data/table serialization. Static validation confirmed 30 files, 282 existing local paths and line anchors, 94 pinned upstream source anchors, four JSON artifacts, and 13 structurally checked Mermaid blocks. Mermaid rendering was not exercised. After browser validation the two new local servers were stopped, the demo build was restored, and the existing demo process returned its expected health response. No test content was changed.

## Prospective acceptance

Before any connected pilot, require independent review of all actor × organization × entity × matter × document × action scopes for browser, BFF, direct backend, jobs, database, retrieval/cache, export and signed URLs. Use two organizations including users with overlapping roles, guests and revocation. Measure empty/unknown states and forbidden upstream attempts. Confirm owner-approved revocation, deadlines, restoration and incident handling under injected failures. Audit accuracy separately for bilingual search and verifications with preserved source spans, dated law, hard negatives, severe errors and blinded lawyer outcomes. Test draft and DOCX golden round-trips, representative assistive technology and ordinary/RTL/LTR workflows. Define SLA and release thresholds with the data, security and legal owners. No favorable demo or mock result waives these gates. [Phase 3B acceptance slices](21-phase3b-implementation-specification.md)
