# Background processing

The only implemented worker command is an internal document integrity check. A queued record carries scoped document/version IDs, initiating user and application session digest, idempotency key, attempt count, state and bounded lease. SKIP LOCKED claims one item, stale leases allow a bounded number of retries, and completion requires the presenting lease. Owner cancellation and revocation are respected before integrity output is published. Payloads are not routed to external systems.

A separate non-elevated worker login can run `.venv/bin/python -m enterprise.worker` to claim one job. Job polling, SLOs, observability and capacity limits must be configured for the intended deployment. [Worker](../../../enterprise/worker.py) · [Migration](../../../migrations/phase3b_enterprise.sql)
