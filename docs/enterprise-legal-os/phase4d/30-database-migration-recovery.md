# Database migration and recovery

The additive migration introduces scoped Phase 4D workpaper and corporate tables with RLS, composite keys, immutable histories and checks. Version-dependent writes use row versions and transactional locks. Quarantine disables the new roles without deleting tables. Restoration reapplies the enablement gates and verifies that a previously restricted resource remains restricted. Tests used isolated PostgreSQL 16.2 with pgvector 0.6.2. Production restoration remains unqualified.
