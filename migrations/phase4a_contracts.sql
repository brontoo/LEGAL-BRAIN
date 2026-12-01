begin;
set local search_path=legal_brain,public;

insert into permissions values ('clm.read'),('clm.request'),('clm.manage'),('clm.finance'),('clm.approve'),('clm.execute');
insert into role_permissions select 'advisor',id from permissions where id like 'clm.%';
insert into role_permissions values ('reader','clm.read'),('reader','clm.request');

create table clm_counterparties (
 org_id uuid not null, entity_id uuid not null, id uuid not null default gen_random_uuid(),
 name text not null check(length(name) between 1 and 180), identity_key text not null,
 payload jsonb not null check(jsonb_typeof(payload)='object'), merged_into uuid,
 created_by uuid not null, created_at timestamptz not null default now(),
 primary key(org_id,entity_id,id), unique(org_id,entity_id,identity_key),
 foreign key(org_id,entity_id) references entities,
 foreign key(org_id,entity_id,merged_into) references clm_counterparties,
 foreign key(org_id,created_by) references memberships, check(merged_into is distinct from id)
);

create table clm_requests (
 org_id uuid not null, entity_id uuid not null, id uuid not null default gen_random_uuid(), matter_id uuid,
 requester uuid not null, advisor uuid, status text not null default 'submitted'
 check(status in ('submitted','intake','clarification','returned','cancelled','converted')),
 revision integer not null default 1 check(revision>0),
 payload jsonb not null check(jsonb_typeof(payload)='object'),
 created_at timestamptz not null default now(),
 primary key(org_id,entity_id,id), foreign key(org_id,entity_id) references entities,
 foreign key(org_id,entity_id,matter_id) references matters,
 foreign key(org_id,requester) references memberships, foreign key(org_id,advisor) references memberships
);

create table clm_contracts (
 org_id uuid not null, entity_id uuid not null, id uuid not null default gen_random_uuid(), matter_id uuid,
 request_id uuid not null, counterparty_id uuid, owner_id uuid not null, advisor uuid not null,
 reference text not null, title text not null check(length(title) between 1 and 180), category text not null,
 department text not null, state text not null default 'intake' check(state in
 ('request','intake','drafting','legal_review','negotiation','internal_approval','pending_execution','executed',
 'active','renewal_review','renewed','terminated','closeout','archived','cancelled','rejected','suspended','expired','disputed')),
 risk text not null default 'pending' check(risk in ('pending','low','medium','high')),
 revision integer not null default 1 check(revision>0),
 terms jsonb not null check(jsonb_typeof(terms)='object'),
 working_version uuid, approved_version uuid, executed_version uuid,
 created_at timestamptz not null default now(),
 primary key(org_id,entity_id,id), unique(org_id,reference), unique(org_id,entity_id,request_id),
 foreign key(org_id,entity_id,request_id) references clm_requests,
 foreign key(org_id,entity_id,matter_id) references matters,
 foreign key(org_id,entity_id,counterparty_id) references clm_counterparties,
 foreign key(org_id,owner_id) references memberships, foreign key(org_id,advisor) references memberships
);

create table clm_finance_terms (
 org_id uuid not null, entity_id uuid not null, contract_id uuid not null,
 payload jsonb not null check(jsonb_typeof(payload)='object'),
 primary key(org_id,entity_id,contract_id),
 foreign key(org_id,entity_id,contract_id) references clm_contracts
);

create table clm_participants (
 org_id uuid not null, entity_id uuid not null, contract_id uuid not null, user_id uuid not null,
 role text not null check(role in ('reader','reviewer','finance')),
 primary key(org_id,entity_id,contract_id,user_id),
 foreign key(org_id,entity_id,contract_id) references clm_contracts,
 foreign key(org_id,user_id) references memberships
);

create table clm_versions (
 org_id uuid not null, entity_id uuid not null, contract_id uuid not null, id uuid not null default gen_random_uuid(),
 document_id uuid not null, version_id uuid not null, origin text not null
 check(origin in ('studio','counterparty','internal','signed')),
 received_on date, sent_on date, notes text not null default '', actor uuid not null,
 created_at timestamptz not null default now(),
 primary key(org_id,entity_id,contract_id,id),
 unique(org_id,entity_id,contract_id,document_id,version_id),
 -- One authoritative operational contract per exact executable document revision.
 unique(org_id,entity_id,document_id,version_id),
 foreign key(org_id,entity_id,contract_id) references clm_contracts,
 foreign key(org_id,entity_id,document_id,version_id) references document_versions,
 foreign key(org_id,actor) references memberships
);

alter table clm_contracts add foreign key(org_id,entity_id,id,working_version) references clm_versions;
alter table clm_contracts add foreign key(org_id,entity_id,id,approved_version) references clm_versions;
alter table clm_contracts add foreign key(org_id,entity_id,id,executed_version) references clm_versions;

create table clm_entries (
 org_id uuid not null, entity_id uuid not null, contract_id uuid not null, id uuid not null default gen_random_uuid(),
 source_contract_id uuid, source_version uuid, kind text not null
 check(kind in ('obligation','financial','date','relationship','round','correspondence','review','occurrence','termination','renewal')),
 status text not null check(status in ('candidate','confirmed','scheduled','completed','rejected','disputed',
 'waived','superseded','cancelled','open')),
 payload jsonb not null check(jsonb_typeof(payload)='object' and octet_length(payload::text)<=180000),
 dedupe text, actor uuid not null, changed_by uuid not null,
 revision integer not null default 1 check(revision>0),
 created_at timestamptz not null default now(), changed_at timestamptz not null default now(),
 primary key(org_id,entity_id,contract_id,id), unique(org_id,entity_id,contract_id,dedupe),
 foreign key(org_id,entity_id,contract_id) references clm_contracts,
 foreign key(org_id,entity_id,source_contract_id,source_version) references clm_versions,
 check((source_contract_id is null)=(source_version is null)),
 foreign key(org_id,actor) references memberships, foreign key(org_id,changed_by) references memberships
);

create table clm_execution (
 org_id uuid not null, entity_id uuid not null, contract_id uuid not null,
 signed_version uuid not null, approved_version uuid,
 execution_date date not null, sha256 text not null check(sha256 ~ '^[0-9a-f]{64}$'),
 signature_method text not null check(signature_method in ('wet','electronic_reported','imported_unknown')),
 signatory text not null, capacity text not null, authority_evidence text not null,
 comparison text not null check(comparison in ('exact_bytes','changed_bytes','imported_without_baseline')),
 evidence_note text not null, registered_by uuid not null, confirmed_by uuid,
 registered_at timestamptz not null default now(), confirmed_at timestamptz, discrepancy_reason text,
 primary key(org_id,entity_id,contract_id),
 foreign key(org_id,entity_id,contract_id,signed_version) references clm_versions,
 foreign key(org_id,entity_id,contract_id,approved_version) references clm_versions,
 foreign key(org_id,registered_by) references memberships, foreign key(org_id,confirmed_by) references memberships,
 check(confirmed_by is distinct from registered_by),
 check((confirmed_by is null)=(confirmed_at is null))
);

create function clm_execution_invariant() returns trigger
language plpgsql security definer set search_path=pg_catalog as $$
begin
 if old.executed_version is not null and old.executed_version is distinct from new.executed_version then
   raise check_violation using message='executed contract version is immutable';
 end if;
 if new.executed_version is distinct from old.executed_version and not exists(
   select from legal_brain.clm_execution e where (e.org_id,e.entity_id,e.contract_id,e.signed_version)=
   (new.org_id,new.entity_id,new.id,new.executed_version) and e.confirmed_by is not null
   and e.approved_version is not distinct from new.approved_version) then
   raise check_violation using message='execution confirmation is required';
 end if;
 if new.state in ('executed','active','renewal_review','renewed','suspended','terminated')
 and new.executed_version is null then
   raise check_violation using message='signed version is required';
 end if;
 return new;
end $$;
revoke execute on function clm_execution_invariant() from public;
create trigger clm_execution_invariant before update on clm_contracts
 for each row execute function clm_execution_invariant();

create table clm_events (
 org_id uuid not null, entity_id uuid not null, id bigint generated always as identity,
 request_id uuid, contract_id uuid, actor uuid not null, code text not null, from_state text, to_state text,
 data jsonb not null default '{}', created_at timestamptz not null default now(),
 primary key(org_id,entity_id,id), check(num_nonnulls(request_id,contract_id)=1),
 foreign key(org_id,entity_id,request_id) references clm_requests,
 foreign key(org_id,entity_id,contract_id) references clm_contracts,
 foreign key(org_id,actor) references memberships
);

create table clm_reminders (
 org_id uuid not null, entity_id uuid not null, contract_id uuid not null, entry_id uuid not null,
 id uuid not null default gen_random_uuid(), occurrence date not null,
 run_at timestamptz not null, requested_by uuid not null, session_digest text not null,
 state text not null default 'pending' check(state in ('pending','available','cancelled')),
 processed_at timestamptz,
 primary key(org_id,entity_id,contract_id,id), unique(org_id,entity_id,contract_id,entry_id,occurrence),
 foreign key(org_id,entity_id,contract_id,entry_id) references clm_entries,
 foreign key(org_id,requested_by) references memberships
);

create index clm_register_scope on clm_contracts(org_id,entity_id,state,created_at desc);
create index clm_request_scope on clm_requests(org_id,entity_id,status,created_at desc);
create index clm_entries_scope on clm_entries(org_id,entity_id,contract_id,kind,status);
create index clm_events_scope on clm_events(org_id,entity_id,contract_id,created_at desc);
create index clm_reminders_due on clm_reminders(run_at) where state='pending';

create function clm_member(o uuid,e uuid,m uuid,u uuid, capability text) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select exists(select from legal_brain.memberships p join legal_brain.role_permissions rp on rp.role_id=p.role_id
   join legal_brain.entity_grants g on (g.org_id,g.entity_id,g.user_id)=(o,e,u)
   join legal_brain.profiles f on f.id=u and f.enabled
   where (p.org_id,p.user_id)=(o,u) and p.active and rp.permission_id=capability)
 and (m is null or exists(select from legal_brain.matter_grants mg join legal_brain.matters mt
   on (mt.org_id,mt.entity_id,mt.id)=(o,e,m) where (mg.org_id,mg.entity_id,mg.matter_id,mg.user_id)=(o,e,m,u)
   and (mt.department_id is null or exists(select from legal_brain.department_grants dg
   where (dg.org_id,dg.entity_id,dg.department_id,dg.user_id)=(o,e,mt.department_id,u)))))
$$;

create function clm_access(o uuid,e uuid,c uuid,code text) returns boolean
language sql volatile security definer set search_path=pg_catalog as $$
 select exists(select from legal_brain.clm_contracts p
 where (p.org_id,p.entity_id,p.id)=(o,e,c)
 and legal_brain.allowed(o,e,p.matter_id,code)
 and (p.owner_id=legal_brain.actor() or p.advisor=legal_brain.actor() or exists(
   select from legal_brain.clm_participants a
   where (a.org_id,a.entity_id,a.contract_id,a.user_id)=(o,e,c,legal_brain.actor())
   and (code='clm.read' or code='clm.finance' and a.role='finance' or code in ('clm.approve','clm.execute') and a.role='reviewer'))))
$$;

create function clm_request_access(o uuid,e uuid,c uuid) returns boolean
language sql volatile security definer set search_path=pg_catalog as $$
 select exists(select from legal_brain.clm_requests r where (r.org_id,r.entity_id,r.id)=(o,e,c)
 and (legal_brain.allowed(o,e,r.matter_id,'clm.manage') or r.requester=legal_brain.actor()
      and legal_brain.allowed(o,e,r.matter_id,'clm.request')))
$$;

create function clm_version_access(o uuid,e uuid,c uuid,v uuid) returns boolean
language sql volatile security definer set search_path=pg_catalog as $$
 select legal_brain.clm_access(o,e,c,'clm.read') and exists(select from legal_brain.clm_versions r
 where (r.org_id,r.entity_id,r.contract_id,r.id)=(o,e,c,v)
 and legal_brain.can_document(o,e,r.document_id,'document.read')
 and legal_brain.current_knowledge_version(o,e,r.document_id,r.version_id)
 and legal_brain.studio_document_visible(o,e,r.document_id)
 and legal_brain.studio_sources_visible(o,e,r.document_id,r.version_id))
$$;

create function clm_grant_document(o uuid,e uuid,c uuid,v uuid,u uuid) returns boolean
language plpgsql security definer set search_path=pg_catalog as $$
declare d uuid;
begin
 if not legal_brain.clm_access(o,e,c,'clm.manage') or not legal_brain.clm_version_access(o,e,c,v) then return false; end if;
 select r.document_id into d from legal_brain.clm_versions r join legal_brain.documents q
 on (q.org_id,q.entity_id,q.id)=(r.org_id,r.entity_id,r.document_id)
 where (r.org_id,r.entity_id,r.contract_id,r.id)=(o,e,c,v)
 and q.created_by=legal_brain.actor() and legal_brain.clm_member(o,e,q.matter_id,u,'document.read')
 and exists(select from legal_brain.clm_participants p where (p.org_id,p.entity_id,p.contract_id,p.user_id)=(o,e,c,u));
 if d is null then return false; end if;
 insert into legal_brain.document_grants values(o,e,d,u) on conflict do nothing;
 return true;
end $$;

-- Deliver an internal event only, in the existing restricted worker. Locking and the
-- unique occurrence key make retries safe. Reapply the originating actor and source policy.
create function clm_deliver_reminder() returns text
language plpgsql security definer set search_path=pg_catalog as $$
declare r legal_brain.clm_reminders; m uuid; live_digest text; allowed_delivery boolean;
begin
 select * into r from legal_brain.clm_reminders
 where state='pending' and run_at<=statement_timestamp()
 and exists(select from legal_brain.auth_sessions s where s.user_id=clm_reminders.requested_by
   and s.revoked_at is null and s.expires_at>statement_timestamp())
 order by run_at,id limit 1 for update skip locked;
 if not found then return 'idle'; end if;
 select matter_id into m from legal_brain.clm_contracts where (org_id,entity_id,id)=(r.org_id,r.entity_id,r.contract_id);
 select digest into live_digest from legal_brain.auth_sessions s where s.user_id=r.requested_by
 and s.revoked_at is null and s.expires_at>statement_timestamp() order by expires_at desc limit 1;
 perform set_config('legal_brain.session',coalesce(live_digest,''),true);
 perform set_config('legal_brain.org',r.org_id::text,true);
 perform set_config('legal_brain.entity',r.entity_id::text,true);
 perform set_config('legal_brain.matter',coalesce(m::text,''),true);
 select (legal_brain.actor()=r.requested_by and legal_brain.clm_access(r.org_id,r.entity_id,r.contract_id,'clm.manage')
 and exists(select from legal_brain.clm_entries e where (e.org_id,e.entity_id,e.contract_id,e.id)=(r.org_id,r.entity_id,r.contract_id,r.entry_id)
   and e.status in ('confirmed','scheduled') and legal_brain.clm_version_access(e.org_id,e.entity_id,e.source_contract_id,e.source_version)))
 into allowed_delivery;
 update legal_brain.clm_reminders set state=case when allowed_delivery then 'available' else 'cancelled' end,processed_at=now()
 where (org_id,entity_id,contract_id,id)=(r.org_id,r.entity_id,r.contract_id,r.id);
 return case when allowed_delivery then 'reminder_available' else 'reminder_cancelled' end;
end $$;

do $$
declare n text;
begin
 foreach n in array array['clm_counterparties','clm_requests','clm_contracts','clm_participants','clm_versions',
   'clm_entries','clm_execution','clm_events','clm_reminders','clm_finance_terms']
 loop execute format('alter table legal_brain.%I enable row level security',n); end loop;
end $$;

create policy cp_read on clm_counterparties for select to legal_brain_app using(
 org_id=setting_uuid('legal_brain.org') and entity_id=setting_uuid('legal_brain.entity')
 and has_scope(org_id,entity_id,setting_uuid('legal_brain.matter')) and capability(org_id,'clm.manage'));
create policy cp_insert on clm_counterparties for insert to legal_brain_app with check(
 org_id=setting_uuid('legal_brain.org') and entity_id=setting_uuid('legal_brain.entity')
 and has_scope(org_id,entity_id,setting_uuid('legal_brain.matter')) and capability(org_id,'clm.manage') and created_by=actor());
create policy cp_merge on clm_counterparties for update to legal_brain_app using(
 org_id=setting_uuid('legal_brain.org') and entity_id=setting_uuid('legal_brain.entity')
 and has_scope(org_id,entity_id,setting_uuid('legal_brain.matter')) and capability(org_id,'clm.manage'));
create policy request_read on clm_requests for select to legal_brain_app using(clm_request_access(org_id,entity_id,id));
create policy request_insert on clm_requests for insert to legal_brain_app with check(
 requester=actor() and status='submitted' and allowed(org_id,entity_id,matter_id,'clm.request'));
create policy request_update on clm_requests for update to legal_brain_app using(
 allowed(org_id,entity_id,matter_id,'clm.manage') or requester=actor() and allowed(org_id,entity_id,matter_id,'clm.request'));
create policy contract_read on clm_contracts for select to legal_brain_app using(clm_access(org_id,entity_id,id,'clm.read'));
create policy contract_insert on clm_contracts for insert to legal_brain_app with check(
 advisor=actor() and allowed(org_id,entity_id,matter_id,'clm.manage') and clm_request_access(org_id,entity_id,request_id));
create policy contract_update on clm_contracts for update to legal_brain_app using(clm_access(org_id,entity_id,id,'clm.manage'));
create policy finance_terms_read on clm_finance_terms for select to legal_brain_app using(
 clm_access(org_id,entity_id,contract_id,'clm.finance'));
create policy finance_terms_insert on clm_finance_terms for insert to legal_brain_app with check(
 clm_access(org_id,entity_id,contract_id,'clm.manage') and clm_access(org_id,entity_id,contract_id,'clm.finance'));
create policy finance_terms_update on clm_finance_terms for update to legal_brain_app using(
 clm_access(org_id,entity_id,contract_id,'clm.manage') and clm_access(org_id,entity_id,contract_id,'clm.finance'));
create policy participant_read on clm_participants for select to legal_brain_app using(clm_access(org_id,entity_id,contract_id,'clm.read'));
create policy participant_insert on clm_participants for insert to legal_brain_app with check(clm_access(org_id,entity_id,contract_id,'clm.manage'));
create policy version_read on clm_versions for select to legal_brain_app using(clm_version_access(org_id,entity_id,contract_id,id));
create policy version_insert on clm_versions for insert to legal_brain_app with check(
 actor=legal_brain.actor() and clm_access(org_id,entity_id,contract_id,'clm.manage')
 and can_document(org_id,entity_id,document_id,'document.read'));
create policy entry_read on clm_entries for select to legal_brain_app using(
 clm_access(org_id,entity_id,contract_id,'clm.read')
 and (kind<>'financial' or clm_access(org_id,entity_id,contract_id,'clm.finance'))
 and (source_version is null or clm_version_access(org_id,entity_id,source_contract_id,source_version)));
create policy entry_insert on clm_entries for insert to legal_brain_app with check(
 actor=legal_brain.actor() and changed_by=legal_brain.actor() and clm_access(org_id,entity_id,contract_id,'clm.manage')
 and (kind<>'financial' or clm_access(org_id,entity_id,contract_id,'clm.finance'))
 and (source_version is null or clm_version_access(org_id,entity_id,source_contract_id,source_version)));
create policy entry_update on clm_entries for update to legal_brain_app using(
 clm_access(org_id,entity_id,contract_id,'clm.manage') and (kind<>'financial' or clm_access(org_id,entity_id,contract_id,'clm.finance'))
 and (source_version is null or clm_version_access(org_id,entity_id,source_contract_id,source_version)));
create policy execution_read on clm_execution for select to legal_brain_app using(
 clm_version_access(org_id,entity_id,contract_id,signed_version)
 and (approved_version is null or clm_version_access(org_id,entity_id,contract_id,approved_version)));
create policy execution_insert on clm_execution for insert to legal_brain_app with check(
 registered_by=actor() and confirmed_by is null and confirmed_at is null and discrepancy_reason is null
 and clm_access(org_id,entity_id,contract_id,'clm.execute')
 and clm_version_access(org_id,entity_id,contract_id,signed_version)
 and (approved_version is null or clm_version_access(org_id,entity_id,contract_id,approved_version)));
create policy execution_update on clm_execution for update to legal_brain_app using(
 confirmed_by is null and registered_by<>actor() and clm_access(org_id,entity_id,contract_id,'clm.execute'))
 with check(confirmed_by=actor() and registered_by<>actor()
 and clm_version_access(org_id,entity_id,contract_id,signed_version)
 and (approved_version is null or clm_version_access(org_id,entity_id,contract_id,approved_version)));
create policy event_read on clm_events for select to legal_brain_app using(
 case when contract_id is not null then clm_access(org_id,entity_id,contract_id,'clm.read')
 else clm_request_access(org_id,entity_id,request_id) end);
create policy event_insert on clm_events for insert to legal_brain_app with check(actor=legal_brain.actor()
 and case when contract_id is not null then
   clm_access(org_id,entity_id,contract_id,'clm.manage') or clm_access(org_id,entity_id,contract_id,'clm.approve')
 else clm_request_access(org_id,entity_id,request_id) end);
create policy reminder_read on clm_reminders for select to legal_brain_app using(
 clm_access(org_id,entity_id,contract_id,'clm.read') and exists(select from legal_brain.clm_entries e
   where (e.org_id,e.entity_id,e.contract_id,e.id)=(clm_reminders.org_id,clm_reminders.entity_id,clm_reminders.contract_id,entry_id)));
create policy reminder_insert on clm_reminders for insert to legal_brain_app with check(
 requested_by=actor() and session_digest=current_setting('legal_brain.session',true)
 and clm_access(org_id,entity_id,contract_id,'clm.manage') and state='pending');

-- Restrict direct access through the shared approval endpoint as well as the CLM route.
create function clm_approval_step(o uuid,e uuid,d uuid,v uuid,step text,deciding boolean) returns boolean
language plpgsql stable security definer set search_path=pg_catalog as $$
declare record_row record; schedule jsonb; position integer;
begin
 if step not like 'clm.%' then return true; end if;
 select c.id,c.state,c.terms->>'approval_policy' as policy into record_row
 from legal_brain.clm_contracts c join legal_brain.clm_versions r
 on (r.org_id,r.entity_id,r.contract_id,r.id)=(c.org_id,c.entity_id,c.id,c.working_version)
 where (r.org_id,r.entity_id,r.document_id,r.version_id)=(o,e,d,v)
 and legal_brain.clm_version_access(o,e,c.id,r.id);
 if not found or record_row.state<>'internal_approval' then return false; end if;
 if not legal_brain.clm_access(o,e,record_row.id,
   case when deciding then 'clm.approve' else 'clm.manage' end) then return false; end if;
 schedule=case record_row.policy
  when 'financial' then '{"clm.legal":1,"clm.commercial":2,"clm.finance":2}'::jsonb
  when 'escalated' then '{"clm.legal":1,"clm.commercial":2,"clm.finance":2,"clm.department":2,"clm.executive":3}'::jsonb
  else '{"clm.legal":1,"clm.commercial":2}'::jsonb end;
 position=(schedule->>step)::integer;
 if position is null then return false; end if;
 return not exists(select from jsonb_each_text(schedule) prior
   where prior.value::integer<position and not exists(select from legal_brain.approvals a
    where (a.org_id,a.entity_id,a.document_id,a.version_id,a.action)=(o,e,d,v,prior.key)
    and a.status='approved' and a.reviewer is not null));
end $$;
create unique index clm_approval_unique_phase on approvals(org_id,entity_id,document_id,version_id,action)
 where action like 'clm.%';
create policy clm_approval_request_gate on approvals as restrictive for insert to legal_brain_app
 with check(clm_approval_step(org_id,entity_id,document_id,version_id,action,false));
create policy clm_approval_decision_gate on approvals as restrictive for update to legal_brain_app
 using(clm_approval_step(org_id,entity_id,document_id,version_id,action,true))
 with check(clm_approval_step(org_id,entity_id,document_id,version_id,action,true));
revoke execute on function clm_approval_step(uuid,uuid,uuid,uuid,text,boolean) from public;
grant execute on function clm_approval_step(uuid,uuid,uuid,uuid,text,boolean) to legal_brain_app;

-- The same document may be opened in Studio, so its clean-export gate must
-- respect CLM policy even when the request bypasses the CLM UI.
create function clm_clean_export(o uuid,e uuid,d uuid,v uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select not exists(select from legal_brain.clm_versions r where (r.org_id,r.entity_id,r.document_id)=(o,e,d))
 or exists(select from legal_brain.clm_versions r join legal_brain.clm_contracts c
   on (c.org_id,c.entity_id,c.id,c.approved_version)=(r.org_id,r.entity_id,r.contract_id,r.id)
   where (r.org_id,r.entity_id,r.document_id,r.version_id)=(o,e,d,v)
   and c.working_version=r.id and c.state in ('pending_execution','executed','active','renewal_review','renewed',
       'suspended','disputed','terminated','expired','closeout','archived')
   and legal_brain.clm_version_access(o,e,c.id,r.id))
$$;
revoke execute on function clm_clean_export(uuid,uuid,uuid,uuid) from public;
grant execute on function clm_clean_export(uuid,uuid,uuid,uuid) to legal_brain_app;

revoke execute on function clm_member(uuid,uuid,uuid,uuid,text),clm_access(uuid,uuid,uuid,text),
 clm_request_access(uuid,uuid,uuid),clm_version_access(uuid,uuid,uuid,uuid),
 clm_grant_document(uuid,uuid,uuid,uuid,uuid),clm_deliver_reminder() from public;
grant execute on function clm_member(uuid,uuid,uuid,uuid,text),clm_access(uuid,uuid,uuid,text),
 clm_request_access(uuid,uuid,uuid),clm_version_access(uuid,uuid,uuid,uuid),
 clm_grant_document(uuid,uuid,uuid,uuid,uuid) to legal_brain_app;
grant execute on function clm_deliver_reminder() to legal_brain_worker;
grant select,insert on clm_counterparties,clm_requests,clm_contracts,clm_participants,clm_versions,
 clm_entries,clm_execution,clm_events to legal_brain_app;
grant select(org_id,entity_id,contract_id,entry_id,id,occurrence,run_at,state,processed_at) on clm_reminders to legal_brain_app;
grant insert on clm_reminders to legal_brain_app;
grant usage on sequence clm_events_id_seq to legal_brain_app;
grant select,insert on clm_finance_terms to legal_brain_app;
grant update(payload) on clm_finance_terms to legal_brain_app;
grant update(merged_into) on clm_counterparties to legal_brain_app;
grant update(advisor,status,revision,payload) on clm_requests to legal_brain_app;
grant update(counterparty_id,state,risk,revision,terms,working_version,approved_version,executed_version) on clm_contracts to legal_brain_app;
grant update(status,payload,changed_by,revision,changed_at) on clm_entries to legal_brain_app;
grant update(confirmed_by,confirmed_at,discrepancy_reason) on clm_execution to legal_brain_app;
commit;
