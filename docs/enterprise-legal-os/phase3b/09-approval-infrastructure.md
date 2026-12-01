# Approval infrastructure

The initial action is internal review of an immutable document version. Submission is idempotent for requester/action/version. A separate enabled reviewer with approval capability and access can approve, reject or request changes. Document-level transaction locks serialize uploads and decisions. Once another version becomes current, the earlier decision remains in audit history and cannot apply to the new version. No external execution, reliance or signature is conferred by the review state.

Full assignment queues and organizational delegation rules can extend the shared schema. Review currently accepts any eligible distinct reviewer in scope and stores a reason code. [Approval endpoints](../../../enterprise/api.py) · [SQL policy](../../../migrations/phase3b_enterprise.sql)
