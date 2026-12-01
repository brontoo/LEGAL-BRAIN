# Target enterprise architecture

Keep Next.js, FastAPI and PostgreSQL/pgvector. Organize a modular monolith with explicit application interfaces and a separately runnable bounded Python worker. Use one relational source of business state, private immutable blob storage for originals/exports, transactional job/outbox records, and read projections for dashboards. Use region- and retention-appropriate managed services only after owner review. Module APIs are typed commands and queries with authorization in application and database layers.

```mermaid
flowchart TB
  U[Lawyer and approved staff] --> I[Corporate identity]
  U --> B[Next.js BFF and bilingual UI]
  I --> B
  B --> A[FastAPI operation APIs and policy]
  A --> D[Matters Contracts Entities Correspondence]
  A --> W[Drafting Evidence Knowledge]
  A --> O[Operations Calendar Reports]
  D --> P[Postgres RLS and pgvector]
  W --> P
  O --> P
  P --> J[Outbox and bounded worker]
  J --> S[Private object storage]
  J --> K[Authorized model and connector adapters]
  A --> E[Audit metadata]
  J --> E
```

- **Write ownership.** Matters own proceedings, CLM owns contracts and obligations, Corporate owns entities and mandate, Mail owns message/provider identity, Documents own versions/blobs, Knowledge owns source lineage and chunk eligibility, Operations owns tasks/deadlines, and workflow owns approvals. A role approval can reference a document hash without copying document bytes.
- **Shared read model.** Queries compute scoped aggregates over transactional records and explicit refresh checkpoints. A snapshot carries source version, evaluation time, dimensions and policy revision. Exports reauthorize at job start and delivery. Search read projections carry policy lineage and hide stale authorization.
- **User experience.** Arabic and English message catalogs, locale-aware date/money formatting, direction per document/block, correct bidirectional punctuation and keyboard navigation. Keep review panel patterns and local fonts. Show synthetic mode and empty/unavailable states deliberately.
- **Failure model.** Idempotency key per aggregate and command, compare-and-set aggregate revision, leased jobs with attempt budgets, transactionally written audit and outbox, dead letter for review, storage quarantine before promotion. External calls carry a permitted purpose and version-bound input. Use database restore tests; preserve original bytes and access history on legal hold.
- **Boundary of design.** Bounded modular ownership and rollout gates can be introduced incrementally around existing APIs. External signature, mail, and document editor services remain replaceable adapters. See [decisions](19-architecture-decision-records.md) and [Phase 3B backlog](21-phase3b-implementation-specification.md).
