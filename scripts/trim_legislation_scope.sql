-- Trim the approved legislation scope to the most substantial laws
-- ============================================================================
-- Why: archive_model_candidates hashes every approved member on each query.
-- 14,875 members measured ~61s per retrieval; the budget is unusable.
-- Keeping the N laws with the most articles cuts the scanned member count and
-- therefore the latency, while leaving the drafts/contracts families intact.
--
-- Revocation is the designed path: revoked_at is append-only (the audit trigger
-- forbids editing anything else), and re-approving a law later is a normal
-- approve_archive_model call.
--
-- Run in the Supabase SQL editor. Idempotent.
-- ============================================================================
begin;
set local statement_timeout = '0';

do $trim$
declare
  v_keep constant int := 300;
  v_conn uuid;
  v_kept int;
  v_revoked int;
  v_members int;
begin
  select a.connector into v_conn
    from legal_brain.archive_model_approvals a
   where a.family = 'legal_documents' and a.revoked_at is null
   limit 1;

  if v_conn is null then
    raise exception 'No active legislation approvals; nothing to trim.';
  end if;

  create temporary table keep_law on commit drop as
  select d.document_name,
         coalesce(nullif(btrim(d.source_file),''), nullif(btrim(d.metadata->>'source_file'),'')) as locator
    from public.legal_documents d
   where d.document_type = 'تشريع اتحادي'
   group by 1, 2
  having coalesce(nullif(btrim(d.source_file),''), nullif(btrim(d.metadata->>'source_file'),'')) is not null
   order by count(*) desc, d.document_name
   limit v_keep;

  update legal_brain.archive_model_approvals a
     set revoked_at = statement_timestamp()
   where a.family = 'legal_documents'
     and a.revoked_at is null
     and a.locator not in (select k.locator from keep_law k);
  get diagnostics v_revoked = row_count;

  select count(*) into v_kept
    from legal_brain.archive_model_approvals a
   where a.family = 'legal_documents' and a.revoked_at is null;

  select count(*) into v_members
    from legal_brain.archive_model_members m
    join legal_brain.archive_model_approvals a on a.id = m.approval
   where a.family = 'legal_documents' and a.revoked_at is null;

  raise notice 'legislation kept=% revoked=% members=%',
    v_kept, v_revoked, v_members;
end
$trim$;

commit;
