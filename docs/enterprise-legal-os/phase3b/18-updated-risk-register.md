# Updated risk register

| Phase 3A risk | Phase 3B handling | Residual gate |
|---|---|---|
| S01 shared bearer | Fixed application routes, user token and scoped backend authorization | Validate production IdP, cookies, egress and ingress policies |
| S02 session/tenant crossover | SQL owner scope, grants, restricted identity and scoped history | Enterprise policy provisioning and independent tests |
| S03 database bypass | Scoped RLS, role split and public/anon RPC revocation | Actual Supabase privileges, storage and independent audit |
| S04 source ACL stale | Reviewed source corpus, pre-model scope, checked dependent results | Real connector ACL and legal authority validation |
| S05 untrusted input | Read-only tool registry and bounded text. Command authority stays outside the model. | Adversarial model evaluation with approved independent dataset |
| S06–S07 privacy/resources | Bounded fixtures, metadata audit, private small attachments and worker limits | Distributed throttling, scanning, vendor terms and retention |
| S08–S09 action/audit/restore | Version-bound review, lease checks and ordinary append-only audit | External actions, disaster recovery, legal hold and audit tenancy |
| S10–S13 | Existing deterministic checks, new platform gates and continued Phase 3A ADRs | No legal, licensing, Word interoperability or production approval implied |
