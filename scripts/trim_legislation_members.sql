-- Trim approved legislation to a member budget (~1,500 chunks)
-- ============================================================================
-- Measured cost: ~4 ms per approved member per retrieval (14,875 members = 61s).
-- Trimming by law count did not help: the 300 largest laws still hold ~12,200
-- members. This script budgets by CHUNKS, not by laws.
--
-- Order: core codes first (Civil Transactions, Labour, Companies, Commercial,
-- Evidence, Penal, Civil Procedure, Real Estate, Arbitration), then the
-- smallest laws, so the budget buys the widest coverage.
--
-- Revocation is append-only (revoked_at); re-approve any law later normally.
-- Run in the Supabase SQL editor. Idempotent.
-- ============================================================================
begin;
set local statement_timeout = '0';

do $trim$
declare
  v_budget  constant int := 1500;
  v_conn    uuid;
  v_kept    int;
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
  with law as (
    select d.document_name,
           coalesce(nullif(btrim(d.source_file),''), nullif(btrim(d.metadata->>'source_file'),'')) as locator,
           count(*) as chunks,
           case when d.document_name ~ '(المعاملات المدنية|قانون العمل|الشركات|التجارة|الإثبات|العقوبات|الإجراءات المدنية|العقاري|التحكيم)'
                then 0 else 1 end as prio
      from public.legal_documents d
     where d.document_type = 'تشريع اتحادي'
     group by 1, 2
    having coalesce(nullif(btrim(d.source_file),''), nullif(btrim(d.metadata->>'source_file'),'')) is not null
  ), ranked as (
    select l.*, sum(l.chunks) over (order by l.prio, l.chunks, l.document_name) as running
      from law l
  )
  select r.locator from ranked r where r.running <= v_budget;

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

  raise notice 'legislation kept_laws=% revoked_laws=% members=% estimated_seconds=%',
    v_kept, v_revoked, v_members, round(v_members * 0.004, 1);
end
$trim$;

commit;
