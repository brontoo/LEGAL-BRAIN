# Repository baseline and reuse audit

Remote main remained at `57e6cb941241e6c8e2070d7249f307f0d8cd4607`. Local Phase 3B was `31cc394ca97f6ba70799cc22f8c86f534449adc3`. The 30 Phase 3A files were checksum-verified, reviewed for sensitive content, and independently committed as `1d7b9254a41a19697fa728f55d16cee86b2d7242` before switching to `feature/phase3c-legal-knowledge-hub`. No remote Phase 3C branch was present. No other starting changes were found.

| Treatment | Existing surfaces | Reason |
|---|---|---|
| Retain | `authority.py`, `facts.py`, `claims.py`, clause intelligence and Phase 2C/2D flags | Legal reasoning, assessment and evidence semantics stay explicit |
| Extend | `citations.py`, `retrieval/`, `enterprise/scoped_data.py`, `enterprise/database.py` | Existing model evidence, hybrid routing, numeric chunk identity and scoped SQL carry version provenance |
| Wrap | `pdf_ingester.py`, `html_ingester.py`, `drafts_ingester.py`, `contracts_ingester.py`, `poa_ingester.py`, `notices_ingester.py` and `ingest_documents.py` patterns | Reuse local PDF, OCR and text practices with explicit connector and isolated parsing; legacy scripts remain untouched |
| Migrate later | Five legacy families and unassigned archive provenance in `schema.sql` | Preserve existing 1,024-dimensional E5 embeddings. Apply reviewed ownership mapping on a separately approved archive |
| Deprecate later | Manual batch entry points and legacy name-grouped archive | Scoped fallback archive remains available while the new workspace has managed source IDs |

Phase 3B access, storage, worker and readiness constraints were confirmed against [its implementation report](../phase3b/20-phase3b-completion-report.md) and the actual [scoped API adapter](../../../enterprise/scoped_data.py). The fresh baseline was 1,584 offline regressions and 12 pre-migration enterprise integration checks.
