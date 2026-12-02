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

Supabase reports no available physical backups, with PITR disabled. A verified recovery artifact is pending. Before modifying the site database, obtain the owner's approved encrypted destination and recovery route. For a local logical backup, use PostgreSQL 17 or a compatible newer client, the provider CA, and a verified TLS direct or session-pooler connection. Use an authorized operator credential supplied through a secure local mechanism. Preserve a consistent custom-format archive, a separately protected record of roles and grants without password hashes, provider settings and extension versions, and migration history. Keep archive checksums and manifests in the same approved recovery boundary. Validate the archive with `pg_restore --list`, then perform a local restoration with compatible extensions. Compare counts, exact IDs, row and vector digests, indexes, relationships and function signatures using the same snapshot or accounting for concurrent writes. Verify the restored authorization behavior before declaring recovery ready. [Supabase backups](https://supabase.com/docs/guides/platform/backups) · [PostgreSQL TLS](https://supabase.com/docs/guides/database/psql)

Backup inspection found zero Supabase Storage objects. Keep a separate Storage manifest. If objects appear, use an authorized Storage/S3 listing and backup into the approved encrypted destination and verify checksums and recovery. Resolve original-file references with the source owner before assuming those files can be recovered from database records. [Storage object backup](https://supabase.com/docs/guides/storage/management/download-objects)

After recovery is verified, record the reviewed migration artifact and its checksum, verify the target identity and plan capacity, and apply under a controlled transaction. Record each application and its before-and-after checks. Stop on an unexpected authorization, relationship, count, digest or retrieval change. Preserve the ability to disable the new ingress and worker without touching the corpus.

## Source integration and account setup

Use scoped link records to resolve a legacy table and original chunk ID to approved enterprise source and version IDs. Capture an immutable content digest at approval and reauthorize the source and exact version on every read, export, citation, and job. Review classification, confidentiality, jurisdiction, case number, instrument identity and version with a human authorized for the source. Preserve the real source file, article or chunk locator whenever supported. Where the original page is unknown, verify against the approved chunk and record that locator explicitly. The current page-based verifier needs an adapter for this evidence. Keep unreviewed provenance and unapproved sources out of normal retrieval. Keep live integrations and third-party model calls disabled.

Configure the authorized owner account directly in the existing project's Supabase Auth account controls. The application operator then maps the exact HTTPS issuer and Auth user ID to a scoped enterprise profile and approved memberships. Use separate non-inheriting app and worker logins, TLS verification, and separate Fly secret stores. Reserve administrative access for backup and migrations. Confirm public Data API containment and impacted-client handling with the owner before hosted acceptance.
