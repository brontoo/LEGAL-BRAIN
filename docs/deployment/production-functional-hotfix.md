# Production functional recovery hotfix — local qualification

Date: 2026-12-08. Status: implemented and locally qualified; **not deployed and not production acceptance**.

The working tree started clean at `5ca2c79019a05a5e4685adf647436285d096294a`. HEAD and the local `origin/main` reference still identify that commit. This checkout is detached; there is no local `main` branch. The existing `release/vercel-integration` branch was preserved. No branch, commit, push, promotion, hosted migration, approval change or corpus operation was performed. The remote branch was not independently refreshed during this task.

## Findings and changes

| Area | Confirmed finding | Implemented behavior |
| --- | --- | --- |
| Conversation lifecycle | The browser generated a UUID for the first message, while the server treats any supplied ID as an existing owner-bound record. That request can correctly fail with `record_unavailable`. | First request omits `session_id`; only a successful server response supplies the ID. IDs are kept in page memory, not shared browser storage. Reload starts a new conversation. Stale/denied/expired/conflicted conversations clear local state without automatically replaying the prompt. |
| Identity and scope | A persistent browser ID could outlive a session or workspace selection. | An opaque context marker changes with session or scope. Chat checks it before sending, before displaying the response, and on returning to the tab. New conversations and cancelled requests cannot accept late results from the previous request. Ownership/RLS and source revalidation remain authoritative. |
| Gateway | Chat had a 60-second upstream timeout, generation had 180 seconds, browsers waited 600 seconds, and the route declared no function duration. All transport exceptions became the same 502. | Legal upstream budget 270 seconds; function `maxDuration=300`; chat/workspace browser budget 310 seconds. Ordinary upstream calls remain 60 seconds; identity and health checks remain short. 504 timeout, 502 network failure, 499 cancellation and backend HTTP failures remain distinct. JSON body failures and interrupted SSE streams are handled. |
| Provider execution | Model calls had zero recovery; the endpoint hid the cause behind `generation_unavailable`. The supplied `GoogleAPIError` does not establish its underlying HTTP status. | Sanitized logs preserve outer/cause categories, available provider status, stage, request UUID, elapsed duration and attempt. One retry only for 429/500/502/503/504; no retry for terminal authorization/configuration errors, unknown errors or ambiguous network/timeouts. Retry-After is honored if at most five seconds; longer/invalid values fail closed. Access is rechecked before each attempt. |
| Bounds and duplicates | Retrying the graph or resending after an ambiguous failure could duplicate work. | Retry only the failed non-streamed model invocation, never the graph or completed tools. SDK retries remain disabled. Existing recursion limit 12 remains; a shared 240-second model-execution budget stops new 30-second calls that cannot fit. Truncated/blocked model output is not accepted as complete. Browser synchronous admission prevents double Enter; a bounded, scope-bound process-local digest guard rejects active/recent duplicates with 429 and Retry-After 30. |
| Attribution | Extraction treated sufficiently long prose following an article reference as a literal quotation. | Explicit quoted spans, colon-led statutory text and statutory quotation introductions are checked. Ordinary explanatory references are left to the existing article-reference checks. Existing literal citation matching, strict wrong-article rejection and provenance handling are unchanged. |
| Independent review | Exceptions produced both `failed=True` and `clean=True`; chat discarded the review frame. | Failed review is `clean=False/status=failed`; dropped findings make it `incomplete`, not successful evidence for downstream assessment. Chat preserves the existing three-element collector contract while carrying review metadata, exposes top-level review/readiness fields, and displays review findings separately from literal citations and attribution. Readiness remains `human_review_required`. Older citation payload shapes remain accepted. |

Gemini remains `gemini-3.8-flash` with the existing environment selection. No alternative model, E5 activation, live Drive connection, new infrastructure, larger machine, or new database migration was introduced. No identity assets or Character Registry entries changed. Only an authorized human may approve an exact document version.

`citations.py` was inspected and intentionally left unchanged. Its literal-verification and provenance contracts remain covered by the full regression suite and the new original-archive test. The actual database integration also verifies that changing a synthetic approval's digest pin excludes the source, without modifying its original source row.

## Exact changed files

Modified:

- `attribution.py`
- `enterprise/ingress.py`
- `frontend/app/api/[...path]/route.ts`
- `frontend/app/chat/page.tsx`
- `frontend/app/workspace/page.tsx`
- `frontend/components/chat-answer.tsx`
- `frontend/components/review-panel.tsx`
- `legal_agent.py`
- `main.py`
- `tests/test_main.py`

Added:

- `chat_execution.py`
- `provider_execution.py`
- `frontend/lib/chat-session.ts`
- `frontend/lib/legal-timeouts.ts`
- `frontend/lib/hotfix.test.cjs`
- `tests/test_production_hotfix.py`
- `scripts/test_chat_hotfix_integration.py`
- `scripts/test_hotfix_browser.py`
- `scripts/run_hotfix_integration.py`
- `scripts/qualify_production_hotfix.sh`
- `scripts/qualify_hotfix_database.sh`
- `docs/deployment/production-functional-hotfix.md`
- `docs/deployment/production-functional-hotfix-validation.json`

The tracked-file diff is 10 files, 235 insertions and 145 deletions. Ordinary `git diff --stat` does not include the added, untracked files listed above. The validation JSON records file hashes and complete added-line counts. Logs are local artifacts under `.venv/hotfix-evidence/`, not release inputs.

## Validation

| Check | Result |
| --- | --- |
| Complete Python regression suite on Linux | 1,600 cases: 1,599 passed; one Git-metadata check skipped in the exported snapshot. |
| Original-checkout module-health suite | All seven passed, including the Git-metadata check skipped above. |
| New provider/attribution/review regressions | 16 cases included in the complete suite; passed. |
| Actual PostgreSQL/FastAPI chat hotfix integration | Four passed: first/follow-up/stale/cross-user/cross-organization; failed generation leaves history unchanged; genuine graph flow over synthetic approved source; digest mismatch exclusion. |
| Existing functional recovery | Five passed. |
| Enterprise foundation | 12 passed. |
| Knowledge Hub / owned archive / administration | 7 / 2 / 8 passed. |
| Drafting studio / contracts / litigation | 9 / 13 / 13 passed. |
| Mail / governance / legal operations | 14 / 12 / 10 passed. |
| Document parser, including local Arabic OCR | Six passed. |
| Total database/integration/parser cases | 115 passed across 13 modules. |
| Frontend executable regressions | Ten passed, including actual gateway invocation, response-body failure and SSE interruption. |
| Chrome against the production build | Passed first/follow-up/new/stale/expired/scope-change, double Enter, review failure messaging, office/workspace navigation. Synthetic local transport only. |
| Frontend lint / TypeScript / production build | Passed. Build manifest contains `maxDuration: 300` for `/api/[...path]`. |
| Whitespace check | `git diff --check` passed. |

The Linux fixture uses the committed baseline plus the local source overlay, with checkout CRLF restored to canonical LF. Frozen benchmark files were not edited. This resolves Windows byte-hash, symlink and Unix-permission differences without weakening assertions. PostgreSQL databases are fresh private Unix-socket fixtures and are stopped after each module. The integration runner uses real FastAPI, PostgreSQL, LangGraph and the pinned Gemini client; model responses/external transports are controlled by the tests. E5 construction raises immediately in that runner. No hosted data is used as a fixture.

Reproduce on a prepared Linux machine (PostgreSQL 18 + pgvector, Python venv, Tesseract Arabic/English): `bash scripts/qualify_production_hotfix.sh`. This creates a temporary snapshot and environment and runs the suites. Frontend: `npm ci`, `npm run lint`, `node --test lib/hotfix.test.cjs`, `npx tsc --noEmit`, `npm run build`. The browser script additionally needs Python Playwright and local Chrome: `python scripts/test_hotfix_browser.py`.

## Remaining limits and release gates

1. The exact two Article 9 prose passages were not supplied or found in this task. The two regression cases reproduce the reported *patterns*, not the exact hosted wording. Add those sanitized passages and confirm their outcomes before closing that production finding.
2. The underlying cause/status of the observed hosted GoogleAPIError and 4.53-second 503 remains unproven. New correlated diagnostics support that investigation; synthetic retry tests are not evidence that live Gemini recovered.
3. Duplicate suppression is process-local and bounded, appropriate as a cost guard for the existing web machine. It is not durable exactly-once delivery across processes/restarts. RLS and optimistic append remain the authorization/concurrency boundary. No automatic retry of an entire chat is added.
4. The 240-second budget governs starting model calls; it is not a forceful cancellation of an arbitrary blocking database/SDK thread. Keep the existing provider/database timeouts and deployment capacity bounds. Confirm the existing Vercel project's duration support and Fly/proxy behavior without upgrading infrastructure automatically.
5. Authenticated browser chat with real approved retrieval, exact citation/provenance validation, follow-up, successful independent review and final response delivery must still be demonstrated on the deployed candidate and exact primary domain. Production recovery is **not claimed**.

## Coordinated deployment procedure

Follow [the production runbook](production.md). All steps below are pending operator execution; no promotion was attempted.

1. Refresh authoritative `brontoo/LEGAL-BRAIN` main and compare it with `5ca2c79019a05a5e4685adf647436285d096294a`. Review/integrate this local patch on main and rerun affected qualification if main changed. Record the resulting immutable candidate SHA. Do not deploy a detached/uncommitted tree or create a new provider project.
2. Keep production auto-promotion paused. Record the existing Vercel deployment ID, Fly web/worker image digests and machine revisions, rollback references, database backup checkpoint and the 11-entry hosted migration ledger. This hotfix has **no migration to apply**. Verify the original 25,990 chunks/embeddings and preservation fingerprints read-only.
3. Confirm the existing approval `bf1de18a-6cee-4ac9-8bc3-187187dc3524`, its reviewed 74 members, exact digests, expiry and Gemini model still authorize the intended processing. Preserve the original `public.legal_documents` record `14810` and its genuine digest. Do not broaden the approval or activate E5/Drive.
4. Build the reviewed Fly web image and protected Vercel candidate from the same main SHA. Use the existing FastAPI app `legal-brain-preview-api`, machine `48ee74dc0e5938`, and Vercel project `legal-brain` in `elavukatoo-7058s-projects`. Preserve service sizing, networking, ingress/origin checks, secrets and limits. Check worker compatibility on `legal-brain-private-worker` / `683e761c622628`; retain its pinned revision if unaffected, or qualify its matching image before a coordinated update. Record the actual decision and digest.
5. Release the backward-compatible backend first, then the protected frontend candidate with connected mode and the declared 300-second route duration. Do not alias the primary domain yet. Confirm request UUIDs match gateway/backend records and logs contain only the permitted diagnostic fields.
6. On the protected candidate, use a real authorized enterprise browser session. Verify the first request omits `session_id`, the response returns a server UUID, and a follow-up reuses it. Test explicit new/stale/session-expired/scope-changed behavior and cross-user/organization denials. Confirm genuine retrieval of the approved Article 9 source, exact literal quotation checks, original table/ID/digest, corrected explanatory attribution, independent review completion/findings, final delivery and `human_review_required`. Exercise the existing drafting workspace and office workflow. Controlled failure tests must remain clearly separate from genuine acceptance evidence.
7. Promote only after these gates pass. Verify **https://legal-brain-six.vercel.app/** itself, including public homepage access and authenticated legal operations; repeat the real-source chat/follow-up/review/final-delivery checks. Record primary-domain deployment ID, main SHA, web/worker revisions, migration ledger, source-approval evidence and acceptance results. Do not call a preview URL production recovery.
8. If acceptance fails, leave promotion paused or restore the recorded Vercel alias and Fly image digests. Do not roll back by changing original source data or permissions. Audit branches only after integration; preserve the existing branch, active PRs, checked-out work and rollback checkpoints.

Current production identifiers: baseline SHA and the 11 applied migrations/25,990 chunks are supplied evidence, not newly reverified hosted state. Actual running Fly revisions, Vercel deployment ID and primary-domain acceptance remain **not collected / pending**. Local release candidate SHA: **not yet committed**.
