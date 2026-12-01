-- Apply as the migration owner after stopping the CLM web and reminder workers.
begin;
set local search_path=legal_brain,public;
revoke execute on function clm_deliver_reminder() from legal_brain_worker;
revoke select,insert,update on clm_requests,clm_contracts,clm_participants,clm_versions,
 clm_counterparties,clm_finance_terms,clm_entries,clm_execution,clm_events,clm_reminders from legal_brain_app;

-- Existing column grants remain subordinate to these deny policies.
do $$
declare n text;
begin
 foreach n in array array['clm_requests','clm_contracts','clm_participants','clm_versions',
   'clm_counterparties','clm_finance_terms','clm_entries','clm_execution','clm_events','clm_reminders']
 loop execute format('create policy clm_quarantine on legal_brain.%I as restrictive
  to legal_brain_app using(false) with check(false)',n); end loop;
end $$;
create or replace function clm_clean_export(o uuid,e uuid,d uuid,v uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select not exists(select from legal_brain.clm_versions r where (r.org_id,r.entity_id,r.document_id)=(o,e,d))
$$;
create or replace function clm_approval_step(o uuid,e uuid,d uuid,v uuid,step text,deciding boolean) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select step not like 'clm.%'
$$;
commit;
