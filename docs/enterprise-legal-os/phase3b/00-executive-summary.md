# Executive summary

Phase 3B replaces the HTTP shared-service-token access model with a verified user session, a fixed route inventory and database-scoped authorization. It adds a PostgreSQL-backed foundation for matters, private document versions, draft and chat ownership, internal approvals, metadata audit and a limited durable worker. It preserves the existing legal engines and isolated demo.

The local validation uses two synthetic organizations and a disposable PostgreSQL database. Real identity-provider and enterprise operations require separate approval. See [verification](14-security-test-results.md), [production prerequisites](16-deployment-prerequisites.md) and [Phase 3C gates](19-phase3c-readiness.md).
