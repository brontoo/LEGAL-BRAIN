-- Run as migration owner after stopping Phase 4B traffic. Preserves the records.
begin;
set local search_path=legal_brain,pg_catalog;
revoke execute on function lit_deliver_reminder() from legal_brain_worker;
do $$
declare relation_name text;
begin
 foreach relation_name in array array['lit_matters','lit_proceedings','lit_entries','lit_history','lit_reminders']
 loop
  execute format('create policy lit_quarantine on legal_brain.%I as restrictive to legal_brain_app using (false) with check (false)',relation_name);
 end loop;
end $$;
commit;
