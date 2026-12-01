# Row-level security policy inventory

Role `legal_brain_app` has narrow schema privileges. RLS checks active application session, operator-assigned membership, explicit grants and transaction scope. All new tables have RLS enabled. Identity and policy authority tables have no ordinary direct grants. Scoped SECURITY DEFINER routines use a fixed pg_catalog search path and qualified object names. Their owner is a privileged migration trust boundary. Worker access has only schema USAGE and two routines. PUBLIC function execution is explicitly revoked.

RLS uses context set by a trusted restricted application login. People with that raw login could alter connection context or mint tokens via the restricted database routine. Keep that credential internal. Migration-owner, Supabase service access, direct grants and schema exposure need independent verification on the intended instance. [Policies and grants](rls-policy-inventory.json) · [Database adapter](../../../enterprise/database.py)

The disposable catalog returned 24 enterprise tables, 24 with RLS, 18 explicit policies, and zero routine EXECUTE grants to PUBLIC. This count covers the implemented migration scope. [Machine inventory](rls-policy-inventory.json)
