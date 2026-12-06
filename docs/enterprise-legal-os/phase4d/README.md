# Phase 4D — Legal Workpapers and Corporate Affairs

Use [the completion report](37-phase4d-completion-report.md) for the implemented scope and remaining gates, [the product review](00-integrated-product-ux-review.md) for the Chromium findings, and [the readiness matrix](implementation-status.json) for all statuses.

## Integrated synthetic preview

From the repository root, install this checkout's Python dependencies in an isolated environment and install frontend dependencies with the lock file. Use local PostgreSQL 16 with pgvector, Node compatible with the recorded Next.js version, and the available Chromium binary for the browser checks. The shell below assumes the Python environment is already active.

```bash
export PHASE3B_TEST_SOCKET="$(scripts/bootstrap_governance_fixture.sh /absolute/path/to/postgresql/bin)"
PYTHONPATH=. python scripts/phase4d_browser_fixture.py --port 8121 --samples /tmp/legal-brain-4d-samples
```

In another terminal from the repository root:

```bash
cd frontend
LEGAL_BRAIN_WORKSPACE_MODE=protected npm run build
BACKEND_URL=http://127.0.0.1:8121 \
  LEGAL_BRAIN_APP_ORIGIN=http://localhost:4066 \
  LEGAL_BRAIN_INGRESS_KEY=phase3b-synthetic-ingress-configuration \
  LEGAL_BRAIN_WORKSPACE_MODE=protected \
  npm run start -- --hostname 127.0.0.1 --port 4066
```

Open `http://localhost:4066/login` locally. Sign in as `advisor@example.invalid` or `reviewer@example.invalid` using `synthetic-password`, select the fixture organization and **Fictional Cedar Holdings**, then open **Legal Workpapers** or **Corporate Affairs**. These accounts exist only in the local test authentication provider. Use a fresh fixture before running browser smoke tests that create records.

```bash
PYTHONPATH=. python scripts/smoke_governance.py --base-url http://localhost:4066 \
  --output /tmp/legal-brain-4d-captures --samples /tmp/legal-brain-4d-samples
PYTHONPATH=. python scripts/review_integrated_product.py --base-url http://localhost:4066 \
  --output /tmp/legal-brain-4d-product-review
```

For a Phase 4C comparison, build the UI at `e4185ef` in a separate checkout and use a fresh socket from `scripts/bootstrap_mail_fixture.sh` with `phase4d_browser_fixture.py --baseline`. Use the same review command. Keep both services on loopback and stop the fixture when finished. Use `pg_ctl -D "$PHASE3B_TEST_SOCKET/data" -m fast -w stop` with the same PostgreSQL installation.

## Validation entry points

`scripts/test_workpapers_governance.py` uses a fresh Phase 4D fixture. It covers precision, permissions, record recovery, the reviewed import, corporate transitions and source revocation. It also executes quarantine and restoration. Run the existing suites against separate fresh fixtures because they mutate their test data. [Regression counts](regression-test-results.json)
