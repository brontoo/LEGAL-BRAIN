# LEGAL BRAIN project state

The goal is a source-backed, bilingual working environment for corporate legal departments. LEGAL BRAIN combines legal research, drafting, document review and operational matters with scoped authorization and human decisions.

`main` is the authoritative branch. The connected recovery follows GitHub PRs #15 and #16 at `c34b8093e9a5eda1d09ddf0ae038587fdc3096a9`. The follow-up code and provider checklist use the existing `fix/restore-connected-production` branch for review. Live activation requires the existing infrastructure and the [production runbook](../deployment/production.md).

## Requirements baseline

| Phase | Scope | Evidence status | Open work |
| --- | --- | --- | --- |
| 3A | Architecture research and phased plan | Documented | Track implementation and validate licenses when integrating third-party code |
| 3B | Identity, entity and matter authorization, approvals, audit and jobs | Synthetic scope exercised | Hosted IdP, runtime role grants, recovery and residency |
| 3C | Knowledge Hub, reviewed citations, scoped synthetic sources | Partial | Scan binary uploads, qualify object storage and evaluate retrieval and OCR |
| 3D | Bilingual Studio, immutable revisions, review and exports | Partial | Word interoperability, semantic support and independent legal assessment |
| 4A | Contract lifecycle, evidence, negotiation and obligations | Partial | Legal review of execution and broader financial reconciliation |
| 4B | Litigation Center, proceedings, scope, approvals and deadlines | Partial | Procedural calendar and judgment, appeal and enforcement coverage |
| 4C | Mail Center, incremental synthetic sync and outbound approval | Partial | Binary scanning, live connectors and external dispatch remain disallowed |
| 4D | Workpapers, corporate governance and ninth office specialist | Partial | Large-grid workflows, ownership detail, extraction quality and cross-module depth |
| 5A | Legal Operations Center, calendar, service desk, evidence-bound dates and internal reminders | Isolated synthetic scope exercised | Hosted activation, live legal-rule qualification and broader workflow automation |

## Verified historical checkpoints

- Phase 3B — `31cc394ca97f6ba70799cc22f8c86f534449adc3`
- Phase 3A — `1d7b9254a41a19697fa728f55d16cee86b2d7242`
- Office preservation — `15d2a8b6cb4fbbb56bedab8fdb7414396445a7a2`
- Phase 3C — `6297287114390969f69db2877594956e2bee03af`
- Phase 3D — `8e1544012b1b7fb9bc2a5e050cbb20b086bc4408`
- Phase 4A — `02f4c76ea75f149ed1e654cdb5716e0d281ff5e1`
- Phase 4B — `4ce845ed731764c10fea17e7feb2d93a48efaeea`
- Phase 4C — `e4185ef54c9866c9d86c1e9337acba8eff262cb3`
- Phase 4D — `c416334407d426c05c0c51cba657c355a0978e21`

## Intelligent Law Office

Keep أمين المكتبة (`library`), مُسوَدَّة أفندي (`drafter`), المفتش ثُغرة (`inspector`), سيبويه المُكشّر (`polisher`), المعلم أبو الختم (`sealer`), المستشار بند (`contract_counsel`), أبو الدفوع (`litigation_strategist`), ساعي البريد (`mail_courier`) ناظر السجلات (`corporate_records_officer`) and حارس الميعاد (`deadline_controller`). Preserve original portraits, temporary art, stable identifiers and actual authorized duties. [Repository guidance](../../AGENTS.md)

## Architecture and eligibility

Next.js is the user-facing proxy, FastAPI owns authorization and legal workflows, and PostgreSQL/pgvector stores scoped state. Persistent jobs and native OCR run outside the web tier. The existing LEGAL-BRAIN Supabase project is the authoritative legal repository. Add enterprise workloads in a private schema and keep synthetic operational writes in a separate evaluation organization. Existing legal-source access requires explicit review and scope grants. Real mail, Drive, legal transactions and filings remain restricted. Production is unapproved.

The protected Vercel release Preview connects to the active Singapore FastAPI service and the authoritative Supabase database. The owner identity is bound to its evaluation entity. The separate private worker completed an authenticated synthetic integrity job. Supabase blocks anonymous and general signed-in access to the six legacy tables and eight legacy search RPCs. The owner's Knowledge Hub scope includes two UAE federal laws with four reviewed provisions linked to the original corpus. The private batch review queue covers all 25,990 original chunks. Judicial and confidential candidates remain restricted pending provenance and access review. [Deployment evidence](../deployment/deployment-completion-report.md) · [Preservation and reconciliation](../deployment/database-configuration.md)

## Phase 3C+ development checkpoint

`feature/phase3c-plus-knowledge-intelligence` adds scoped administration, independent human review and publication, a bounded evidence check queue, and exact-version qualification for semantic and hybrid search. The existing hosted release remains separate. The new workflows are supported by isolated synthetic testing. Hosted embedding compatibility and activation remain pending. [Implementation and limitations](phase3c-plus/README.md) · [Activation and preservation](phase3c-plus/activation.md)

[Machine-readable state](project-state.json) · [Phase 4D report](phase4d/37-phase4d-completion-report.md) · [Phase 5A handoff](phase4d/36-phase5a-readiness.md) · [Deployment](../deployment/README.md)

## Phase 5A development checkpoint

The operations branch adds the integrated bilingual calendar, task board, internal intake, evidence-bound deadline review, internal notifications, and a tenth office specialist backed by real scoped records. The Phase 5A handoff used hosted release checkpoint `c58cabf0c9a26d47a1d820a00c3430a0e5fb195a`. Subsequent Git merges are recorded below. [Completion evidence](phase5a/completion.md) · [Coordinated activation](phase5a/activation.md) · [Phase 5B handoff](phase5a/phase5b-readiness.md)

## Phase 6C integrated checkpoint

GitHub release head `844acbba1f48084917a1701daf7febd270ba7b3a` contains the merged Phase 3C+ and Phase 5A implementations. Phase 6C builds from that integrated source in `feature/phase6c-premium-ui-ux`. The roadmap moves directly to the premium workspace and coordinated release. Hosted activation at `https://legal-brain-six.vercel.app/` is pending protected full-stack acceptance. [Implementation](phase6c/README.md) · [Release handoff](phase6c/release-handoff.md)

## Functional recovery after PR #16

Original archive browsing and external model processing have separate grants. The recovery uses approved original rows in all five existing retrieval tools, records original IDs and digests in verified citations, and revalidates dependencies as they move into chat history and Studio versions. Existing Gemini drafting and independent review use the same protected application routes. The existing private worker can run approved read-only Drive synchronization with a dedicated database login, verified TLS, explicit Drive roots and a private scanner socket. Hosting, model, scanner, semantic search and authorized real-source acceptance remain pending. [Production and acceptance procedure](../deployment/production.md)
