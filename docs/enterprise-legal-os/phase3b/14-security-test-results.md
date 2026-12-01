# Security test results

The real local PostgreSQL/pgvector and FastAPI integration suite includes 12 passing tests, with 32 authenticated feature-flag subcases. It covers anonymous direct requests, forged scope and role, organization/entity/matter/department access, restricted source and download isolation, token signature/claims/expiry, version concurrence, review, cache revocation, expiry, logout, jobs and administrative boundaries. Synthetic identity is injected into the integration process and uses real local authorization tables. Model outputs in HTTP sweeps are test doubles. [Suite](../../../scripts/test_enterprise_foundation.py) · [Machine results](security-test-results.json)

Browser validation and residual gates are recorded in [regression results](15-regression-test-results.md). Corporate identity, live permissions, model processing and independent security review remain separate gates.
