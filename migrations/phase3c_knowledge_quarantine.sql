-- Run as migration owner after stopping the synthetic worker. Existing uploads are preserved.
begin;
update legal_brain.knowledge_connectors set state='disconnected', cursor=null, last_scan_at=null;
update legal_brain.knowledge_sources set state='quarantined',reason='operator_quarantine',permission_checked_at=null;
revoke usage on schema legal_brain from legal_brain_sync;
commit;
-- Re-enable schema USAGE only after review. Connectors need an explicit fixture re-enable and full reconciliation.
