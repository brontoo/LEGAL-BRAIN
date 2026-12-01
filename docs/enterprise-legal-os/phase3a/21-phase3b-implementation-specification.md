# Phase 3B implementation specification

**Ready for owner review.** Implementation starts after explicit approval. Initial scope is synthetic or isolated nonproduction only. Retain legacy APIs through a compatible, authenticated adapter; treat release safeguards as cohort switches that fail closed.

## Inputs and contracts

- Identity key = issuer + immutable subject. On authenticated exchange resolve session, active membership, allowed organization, optional entity/matter scope, capability, policy version and expiry server-side. Use protected session cookie, CSRF for requests with side effects, local login/logout/session flows and short-lived internal assertion with audience and rotation. Ignore browser-supplied privileged actor/role assertions. Backend validates authentication and policy even if BFF is bypassed internally.
- Define canonical permission names for `matter.read`, `matter.create`, `document.read`, `document.write`, `archive.search`, `draft.generate`, `revision.write`, `conversation.read`, `approval.decide`, and `audit.read`. Initial writer grants stay narrow and explicit. Caller action routes need capability plus object grants and same-org referential proof. Policy outputs allow/deny, reason code and policy revision; external denial avoids resource existence leaks. Public route allowlist may include liveness and identity callback only; decide safe metadata exposure before code.
- Propose an internal actor envelope (subject reference, org, membership, permitted purpose, audience, issued/expiry, request correlation), never persist a reusable token; scope is recalculated at worker acquire and deliver. Use per-action request size, duration and component admission; audit denial without restricted content. Standardize JSON problem envelope and safe SSE terminal error with correlation ID; preserve known frontend framing until versioned.
- App roles and connector roles remain separate. Worker claims command ID, version, org/subject or named service identity, resource locators, effect scope and an idempotency key. Command lifecycle is queued, leased, completed, retryable, dead-lettered or cancelled. Use transaction to write decision and outbox; audit event actor/subject, operation, object ref, decision, policy version, request ID and sensitive-data classification. Freeze write-only audit capture and explicitly approve reads.

## Ordered delivery slices

| Slice | Scope and files affected | Verification and objective exit |
|---|---|---|
| B1 Policy and identity spine | ADR for corporate OIDC vs federation. Add FastAPI dependency/context, Next session logic, route registry, synthetic membership fixtures and schema draft. | Anonymous denied at ingress, invalid issuer/audience/expired identity denied at backend, allow-listed operation continues only with correct active membership. Cross-user/tenant operation matrix in CI. |
| B2 Rows, links and scopes | Add org/entity/matter/document identity primitives, membership and scope grants, unique co-keys and validators. RLS in disposable SQL. Bound access to old archive/revisions and deny if ownership unverified. | Actor A and B see scoped rows, direct role/RPC/storage and composite FK checks deny forbidden reads/writes. Old permitted response shapes, including SSE, remain compatible through adapter. |
| B3 Conversation and request limits | Server-minted conversations bound to actor/org, access rechecked every turn. Explicit per-session concurrency and expiry plus bounds for request and SSE/model admission. [Current behavior](../../../main.py#L2408) | No global/default conversation in connected mode; absent session creates independent ID; expired/revoked/different subject cannot read; cancellation still holds active worker slot. Load test budget failure and redacted errors. |
| B4 Audit, private documents and outbox | Introduce private version/blob mapping, audit append, job lease/retry/cancel/idempotency, quarantine and access proof, minimal observability. | Duplicate/crash/replay yields one committed effect; revoked grant precludes resumed jobs/delivery; recreate audit trails with synthetic restore, no body/secret in structured logs. |
| B5 Migration and pilot readiness | Test expand/backfill/rollback and compatibility with feature flags, select policy ownership and governance. Onboarding disabled for real Drive/mail until independent test sign-off. | Two-tenant negative suite across all routes/storage/provider mock boundaries, rollback drill, audit and restore review by security plus owner sign-off. |

## Migration and environments

Use disposable Postgres with pgvector and synthetic two-organization fixture including revoked users/groups, restricted matters, evidence and records across different entities. Review checksum-backed staged migrations, lock and rollback assessment, lineage gaps, column defaults, row policies and audit ownership. Add before backfill and quarantine ambiguous records. Switch readers only after parity and policy checks. Rollback by disabling new cohorts and using previously secure adapters where available. Protect facts written under new version, deny access if compatibility cannot enforce ownership. See [database blueprint](08-database-evolution-blueprint.md).

Deliver a policy matrix, OpenAPI and SSE contract diffs, migration and rollback scripts for approval, privacy threat model update, operational playbook, evidence checklist and acceptance artifact from CI. Test in sequence: deterministic Python/Node, SQL role tests, real isolated HTTP tests, browser UX, worker and object-storage failures, independent security and recovery review. Start subsequent connector pilots only after required controls pass. Owner confirms identity provider, data governance region/retention, permitted admin roles and pilot scope before implementation decisions become binding.

## Compatibility and route acceptance

| Existing surface | Proposed connected operation | Required check before enabling |
|---|---|---|
| `GET /health` and `GET /` diagnostic HTML | Allowlist minimal liveness; internal health protected; disable or restrict diagnostic form | Anonymous response contains no internal data, archive metadata or usable debug surface. |
| `GET /skills`, `POST /skills/resolve` | Read active policy-selected skill metadata and authorize resolution scope | Disabled resolution remains disabled; no local file or hidden playbook instructions in responses. |
| `POST /generate`, `POST /analyze/clauses` | `draft.generate` / `clause.analyze`, bounded workload with document scope when supplied | Known supported fixtures retain response/SSE contracts, denied references never reach provider boundary, no external calls on invalid payload. |
| `POST /chat` | `conversation.write` and owner-alone or explicitly shared conversation access | New conversation stable, cross-user and cross-scope denial, concurrent append order deterministic. |
| `POST /revisions`, `GET /revisions/stats` | `revision.write` and `revision.stats` with authorized document/project dimensions | Writes bind to managed version and actor, stats do not disclose excluded cohorts. |
| Archive overview, documents and chunks | `archive.search`, scoped aggregation and canonical version views | Exact, lexical and vector parity within authorized population, no legacy bypass on empty access set. |

Before PR review agree on error semantics (401 unauthenticated, 403 denied where resource existence can be disclosed, otherwise 404), admin break-glass expiry, group mapping and source-rights ownership. Preserve request IDs across BFF, API, event commit and job attempt without recording sensitive payload. Avoid role assertions from user-supplied headers and ownership trust in generic JSON.
