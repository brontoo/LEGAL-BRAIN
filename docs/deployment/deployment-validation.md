# Deployment validation

The fresh connected and demo builds, lint, TypeScript and `pip check` passed. The reference validation ran with Node 24.22.3, Next.js 16.3.6, Python 3.12.14, PostgreSQL 16.2 and pgvector 0.6.2.

| Suite | Passed |
| --- | ---: |
| Historical offline | 1,584 |
| Parser and OCR | 6 |
| Enterprise foundation | 12 |
| Knowledge Hub | 7 |
| Drafting Studio | 9 |
| Contract lifecycle | 13 |
| Litigation Center | 13 |
| Legal Mail | 14 |
| Workpapers and Corporate Affairs | 12 |
| Frontend input assertions | 45 |

The first offline run hit 12 temporary-directory errors. The privacy fixtures rejected the Git-managed parent of their temporary files. Retrying under an isolated writable directory in `/dev/shm` passed without modifying assertions. The disposable integration databases exercised migrations, scopes, RLS and recovery. Fresh local Chromium passed the authenticated Phase 4D workflow and the eight-route integrated sweep. Both new API prefixes denied anonymous access. The capture set includes the ninth employee and the actual review response. Hosted Chromium, external sign-in, HTTPS and external API denial require an actual deployment.

From the repository root use `PYTHONPATH=. python -m unittest discover -s tests -t .`, `PYTHONPATH=. python scripts/test_knowledge_parser.py`, and `node frontend/app/workspace/generate-inputs.check.mjs`. Run the separate enterprise tests against fresh disposable sockets. Use `npm run lint`, `npm run build` with each demo flag and `npx --no-install tsc --noEmit` from `frontend/`.
