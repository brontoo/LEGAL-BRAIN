# Isolated validation

Each integration run used a fresh PostgreSQL 16 and pgvector Unix-socket database. No real source data was loaded. The larger test used 3,057 synthetic groups and returned 60. A separate migration rehearsal compared a synthetic original row and vector, database index definitions, and raw grants before and after applying the new migrations. All reported preservation fingerprints and privilege results matched.

| Check | Executed result |
| --- | --- |
| `python -m unittest discover -s tests -t .` | 1,584 passed. The private-output fixtures used a temporary directory outside a Git working tree. |
| `python scripts/test_knowledge_hub.py` | 7 passed after applying the reviewed migration chain. |
| `python scripts/test_knowledge_administration.py -v` | 8 passed, including raw and cross-tenant denial, batch rollback, stale digest, exact quotation, grant/revoke, calibrated-vector fixtures, metadata correction, withdrawal, worker cancellation and preservation. |
| `python scripts/test_knowledge_parser.py` | 6 passed with local Arabic tessdata. |
| `npm run lint`, `npm run build`, local `tsc --noEmit` | Passed. |
| `python scripts/smoke_knowledge_administration.py` | Chromium passed login, anonymous denial, Arabic RTL, English LTR, review, publication and labelled keyword fallback. |

The benchmark scored six synthetic cases. Both language subsets reached Recall@5 and MRR of 1.0, Precision@5 of 0.20 with one expected passage per case, and 100% exact-citation validity. The 100 proposed UAE questions await human source labelling. The synthetic semantic tests use predetermined vectors to exercise qualification, ranking and fallback. They measure neither E5 quality nor legal correctness. [Executed benchmark](benchmark-results.json)

## Reproduce the integration tests

In an environment with the repository dependencies, PostgreSQL 16 with pgvector and local Arabic tessdata installed, use a fresh fixture per suite.

```bash
export PHASE3B_TEST_SOCKET="$(scripts/bootstrap_knowledge_intelligence_fixture.sh /absolute/path/to/postgresql/bin)"
PYTHONPATH=. PHASE3C_PLUS_BENCHMARK_REPORT=/tmp/knowledge-results.json python scripts/test_knowledge_administration.py -v
```

For the browser test allocate a separate fresh fixture with the same script. Run `PYTHONPATH=. python scripts/phase3c_plus_browser_fixture.py --port 8145` and serve the connected frontend build with `BACKEND_URL=http://127.0.0.1:8145`, `LEGAL_BRAIN_APP_ORIGIN=http://localhost:4089`, and the isolated Phase 3B fixture ingress key. Run `PYTHONPATH=. python scripts/smoke_knowledge_administration.py --base http://localhost:4089 --output /tmp/knowledge-browser`. The fixture-only identity signs in through the ordinary protected application routes.

Stop the disposable databases with the PostgreSQL installation's `pg_ctl -D "$PHASE3B_TEST_SOCKET/data" -m fast -w stop`.
