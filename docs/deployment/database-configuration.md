# Authoritative database and preservation

The existing LEGAL-BRAIN Supabase project in Mumbai is the authoritative legal repository and the target for additive enterprise hosting. Keep the existing corpus in `public`. Place enterprise identity, governance, operational records, source access and durable jobs in the private `legal_brain` schema. Use a separate evaluation organization and entities for synthetic operational writes. Access to existing sources requires explicit approval per source and scope.

## Read-only baseline

Authenticated catalog and aggregate queries observed PostgreSQL 17.11, pgvector 0.8.2 in `public`, and five valid cosine HNSW indexes. The primary keys are table-local bigint identifiers. The five corpus tables contain 25,990 chunks and 25,990 vectors. The revision table contains two records. No Supabase Auth users, Storage buckets, Storage objects, or application migration ledger were observed. Provider-managed Auth and Storage each have their own migration history.

| Existing table | Chunks | Vectors | Distinct titles within table |
| --- | ---: | ---: | ---: |
| `legal_documents` | 24,502 | 24,502 | 2,778 |
| `legal_drafts` | 168 | 168 | 50 |
| `legal_contracts` | 817 | 817 | 122 |
| `legal_notices` | 164 | 164 | 44 |
| `legal_poa` | 339 | 339 | 63 |

Of the general document chunks, 14,875 had legislation-like type labels and 9,627 had judgment-like labels. These are provisional chunk counts. Distinct titles are grouping indicators. The audit found article and chunk metadata, but did not establish authoritative document counts by legal class, original file availability, jurisdiction, instrument versions, court or case identity, or provenance for every row. Review the existing labels and source evidence before exposing documents to enterprise users.

The embedding type is `vector(1024)`. A sample of 932 vectors had norms between 0.9999999 and 1.0000001. Repository ingestion scripts name `intfloat/multilingual-e5-large`. The hosted metadata fields checked did not attest the model revision. Preserve the original vectors and indexes. Qualify semantic compatibility against approved samples before assigning an enterprise embedding profile.

## Schema reconciliation

| Repository reference | Hosted comparison | Additive path |
| --- | --- | --- |
| `schema.sql` | Six matching table names and eight legacy RPC signatures. The document table uses a sequence-default bigint rather than identity. Legacy corpus nullability differs, and the hosted vector indexes use HNSW. No relational foreign keys connect the legacy corpus tables. | Retain current IDs, defaults, nullability, indexes, RPCs and metadata. Use table-qualified bigint IDs in mappings. |
| Phase 2A hybrid retrieval | Required vector type and extension are present. The Phase 2A view, functions and lexical indexes are absent. Existing vector RPCs are separate signatures. | Begin with scoped enterprise lexical retrieval. Review any performance indexes and versioned interfaces separately, including DDL lock impact and access grants. |
| Phase 3B enterprise | The `legal_brain` schema, application roles, identity mappings, organizations, jobs and audit tables are absent. The reference script includes a legacy RLS and privilege cutover that can affect existing clients. | Apply the reviewed private-schema candidate after recovery verification. Review legacy containment separately with the owner and affected clients. |
| Phase 3C Knowledge Hub | Enterprise source versions, ACLs, pages, and reviews are absent. Legacy chunk IDs and text lack validated original-page offsets. The Phase 3C reference replaces a size constraint on the enterprise document-version table created by Phase 3B. | Add the Phase 3C tables inside the private enterprise transaction. Integrate existing sources using explicit approvals, immutable version mappings and genuine chunk anchors. |
| Phase 3D Drafting Studio | The legacy correction table has a different record model from scoped corrections and immutable Studio revisions. | Add private Studio structures. Preserve existing corrections and exclude them from automatic promotion into training or style evidence. |
| Phase 4A contracts | Legacy contract chunks have no CLM contract IDs, immutable business versions, or approvals. | Add scoped CLM structures. Link existing evidence only after review. |
| Phase 4B litigation | Legacy judgment chunks have no enterprise matter, proceeding, or filing IDs. | Add litigation structures and scope access independently from legacy classifications. |
| Phase 4C mail | Neither enterprise mailbox/ACL records nor synthetic transport history are present. | Add private records and use synthetic mail for qualification. |
| Phase 4D workpapers and corporate governance | No workpaper or governance schema is installed. | Add the private phase structures and use synthetic writes through existing authorization checks. |

The [candidate renderer](../../scripts/render_hosted_enterprise_schema.py) generates a single transaction from the pinned Phase 3B through 4D references and omits the Phase 3B legacy privilege cutover. It checks for the existing public vector extension and corpus dimensions, protects the new schema from Supabase API roles, uses a lock timeout and refuses to rerun over existing enterprise objects. The Windows rehearsal reproduced the catalog shape in synthetic PostgreSQL 17.5 and compared row digests, legacy ACLs and HNSW definitions before and after. It checked Phase 4D table creation, isolated worker execution privileges and the reapplication guard. The rehearsal used synthetic data and did not restore a real backup or modify Supabase.

## Recovery and application gate

Supabase reports no available physical backups, with PITR disabled. A PostgreSQL 17.12 client used the provider CA and certificate and hostname verification to create a 142,565,083-byte EFS-encrypted custom archive with 780 catalog entries. The separate encrypted role export excludes password hashes. The public corpus restored to isolated encrypted PostgreSQL 17 storage, including all six tables and five valid HNSW indexes. All six record, ID, and content/vector fingerprints matched the hosted baseline. The archive also contains provider-managed metadata. The restore rehearsal covered the public corpus. Retain the archive and the recovery key in the owner's approved encrypted backup boundary. [Supabase backups](https://supabase.com/docs/guides/platform/backups) · [PostgreSQL TLS](https://supabase.com/docs/guides/database/psql)

Backup inspection found zero Supabase Storage objects. Keep a separate Storage manifest. If objects appear, use an authorized Storage/S3 listing and backup into the approved encrypted destination and verify checksums and recovery. Resolve original-file references with the source owner before assuming those files can be recovered from database records. [Storage object backup](https://supabase.com/docs/guides/storage/management/download-objects)

After recovery verification, the controlled migration applied candidate `ae35a4ae95117cd26962f2faf9231750ea9292a58897a6a21adc65b765356037`. The transaction recorded it in `legal_brain.hosted_schema_migrations` after checking legacy corpus fingerprints, published RPC metadata, indexes, role grants and storage counts. The six table fingerprints also matched in a new read-only transaction after commit. Keep those comparisons as acceptance checks for later changes.

## Source integration and account setup

The reviewed-source adapter groups table-qualified legacy chunks by matching original title and recorded source locator. Missing grouping metadata leaves one candidate per original chunk. The private candidate view covers 3,057 groups and all 25,990 chunks across legislation, judicial materials, memoranda, contracts, notices, and powers of attorney. A candidate classification grants no access. An operator can publish a reviewed group or selected excerpts using exact original digests, a provenance reference, a reviewer with `knowledge.review`, and a named recipient in the same entity. Public legislation and judicial authorities require verified HTTPS evidence. Internal and confidential sources require separate review and exactly matching internal provenance.

Published groups share an immutable enterprise document and version. Each passage retains its original table, record identifier, exact text, digest, and evidence reference. Every read rechecks current digests, revocation, the recipient ACL, and tenant scope. Citation verification uses the original table and record locator where original page offsets are unavailable. The existing vectors are preserved and their model remains unverified. Keep live integrations and third-party model calls disabled.

The scoped lexical index normalizes Arabic text for search and includes English terms derived from the official translations for the four reviewed provisions. The terms are limited to the search index. Quotation and evidence endpoints continue to use the original text and authority reference. [Commercial Companies English text](https://uaelegislation.gov.ae/en/legislations/1542/download#page=7) · [Labour Relations English text](https://www.uaelegislation.gov.ae/en/legislations/1541/download#page=17)

The owner-approved containment transaction enabled RLS on all six original tables and removed broad direct privileges and execution on eight legacy search RPCs. Unauthenticated HTTPS checks returned 401 and unauthorized signed-in checks returned 403 on all six tables. The existing service role retained its prior execution access and passed six zero-row table checks. The dependency review found no dependent database views or custom corpus triggers. Existing offline clients using general public credentials need an explicitly scoped access path. Retained provider metrics cannot establish the activity of external clients outside their retention window.

Configure the authorized owner account directly in the existing project's Supabase Auth account controls. The application operator then maps the exact HTTPS issuer and Auth user ID to a scoped enterprise profile and approved memberships. Use separate non-inheriting app and worker logins, TLS verification, and separate Fly secret stores. Reserve administrative access for backup and migrations. Confirm public Data API containment and impacted-client handling with the owner before hosted acceptance.
