# Phase 6C | Premium workspace and coordinated release

The integrated source baseline is `844acbba1f48084917a1701daf7febd270ba7b3a`. PR #9 merged at that checkpoint. PR #10 merged at `da9421f3b816fdb0266282882d62eeee2e47be5e`, an ancestor. The production branch baseline is `236faacf7a9a492868efdc89ab067cb2adf605e8`. The Phase 6C integration branch is `feature/phase6c-premium-ui-ux`.

## What changed

- The public root renders the workspace immediately. Anonymous module URLs render an interactive, record-free exploration view with working view selection and explicit sign-in. The BFF still requires a verified application session for protected requests and the existing exact Origin for mutations. Next middleware restores a valid saved scope or chooses a single unambiguous authorized organization and entity. Ambiguous scopes continue through the existing scope picker.
- The shared shell groups navigation around work, legal intelligence, management and operations. It provides collapse, a mobile drawer, keyboard focus, breadcrumbs, scoped search access, notifications and persistent Arabic and English presentation.
- The homepage shows recent protected records, upcoming events and pending reviews from the existing scoped APIs. The new Assistant layout adds a conversation index and source links while keeping the existing answer and evidence engine. Studio, Knowledge Hub and all management modules retain their application flows while sharing typography, navigation, focus, and panel styles.
- The dedicated Office exposes all ten registered profiles and their original assets and capabilities. Authorized assignments open the existing operational module, where execution, evidence and review status are available. There is no global execution log. The homepage photograph is a newly generated decorative workspace asset. It does not depict an actual office or change the character portraits.
- Existing backend, worker, OCR, export and database source files are preserved. No Phase 6C database migration was introduced. Pending Phase 3C+ and 5A migrations retain their checksums. The new rehearsal uses fictional rows only.

## Local evidence

The before and after captures come from the integrated application backed by the disposable PostgreSQL/pgvector fixture. The candidate includes both Arabic RTL and English LTR shell and module captures. The responsive sequence uses 1920, 1440, 1280, 768, and 390 CSS pixels. The test checks page width while existing internal tables retain their own scroll containers. Accessibility checks cover focus, keyboard navigation, directional layout and reduced-motion handling. Full manual WCAG 2.2 AA certification was outside the executed scope.

```sh
socket=$(scripts/bootstrap_operations_fixture.sh /absolute/path/to/postgresql/bin)
PHASE3B_TEST_SOCKET="$socket" PYTHONPATH=. python scripts/phase6c_browser_fixture.py --port 8161
```

```sh
cd frontend
npm ci
LEGAL_BRAIN_WORKSPACE_MODE=protected npm run build
BACKEND_URL=http://127.0.0.1:8161 LEGAL_BRAIN_APP_ORIGIN=http://localhost:4102 \
  LEGAL_BRAIN_INGRESS_KEY=phase3b-synthetic-ingress-configuration \
  npm run start -- --hostname 127.0.0.1 --port 4102
```

Run `python scripts/smoke_phase6c_workspace.py --base http://localhost:4102 --output /tmp/phase6c-evidence` from the repository root using Playwright and Chromium. Pass `--before http://localhost:4100` when the pre-change production build is running there. Run `scripts/rehearse_phase6c_migrations.sh /absolute/path/to/postgresql/bin` to recheck preservation against fictional data.

The legacy guided drafting flow and some domain status strings retain Arabic-only text. The public module exploration uses empty states. Hosted identity, legal-rule and embedding qualifications, and cross-module workflow limits stay governed by their existing safeguards. Phases 5B, 6A, 6B and 6D are outside the current implementation.

[Exact verification and status](validation.md) · [Coordinated release handoff](release-handoff.md)
