# Phase 3C+ and Phase 5A activation package

Activation requires coordinated review by an authorized operator. The tested package is for the existing protected Vercel Preview, persistent FastAPI service, private worker and authoritative Supabase project. Provisioning cost in the executed scope was USD 0. The Vercel Git configuration disables deployments from both feature branches. The hosted release checkpoint is `c58cabf0c9a26d47a1d820a00c3430a0e5fb195a`.

1. Review the protected baseline, migration history and approval record on the authorized host. Check the package from the repository root with `sha256sum -c docs/enterprise-legal-os/phase5a/migrations.sha256`.
2. Execute the Phase 3C+ preflight, corpus fingerprints and access checks in the documented order. Verify that the original 25,990 legal chunks, embeddings, original identifiers and five HNSW indexes remain preserved. The Operations migration targets private `legal_brain` tables and projections. [Phase 3C+ activation](../phase3c-plus/activation.md)
3. On the isolated qualification database, apply the two Phase 3C+ migrations and then `20261204000300_legal_operations.sql`. Inspect version lineage and source access with distinct authorized and unauthorized identities. Review the actual grants to the application worker login and the private schemas.
4. Following owner approval for hosted activation, apply only the reviewed pending migrations with the authorized migration role and `ON_ERROR_STOP`. Stage the matching FastAPI, worker and protected front-end builds together. Keep the existing authentication and separate synthetic evaluation entities. Verify lexical behavior until embedding qualification is complete.
5. Exercise source updates, independent deadline confirmation, evidence revocation, retries, sensitive cross-module access, in-app delivery, and recipient revocation. Compare the preflight and postflight corpus fingerprints. Keep external dispatch, production and unqualified rule activation outside this checkpoint.

## Quarantine and restoration

Quarantine by pausing Phase 5A operations at the application tier and applying `phase5a_legal_operations_quarantine.sql`. It withdraws runtime data access and the worker's Phase 5A execution grant while preserving operations records, revision history, and source events. Other module workers retain their existing permissions. Take a private backup and capture scoped queue counts for operational recovery. A pending queue can include overdue entries; review a controlled resume against the existing revision, recipient access and source evidence rules.

Restore with `phase5a_legal_operations_restore.sql` after the matching application and worker versions are ready. Confirm cross-organization denial before reopening the route. The synthetic recovery test proves history retention, denied access under quarantine and cross-organization denial after restoration. Hosted restoration and production recovery qualification remain pending.
