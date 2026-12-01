-- Emergency recovery control. First disable ingress and stop the worker.
-- Preserves Phase 3B records and leaves legacy grants closed.
begin;
revoke usage on schema legal_brain from legal_brain_app, legal_brain_worker;
commit;
-- After diagnosing and revalidating independently, the migration owner may
-- explicitly restore schema USAGE to those roles. Never enable legacy fallback.
