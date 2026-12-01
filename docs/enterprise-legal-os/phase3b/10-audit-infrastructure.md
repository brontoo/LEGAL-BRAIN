# Audit infrastructure

Audit rows contain operation, outcome, actor, scope, opaque object identifier, timestamp and correlation ID. Grant changes are captured by database triggers. Middleware and endpoints record supported identity, denied scope, legal operations, downloads, approvals and worker effects. Ordinary application role grants permit authorized audit read and append via controlled routines, with no direct update/delete. View output excludes private content and app token/session digest.

Application audit is append-only under ordinary access. Privileged database operators can still affect the database, and metadata storage is not a cryptographic audit trail. Ingress events rejected outside FastAPI need centralized deployment logging. [SQL and RLS](../../../migrations/phase3b_enterprise.sql) · [Ingress](../../../enterprise/ingress.py)
