# Reproduce the synthetic evidence

The bootstrap requires a local PostgreSQL installation with pgvector. It starts a disposable database on a private Unix socket. Use a fresh socket for each integration suite.

```sh
PHASE3B_TEST_SOCKET="$(scripts/bootstrap_mail_fixture.sh /path/to/postgres/bin)"
export PHASE3B_TEST_SOCKET
PYTHONPATH=. .venv/bin/python scripts/test_legal_mail.py
```

For browser acceptance, use a second fresh socket. Run the fixture script in a separate terminal and start an ordinary local Next.js production build with the backend pointing to `http://127.0.0.1:8117`. Set `LEGAL_BRAIN_APP_ORIGIN` to the local Next.js URL and use the synthetic ingress fixture value in `scripts/test_enterprise_foundation.py`. Browser acceptance uses Playwright and Chromium. The optional fixture socket runs the restricted local worker after the UI queues an approved draft.

```sh
PYTHONPATH=. .venv/bin/python scripts/phase4c_browser_fixture.py
PYTHONPATH=. python scripts/smoke_legal_mail.py --base-url http://localhost:4041 \
  --output /workspace/shared/phase4c --fixture-socket "$PHASE3B_TEST_SOCKET"
```

[Browser fixture](../../../scripts/phase4c_browser_fixture.py) · [Browser acceptance](../../../scripts/smoke_legal_mail.py) · [Test suite](../../../scripts/test_legal_mail.py) · [Executed results](test-results.json)
