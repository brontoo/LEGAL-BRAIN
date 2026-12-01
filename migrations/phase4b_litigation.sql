-- Apply after Phase 4A on an authorized database.
begin;
set local search_path=legal_brain,pg_catalog;

insert into permissions values ('litigation.read'),('litigation.manage'),('litigation.review'),
 ('litigation.finance'),('litigation.export');
-- Inherit existing capability assignment rather than assuming deployment-specific role names.
insert into role_permissions
 select distinct r.role_id,p.code from role_permissions r join (values
   ('matter.read','litigation.read'),('matter.create','litigation.manage'),
   ('approval.decide','litigation.review'),('clm.finance','litigation.finance'),
   ('document.download','litigation.export')
 ) p(base,code) on r.permission_id=p.base on conflict do nothing;

create table lit_matters (
 org_id uuid not null, entity_id uuid not null, matter_id uuid not null,
 reference text not null, title text not null, category text not null,
 advisor uuid not null, created_by uuid not null, private boolean not null default false,
 state text not null default 'intake', revision int not null default 1 check(revision>0),
 profile jsonb not null check(jsonb_typeof(profile)='object'), created_at timestamptz not null default now(),
 primary key(org_id,entity_id,matter_id), unique(org_id,entity_id,reference),
 foreign key(org_id,entity_id,matter_id) references matters,
 foreign key(org_id,advisor) references memberships, foreign key(org_id,created_by) references memberships
);

create table lit_proceedings (
 org_id uuid not null, entity_id uuid not null, matter_id uuid not null, id uuid not null,
 parent_id uuid, viewer uuid, restricted boolean not null default false,
 level text not null, forum text not null, reference text not null,
 state text not null default 'planned', revision int not null default 1 check(revision>0),
 current_entry uuid, profile jsonb not null check(jsonb_typeof(profile)='object'),
 created_by uuid not null, created_at timestamptz not null default now(),
 primary key(org_id,entity_id,matter_id,id),
 foreign key(org_id,entity_id,matter_id) references lit_matters,
 foreign key(org_id,entity_id,matter_id,parent_id) references lit_proceedings,
 foreign key(org_id,created_by) references memberships, foreign key(org_id,viewer) references memberships,
 check(parent_id is distinct from id), check(viewer is null or restricted)
);

create table lit_entries (
 org_id uuid not null, entity_id uuid not null, matter_id uuid not null, id uuid not null,
 proceeding_id uuid, related_id uuid, kind text not null,
 document_id uuid, version_id uuid, anchor jsonb,
 contract_id uuid, contract_version uuid,
 status text not null default 'candidate' check(status in ('candidate','clarify','confirmed','rejected','superseded')),
 payload jsonb not null check(jsonb_typeof(payload)='object'), created_by uuid not null,
 created_at timestamptz not null default now(), revision int not null default 1 check(revision>0),
 primary key(org_id,entity_id,matter_id,id),
 foreign key(org_id,entity_id,matter_id) references lit_matters,
 foreign key(org_id,entity_id,matter_id,proceeding_id) references lit_proceedings,
 foreign key(org_id,entity_id,matter_id,related_id) references lit_entries,
 foreign key(org_id,entity_id,document_id,version_id) references document_versions,
 foreign key(org_id,entity_id,contract_id,contract_version) references clm_versions(org_id,entity_id,contract_id,id),
 foreign key(org_id,created_by) references memberships,
 check((document_id is null)=(version_id is null)), check(anchor is null or document_id is not null),
 check((contract_id is null)=(contract_version is null)), check(id is distinct from related_id)
);
alter table lit_proceedings add foreign key(org_id,entity_id,matter_id,current_entry) references lit_entries;

create table lit_history (
 id uuid primary key default gen_random_uuid(), org_id uuid not null, entity_id uuid not null,
 matter_id uuid not null, proceeding_id uuid, entry_id uuid, actor_id uuid not null,
 code text not null, prior text, outcome text, effective date, reason text not null,
 created_at timestamptz not null default now(),
 foreign key(org_id,entity_id,matter_id) references lit_matters,
 foreign key(org_id,entity_id,matter_id,proceeding_id) references lit_proceedings,
 foreign key(org_id,entity_id,matter_id,entry_id) references lit_entries,
 foreign key(org_id,actor_id) references memberships
);
create table lit_reminders (
 org_id uuid not null, entity_id uuid not null, matter_id uuid not null, entry_id uuid not null,
 requested_by uuid not null, run_at timestamptz not null,
 state text not null default 'pending' check(state in ('pending','available','cancelled')),
 primary key(org_id,entity_id,matter_id,entry_id),
 foreign key(org_id,entity_id,matter_id,entry_id) references lit_entries,
 foreign key(org_id,requested_by) references memberships
);
create index lit_reminders_due on lit_reminders(run_at) where state='pending';
create index lit_matter_register on lit_matters(org_id,entity_id,state,created_at desc);
create unique index lit_recorded_transaction on lit_entries(org_id,entity_id,matter_id,
 (payload->>'currency'),(payload->>'direction'),(lower(payload->>'transaction_reference')))
 where kind in ('recovery','fee','settlement') and payload->>'basis' in ('received','paid') and status<>'rejected';
create unique index lit_case_reference on lit_proceedings(org_id,entity_id,matter_id,level,forum,
 (lower(reference)),(coalesce(profile->>'year','')));
create index lit_entries_by_kind on lit_entries(org_id,entity_id,matter_id,kind,created_at desc);
create index lit_history_recent on lit_history(org_id,entity_id,matter_id,created_at desc);

create function lit_matter_access(o uuid,e uuid,m uuid,code text) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select has_function_privilege('legal_brain_worker','legal_brain.lit_deliver_reminder()','EXECUTE')
 and legal_brain.allowed(o,e,m,code) and exists(select from legal_brain.lit_matters a
 where (a.org_id,a.entity_id,a.matter_id)=(o,e,m) and
 (not a.private or legal_brain.actor() in (a.created_by,a.advisor)))
$$;

create function lit_can_close(o uuid,e uuid,m uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select legal_brain.lit_matter_access(o,e,m,'litigation.manage') and exists (
   select from legal_brain.lit_matters a where (a.org_id,a.entity_id,a.matter_id)=(o,e,m)
   and legal_brain.actor() in (a.created_by,a.advisor))
 and not exists(select from legal_brain.lit_proceedings p
   where (p.org_id,p.entity_id,p.matter_id)=(o,e,m) and p.state<>'closed')
$$;
revoke execute on function lit_can_close(uuid,uuid,uuid) from public;
grant execute on function lit_can_close(uuid,uuid,uuid) to legal_brain_app;

create function lit_source_access(o uuid,e uuid,d uuid,v uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select d is null or (legal_brain.can_document(o,e,d,'document.download') and
   legal_brain.current_knowledge_version(o,e,d,v) and exists(
     select from legal_brain.document_versions x where (x.org_id,x.entity_id,x.document_id,x.id)=(o,e,d,v)))
$$;

-- Every ancestor's access restrictions apply to a child proceeding.
create function lit_proceeding_access(o uuid,e uuid,m uuid,p uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 with recursive lineage as (
   select r.* from legal_brain.lit_proceedings r where (r.org_id,r.entity_id,r.matter_id,r.id)=(o,e,m,p)
   union
   select r.* from legal_brain.lit_proceedings r join lineage l
     on (r.org_id,r.entity_id,r.matter_id,r.id)=(l.org_id,l.entity_id,l.matter_id,l.parent_id)
 )
 select legal_brain.lit_matter_access(o,e,m,'litigation.read') and
   (p is null or coalesce((select bool_and(
     (not l.restricted or legal_brain.actor() in (l.created_by,coalesce(l.viewer,l.created_by))) and
     (l.current_entry is null or exists(select from legal_brain.lit_entries x
       where (x.org_id,x.entity_id,x.matter_id,x.id)=(o,e,m,l.current_entry)
       and legal_brain.lit_source_access(o,e,x.document_id,x.version_id)))
   ) from lineage l),false))
$$;

create function lit_entry_access(o uuid,e uuid,m uuid,i uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 with recursive chain as (
   select r.* from legal_brain.lit_entries r where (r.org_id,r.entity_id,r.matter_id,r.id)=(o,e,m,i)
   union
   select r.* from legal_brain.lit_entries r join chain c
     on (r.org_id,r.entity_id,r.matter_id,r.id)=(c.org_id,c.entity_id,c.matter_id,c.related_id)
 )
 select coalesce((select bool_and(legal_brain.lit_proceeding_access(o,e,m,c.proceeding_id)
   and (c.kind not in ('fee','exposure','recovery','settlement') or legal_brain.allowed(o,e,m,'litigation.finance'))
   and legal_brain.lit_source_access(o,e,c.document_id,c.version_id)
   and (c.document_id is null or exists(select from legal_brain.documents d where
     (d.org_id,d.entity_id,d.id)=(o,e,c.document_id) and (d.matter_id is null or d.matter_id=m)))
   and (c.contract_id is null or legal_brain.clm_version_access(o,e,c.contract_id,c.contract_version)))
   from chain c),false)
$$;

create function lit_deliver_reminder() returns text
language plpgsql security definer set search_path=pg_catalog as $$
declare reminder legal_brain.lit_reminders; live_digest text; eligible boolean;
begin
 select r.* into reminder from legal_brain.lit_reminders r where r.state='pending' and r.run_at<=statement_timestamp()
 and exists(select from legal_brain.auth_sessions a where a.user_id=r.requested_by and a.revoked_at is null
 and a.expires_at>statement_timestamp()) order by r.run_at,r.entry_id limit 1 for update skip locked;
 if not found then return 'idle'; end if;
 select a.digest into live_digest from legal_brain.auth_sessions a where a.user_id=reminder.requested_by
 and a.revoked_at is null and a.expires_at>statement_timestamp() order by expires_at desc limit 1;
 perform set_config('legal_brain.session',coalesce(live_digest,''),true);
 perform set_config('legal_brain.org',reminder.org_id::text,true);
 perform set_config('legal_brain.entity',reminder.entity_id::text,true);
 perform set_config('legal_brain.matter',reminder.matter_id::text,true);
 eligible := legal_brain.actor()=reminder.requested_by and
   legal_brain.lit_entry_access(reminder.org_id,reminder.entity_id,reminder.matter_id,reminder.entry_id)
   and exists(select from legal_brain.lit_entries x where (x.org_id,x.entity_id,x.matter_id,x.id)=
      (reminder.org_id,reminder.entity_id,reminder.matter_id,reminder.entry_id) and x.status='confirmed');
 update legal_brain.lit_reminders set state=case when eligible then 'available' else 'cancelled' end
  where (org_id,entity_id,matter_id,entry_id)=(reminder.org_id,reminder.entity_id,reminder.matter_id,reminder.entry_id);
 return case when eligible then 'litigation_reminder_available' else 'litigation_reminder_cancelled' end;
end $$;
revoke execute on function lit_deliver_reminder() from public;
grant execute on function lit_deliver_reminder() to legal_brain_worker;

alter table lit_reminders enable row level security;
create policy lit_reminder_read on lit_reminders for select to legal_brain_app using (
 lit_entry_access(org_id,entity_id,matter_id,entry_id));
create policy lit_reminder_create on lit_reminders for insert to legal_brain_app with check (
 requested_by=legal_brain.actor() and lit_matter_access(org_id,entity_id,matter_id,'litigation.review') and
 lit_entry_access(org_id,entity_id,matter_id,entry_id) and exists(select from lit_entries x
   where (x.org_id,x.entity_id,x.matter_id,x.id)=(lit_reminders.org_id,lit_reminders.entity_id,lit_reminders.matter_id,lit_reminders.entry_id)
   and x.kind='deadline' and x.status='confirmed' and x.payload#>>'{result,internal_reminder_at}' is not null
   and (x.payload#>>'{result,internal_reminder_at}')::timestamptz=lit_reminders.run_at));
grant select,insert on lit_reminders to legal_brain_app;

alter table lit_matters enable row level security;
alter table lit_proceedings enable row level security;
alter table lit_entries enable row level security;
alter table lit_history enable row level security;

create policy lit_matter_read on lit_matters for select to legal_brain_app using(lit_matter_access(org_id,entity_id,matter_id,'litigation.read'));
create policy lit_matter_write on lit_matters for insert to legal_brain_app with check(
 legal_brain.allowed(org_id,entity_id,matter_id,'litigation.manage') and created_by=legal_brain.actor());
create policy lit_matter_update on lit_matters for update to legal_brain_app using(lit_matter_access(org_id,entity_id,matter_id,'litigation.manage'));

create policy lit_proceeding_read on lit_proceedings for select to legal_brain_app using(lit_proceeding_access(org_id,entity_id,matter_id,id));
create policy lit_proceeding_write on lit_proceedings for insert to legal_brain_app with check(
 legal_brain.lit_matter_access(org_id,entity_id,matter_id,'litigation.manage') and created_by=legal_brain.actor()
 and lit_proceeding_access(org_id,entity_id,matter_id,parent_id));
create policy lit_proceeding_update on lit_proceedings for update to legal_brain_app using(
 lit_proceeding_access(org_id,entity_id,matter_id,id) and lit_matter_access(org_id,entity_id,matter_id,'litigation.manage'));

create policy lit_entry_read on lit_entries for select to legal_brain_app using(lit_entry_access(org_id,entity_id,matter_id,id));
create policy lit_entry_write on lit_entries for insert to legal_brain_app with check(
 created_by=legal_brain.actor() and lit_matter_access(org_id,entity_id,matter_id,'litigation.manage')
 and lit_proceeding_access(org_id,entity_id,matter_id,proceeding_id)
 and (related_id is null or lit_entry_access(org_id,entity_id,matter_id,related_id))
 and (kind not in ('fee','exposure','recovery','settlement') or legal_brain.allowed(org_id,entity_id,matter_id,'litigation.finance'))
 and lit_source_access(org_id,entity_id,document_id,version_id)
 and (document_id is null or exists(select from documents d where (d.org_id,d.entity_id,d.id)=
   (lit_entries.org_id,lit_entries.entity_id,lit_entries.document_id) and (d.matter_id is null or d.matter_id=lit_entries.matter_id)))
 and (contract_id is null or legal_brain.clm_version_access(org_id,entity_id,contract_id,contract_version)));
create policy lit_entry_update on lit_entries for update to legal_brain_app using(
 lit_entry_access(org_id,entity_id,matter_id,id) and lit_matter_access(org_id,entity_id,matter_id,'litigation.review'));
create policy lit_history_read on lit_history for select to legal_brain_app using(
 lit_proceeding_access(org_id,entity_id,matter_id,proceeding_id) and
 (entry_id is null or lit_entry_access(org_id,entity_id,matter_id,entry_id)));
create policy lit_history_write on lit_history for insert to legal_brain_app with check(
 actor_id=legal_brain.actor() and lit_proceeding_access(org_id,entity_id,matter_id,proceeding_id)
 and (lit_matter_access(org_id,entity_id,matter_id,'litigation.manage') or lit_matter_access(org_id,entity_id,matter_id,'litigation.review'))
 and (entry_id is null or lit_entry_access(org_id,entity_id,matter_id,entry_id)));

grant select,insert on lit_matters,lit_proceedings,lit_entries,lit_history to legal_brain_app;
grant update(state,revision) on lit_matters to legal_brain_app;
grant update(state,revision,current_entry) on lit_proceedings to legal_brain_app;
grant update(status,revision) on lit_entries to legal_brain_app;
revoke execute on function lit_matter_access(uuid,uuid,uuid,text),lit_source_access(uuid,uuid,uuid,uuid),
 lit_proceeding_access(uuid,uuid,uuid,uuid),lit_entry_access(uuid,uuid,uuid,uuid) from public;
grant execute on function lit_matter_access(uuid,uuid,uuid,text),lit_source_access(uuid,uuid,uuid,uuid),
 lit_proceeding_access(uuid,uuid,uuid,uuid),lit_entry_access(uuid,uuid,uuid,uuid) to legal_brain_app;
commit;
