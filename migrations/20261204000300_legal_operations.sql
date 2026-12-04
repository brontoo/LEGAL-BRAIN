begin;
set local lock_timeout='3s';
set local search_path=legal_brain,pg_catalog;

insert into permissions values ('operations.read'),('operations.intake'),('operations.manage'),('operations.review');
insert into role_permissions values ('reader','operations.read'),('reader','operations.intake'),
 ('advisor','operations.read'),('advisor','operations.intake'),('advisor','operations.manage'),('advisor','operations.review');

create function ops_date(value text) returns date language plpgsql immutable strict set search_path=pg_catalog as $$
begin
 if value !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' then return null; end if;
 return value::date;
exception when invalid_datetime_format or datetime_field_overflow then return null;
end $$;

-- Explicit source policies also apply when a private worker replays the view under a verified actor.
-- The invoker view additionally enforces the source table RLS for app reads.
create view ops_source_feed with (security_invoker=true) as
 select x.org_id,x.entity_id,x.matter_id,'litigation'::text as module,x.id,x.revision::text as version,
   x.proceeding_id as parent, lm.advisor as responsible, x.status, x.kind as category,
   case when x.kind='hearing' and x.status='confirmed' and x.document_id is not null then 'appointment'
        when x.kind in ('judgment','enforcement_action') then 'recorded_event' else 'candidate' end as basis,
   legal_brain.ops_date(coalesce(x.payload#>>'{calculation,date}',x.payload->>'date',x.payload->>'filed_on')) as due,
   x.payload->>'time' as time_of_day,coalesce(x.payload->>'timezone','Asia/Dubai') as timezone,
   coalesce(nullif(x.payload->>'title',''),lm.title) as title, x.document_id as evidence_doc,
   x.version_id as evidence_version, coalesce(x.anchor,'{}'::jsonb) as evidence,
   '/litigation?matter='||x.matter_id as link, x.created_at
 from lit_entries x join lit_matters lm using(org_id,entity_id,matter_id)
 where x.kind in ('deadline','hearing','judgment','filing','enforcement_action')
 and x.status in ('candidate','clarify','confirmed')
 and legal_brain.lit_matter_access(x.org_id,x.entity_id,x.matter_id,'litigation.read')
 and legal_brain.lit_entry_access(x.org_id,x.entity_id,x.matter_id,x.id)
 union all
 select x.org_id,x.entity_id,c.matter_id,'contracts',x.id,x.revision::text,c.id,c.advisor,
  x.status,coalesce(x.payload->>'purpose',x.kind),
  case when x.status in ('confirmed','scheduled') and x.source_version is not null then 'contractual' else 'candidate' end,
  legal_brain.ops_date(coalesce(x.payload#>>'{calculation,date}',x.payload->>'due',x.payload->>'date')),
  null,'Asia/Dubai',coalesce(nullif(x.payload->>'description',''),c.title),
  null,null,jsonb_strip_nulls(jsonb_build_object('contract',x.source_contract_id,'version',x.source_version,'source',x.payload->'source')),
  '/contracts?contract='||c.id,x.created_at
 from clm_entries x join clm_contracts c on (x.org_id,x.entity_id,x.contract_id)=(c.org_id,c.entity_id,c.id)
 where x.kind in ('date','obligation','occurrence','renewal','termination') and x.status in ('candidate','confirmed','scheduled','open')
 and legal_brain.clm_access(c.org_id,c.entity_id,c.id,'clm.read')
 and (x.source_version is null or legal_brain.clm_version_access(x.org_id,x.entity_id,x.source_contract_id,x.source_version))
 union all
 select x.org_id,x.entity_id,x.matter_id,'contracts',x.id,'contract-'||x.revision,x.id,x.advisor,x.state,
  case when x.category in ('lease','office_lease') then 'lease_expiry' else 'contract_expiry' end,
  case when x.executed_version is not null then 'contractual' else 'candidate' end,
  legal_brain.ops_date(x.terms->>'expiry'),null,'Asia/Dubai',x.title,null,null,
  jsonb_strip_nulls(jsonb_build_object('executed_version',x.executed_version)),
  '/contracts?contract='||x.id,x.created_at
 from clm_contracts x where x.terms->>'expiry' is not null
 and x.state not in ('terminated','cancelled','rejected','archived')
 and legal_brain.clm_access(x.org_id,x.entity_id,x.id,'clm.read')
 and (x.executed_version is null or legal_brain.clm_version_access(x.org_id,x.entity_id,x.id,x.executed_version))
 union all
 select x.org_id,x.entity_id,x.target_matter,'mail',x.id,
  x.revision::text||'-'||x.state,x.mailbox_id,x.actor,x.state,'followup',
  case when x.state='confirmed' then 'internal_target' else 'candidate' end, legal_brain.ops_date(x.payload->>'due'),
  null,'Asia/Dubai', coalesce(nullif(x.payload->>'title',''),'Correspondence follow-up'),null,null,
  jsonb_build_object('mailbox',x.mailbox_id,'message',x.message_id,'revision',x.revision),
  '/mail?mailbox='||x.mailbox_id||'&message='||x.message_id||'&revision='||x.revision,x.created_at
 from mail_records x where x.kind='followup' and x.state in ('confirmed','candidate')
 and legal_brain.allowed(x.org_id,x.entity_id,null,'mail.read')
 and legal_brain.mail_source(x.org_id,x.entity_id,x.mailbox_id,x.message_id,x.revision)
 and legal_brain.mail_target(x.org_id,x.entity_id,x.target_kind,x.target_matter,x.target_proceeding,x.target_contract)
 union all
 select x.org_id,x.entity_id,null,'corporate',x.id,x.version::text,x.transaction_id,
  x.proposed_by,x.status,x.kind,'recorded_expiry',x.expiry,null,'Asia/Dubai',x.title,x.document_id,x.version_id,
  x.provenance,'/corporate?transaction='||x.transaction_id,x.created_at
 from corp_records x where x.status='effective' and x.expiry is not null
 and legal_brain.corp_record_access(x.org_id,x.entity_id,x.id,x.version)
 and x.version=legal_brain.corp_version_at(x.org_id,x.entity_id,x.id,(statement_timestamp() at time zone 'Asia/Dubai')::date)
 union all
 select x.org_id,x.entity_id,null,'workpapers',x.id,x.current_version::text,x.sheet_id,w.owner,'recorded','workpaper_due',
  'internal_target',legal_brain.ops_date(v.data->>'due'),null,'Asia/Dubai',w.title,null,null,'{}'::jsonb,
  '/api/enterprise/workpapers/sheets/'||x.sheet_id||'/rows/'||x.id||'/history',v.created_at
 from wp_rows x join wp_sheets w on (w.org_id,w.entity_id,w.id)=(x.org_id,x.entity_id,x.sheet_id)
 join wp_versions v on (v.org_id,v.entity_id,v.sheet_id,v.row_id,v.version)=(x.org_id,x.entity_id,x.sheet_id,x.id,x.current_version)
 where not w.archived and v.data->>'due' is not null and exists(select from jsonb_array_elements(w.columns) j
   where j->>'key'='due' and j->>'kind'='date' and coalesce(j->>'restricted','false')='false')
 and legal_brain.wp_row_access(x.org_id,x.entity_id,x.sheet_id,x.id)
 union all
 select x.org_id,x.entity_id,d.matter_id,case when d.kind='draft' then 'studio' else 'approval' end,
  x.id,x.version_id::text,x.document_id,x.reviewer,x.status,'approval','work_queue',null,null,'Asia/Dubai',
  d.title,x.document_id,x.version_id,'{}'::jsonb,
  case when d.kind='draft' then '/workspace?draft='||d.id else '/foundation' end,x.created_at
 from approvals x join documents d on (x.org_id,x.entity_id,x.document_id)=(d.org_id,d.entity_id,d.id)
 where x.status='pending' and legal_brain.can_document(x.org_id,x.entity_id,x.document_id,'document.read')
 and legal_brain.current_knowledge_version(x.org_id,x.entity_id,x.document_id,x.version_id)
 and legal_brain.studio_document_visible(x.org_id,x.entity_id,x.document_id)
 and exists(select from document_versions v where (v.org_id,v.entity_id,v.document_id,v.id)=(x.org_id,x.entity_id,x.document_id,x.version_id))
 and (x.requester=legal_brain.actor() or legal_brain.can_document(x.org_id,x.entity_id,x.document_id,'approval.decide'))
 union all
 select x.org_id,x.entity_id,x.matter_id,'jobs',x.id,x.version_id::text,x.document_id,x.user_id,
  x.state,'failed_job','work_queue',null,null,'Asia/Dubai','Document integrity job',x.document_id,x.version_id,
  '{}'::jsonb,'/api/enterprise/jobs/'||x.id,x.created_at
 from jobs x where x.state='failed' and x.user_id=legal_brain.actor()
 and legal_brain.can_document(x.org_id,x.entity_id,x.document_id,'job.run')
 and legal_brain.current_knowledge_version(x.org_id,x.entity_id,x.document_id,x.version_id)
 union all
 select x.org_id,x.entity_id,d.matter_id,'knowledge',x.document_id,x.current_version_id::text,x.connector_id,
  null,'ready','evidence_reference','reference',null,null,'Asia/Dubai',d.title,x.document_id,x.current_version_id,
  '{}'::jsonb,'/api/enterprise/knowledge/documents/'||x.document_id,x.updated_at
 from knowledge_sources x join documents d on (x.org_id,x.entity_id,x.document_id)=(d.org_id,d.entity_id,d.id)
 where x.state='ready' and legal_brain.can_document(x.org_id,x.entity_id,x.document_id,'archive.search');

create function ops_origin_visible(o uuid,e uuid,m uuid,k text,i uuid,v text)
returns boolean language sql stable security definer set search_path=pg_catalog as $$
 select k is null or exists(select from legal_brain.ops_source_feed f
  where (f.org_id,f.entity_id,f.module,f.id,f.version)=(o,e,k,i,v) and f.matter_id is not distinct from m)
$$;
create function ops_evidence(o uuid,e uuid,m uuid,d uuid,v uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select d is null or (legal_brain.can_document(o,e,d,'document.read')
 and legal_brain.current_knowledge_version(o,e,d,v)
 and exists(select from legal_brain.documents a join legal_brain.document_versions b
  on (a.org_id,a.entity_id,a.id)=(b.org_id,b.entity_id,b.document_id)
  where (a.org_id,a.entity_id,a.id,b.id)=(o,e,d,v) and (a.matter_id is null or a.matter_id is not distinct from m)
    and b.sequence=(select max(n.sequence) from legal_brain.document_versions n
      where (n.org_id,n.entity_id,n.document_id)=(o,e,d))))
$$;

create table ops_source_events (
 org_id uuid not null,entity_id uuid not null,module text not null,source uuid not null,
 version text not null,outcome text not null,recorded_at timestamptz not null default now(),
 primary key(org_id,entity_id,module,source,version,outcome),
 foreign key(org_id,entity_id) references entities
);
alter table ops_source_events enable row level security;
revoke all on ops_source_events from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker;

-- Append source identifiers and versions only. Read paths still resolve the live source.
create function ops_source_event_at(o uuid,e uuid,m uuid,k text,i uuid,v text) returns timestamptz
language sql stable security definer set search_path=pg_catalog as $$
 select max(recorded_at) from legal_brain.ops_source_events
 where (org_id,entity_id,module,source,version)=(o,e,k,i,v)
 and legal_brain.ops_origin_visible(o,e,m,k,i,v)
$$;
revoke execute on function ops_source_event_at(uuid,uuid,uuid,text,uuid,text) from public,anon,authenticated,service_role;
grant execute on function ops_source_event_at(uuid,uuid,uuid,text,uuid,text) to legal_brain_app;

create function ops_record_source_event() returns trigger
language plpgsql security definer set search_path=pg_catalog as $$
declare r jsonb:=to_jsonb(new); source_id uuid; source_version text; outcome text;
begin
 source_id:=(r->>tg_argv[1])::uuid;
 source_version:=coalesce(tg_argv[3],'')||(r->>tg_argv[2]);
 outcome:=coalesce(r->>'status',r->>'state','updated');
 if source_id is null or source_version is null then return new; end if;
 if tg_table_name='mail_records' then
  if r->>'kind'<>'followup' then return new; end if;
  source_version:=source_version||'-'||outcome;
 end if;
 if tg_table_name='approvals' and exists(select from legal_brain.studio_documents d
   where (d.org_id,d.entity_id,d.document_id)=(new.org_id,new.entity_id,(r->>'document_id')::uuid)) then
   insert into legal_brain.ops_source_events(org_id,entity_id,module,source,version,outcome)
    values(new.org_id,new.entity_id,'studio',source_id,source_version,outcome) on conflict do nothing;
 else
   insert into legal_brain.ops_source_events(org_id,entity_id,module,source,version,outcome)
    values(new.org_id,new.entity_id,tg_argv[0],source_id,source_version,outcome) on conflict do nothing;
 end if;
 return new;
end $$;
revoke execute on function ops_record_source_event() from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker;
create trigger operations_litigation after insert or update on lit_entries
 for each row execute function ops_record_source_event('litigation','id','revision','');
create trigger operations_contract_terms after insert or update on clm_contracts
 for each row execute function ops_record_source_event('contracts','id','revision','contract-');
create trigger operations_contracts after insert or update on clm_entries
 for each row execute function ops_record_source_event('contracts','id','revision','');
create trigger operations_mail after insert or update on mail_records
 for each row execute function ops_record_source_event('mail','id','revision','');
create trigger operations_corporate after insert or update on corp_records
 for each row execute function ops_record_source_event('corporate','id','version','');
create trigger operations_workpapers after insert or update on wp_rows
 for each row execute function ops_record_source_event('workpapers','id','current_version','');
create trigger operations_approval after insert or update on approvals
 for each row execute function ops_record_source_event('approval','id','version_id','');
create trigger operations_knowledge after insert or update on knowledge_sources
 for each row execute function ops_record_source_event('knowledge','document_id','current_version_id','');
create trigger operations_jobs after insert or update on jobs
 for each row execute function ops_record_source_event('jobs','id','version_id','');

create function ops_people(o uuid,e uuid,m uuid)
returns table(id uuid,name text) language sql stable security definer set search_path=pg_catalog as $$
 select p.id,p.display_name from legal_brain.profiles p
 where legal_brain.setting_uuid('legal_brain.entity')=e and legal_brain.allowed(o,e,m,'operations.read')
 and legal_brain.clm_member(o,e,m,p.id,'operations.read')
 order by p.display_name,p.id limit 150
$$;
revoke execute on function ops_people(uuid,uuid,uuid) from public,anon,authenticated,service_role;
grant execute on function ops_people(uuid,uuid,uuid) to legal_brain_app;

create table ops_rules (
 org_id uuid not null, entity_id uuid not null, id uuid not null default gen_random_uuid(), version int not null check(version>0),
 jurisdiction text not null, label text not null, owner uuid not null, reviewer uuid,
 document_id uuid not null, version_id uuid not null, calendar jsonb not null,
 method text not null check(method in ('calendar','business')), days int not null check(days between 0 and 366),
 include_trigger boolean not null, cutoff time not null,
 created_at timestamptz not null default now(),
 primary key(org_id,entity_id,id,version),
 foreign key(org_id,entity_id) references entities,
 foreign key(org_id,entity_id,document_id,version_id) references document_versions,
 foreign key(org_id,owner) references memberships, foreign key(org_id,reviewer) references memberships,
 check(reviewer is distinct from owner), check(jsonb_typeof(calendar)='object')
);
create table ops_sla (
 org_id uuid not null,entity_id uuid not null,category text not null,version int not null check(version>0),
 hours int not null check(hours between 1 and 720),owner uuid not null,created_at timestamptz not null default now(),
 primary key(org_id,entity_id,category,version), foreign key(org_id,entity_id) references entities,
 foreign key(org_id,owner) references memberships
);
create table ops_items (
 org_id uuid not null,entity_id uuid not null,matter_id uuid,id uuid not null default gen_random_uuid(),
 request_key uuid not null, kind text not null check(kind in ('task','request','deadline')),
 title text not null check(length(title) between 1 and 180), owner uuid not null, assignee uuid, reviewer uuid,
 state text not null check(state in ('open','in_progress','review','done','rejected','triage','appointed','candidate','confirmed','closed')),
 category text not null, priority text not null check(priority in ('normal','high','urgent')),
 due_at timestamptz, zone text not null, revision int not null default 1, payload jsonb not null default '{}',
 evidence_doc uuid, evidence_version uuid, origin_module text, origin_id uuid, origin_version text,
 parent uuid, recurring text check(recurring in ('weekly','monthly')), request_hash text not null,
 created_at timestamptz not null default now(),
 primary key(org_id,entity_id,id), unique(org_id,entity_id,owner,request_key),
 foreign key(org_id,entity_id) references entities,
 foreign key(org_id,entity_id,matter_id) references matters,
 foreign key(org_id,entity_id,evidence_doc,evidence_version) references document_versions,
 foreign key(org_id,entity_id,parent) references ops_items,
 foreign key(org_id,owner) references memberships, foreign key(org_id,assignee) references memberships,
 foreign key(org_id,reviewer) references memberships,
 check((evidence_doc is null)=(evidence_version is null)),
 check(num_nonnulls(origin_module,origin_id,origin_version) in (0,3)),
 check(reviewer is distinct from owner),
 check(kind<>'deadline' or state<>'confirmed' or (reviewer is not null and evidence_version is not null and due_at is not null)),
 check(jsonb_typeof(payload)='object'), check(parent is distinct from id)
);
create index ops_due on ops_items(org_id,entity_id,due_at,id);
create table ops_dependencies (
 org_id uuid not null,entity_id uuid not null,item uuid not null,requires_item uuid not null,
 primary key(org_id,entity_id,item,requires_item),
 foreign key(org_id,entity_id,item) references ops_items,
 foreign key(org_id,entity_id,requires_item) references ops_items,
 check(item<>requires_item)
);
create table ops_history (
 org_id uuid not null,entity_id uuid not null,item uuid not null,revision int not null, actor_id uuid not null,
 operation text not null, prior_due timestamptz, due_at timestamptz, state text not null, recorded_at timestamptz not null default now(),
 primary key(org_id,entity_id,item,revision), foreign key(org_id,entity_id,item) references ops_items,
 foreign key(org_id,actor_id) references memberships
);
create table ops_reminders (
 org_id uuid not null,entity_id uuid not null,item uuid not null,revision int not null,id uuid not null default gen_random_uuid(),
 sender uuid not null,recipient uuid not null,due_at timestamptz not null,
 urgency text not null check(urgency in ('reminder','escalation')),
 state text not null default 'queued' check(state in ('queued','available','cancelled','acknowledged','failed')),
 attempts int not null default 0,retry_at timestamptz not null default now(), processed_at timestamptz,
 primary key(org_id,entity_id,id),unique(org_id,entity_id,item,revision,recipient,due_at,urgency),
 foreign key(org_id,entity_id,item) references ops_items, foreign key(org_id,sender) references memberships,
 foreign key(org_id,recipient) references memberships
);
create index ops_reminders_pending on ops_reminders(due_at,retry_at) where state='queued';

create function ops_item_visible(o uuid,e uuid,i uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select exists(select from legal_brain.ops_items a where (a.org_id,a.entity_id,a.id)=(o,e,i)
  and legal_brain.setting_uuid('legal_brain.entity')=e
  and legal_brain.allowed(o,e,a.matter_id,'operations.read')
  and (legal_brain.actor() in (a.owner,a.assignee,a.reviewer)
    or legal_brain.allowed(o,e,a.matter_id,'operations.manage'))
  and legal_brain.ops_evidence(o,e,a.matter_id,a.evidence_doc,a.evidence_version)
  and legal_brain.ops_origin_visible(o,e,a.matter_id,a.origin_module,a.origin_id,a.origin_version))
$$;
create function ops_requirements_done(o uuid,e uuid,i uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select legal_brain.ops_item_visible(o,e,i) and not exists(
  select from legal_brain.ops_dependencies d join legal_brain.ops_items a
    on (a.org_id,a.entity_id,a.id)=(d.org_id,d.entity_id,d.requires_item)
  where (d.org_id,d.entity_id,d.item)=(o,e,i)
    and (a.state not in ('done','closed') or not legal_brain.ops_item_visible(o,e,a.id)))
 and not exists(select from legal_brain.ops_items a where (a.org_id,a.entity_id,a.parent)=(o,e,i)
    and (a.state<>'done' or not legal_brain.ops_item_visible(o,e,a.id)))
$$;
create function ops_dependency_cycle(o uuid,e uuid,i uuid, prerequisite uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 with recursive tail(id) as (
  select prerequisite
  union
  select d.requires_item from legal_brain.ops_dependencies d join tail t on t.id=d.item
  where (d.org_id,d.entity_id)=(o,e)
 )
 select not (legal_brain.ops_item_visible(o,e,i) and legal_brain.ops_item_visible(o,e,prerequisite))
  or exists(select from tail where id=i)
$$;

do $$
declare relation text;
begin
 foreach relation in array array['ops_rules','ops_sla','ops_items','ops_dependencies','ops_history','ops_reminders']
 loop execute format('alter table legal_brain.%I enable row level security',relation); end loop;
end $$;
revoke all on ops_rules,ops_sla,ops_items,ops_dependencies,ops_history,ops_reminders,ops_source_feed
 from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker;

create policy ops_rule_read on ops_rules for select to legal_brain_app using(
 setting_uuid('legal_brain.entity')=entity_id and allowed(org_id,entity_id,null,'operations.read')
 and ops_evidence(org_id,entity_id,null,document_id,version_id));
create policy ops_rule_add on ops_rules for insert to legal_brain_app with check(
 setting_uuid('legal_brain.entity')=entity_id and allowed(org_id,entity_id,null,'operations.manage')
 and owner=actor() and reviewer is null and ops_evidence(org_id,entity_id,null,document_id,version_id));
create policy ops_rule_review on ops_rules for update to legal_brain_app using(
 setting_uuid('legal_brain.entity')=entity_id and allowed(org_id,entity_id,null,'operations.review')
 and reviewer is null and owner<>actor() and ops_evidence(org_id,entity_id,null,document_id,version_id))
 with check(reviewer=actor() and owner<>actor() and ops_evidence(org_id,entity_id,null,document_id,version_id));
create policy ops_sla_read on ops_sla for select to legal_brain_app using(
 setting_uuid('legal_brain.entity')=entity_id and allowed(org_id,entity_id,null,'operations.read'));
create policy ops_sla_add on ops_sla for insert to legal_brain_app with check(
 setting_uuid('legal_brain.entity')=entity_id and allowed(org_id,entity_id,null,'operations.manage') and owner=actor());
create policy ops_item_select on ops_items for select to legal_brain_app using(
 setting_uuid('legal_brain.entity')=entity_id and allowed(org_id,entity_id,matter_id,'operations.read')
 and (actor() in (owner,assignee,reviewer) or allowed(org_id,entity_id,matter_id,'operations.manage'))
 and ops_evidence(org_id,entity_id,matter_id,evidence_doc,evidence_version)
 and ops_origin_visible(org_id,entity_id,matter_id,origin_module,origin_id,origin_version));
create policy ops_item_add on ops_items for insert to legal_brain_app with check(
 owner=actor() and setting_uuid('legal_brain.entity')=entity_id
 and allowed(org_id,entity_id,matter_id,case when kind='request' then 'operations.intake' else 'operations.manage' end)
 and ops_evidence(org_id,entity_id,matter_id,evidence_doc,evidence_version)
 and ops_origin_visible(org_id,entity_id,matter_id,origin_module,origin_id,origin_version));
create policy ops_item_update on ops_items for update to legal_brain_app using(ops_item_visible(org_id,entity_id,id)
 and (allowed(org_id,entity_id,matter_id,'operations.manage') or assignee=actor() or reviewer=actor()))
 with check(setting_uuid('legal_brain.entity')=entity_id and allowed(org_id,entity_id,matter_id,'operations.read')
 and ops_evidence(org_id,entity_id,matter_id,evidence_doc,evidence_version)
 and ops_origin_visible(org_id,entity_id,matter_id,origin_module,origin_id,origin_version));
create policy ops_dependency_read on ops_dependencies for select to legal_brain_app using(
 ops_item_visible(org_id,entity_id,item) and ops_item_visible(org_id,entity_id,requires_item));
create policy ops_dependency_add on ops_dependencies for insert to legal_brain_app with check(
 ops_item_visible(org_id,entity_id,item) and ops_item_visible(org_id,entity_id,requires_item)
 and exists(select from ops_items a where (a.org_id,a.entity_id,a.id)=(ops_dependencies.org_id,ops_dependencies.entity_id,ops_dependencies.item)
   and allowed(a.org_id,a.entity_id,a.matter_id,'operations.manage')));
create policy ops_history_read on ops_history for select to legal_brain_app using(ops_item_visible(org_id,entity_id,item));
create policy ops_history_add on ops_history for insert to legal_brain_app with check(actor_id=actor() and ops_item_visible(org_id,entity_id,item));
create policy ops_reminder_read on ops_reminders for select to legal_brain_app using(
 ops_item_visible(org_id,entity_id,item) and actor() in (sender,recipient));
create policy ops_reminder_add on ops_reminders for insert to legal_brain_app with check(
 sender=actor() and ops_item_visible(org_id,entity_id,item)
 and exists(select from ops_items a where (a.org_id,a.entity_id,a.id,a.revision)=
  (ops_reminders.org_id,ops_reminders.entity_id,ops_reminders.item,ops_reminders.revision)
 and allowed(a.org_id,a.entity_id,a.matter_id,'operations.manage')));
create policy ops_reminder_update on ops_reminders for update to legal_brain_app using(
 ops_item_visible(org_id,entity_id,item) and actor() in (sender,recipient))
 with check((state='cancelled' and sender=actor()) or (state='acknowledged' and recipient=actor()));

-- Use the shared private worker. SKIP LOCKED, bounded retries and a committed
-- internal notification state prevent duplicate delivery across restarts.
create function ops_deliver_reminder() returns text
language plpgsql security definer set search_path=pg_catalog as $$
declare r legal_brain.ops_reminders%rowtype; a legal_brain.ops_items%rowtype; digest text; outcome text; recipient_session text;
begin
 select * into r from legal_brain.ops_reminders where state='queued' and due_at<=now() and retry_at<=now()
 order by due_at,id for update skip locked limit 1;
 if not found then return 'idle'; end if;
 begin
  select * into a from legal_brain.ops_items where (org_id,entity_id,id)=(r.org_id,r.entity_id,r.item);
  select s.digest into digest from legal_brain.auth_sessions s
   where user_id=r.sender and revoked_at is null and expires_at>statement_timestamp() order by expires_at desc limit 1;
  perform set_config('legal_brain.session',coalesce(digest,''),true),set_config('legal_brain.org',r.org_id::text,true),
   set_config('legal_brain.entity',r.entity_id::text,true),set_config('legal_brain.matter',coalesce(a.matter_id::text,''),true);
  outcome:=case when a.revision=r.revision and a.state not in ('done','closed','rejected') and
   legal_brain.actor()=r.sender and legal_brain.allowed(r.org_id,r.entity_id,a.matter_id,'operations.manage')
   and legal_brain.ops_item_visible(r.org_id,r.entity_id,r.item)
   and legal_brain.clm_member(r.org_id,r.entity_id,a.matter_id,r.recipient,'operations.read')
   then 'available' else 'cancelled' end;
  if outcome='available' and r.recipient<>r.sender then
   select s.digest into recipient_session from legal_brain.auth_sessions s
    where user_id=r.recipient and revoked_at is null and expires_at>statement_timestamp() order by expires_at desc limit 1;
   -- The inbox always rechecks the recipient's source access. If an active session
   -- exists at delivery, recheck it now as well.
   if recipient_session is not null then
    perform set_config('legal_brain.session',recipient_session,true);
    if legal_brain.actor() is distinct from r.recipient or not legal_brain.ops_item_visible(r.org_id,r.entity_id,r.item) then
     outcome:='cancelled';
    end if;
   end if;
  end if;
  update legal_brain.ops_reminders set state=outcome,processed_at=now() where (org_id,entity_id,id)=(r.org_id,r.entity_id,r.id);
 exception when lock_not_available or deadlock_detected or serialization_failure or query_canceled then
  outcome:=case when r.attempts>=2 then 'failed' else 'queued' end;
  update legal_brain.ops_reminders set state=outcome,attempts=attempts+1,retry_at=now()+interval '30 seconds'*(attempts+1)
   where (org_id,entity_id,id)=(r.org_id,r.entity_id,r.id);
  return case when outcome='queued' then 'retry' else outcome end;
 end;
 return outcome;
end $$;

revoke execute on function ops_date(text),ops_origin_visible(uuid,uuid,uuid,text,uuid,text),
 ops_evidence(uuid,uuid,uuid,uuid,uuid),ops_item_visible(uuid,uuid,uuid),ops_requirements_done(uuid,uuid,uuid),
 ops_dependency_cycle(uuid,uuid,uuid,uuid),ops_deliver_reminder() from public,anon,authenticated,service_role;
grant execute on function ops_date(text),ops_origin_visible(uuid,uuid,uuid,text,uuid,text),
 ops_evidence(uuid,uuid,uuid,uuid,uuid),ops_item_visible(uuid,uuid,uuid),ops_requirements_done(uuid,uuid,uuid),
 ops_dependency_cycle(uuid,uuid,uuid,uuid) to legal_brain_app;
grant execute on function ops_deliver_reminder() to legal_brain_worker;
grant select on ops_source_feed,ops_rules,ops_sla,ops_items,ops_dependencies,ops_history,ops_reminders to legal_brain_app;
grant insert on ops_rules,ops_sla,ops_items,ops_dependencies,ops_history,ops_reminders to legal_brain_app;
grant update(reviewer) on ops_rules to legal_brain_app;
grant update(assignee,reviewer,state,due_at,zone,revision,payload) on ops_items to legal_brain_app;
grant update(state) on ops_reminders to legal_brain_app;
commit;
