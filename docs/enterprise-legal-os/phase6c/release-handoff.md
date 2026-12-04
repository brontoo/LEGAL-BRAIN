# Phase 6C coordinated release handoff

**Status: hosted acceptance pending.** The intended application URL is `https://legal-brain-six.vercel.app/`. Codex Cloud returned a proxy CONNECT 403 before reaching that domain. Cloud status showed restricted egress and no provider identity. No hosted changes or production merge were performed.

## Authorized release targets

| Component | Existing target |
| --- | --- |
| Git | `brontoo/LEGAL-BRAIN`, integration branch `release/vercel-integration`, production branch currently `main` |
| Vercel | Team `elavukatoo-7058s-projects`, project `legal-brain`, ID `prj_0gowHVYrLjTHPFX5LaPUjuNMxN83`, root `frontend` |
| FastAPI | Singapore service historically recorded as `legal-brain-preview-api`, web Machine `48ee74dc0e5938` |
| Worker | Historically recorded private Singapore worker Machine `683e761c622628`, start command `python -m enterprise.worker --serve` |
| Database | Existing Supabase project `akpoyueqzpmezgbnmcdc` |

The Fly configuration checked into the repository describes an older, different Tokyo service. Use current provider configuration and verify exact project, scope, region, service sizing, worker command and live image digests before changing them. Current hosted revisions and Vercel alias ownership still need live verification. [Prior hosted evidence](../../deployment/deployment-completion-report.md) · [Environment inventory](../../deployment/environment-variables.md)

## Ordered release gates

1. From an authorized terminal, verify CLI identities with `vercel whoami`, `fly auth whoami` and `supabase projects list`. Retrieve the existing Vercel project and deployments with `vercel project inspect legal-brain --scope elavukatoo-7058s-projects` and `vercel ls legal-brain --scope elavukatoo-7058s-projects`. Verify the existing FastAPI app with `fly status -a legal-brain-preview-api` and `fly machine list -a legal-brain-preview-api`. Resolve the private worker's actual app slug by its machine ID, then record each running image and rollback digest. Keep secrets in provider stores.
2. In Vercel, pause automatic production deployment for this coordinated change or put a reviewed ignore-build gate on the production branch. Keep existing Preview protection. Record the currently assigned production deployment ID and rollback target. The feature branch disables its own Git-triggered deployment in `frontend/vercel.json`.
3. On the authorized database host, validate that the migration DSN points to the authoritative project. Use the provider CA and hostname verification, check the verified backup and hosted migration ledger, and compare the pending IDs and file hashes. Then execute the read-only baseline below. Keep the fingerprints and any backup inside the authorized data boundary.

   ```sh
   sha256sum -c docs/enterprise-legal-os/phase5a/migrations.sha256
   psql "$LEGAL_BRAIN_MIGRATION_DSN" -X -At -f scripts/phase3c_plus_preservation.sql > before.txt
   ```

4. The pending sequence is `20261204000100_knowledge_administration.sql`, `20261204000200_knowledge_embedding_qualification.sql`, and `20261204000300_legal_operations.sql`. Apply only entries confirmed absent from the production ledger, in order. For each reviewed unapplied file run `psql "$LEGAL_BRAIN_MIGRATION_DSN" -X -v ON_ERROR_STOP=1 -f migrations/FILE.sql` and record the result and hash in the existing ledger. Execute `psql "$LEGAL_BRAIN_MIGRATION_DSN" -X -At -f scripts/phase3c_plus_preservation.sql > after.txt` and compare with `diff -u before.txt after.txt`. Verify all 25,990 legacy chunks and vectors, two revision records, five valid HNSW definitions and the six raw table and eight restricted RPC denials. Preserve semantic qualification and scoped curator enrollment gates. [Phase 3C+ activation](../phase3c-plus/activation.md) · [Phase 5A activation and quarantine](../phase5a/activation.md)
5. Build the reviewed Git commit. Use `docker build --label org.opencontainers.image.revision="$(git rev-parse HEAD)" -t legal-brain-backend:phase6c .` with the approved build configuration. Push the verified immutable image to the existing authorized registry, then update the existing web and worker machines with the digest through their reviewed provider configuration. Preserve volume, memory, private networking and TLS settings. Verify web liveness, startup role restrictions, a scoped login, a leased synthetic job and one Operations reminder under the worker identity.
6. Link the CLI to the verified existing Vercel ID using the existing team configuration, then run `vercel deploy --target preview --scope elavukatoo-7058s-projects` with the project configured to build `frontend`. Set the Preview `LEGAL_BRAIN_APP_ORIGIN` to the exact protected Preview origin and set Production to `https://legal-brain-six.vercel.app`. Keep demo disabled and retain the server-only ingress key and matched FastAPI origin settings. Inspect the candidate commit and environment before exercising the protected Preview with an approved synthetic identity. Test root without application sign-in, restricted anonymous APIs, cross-entity denials, all modules, document exports, uploads, and the worker.
7. After signed acceptance, integrate the reviewed release lineage into `main` through a separate GitHub PR while the automatic production gate is held. Create a production-target deployment while skipping domain assignment using `vercel deploy --prod --skip-domain --scope elavukatoo-7058s-projects`. Verify project ID, commit metadata, build, loaded assets, anonymous denials, and backend health. The temporary host cannot complete a browser write under the primary-domain-only origin policy. Require the full protected Preview sign-in journey before promotion and verify production-origin sign-in immediately after assignment.
8. Assign the approved deployment with `vercel promote DEPLOYMENT --scope elavukatoo-7058s-projects` after confirming the domain mapping in the project. Independently open the primary URL, check the served commit, verify the public homepage and anonymous API denials, then verify the synthetic authenticated workspace journey at the exact primary origin. Record the production ID, backend and worker digests, migration evidence and browser evidence. Restore the intended Git policy only after successful smoke tests.

## Recovery

Keep the previous verified frontend deployment and corresponding backend and worker image digests available. If primary verification fails, restore that deployment and matching runtime revisions. The migration quarantine scripts preserve rows and narrow only the new runtime grants. Keep the corpus containment and original fingerprint baseline. Full hosted recovery remains a separate qualification.

The existing password sign-in and origin checks remain in place. SSO or passwordless would require a separately configured and qualified identity provider. No additional paid resources were provisioned.
