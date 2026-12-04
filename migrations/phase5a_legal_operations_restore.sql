begin;
set local search_path=legal_brain,pg_catalog;
set local lock_timeout='3s';

-- Restore the original Phase 5A privileges under the unchanged RLS policies.
grant select on ops_source_feed to legal_brain_app;
grant select, insert on ops_rules,ops_sla,ops_items,ops_dependencies,ops_history,ops_reminders to legal_brain_app;
grant update(reviewer) on ops_rules to legal_brain_app;
grant update(assignee,reviewer,state,due_at,zone,revision,payload) on ops_items to legal_brain_app;
grant update(state) on ops_reminders to legal_brain_app;
grant execute on function ops_people(uuid,uuid,uuid),ops_source_event_at(uuid,uuid,uuid,text,uuid,text),
 ops_origin_visible(uuid,uuid,uuid,text,uuid,text),ops_evidence(uuid,uuid,uuid,uuid,uuid),
 ops_item_visible(uuid,uuid,uuid),ops_requirements_done(uuid,uuid,uuid),ops_dependency_cycle(uuid,uuid,uuid,uuid)
 to legal_brain_app;
grant execute on function ops_deliver_reminder() to legal_brain_worker;
commit;
