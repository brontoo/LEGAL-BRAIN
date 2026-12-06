# LEGAL BRAIN production runbook

This is the authoritative production release procedure for `brontoo/LEGAL-BRAIN` and the existing primary domain `https://legal-brain-six.vercel.app/`. Main is authoritative. The current recovery follows PRs #15 and #16 at `c34b8093e9a5eda1d09ddf0ae038587fdc3096a9`. See the [branch audit](branch-audit.md).

| Service | Existing production target |
|---|---|
| Vercel | Team `elavukatoo-7058s-projects`, project `legal-brain`, primary domain `legal-brain-six.vercel.app` |
| FastAPI | Fly app `legal-brain-preview-api`, Machine `48ee74dc0e5938` |
| Background and Drive worker | Fly app `legal-brain-private-worker`, Machine `683e761c622628` |
| Database | Supabase project `akpoyueqzpmezgbnmcdc` |

Use the existing infrastructure and budget. Keep public homepage access, browser sessions for private features, the production-disabled demo switch and the existing exact-origin and ingress checks. Keep automatic production promotion paused during coordinated changes. Record the active production deployment ID, both running Fly image digests, exact environment configuration references and database backup checkpoint before staging. Verify deployments by immutable digest and the intended Git commit. Restore the previous images and Vercel deployment if verification fails. Revoke scoped approvals or disconnect a connector to suspend new features without removing existing records.

## Verify access and database preservation

From a provider-authorized PowerShell terminal, load the operator DSN from the approved secret manager with `sslmode=verify-full` and the verified Supabase CA. The DSN must identify the existing project and must never appear in the release report. Verify Git remote, provider identities, and machine assignments.

```powershell
$ErrorActionPreference = 'Stop'
git fetch origin main fix/restore-connected-production
git rev-parse origin/main
git rev-parse origin/fix/restore-connected-production
vercel whoami
vercel project inspect legal-brain --scope elavukatoo-7058s-projects
fly auth whoami
fly machine status 48ee74dc0e5938 -a legal-brain-preview-api
fly machine status 683e761c622628 -a legal-brain-private-worker
supabase projects list
Get-FileHash migrations/20261206* -Algorithm SHA256
```

Review the migration ledger before running anything. The recovery migrations depend on the hosted corpus bridge, containment, group review, indexed search, Phase 3C+ administration and qualification, Phase 5A, and `20261206000100_owned_archive_read.sql`. If the archive-read migration is absent, apply it in order using the [previous recovery checkpoint](connected-production-recovery.md).

```powershell
$Db = $env:LEGAL_BRAIN_MIGRATION_DSN
if (-not $Db) { throw 'Load the existing approved Supabase operator DSN first.' }
psql "$Db" -X -v ON_ERROR_STOP=1 -At -f scripts/phase3c_plus_preservation.sql > corpus-before.txt
if ($LASTEXITCODE) { throw 'Baseline failed' }
psql "$Db" -X -v ON_ERROR_STOP=1 -f migrations/20261206000200_owned_archive_model.sql
if ($LASTEXITCODE) { throw 'Model authorization migration failed' }
psql "$Db" -X -v ON_ERROR_STOP=1 -f migrations/20261206000300_hosted_drive_worker.sql
if ($LASTEXITCODE) { throw 'Drive connector migration failed' }
psql "$Db" -X -v ON_ERROR_STOP=1 -At -f scripts/phase3c_plus_preservation.sql > corpus-after.txt
if ($LASTEXITCODE -or (Compare-Object (Get-Content corpus-before.txt) (Get-Content corpus-after.txt))) {
  throw 'Original corpus preservation failed'
}
```

The reviewed migration SHA-256 values are:

| Migration | SHA-256 |
|---|---|
| `20261206000200_owned_archive_model.sql` | `cb5d8ec2d8b7bfad3a606041fd3dd7a9337b6451e4d1fbd5c46f35a7bfbf914f` |
| `20261206000300_hosted_drive_worker.sql` | `1f6f281042321d464d8ee0e0719c7d32d6b55b81d44934103c4e8e86c6ce6323` |

Each migration is transactional and should be applied once and recorded in the ledger. Require exactly 25,990 original chunks and matching hashes, vector counts, native index definitions, original revision counts, and closed anonymous/public corpus routes. A migration does not authorize any collection or Drive source.

## Gemini and original source approvals

Run `python -m scripts.gemini_readiness` on the authorized host with the approved `GOOGLE_API_KEY` or `GEMINI_API_KEY`. It returns available generation-model IDs and checks the same LangChain client used by the legal stack using fixed synthetic prompts. Run again with the approved exact `LEGAL_BRAIN_GEMINI_MODEL` selected from the model catalog. Require successful connectivity, tool calling and streamed output. The connector does not need Gemini credentials.

Configure the approved named key and model on the existing FastAPI application. Use secret import or provider UI with values from the secret manager. For PowerShell without putting the credentials in the invocation:

```powershell
if (-not $env:GEMINI_API_KEY -or -not $env:LEGAL_BRAIN_GEMINI_MODEL) { throw 'Load approved Gemini credentials and model.' }
@("GEMINI_API_KEY=$env:GEMINI_API_KEY", "LEGAL_BRAIN_GEMINI_MODEL=$env:LEGAL_BRAIN_GEMINI_MODEL") |
  fly secrets import --stage -a legal-brain-preview-api
if ($LASTEXITCODE) { throw 'Fly secret staging failed' }
```

Confirm whether `GOOGLE_API_KEY` is already present, because the app gives it precedence. Maintain a single approved key. Confirm that external SDK tracing and debug payload logging are disabled. Approve the handling of user-submitted prompts and selections before users submit private text.

Review collections in the existing curated corpus inventory. A privileged operator can use `legal_brain.corpus_snapshot(key)` to obtain the ordered original IDs and digests for a reviewed collection. For each approved collection, use the SQL below after inspecting the genuine source, recorded locator, reviewer authority, service provider and confidentiality classification. Use only official legislation or judicial sources for authoritative classification. Earlier memoranda, contracts, notices and POAs may be explicitly allowed as drafting references. Client files or third-party information require specific documented processing authorization for Gemini. A human reader grant remains necessary for every user and the original scope is the enrolled entity without a matter hint.

```sql
select legal_brain.approve_archive_model(
  '<owned-connector>'::uuid, '<legal_documents-or-other-original-table>',
  '<authorized-knowledge-reviewer>'::uuid, array[<ordered-reviewed-bigint-ids>]::bigint[],
  array[<ordered-single-quoted-source-digests>]::text[],
  '<official_legislation|judicial_decision|administrative_regulatory|drafting_precedent>',
  '<verified-https-authority-reference>', '<external-processing-decision-reference>',
  '<exact-approved-Gemini-ID>', '<approval-expiration-UTC>'::timestamptz);
```

Pass SQL `NULL` for the reference field on prior drafting materials. Approvals pin exact original members and source digests. To revoke a collection, set its `legal_brain.archive_model_approvals.revoked_at` to `statement_timestamp()`. Do not reuse an old approval by clearing that field or editing its reviewed members. Issue a new approval for changed content. Removing a reader grant also closes their dependent history and drafts. Documents downloaded previously remain outside system control.

## E5 and real retrieval

Provide a privately mounted, pinned multilingual E5 large snapshot and a reviewed manifest as `LEGAL_BRAIN_KNOWLEDGE_E5_PATH` and `LEGAL_BRAIN_KNOWLEDGE_E5_MANIFEST`. The web image and machine must be qualified for local CPU model loading at the approved resource size. Use the existing signed snapshot procedure. The qualification command compares original vectors with the same normalized `passage: ` encoding for every approved group member. It does not replace embeddings or index data.

```powershell
python -m scripts.qualify_archive_model_embeddings '<approval-uuid>'
python -m scripts.qualify_archive_model_embeddings '<approval-uuid>' --activate
```

Run controlled authorized retrieval before activation and compare distinct queries in lexical and hybrid modes. An unqualified collection uses lexical search. Actual semantic readiness requires hosted weights, qualification coverage and evaluation of real searches and citations. [Snapshot procedure](../enterprise-legal-os/phase3c-plus/activation.md)

## Drive activation on the existing private worker

Share only authorized roots with a dedicated read-only service account. Use individual Drive ACLs mapped to existing LEGAL BRAIN identities. The worker does not expand group, public link or domain ACLs. Enroll one connector with the existing scope and a dedicated LOGIN with no administrative privileges or runtime-role membership except `legal_brain_sync`. Use the approved approach for provisioning the login secret. Configure a maintained ClamAV scanner that already fits the approved infrastructure budget and expose its private Unix socket to the worker. Use a credential file mounted with mode `0600`. The runtime never writes to Drive.

```sql
-- Perform these changes using the separately authorized operator connection.
grant legal_brain_sync to <approved-dedicated-sync-login>;
insert into legal_brain.knowledge_connectors
  (id,org_id,entity_id,operator_id,sync_login,label,provider,drive_id,state)
values ('<connector>', '<org>', '<entity>', '<operator>', '<sync-login>',
  'Approved Drive scope', 'google_drive', '<shared-drive-id>', 'disconnected');
insert into legal_brain.knowledge_roots(connector_id,external_id,category)
values ('<connector>', '<approved-folder-id>', 'legislation');
insert into legal_brain.knowledge_principals(connector_id,org_id,entity_id,external_principal,user_id)
values ('<connector>', '<org>', '<entity>', '<approved-user-email>', '<approved-profile>');
-- After checking Drive identity, bound roots, scanner and TLS
update legal_brain.knowledge_connectors set state='active'
where id='<connector>' and provider='google_drive' and state='disconnected';
```

Use SQL `NULL` as `drive_id` only for an approved non-shared root. Use a direct or session-mode database connection with verified TLS because the sync lease is session-bound. Configure `LEGAL_BRAIN_SYNC_DATABASE_URL`, `LEGAL_BRAIN_DRIVE_CREDENTIALS` (private file path), and `LEGAL_BRAIN_DRIVE_CLAMD_SOCKET` on the worker only. Set `LEGAL_BRAIN_DRIVE_CONNECTOR_ID` once ready to start periodic polling with the existing private worker. For an authorized manual pass:

```powershell
fly ssh console -a legal-brain-private-worker --select -C "python -m knowledge.drive_hosted --reconcile"
```

For one approved reference file, inspect `knowledge_sources` and `knowledge_versions` with the operator. Match connector, Drive ID, original provider version, and current document version. Verify parsed page/chunk content through an approved reader and denial for an unmapped account. Run again and confirm no new version of unchanged content. Exercise a controlled approved-file edit and ACL revocation. A source needs fresh checked individual access, a clean scan and successful extraction before publication. Ingested content enters the private Knowledge Hub. It becomes eligible for model retrieval only through the existing reviewed public-source gates. OCR page provenance and review restrictions continue to apply.

## Stage and promote

1. Build candidate web and worker images from the reviewed SHA with the existing Docker/Fly packaging. Record both immutable image references and current rollback references. In Vercel, keep production-domain auto-assignment disabled and stage the matching Git commit and production environment. Keep the existing private preview protection. When the build needs a preview origin, configure its approved preview origin separately from the primary domain.
2. Update the existing Fly web and private worker on the reviewed image, preserving their process, memory, volumes, service, private networking and secret mounts. Inspect Machine health, runtime database connection and worker logs without logging prompts, source text or tokens. Verify the approved actual database and both migrations before enabling connector or model access. Verify production Vercel server-side health, backend URL, origin and ingress settings.
3. Run `python -m scripts.accept_functional_recovery approved-acceptance.json --url https://<approved-team-deployment>.vercel.app` on the authorized operator machine. Load the private account using `LEGAL_BRAIN_ACCEPTANCE_EMAIL` and `LEGAL_BRAIN_ACCEPTANCE_PASSWORD` and use the Vercel protection token only if configured. The private fixture JSON contains `scope` (organization and entity UUIDs), `queries` (each includes `prompt`, `classification`, `table` such as `public.legal_documents`, `id`, and enrolled `connector`), `memorandum` (generate request), `studio` (title, document type, language, and authorized intake), and `drive` (connector, file_id, provider_version, digest, and a distinctive authorized search term). Supply `--require-semantic` to fail acceptance when no verified original citation came from a qualified semantic result. Use distinct approved statutory and judicial sources. Verify genuine stage events, authorized original quotations and exports. Exercise all ten employee profiles, existing module navigation, Drive synchronization and RLS through the exact staged configuration.
4. Integrate through the reviewed GitHub pull request after qualification, keeping automatic promotion paused. Verify the signed-off candidate tree matches the Git SHA selected on Vercel. In the existing project, open the verified **Production** deployment and use **Promote to Production** when it is safe to change the primary alias. Open the exact primary domain and rerun the acceptance command with no `--url`. Record the exact Vercel deployment ID, Git SHA, backend and worker revisions, migration ledger and acceptance evidence. Capture primary-domain screenshots with confidential text excluded.
5. Retain the rollback targets until their review window closes. Confirm branch references and active work before cleanup.


For a staged image already reviewed and published in the existing Fly registry, the in-place commands are:

```powershell
if (-not $env:LEGAL_BRAIN_WEB_IMAGE -or -not $env:LEGAL_BRAIN_WORKER_IMAGE) { throw 'Load the reviewed digest-pinned images.' }
if ($env:LEGAL_BRAIN_WEB_IMAGE -notmatch '@sha256:[0-9a-f]{64}$' -or
    $env:LEGAL_BRAIN_WORKER_IMAGE -notmatch '@sha256:[0-9a-f]{64}$') { throw 'Image references must pin a digest.' }
fly machine update 48ee74dc0e5938 -a legal-brain-preview-api --image $env:LEGAL_BRAIN_WEB_IMAGE --yes
if ($LASTEXITCODE) { throw 'Web update failed' }
fly machine update 683e761c622628 -a legal-brain-private-worker --image $env:LEGAL_BRAIN_WORKER_IMAGE --yes
if ($LASTEXITCODE) { throw 'Worker update failed' }
fly machine status 48ee74dc0e5938 -a legal-brain-preview-api
fly machine status 683e761c622628 -a legal-brain-private-worker
vercel inspect https://legal-brain-six.vercel.app --scope elavukatoo-7058s-projects
```


## Recovery evidence

The candidate passed 1,584 historical regression tests, 5 new functional PostgreSQL/pgvector tests, 7 existing Knowledge Hub tests, 2 owned-archive and Drive inventory tests, 6 document parser tests including controlled Arabic OCR, and 45 frontend input checks. The connected Next.js production build, lint and TypeScript passed. Chromium exercised the public homepage, anonymous access denial, authenticated module navigation, the ten-person office and five viewport widths against the private PostgreSQL fixture over local HTTPS. The disposable compare showed identical original-schema fingerprints before and after the two migrations. That disposable fixture does not contain the production corpus.

The graph acceptance exercised the actual tool, quotation verification, polishing, independent review and final handoff stages through the application. Model responses and Drive API transport were controlled locally. Original vectors were tested with synthetic fixtures and manifest gating. Codex Cloud returned HTTP 403 for requests to the primary site, Vercel, Fly.io, Supabase, Gemini and Drive. Apply and verify these changes using the provider procedures above. Live Gemini, original semantic retrieval, approved Drive extraction, production fingerprints and the exact primary-domain release are pending.
