begin;
set local search_path=legal_brain,pg_catalog;
set local lock_timeout='3s';

-- Keep operations rows, revisions and source events for controlled recovery.
revoke select on ops_source_feed from legal_brain_app;
revoke select, insert on ops_rules,ops_sla,ops_items,ops_dependencies,ops_history,ops_reminders from legal_brain_app;
revoke update(reviewer) on ops_rules from legal_brain_app;
revoke update(assignee,reviewer,state,due_at,zone,revision,payload) on ops_items from legal_brain_app;
revoke update(state) on ops_reminders from legal_brain_app;
revoke execute on function ops_people(uuid,uuid,uuid),ops_source_event_at(uuid,uuid,uuid,text,uuid,text),
 ops_origin_visible(uuid,uuid,uuid,text,uuid,text),ops_evidence(uuid,uuid,uuid,uuid,uuid),
 ops_item_visible(uuid,uuid,uuid),ops_requirements_done(uuid,uuid,uuid),ops_dependency_cycle(uuid,uuid,uuid,uuid)
 from legal_brain_app;
revoke execute on function ops_deliver_reminder() from legal_brain_worker;
commit;
