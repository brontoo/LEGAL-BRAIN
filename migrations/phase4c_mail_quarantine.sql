-- Contain mail access without removing retained synthetic correspondence.
begin;
set local search_path=legal_brain,pg_catalog;
revoke execute on function mail_simulate_outbound() from legal_brain_worker;
do $$
declare relation_name text;
begin
 foreach relation_name in array array['mail_boxes','mail_grants','mail_items','mail_versions','mail_attachments','mail_records','mail_drafts']
 loop execute format('create policy mail_quarantine on legal_brain.%I as restrictive to legal_brain_app using(false) with check(false)',relation_name);
 end loop;
end $$;
commit;
