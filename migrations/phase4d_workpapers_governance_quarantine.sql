begin;
set local search_path=legal_brain,pg_catalog;
revoke execute on function corp_deliver_reminder() from legal_brain_worker;
do $$
declare n text;
begin
 foreach n in array array['wp_sheets','wp_collaborators','wp_rows','wp_versions','wp_views','wp_batches',
 'corp_transactions','corp_records','corp_events','corp_mail_links','corp_draft_sources','corp_reminders']
 loop execute format('create policy governance_quarantine on legal_brain.%I as restrictive to legal_brain_app using(false) with check(false)',n); end loop;
end $$;
commit;
