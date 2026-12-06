# Connected production recovery through PR #16

This checkpoint records the earlier browsing restoration. For current deployment and the subsequent model and Drive integration, follow the [production runbook](production.md).

The owner brief calls for direct homepage access and verified sessions for private legal work. The homepage and public navigation omit account prompts. A visitor who selects a protected workflow can use the contextual private access entry. Existing session reuse, exact-origin checks and entity selection remain in place. The conversational engine, draft review, evidence verification, office roles and original portraits remain in the existing architecture.

## What caused the regression

- PRs #13 and #14 selected sample mode on the primary build. In that mode the BFF and client fetch wrapper replace real requests with fixtures and bypass workspace session lookup. PR #15 restores connected production by default. This follow-up also fails closed if a demo build receives requests at the exact primary hostname. Connected health now checks FastAPI.
- `88716b3` includes the historical FastAPI, five retrieval families, drafting and orchestration. `bb544fc` and `f4d561f` introduced numbered evidence and draft citation verification. `8aecd97` implements the earlier hybrid retrieval path. `31cc394` introduces scoped access and `6297287` moves archive and model retrieval onto the reviewed enterprise projection. `2a24298` adds scoped Studio review and exports. These are source-history checkpoints. Running conditions for their historical deployments were outside this verification.
- The existing engine still uses `legal_agent.py`, `smart_office.py`, the standalone `ask_brain.py` and `app_chainlit.py` entries, and existing authority, citation, review and revision code. The original ingesters use multilingual E5 and the `passage: ` prefix. Connected query encoding uses the locally pinned `query: ` encoder and per-version qualification. Otherwise legal retrieval may fall back to lexical search. The actual hosted Gemini model ID and E5 snapshot still require verification.
- The public corpus containment and legal publication policy stay in force. The new Original private archive reads records through a limited server-side function from the existing tables. It preserves the table name, original record ID and content digest. One archive connector can own each original family. An operator must record ownership and grant each authorized reader the appropriate families. Browsing does not give a record legal authority, publish it, copy data or include it in model prompts. Publication and external-model access continue through the existing reviewed source workflow.
- The Drive helper enumerates a specifically approved folder using a metadata-only service identity and prints counts. It avoids file contents, indexes and provider writes. Drive ingestion remains gated by the fixture-only synchronization worker, scanner, identity mapping, and approved reconciliation. The helper does not enable production synchronization.

## Provider access and rollout

Use the current Vercel project `legal-brain` in `elavukatoo-7058s-projects`, Supabase project `akpoyueqzpmezgbnmcdc`, Singapore Fly web app `legal-brain-preview-api` Machine `48ee74dc0e5938`, and private Fly worker app `legal-brain-private-worker` Machine `683e761c622628`. From an authorized PowerShell terminal, confirm the identities and machine IDs:

```powershell
vercel whoami
vercel project inspect legal-brain --scope elavukatoo-7058s-projects
fly auth whoami
fly machine status 48ee74dc0e5938 -a legal-brain-preview-api
fly machine status 683e761c622628 -a legal-brain-private-worker
supabase projects list
git fetch origin main fix/restore-connected-production
Get-FileHash migrations/20261206000100_owned_archive_read.sql -Algorithm SHA256
```

Migration SHA-256 is `84b5c9c0c4982a30a703612421f347050ccefaf4209bd2600c2fdf6baf203cfe`. Verify the authoritative project, TLS, backup and migration ledger first. With the approved operator DSN already in the environment, record before and after aggregate fingerprints:

```powershell
psql "$env:LEGAL_BRAIN_MIGRATION_DSN" -X -v ON_ERROR_STOP=1 -At -f scripts/phase3c_plus_preservation.sql > corpus-before.txt
psql "$env:LEGAL_BRAIN_MIGRATION_DSN" -X -v ON_ERROR_STOP=1 -f migrations/20261206000100_owned_archive_read.sql
psql "$env:LEGAL_BRAIN_MIGRATION_DSN" -X -v ON_ERROR_STOP=1 -At -f scripts/phase3c_plus_preservation.sql > corpus-after.txt
Compare-Object (Get-Content corpus-before.txt) (Get-Content corpus-after.txt)
```

Apply the archive migration once, after confirming the earlier Phase 3C+ and Phase 5A prerequisites in the ledger. Record the migration there after commit. Require a zero-difference corpus report, including all 25,990 original passages and vectors, two old revisions and five original HNSW indexes. The earlier six-table and eight-RPC denials remain required.

In the authorized SQL editor, confirm the intended legacy connector and its organization/entity ownership, then add the reviewed ownership and reader grants. The values below are placeholders. Use the actual UUIDs and authorized government or organization reference. Grant only fully authorized families. The new records begin empty.

```sql
insert into legal_brain.owned_archive_ownership(family,connector,ownership_ref)
values ('legal_documents','<approved-connector-uuid>','<approved-ownership-reference>');
insert into legal_brain.owned_archive_grants(connector,reader,family,authorization_ref)
values ('<approved-connector-uuid>','<approved-reader-uuid>','legal_documents','<approved-access-reference>');
```

To revoke access, set `revoked_at=statement_timestamp()` for that connector, reader and family. Never grant raw table or RPC access.

Use approved host secret settings to verify the model catalog without sending document text. Set `LEGAL_BRAIN_GEMINI_MODEL` on the web service to the verified model ID if the existing default is unavailable, and verify credentials without printing their values. Qualify the pinned E5 snapshot using the existing Phase 3C+ read-only procedure. On an authorized Drive workstation, set the approved exact root, optional shared Drive ID and metadata-only service account file as `LEGAL_BRAIN_DRIVE_INVENTORY_ROOT`, `LEGAL_BRAIN_DRIVE_INVENTORY_SHARED_DRIVE` and `LEGAL_BRAIN_DRIVE_INVENTORY_CREDENTIALS`. Then run `python -m scripts.inventory_approved_drive`. Reconcile approved files with existing locators before activation work.

Stage matching frontend, FastAPI and private worker artifacts on existing infrastructure. Keep Vercel production promotion paused. Use the exact production origin `https://legal-brain-six.vercel.app`, the approved FastAPI URL and shared server-only ingress setting. Keep the protected Preview origin separate. Record the current deployment and both Fly image digests as rollback targets. Follow the existing coordinated release sequence and verify the exact primary domain after promotion. [Coordinated release](../enterprise-legal-os/phase6c/release-handoff.md) · [E5 qualification](../enterprise-legal-os/phase3c-plus/activation.md)

## Evidence and outstanding acceptance

Local fixture tests cover archive record identity, Arabic matching, wrong-family and cross-organization denial, revocation, and the isolation of original passages from legal research. Treat localized browser evidence and database fingerprints from the fixture as engineering verification only. The Cloud proxy returned CONNECT 403 for the primary domain, Vercel, Fly.io, Supabase, Drive and Gemini. No live provider validation, migration, real Drive ingestion, real model call or production promotion was performed.

Before publication require the hosted acceptance from the incident brief, including real authorized corpus reads, exact statutory and available judicial citations, different legal queries, genuine draft generation and reviewer evidence, DOCX/PDF content checks, original fingerprints and verified anonymous denial. If live Drive synchronization is a release gate, hold promotion until the source scanner, production connector/identity model and approved read-only ingestion workflow have been qualified on the existing infrastructure.
