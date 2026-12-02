-- Restore fixture access after reviewing the retained records and scope grants.
begin;
set local search_path=legal_brain,pg_catalog;
do $$
declare relation_name text;
begin
 foreach relation_name in array array['mail_boxes','mail_grants','mail_items','mail_versions','mail_attachments','mail_records','mail_drafts']
 loop execute format('drop policy mail_quarantine on legal_brain.%I',relation_name);
 end loop;
end $$;
grant execute on function mail_simulate_outbound() to legal_brain_worker;
commit;
