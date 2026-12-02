# Database and isolation

Provision a separate synthetic PostgreSQL database with pgvector and a synthetic Supabase Auth project or another approved compatible issuer. Review the immutable issuer to subject mapping, TLS, a restricted runtime login and separate worker and optional sync identities. Define scoped grants with the existing role migrations. Read paths and exports reauthorize against the scoped transaction. Keep private binaries restricted and verify retention and version access.

The local PostgreSQL 16.2/pgvector 0.6.2 tests applied `schema.sql`, Phase 2A, and additive migrations Phase 3B through Phase 4D. Use `scripts/bootstrap_governance_fixture.sh` to reproduce the disposable sequence. Use the corresponding reviewed migration and quarantine procedure on a dedicated hosted instance only after confirming its identity. Hosted Supabase configuration, applied migrations and connection pooling remain unverified.
