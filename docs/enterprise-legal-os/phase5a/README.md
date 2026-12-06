# Phase 5A | Legal Operations

The authenticated `/operations` workspace brings source-backed legal events, internal tasks, request intake, and human deadline review together. The entity comes from the existing session selection. Matter, employee, source and time-window filters are applied on the server. The calendar, agenda, task board and briefing support Arabic RTL and English LTR. [Completion and readiness](completion.md)

## Data and workflow

- `ops_source_feed` projects current litigation, CLM, Mail, Studio, corporate governance, Workpaper, Knowledge Hub, job and approval records. Transactional change hooks append scoped source identifiers, versions and outcomes using deduplication keys. The originating modules own their records and validation. Existing source rows appear through live projection, including rows predating the hooks.
- Operation-owned items are internal tasks, service desk requests and procedural deadline candidates. Mutations bind the expected revision and preserve audit events and transition history. Creation uses actor-scoped idempotency keys. Dependency completion checks reject cycles and enforce prerequisite visibility. Internal service targets are explicit, versioned elapsed-hour policies.
- Deadline rules pin an evidence version and store jurisdiction, reviewed holidays and weekend, calculation method, day count, trigger inclusion and local cutoff. A distinct authorized reviewer qualifies the rule. A separate permitted decision evaluates a candidate against the current approved rule. Calculations without a rule can carry a provisional calendar date. Changing the trigger resets the item to candidate; an internal task's completion has no effect on external deadlines.
- Internal reminders and escalations use the existing private worker. Queues bind the item and revision with a unique delivery key. Delivery checks current scope, applicable source and evidence, item state, scheduler authority, and recipient membership. An active recipient session is checked when available and every inbox read rechecks the recipient's access. Old revisions disappear from the inbox immediately and are cancelled when processed. Acknowledgements are recorded under the recipient. External dispatch stays disabled.
- حارس الميعاد runs the same scoped briefing used by the workspace, including pending approvals, confirmed deadlines, correspondence, overdue items, expiries, review candidates, failed jobs and reminder failures. The office shows real results after delegation. The new portrait is temporary.

## Reproduce the isolated preview

Use the repository's Python environment, PostgreSQL 16 with pgvector, Node 24, and Chromium. Start a disposable database and the loopback API from the repository root.

```bash
socket=$(scripts/bootstrap_operations_fixture.sh /absolute/path/to/postgresql/bin)
PHASE3B_TEST_SOCKET="$socket" PYTHONPATH=. python scripts/phase5a_browser_fixture.py --port 8156
```

From the repository root, run the frontend in another terminal.

```bash
cd frontend
npm ci
LEGAL_BRAIN_WORKSPACE_MODE=protected npm run build
BACKEND_URL=http://127.0.0.1:8156 LEGAL_BRAIN_APP_ORIGIN=http://localhost:4097 \
  LEGAL_BRAIN_INGRESS_KEY=phase3b-synthetic-ingress-configuration \
  npm run start -- --hostname 127.0.0.1 --port 4097
```

Open `http://localhost:4097/operations`. Use the synthetic preview account `advisor@example.invalid` with password `synthetic-password`. Select Organization A and its first entity if prompted by the fixture. Set the focus date to December 10, 2026 to inspect the fixture hearing. Chromium evidence is reproducible with `python scripts/smoke_legal_operations.py --base http://localhost:4097 --output /tmp/phase5a-browser`.

For integration tests, provision a separate fresh database and run `PHASE3B_TEST_SOCKET="$socket" PYTHONPATH=. python scripts/test_legal_operations.py -v`. Stop a disposable database when finished with `/absolute/path/to/postgresql/bin/pg_ctl -D "$socket/data" -m fast stop`.

[Coordinated activation and recovery](activation.md) · [Phase 5B handoff](phase5b-readiness.md)
