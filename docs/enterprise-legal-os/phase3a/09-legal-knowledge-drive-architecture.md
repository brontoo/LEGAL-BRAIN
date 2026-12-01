# Legal Knowledge Hub and Google Drive

Preserve archive folder structure as a discovered graph of provider IDs and paths. Configure an authorized connection per tenant, selected roots and permitted drives. Record shortcut target separately and resolve it only if its own content and permissions are independently in scope. Do not require folder moves. Inventory in dry-run mode first. Use the existing Google Python client and batch parsers as starting points, with a dedicated connector and a privilege-limited worker. [Drive scripts](../../../drive_folders.py) · [PDF path](../../../pdf_ingester.py) · [Google Drive changes guide](https://developers.google.com/workspace/drive/api/guides/manage-changes)

```mermaid
flowchart TD
  A[Approve connection and scoped roots] --> B[Capture start token then enumerate]
  B --> C[Resolve identities ACL and versions]
  C --> D[Quarantine parse OCR classify and hash]
  D --> E[Publish eligible chunks with ACL epoch]
  E --> F[Replay paginated changes from token]
  F --> G{Deleted removed or ACL uncertain}
  G -->|Yes| H[Suppress immediately and reconcile]
  G -->|No| C
  F --> I[Commit durable token with staged events]
  H --> J[Audit and evaluate retention or hold]
```

- **Sync contract.** Per authorized drive cursor and connection identity. At initial enumeration, retain a start token and replay concurrent events before accepting the snapshot. Shared Drive list/change requests need shared-drive parameters and appropriate scopes. Store page/event keys and next/start token atomically with durable work. Periodic reconciliation repairs missed webhooks and permission drift. Expired or invalid cursors trigger scoped full reconciliation. Webhooks wake a poller; they supply no authority to widen scope.
- **Privileges.** Compare least-scope delegated/shared-drive principal options against entire-archive inventory requirements. A connector's ability to fetch does not equate to every user being permitted to read. Resolve user/group, inherited, external, link, and unsupported permission states against corporate policy. Unknown or stale grant data suppresses access. Revocation advances an ACL epoch and invalidates source reachability in vector, lexical, exact, reranker, context cache, preview and exports. Handle source loss before retrying content extraction. [Onyx boundary and licensing](18-licensing-provenance-review.md)
- **Content.** Separate source identity from immutable byte version and parse version. Store raw and normalized text, page/box or source range, OCR engine/model/language, archive version, parser errors and hashes. Detect exact duplicates within authorized domain without merging ACL grants; quarantine ambiguous MIME/archives and low-confidence critical fields. Compare Tesseract Arabic baseline and Docling on page order, CER, clausal offsets and table/footnote integrity. Re-embed approved versions idempotently on model upgrade. [Retrieval schema](../../../retrieval/schemas.py#L56) · [Benchmark candidates](04-open-source-integration-matrix.md)
- **Authority.** Record issuing authority, jurisdiction/regime, emirate, instrument type/number/year, pinpoint article, effective and superseded dates and amendment chain. Court sources additionally carry court/level, neutral citation where applicable, case/docket identifier, judgment date, principle, reviewer and verified official source. Preserve Arabic original, label translations, jurisdiction scope, official publication proof and applicability dates. Review federal, emirate, ADGM and DIFC layers independently. Archive presence, ranking and exact match are evidence of retrieval only. [Federal legislation portal](https://uaelegislation.gov.ae/en) · [ADGM framework](https://www.adgm.com/legal-framework) · [DIFC laws](https://www.difc.com/business/laws-and-regulations)
- **Acceptance.** On a consented synthetic Shared Drive, test create/move/rename, deleted/revoked membership, group changes, replay/tokens, binary/version dedup, OCR and source preview. Audit per-branch authorization and revoke within an owner-approved bound. Compare Recall@k, precise span recall, ranking with disputed/expired sources, and latency against the existing hybrid path. Direct official-site access limitations are recorded in [source index](23-research-evidence-and-source-index.md).
