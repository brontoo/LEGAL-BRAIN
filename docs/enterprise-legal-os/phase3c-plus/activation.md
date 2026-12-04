# Coordinated hosted activation

Keep the existing authoritative Supabase, protected Vercel release Preview, 4 GiB Singapore backend and private 512 MiB worker. The development branch disables automatic Vercel Git deployment for this branch through the frontend project configuration. Deploy this change only after reviewing the backend, SQL and frontend together. Use existing resources within the approved budget.

## Rehearsal and preservation

The ordered inputs are the baseline schema, Phase 2A, Phase 3B through Phase 4D, the four existing December 2–3 bridge, containment and keyword migrations, and the two December 4 migrations. On the hosted database apply only the two additive December 4 migrations after confirming the rest are already applied. Verify the IDs, reviewed checksums, existing protection and current approved sources. Before and after applying SQL, run `scripts/phase3c_plus_preservation.sql` on the authorized host. Compare corpus records, vectors, draft revisions, HNSW definitions and raw SELECT denials. The script emits fingerprints and counts and prints no original source content.

Apply SQL with `ON_ERROR_STOP` using the authorized migration role. Each migration is transactional. Provision a curator by inserting the reviewed connector and already scoped advisor IDs into `legal_brain.corpus_curators`. Do not broaden legacy table grants. Enroll only identities explicitly authorized to inspect that connector's original confidential candidates.

## Compatibility qualification

Place the exact supported multilingual E5 snapshot on the approved host. Create `knowledge-embedding-manifest.json` containing `model`, exact `revision`, and `files` mapping every relative snapshot asset path to its SHA-256 checksum. Set `LEGAL_BRAIN_KNOWLEDGE_E5_PATH` to its directory, and `LEGAL_BRAIN_KNOWLEDGE_E5_MANIFEST` to the SHA-256 of the manifest. Keep both unset until the qualification run. A single encoder is shared within the backend process, with admission limited to one concurrent corpus inference. Never configure the encoder on the worker.

From an authorized local host, use the scoped application DSN and a short-lived approved application token in `LEGAL_BRAIN_COMPATIBILITY_SESSION`. Run `PYTHONPATH=. python scripts/qualify_knowledge_embeddings.py --authorized-host --org <org> --entity <entity> --version <version>` with one to eight reviewed version arguments. It uses a read-only session and emits only aggregate statistics. A passing sample alone gives no permission to activate. Record an approved per-version qualification, manifest digest and reviewed report digest in `legal_brain.corpus_embedding_qualifications` only after provenance replay, bilingual retrieval results, access-denial checks and operational review. Configure both pins on the backend after the qualified rows exist. The 512 MiB worker uses the existing `python -m enterprise.worker --serve` and its private database login only.

## Hosted acceptance and recovery

1. Confirm actual authorized environment IDs and verify that existing public containment remains enforced. Anonymous and ordinary Auth calls must continue to deny raw legacy reads and RPC access.
2. Verify enrolled and unenrolled reviewer results, independent organization denial, exact digest approval, batch rollback, reader ACL grant and revoke, publication and withdrawal. Exercise worker progress, cancellation and recovery in approved synthetic scope.
3. Verify Arabic and English lexical results, exact references, absent semantic configuration, and accurate UI disclosures. Test qualified semantic and hybrid mode only after approved replay and weight/resource validation.
4. Verify session and evidence permissions in Office, Studio, Litigation, Contracts and Corporate Affairs. Test protected Preview sign-in and confirm the matching deployed backend SHA before publishing the frontend.
5. Roll back application images as a coordinated pair if needed. Unset the encoder variables to restore lexical operation. Revoke curator enrollment and the new function grants to quarantine administrative operations while preserving review history and source ACL records. Withdraw any erroneous publication through the audited source workflow before disabling its endpoint. Do not reverse the established legacy containment or modify the original corpus.

No hosted provider calls, deployment or migration were performed in this development run. No additional database, paid service, integration or production configuration was created.
