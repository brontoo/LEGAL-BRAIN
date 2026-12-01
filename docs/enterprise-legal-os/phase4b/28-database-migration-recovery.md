# Database migration and recovery

The forward migration creates five RLS tables, scoped foreign keys, transaction-reference uniqueness and a narrow worker function. The quarantine and restore scripts were exercised against a populated disposable local PostgreSQL 16.2 and pgvector 0.6.2 environment. Counts were unchanged at 11 profiles, six proceedings, 16 entries, 53 history items and three reminders. Quarantine hid the register and matter detail and removed worker permission. Restoration returned the same register, access and worker privilege. [Recovery tests](security-test-results.json) · [Rehearsal](../../../scripts/rehearse_litigation_recovery.py)

Run the bootstrap with the absolute path of a local PostgreSQL bin directory whose installation includes pgvector. It binds only a private Unix socket and prints that directory on standard output. Use a fresh socket for each integration suite.

```sh
PHASE3B_TEST_SOCKET="$(scripts/bootstrap_litigation_fixture.sh /path/to/postgres/bin)"
export PHASE3B_TEST_SOCKET
PYTHONPATH=. .venv/bin/python scripts/test_litigation.py
PYTHONPATH=. .venv/bin/python scripts/rehearse_litigation_recovery.py
```

The browser seed uses its own fresh socket. Run it with `PYTHONPATH=. .venv/bin/python scripts/phase4b_browser_fixture.py`, point the local Next.js instance at its loopback port, and run the browser script against that Next.js URL. [Fixture bootstrap](../../../scripts/bootstrap_litigation_fixture.sh) · [Browser seed](../../../scripts/phase4b_browser_fixture.py)
