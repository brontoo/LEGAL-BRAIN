# Legal Drafting Studio

Use an editable structured document with stable block IDs, bilingual block direction, versioned templates, section navigation, explicit evidence marks, comments and reviewer workflow. Keep originals and exported artifacts independently hashed. Start with single-writer optimistic concurrency. Evaluate Tiptap core with custom legal citation/footnote anchors, followed by an isolated collaboration test only when required. Editing state and canonical DOCX are separate representations linked by conversion lineage. Preserve layout-critical legal documents as a golden corpus. [Workspace SSE](../../../frontend/app/workspace/page.tsx#L3947) · [Editor ADR](19-architecture-decision-records.md)

```mermaid
flowchart LR
  A[Case intake] --> B[Document analysis]
  B --> C[Chronology]
  C --> D[Facts and evidence]
  D --> E[Claims and defences]
  E --> F[Legal research]
  F --> G[Strategy]
  G --> H[Structured drafting]
  H --> I[Independent verification]
  I --> J[Lawyer review]
  J -->|Approve exact version| K[Export and archive]
  J -->|Request targeted revision| H
```

- **Templates.** Bundle typed sections and versioned conditional fields for pleadings, oral and written appeal/cassation/execution work, legal opinions/notices, settlement/undertakings, resolutions and articles amendments, commercial contracts, NDAs, brokerage, referral, leases and corporate correspondence. Party, entity, forum, matter and reference data resolve under access control at render time. Separate client allegations, corroborated findings, disputed facts, authority, interpretation and strategy by type. Require approvals for letterhead and judicial-format variants.
- **Selective revision.** User chooses block IDs and change intent. Capture base version hash, selection range, protected bindings and only minimally necessary context. Return structured operations carrying before/after text and evidence refs. Validate target scope, unaffected blocks, cross-reference effects and citation staleness. Apply on explicit accept and optimistic lock; stale revisions return a conflict and require rebase or new proposal. Redline and approvals bind to exact before/after hashes.
- **Word interoperability.** Tiptap collaboration/suggestions primitives do not themselves establish legal tracked changes or OOXML fidelity. Evaluate separate OOXML-aware export/diff against Microsoft Word use cases. Test w:ins/w:del, accept/reject, tracked table edits, bidi runs, comments, styles/letterheads, Arabic numbering, page/section breaks, footnotes and reopening without repair. Tiptap paid conversion or editor alternatives require feature- and deployment-specific licensing and confidentiality review. An internal visual diff can be delivered with that limitation clearly labeled. [Tiptap and OOXML candidate evidence](04-open-source-integration-matrix.md)
- **Export.** Use private server-side rendering and signed short-lived delivery after reauthorization. Distinguish draft watermark from approved digest. Keep rendering artifact manifest with template/font versions and source hashes. Lawyer decides style enrollment and may revoke it. Corrections should not silently become prompt examples or model training. [Current correction record](../../../revisions.py#L151)
