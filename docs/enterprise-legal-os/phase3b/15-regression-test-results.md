# Regression test results

Baseline and final historical offline suite runs are recorded in the completion report. Updated transport contract assertions cover byte-preserving bounded forwarding, cookie-derived user identity, nested routes and production fail-closed configuration. Direct unit tests for old engine interfaces continue to use the historical test fakes. The authenticated suite covers the 32 legal feature-flag configurations using the new security boundary, real SQL, and controlled model outputs. It supersedes the shared-token-only HTTP test harness for enterprise routes.

Actual Gemini, production archive contents, external OAuth and enterprise SSO were not exercised. Previously reported office-module import behavior is investigated in [baseline](01-implementation-baseline.md). See [machine-readable outcomes](security-test-results.json).

## Executed commands and results

- `TMPDIR=/var/tmp python3.12 -m unittest discover -s tests -t . -v` passed 1,584 tests with zero failures or skips. The temp override avoids protected Git markers in the cloud sandbox. The intermediate run reported five expected stale-contract/wiring failures. After updating the production guard and assertions for the approved contract, the full suite passed.
- `PHASE3B_TEST_SOCKET=<private fixture socket> PYTHONPATH=. .venv/bin/python scripts/test_enterprise_foundation.py -v` passed 12 tests with zero failures or skips, including the 32 authenticated flag cases. The test driver requires a fresh local Unix-socket database.
- Frontend `npm run lint`, `node app/workspace/generate-inputs.check.mjs` (45 checks), and the ordinary `npm run build` passed. The build includes TypeScript.
- Chromium `scripts/smoke_enterprise_browser.py` passed using a synthetic local identity provider, real backend and disposable PostgreSQL. `scripts/smoke_frontend_acceptance.py --enterprise-fixture` passed using real local login/scope and fictional legal API responses for navigation, Arabic layout, library control hydration, SSE and correction UX.
- Quarantine SQL was executed against the disposable fixture DB. It withdrew schema usage from both roles, retained document row counts and preserved anonymous legacy RPC denial when scoped schema privileges were restored.
- The isolated demo browser smoke passed all 10 route/viewport combinations, 30 denied API operations, two sample responses and zero upstream calls. Direct demo-mode requests to enterprise login and documents returned 403. An initial 405 on an unsupported HTTP verb was resolved by restoring the isolated demo's explicit denial response while keeping the connected verb registry closed.
