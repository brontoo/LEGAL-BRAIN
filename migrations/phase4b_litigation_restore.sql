-- Roll back the quarantine on a reviewed authorized environment while traffic remains stopped.
begin;
set local search_path=legal_brain,pg_catalog;
do $$
declare relation_name text;
begin
 foreach relation_name in array array['lit_matters','lit_proceedings','lit_entries','lit_history','lit_reminders']
 loop
  execute format('drop policy lit_quarantine on legal_brain.%I',relation_name);
 end loop;
end $$;
grant execute on function lit_deliver_reminder() to legal_brain_worker;
commit;
