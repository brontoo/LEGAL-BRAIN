# Enterprise development roadmap

3B and independently verified permission boundaries precede any live connectors. Scope meetings and synthetic benchmark design can proceed in parallel with 3B implementation after approval. The project director should confirm cohort sizes, completion dates, performance budgets and team capacity.

```mermaid
flowchart LR
  A[3A owner approval] --> B[3B shared security]
  B --> C[3C knowledge]
  B --> M[4C mail read-only pilots]
  C --> D[3D drafting]
  C --> L[4B litigation]
  D --> K[4A CLM]
  K --> R[4D workpapers and corporate]
  L --> R
  M --> O[5A operations and calendar]
  R --> O
  O --> N[5B command center and analytics]
  N --> F[6 independent validation]
```

The preferred critical path is 3A → 3B → 3C → 3D → 4A → 4D → 5A → 5B → 6. Team capacity and discovery may shift the path. Start 4B after secure shared primitives and knowledge evidence, alongside 3D/4A when capacity permits. Mail adapter contracts and synthetic mocks can proceed independently after 3B, with shared sync lessons from 3C. Workpapers schema and governing mandates can be planned early, while operational projections depend on CLM and matter contracts. Qualification never implies authority to connect live records.

## 3A · Audit and blueprint

- Prerequisites — Safe repository and discovery access. Deliverables — Docs, evidence and owner review. Reuse — Current code/history/test suite.
- Data — No schema change. Backend — Static audit and safe tests. Frontend — Frontend build and local demo validation.
- Security — No provider data; original source unchanged. Validation — Baseline and document validation.
- Exit — 30 deliverables with gaps labeled and owner review scheduled.
- Risk — Incomplete upstream or live evidence. Rollback — Revise docs, retain evidence history.

## 3B · Secure enterprise platform

- Prerequisites — 3A. Deliverables — Identity, policy, primitives, audit, worker and migration plan. Reuse — Legacy SSE, clause guard, schema adapters.
- Data — Expand org/user/membership/entity/matter/document/audit/jobs with scoped RLS. Backend — Typed ingress, scope and owned sessions, outbox/worker. Frontend — Login/session, scoped UI/BFF and denied states.
- Security — Tenant/capability/source boundary, bounded quotas. Validation — Identity/HTTP/SQL/storage/worker negative CI and recovery.
- Exit — B1–B5 exit criteria satisfied in synthetic environment and independently reviewed.
- Risk — Mis-scoped legacy archive or rollout lockout. Rollback — Disable connected cohorts; preserve audited data and fail closed.

## 3C · Knowledge Hub and Drive sync

- Prerequisites — 3B. Deliverables — Scoped Shared Drive pilot, OCR, provenance and indexed authority retrieval. Reuse — Drive libs, E5, hybrid, library.
- Data — Source/version/grant/cursor/chunk lineage and index epochs. Backend — Connector cursors, permission replay and OCR worker. Frontend — Search, preview, scope/failure statuses.
- Security — Least scopes, stale ACL hide, model data policy. Validation — Replay, revoked group, original-to-embedding mapping and Arabic goldens.
- Exit — Every eligible synthetic source has lineage and revoked content disappears across surfaces within approved interval.
- Risk — Unsupported ACL and stale/jurisdiction metadata. Rollback — Pause sync, tombstone stale projections, select prior authorized generation.

## 3D · Drafting studio

- Prerequisites — 3B, 3C. Deliverables — Editor, memo workflow, templates, redlines and exports. Reuse — Case, facts, claims, citations, SSE and review.
- Data — Draft version, templates, approvals and type-scoped artifact refs. Backend — Block patch, validation and controlled exporters. Frontend — Bilingual editor, citations, history/comments and legal review.
- Security — Scoped context and digest-bound approval. Validation — Word round-trip, selective patch and independent review.
- Exit — Unselected blocks unchanged in golden cases; exports retain approved scope, tracked-change capability labeled honestly.
- Risk — DOCX fidelity and model applicability. Rollback — Disable converter/editor flag, retain versions and permit safe read.

## 4A · CLM

- Prerequisites — 3B, 3D. Deliverables — Intake, negotiation, sign, renewal and obligations. Reuse — Clause analyzer and registry.
- Data — Contract/version/parties/obligation/envelope. Backend — States, provider adapters, reconcile and renewal scheduling. Frontend — Portfolio, clause review and approval UI.
- Security — Human verified obligation activation; evidence and email/signer scope. Validation — Synthetic contract full lifecycle, concurrency and duplicate events.
- Exit — Approved digest matches executed artifact and no unapproved operational dates.
- Risk — Provider ambiguity, milestone/ACL complexity. Rollback — Pause external signing, reconcile envelopes, keep version records.

## 4B · Litigation and matters

- Prerequisites — 3B, 3C. Deliverables — Proceedings, claims, hearings, evidence and exposure. Reuse — Case, facts, claims, authority, deadlines.
- Data — Proceeding/claim/event/exposure and typed links. Backend — Court and chronology flows, scoped counsel access. Frontend — Matter timeline and disputes view.
- Security — Privileged records and counsel access expiry. Validation — Synthetic first-instance, appeal and enforcement; disputed forum/date held.
- Exit — One matter has linked instances, evidence and approved exposure with reproducible official deadline inputs.
- Risk — Wrong forum rules and evidence access drift. Rollback — Keep prior authorized matter reads, defer external workflows.

## 4C · Legal Mail Center

- Prerequisites — 3B. Deliverables — Gmail and Graph read-only pilots then reviewed outbound. Reuse — Connector abstraction from 3C where available.
- Data — Mailbox/thread/message/attachments/cursor/link refs. Backend — Adapters, reconciliation and send approval. Frontend — Thread/attachment/search/proposed links and drafts.
- Security — No live data before gates; narrower mailbox delegation. Validation — Provider fixture replay and a consented isolated shared mailbox.
- Exit — No cross-mailbox data, replay stable; outbound remains gated until separate auth proof.
- Risk — Scopes/consent, duplicate send. Rollback — Revoke connection, pause workers and retain sealed state.

## 4D · Workpapers and corporate

- Prerequisites — 3B, 4A, 4B. Deliverables — Entity governance, derived registers and custom workpaper. Reuse — Library/grid patterns, CLM and matter data, corporate playbook.
- Data — Entity history, views, custom entries, powers and mandate. Backend — Scoped projections/import and approved template fields. Frontend — Tables, import, entities and mandates.
- Security — Row/field permissions, formula safety and holds. Validation — Reconcile two registers, currency/money checks and out-of-scope values absent.
- Exit — No duplicated operational rows; past/current authorized mandates resolve.
- Risk — Copy drift, formula and group leakage. Rollback — Disable view/import publication and revert schema versions without deleting approved records.

## 5A · Operations and calendar

- Prerequisites — 3B, 4A, 4B, 4C, 4D. Deliverables — Intake, tasks, approval, due events and notifications. Reuse — Outbox, deadline helpers and module triggers.
- Data — Task/deadline/outbox/notification policies. Backend — States, retries, SLA and calendar engine. Frontend — Queues, Kanban, lists and calendar.
- Security — Candidate never operational unless confirmed; check reviewer authority. Validation — DST/local business day, appeal and renewal goldens, revocation and duplicate notifications.
- Exit — Every published calendar row has approval and deterministic reproducer, repeated jobs have one effect.
- Risk — Calendar uncertainty, workload duplicate delivery. Rollback — Pause timers or notifications; preserve prior calculations and audit.

## 5B · Command Center and analytics

- Prerequisites — 5A. Deliverables — Role-filtered executive and operational analytics. Reuse — Recharts and authenticated authoritative records.
- Data — Projection checkpoints, formulas and dimension index. Backend — As-of calculations and scoped exports. Frontend — Dashboard, drillthrough, accessible charts.
- Security — Check record/field privacy and suppress aggregate leaks. Validation — Reconcile finance/operating sample and scope-specific totals independently.
- Exit — All published formulas versioned, documented and tied to scoped input rows.
- Risk — Aggregation leaks and stale values. Rollback — Disable affected metric cohort and invalidate snapshots.

## 6 · Enterprise validation and controlled release

- Prerequisites — 3C, 3D, 4A, 4B, 4C, 4D, 5A, 5B. Deliverables — Independent security/legal validation, allowed pilot and go/no-go. Reuse — Phase 2D blind harness, audit and restore.
- Data — Approved migrations, retention and restore evidence. Backend — Provider qualification, on-call and failure drills. Frontend — Bilingual accessibility, support and controlled rollout.
- Security — Owner and counsel approvals and signoffs. Validation — Blind bilingual lawyer holdout, latency/cost, fault injection and recovery.
- Exit — Approved thresholds and release gates met with evidence; no serious unresolved leakage or legal-error blockers.
- Risk — Live model/provider and legal validity gaps. Rollback — Revoke pilot, fail closed and invoke documented restore/containment.

[Machine-readable roadmap](implementation-roadmap.json) · [Acceptance](22-testing-and-acceptance-strategy.md)

## Current owner direction · Phase 6C

The current development checkpoint is Phase 6C, Premium UI/UX Refinement and Unified Production Release. The coordinated release integrates the existing modules and includes required engineering, security and data-preservation acceptance. Phases 5B, 6A, 6B and 6D remain outside the current scope. [Phase 6C scope](../phase6c/README.md) · [Release gates](../phase6c/release-handoff.md)
