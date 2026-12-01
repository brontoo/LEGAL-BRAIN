# Rollback and recovery guide

Pause ingress and the worker first. Preserve diagnostic metadata, identify affected scopes and rotate credentials where necessary. The quarantine migration revokes application and worker schema usage without deleting new data or restoring legacy access. Any review of re-enablement shall independently verify current grants, trust configuration, permission matrix and test results.

Capture pre-migration privileges and verify backups before first nonproduction cutover. Recovery may restore an independently reviewed snapshot or re-enable reviewed grants after remediation. Avoid restoring unconditional shared-token proxy access or autoassigning legacy rows. Preserve approved records and legal holds. [Quarantine migration](../../../migrations/phase3b_enterprise_quarantine.sql)
