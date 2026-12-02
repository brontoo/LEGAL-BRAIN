-- Additive Workpapers and Corporate Affairs schema. Apply after Phase 4C.
begin;
set local search_path=legal_brain,pg_catalog;
insert into permissions values ('workpaper.read'),('workpaper.write'),('workpaper.export'),('workpaper.restricted'),
 ('governance.read'),('governance.write'),('governance.review'),('governance.sensitive');
insert into role_permissions select 'advisor',id from permissions where id like 'workpaper.%' or id like 'governance.%';
insert into role_permissions values ('reader','workpaper.read'),('reader','governance.read');

create table wp_sheets (
 org_id uuid not null, entity_id uuid not null, id uuid not null, owner uuid not null, department_id uuid,
 title text not null, category text not null, description text not null, columns jsonb not null,
 visibility text not null check(visibility in ('private','shared','department','entity','organization')),
 archived boolean not null default false, created_at timestamptz not null default now(),
 primary key(org_id,entity_id,id), foreign key(org_id,entity_id) references entities,
 foreign key(org_id,entity_id,department_id) references departments,
 foreign key(org_id,owner) references memberships,
 check(jsonb_typeof(columns)='array'), check((visibility='department')=(department_id is not null))
);
create table wp_collaborators (
 org_id uuid not null, entity_id uuid not null, sheet_id uuid not null, member_id uuid not null,
 role text not null check(role in ('viewer','editor')),
 primary key(org_id,entity_id,sheet_id,member_id),
 foreign key(org_id,entity_id,sheet_id) references wp_sheets, foreign key(org_id,member_id) references memberships
);
create table wp_rows (
 org_id uuid not null, entity_id uuid not null, sheet_id uuid not null, id uuid not null, current_version int not null check(current_version>0),
 primary key(org_id,entity_id,sheet_id,id), foreign key(org_id,entity_id,sheet_id) references wp_sheets
);
create table wp_versions (
 org_id uuid not null, entity_id uuid not null, sheet_id uuid not null, row_id uuid not null, version int not null check(version>0),
 actor uuid not null, data jsonb not null, refs jsonb not null, origin jsonb not null default '{}', created_at timestamptz not null default now(),
 primary key(org_id,entity_id,sheet_id,row_id,version),
 foreign key(org_id,entity_id,sheet_id,row_id) references wp_rows, foreign key(org_id,actor) references memberships,
 check(jsonb_typeof(data)='object'), check(jsonb_typeof(refs)='array'), check(jsonb_typeof(origin)='object')
);
alter table wp_rows add foreign key(org_id,entity_id,sheet_id,id,current_version)
 references wp_versions(org_id,entity_id,sheet_id,row_id,version) deferrable initially deferred;
create table wp_views (
 org_id uuid not null, entity_id uuid not null, sheet_id uuid not null, id uuid not null, owner uuid not null, payload jsonb not null,
 primary key(org_id,entity_id,sheet_id,id), foreign key(org_id,entity_id,sheet_id) references wp_sheets,
 foreign key(org_id,owner) references memberships, check(jsonb_typeof(payload)='object')
);
create table wp_batches (
 org_id uuid not null, entity_id uuid not null, sheet_id uuid not null, id uuid not null, owner uuid not null,
 digest text not null, workbook bytea not null check(octet_length(workbook) between 1 and 450000),
 payload jsonb not null, report jsonb, created_at timestamptz not null default now(),
 primary key(org_id,entity_id,sheet_id,id), unique(org_id,entity_id,sheet_id,owner,digest),
 foreign key(org_id,entity_id,sheet_id) references wp_sheets, foreign key(org_id,owner) references memberships
);

-- The enterprise legal entity remains the identity. Each corporate record has an immutable evidence-backed history.
create table corp_transactions (
 org_id uuid not null, entity_id uuid not null, id uuid not null, owner uuid not null, kind text not null, title text not null,
 state text not null default 'requested', revision int not null default 1 check(revision>0), instructions text not null,
 sensitive boolean not null default false, created_at timestamptz not null default now(),
 primary key(org_id,entity_id,id), foreign key(org_id,entity_id) references entities, foreign key(org_id,owner) references memberships
);
create table corp_records (
 org_id uuid not null, entity_id uuid not null, id uuid not null, version int not null check(version>0),
 kind text not null, title text not null, payload jsonb not null, proposed_by uuid not null,
 transaction_id uuid not null, effective date, expiry date, reviewed_by uuid, status text not null default 'candidate'
  check(status in ('candidate','effective','rejected')),
 document_id uuid not null, version_id uuid not null, source_digest text not null, provenance jsonb not null,
 related_entity uuid, created_at timestamptz not null default now(),
 primary key(org_id,entity_id,id,version),
 foreign key(org_id,entity_id) references entities, foreign key(org_id,related_entity) references entities,
 foreign key(org_id,entity_id,transaction_id) references corp_transactions,
 foreign key(org_id,entity_id,document_id,version_id) references document_versions,
 foreign key(org_id,proposed_by) references memberships, foreign key(org_id,reviewed_by) references memberships,
 check(reviewed_by is distinct from proposed_by)
);
create table corp_events (
 org_id uuid not null, entity_id uuid not null, transaction_id uuid not null, revision int not null, actor uuid not null,
 state text not null, note text not null, occurred_at timestamptz not null default now(),
 document_id uuid, version_id uuid,
 primary key(org_id,entity_id,transaction_id,revision),
 foreign key(org_id,entity_id,transaction_id) references corp_transactions, foreign key(org_id,actor) references memberships,
 foreign key(org_id,entity_id,document_id,version_id) references document_versions,
 check((document_id is null)=(version_id is null))
);
create table corp_mail_links (
 org_id uuid not null, entity_id uuid not null, tx_id uuid not null, id uuid not null,
 mailbox_id uuid not null, message_id uuid not null, message_revision int not null,
 owner uuid not null, reviewer uuid, state text not null default 'candidate' check(state in ('candidate','confirmed','rejected')),
 primary key(org_id,entity_id,tx_id,id),
 foreign key(org_id,entity_id,tx_id) references corp_transactions,
 foreign key(org_id,entity_id,mailbox_id,message_id,message_revision) references mail_versions,
 foreign key(org_id,owner) references memberships, foreign key(org_id,reviewer) references memberships,
 check(reviewer is distinct from owner)
);
create table corp_draft_sources (
 org_id uuid not null, entity_id uuid not null, document_id uuid not null, record_id uuid not null, record_version int not null,
 primary key(org_id,entity_id,document_id,record_id,record_version),
 foreign key(org_id,entity_id,document_id) references documents,
 foreign key(org_id,entity_id,record_id,record_version) references corp_records
);
create table corp_reminders (
 org_id uuid not null, entity_id uuid not null, record_id uuid not null, version int not null,
 actor uuid not null, run_at timestamptz not null, state text not null default 'pending' check(state in ('pending','available','cancelled')),
 primary key(org_id,entity_id,record_id,version), foreign key(org_id,entity_id,record_id,version) references corp_records,
 foreign key(org_id,actor) references memberships
);
create index corp_reminders_due on corp_reminders(run_at) where state='pending';
create index corp_records_register on corp_records(org_id,entity_id,kind,effective desc);
create index corp_records_transaction on corp_records(org_id,entity_id,transaction_id);

-- A related entity is visible only where the principal has its own entity grant.
create function corp_peer(o uuid,e uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select o=legal_brain.setting_uuid('legal_brain.org') and
        legal_brain.clm_member(o,e,null,legal_brain.actor(),'governance.read')
$$;
create function corp_document(o uuid,e uuid,d uuid,v uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select legal_brain.can_document(o,e,d,'document.read') and legal_brain.current_knowledge_version(o,e,d,v)
 and exists(select from legal_brain.document_versions a where (a.org_id,a.entity_id,a.document_id,a.id)=(o,e,d,v))
$$;
create function corp_sensitive(k text) returns boolean language sql immutable set search_path=pg_catalog as $$
 select k in ('shareholder','ownership','signatory','poa','authentication')
$$;
create function governance_online() returns boolean
language sql stable set search_path=pg_catalog as $$
 select has_function_privilege('legal_brain_worker','legal_brain.corp_deliver_reminder()','EXECUTE')
$$;
revoke execute on function governance_online() from public;
grant execute on function governance_online() to legal_brain_app;

create function corp_record_access(o uuid,e uuid,i uuid,v int) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select legal_brain.governance_online() and legal_brain.allowed(o,e,null,'governance.read') and exists(select from legal_brain.corp_records a
 where (a.org_id,a.entity_id,a.id,a.version)=(o,e,i,v)
 and legal_brain.corp_document(o,e,a.document_id,a.version_id)
 and (a.status<>'effective' or exists(select from legal_brain.corp_events h where
  (h.org_id,h.entity_id,h.transaction_id)=(o,e,a.transaction_id) and h.state='registration_confirmed'
  and h.document_id is not null and legal_brain.corp_document(o,e,h.document_id,h.version_id)))
 and (a.provenance->>'method'<>'reviewed_ocr' or (a.provenance->>'review')::int=(
   select max(x.revision) from legal_brain.studio_ocr_transcriptions x where
   (x.org_id,x.entity_id,x.document_id,x.version_id,x.page)=(o,e,a.document_id,a.version_id,(a.provenance->>'page')::int)))
 and (a.related_entity is null or legal_brain.corp_peer(o,a.related_entity))
 and (not legal_brain.corp_sensitive(a.kind) or legal_brain.allowed(o,e,null,'governance.sensitive')))
$$;
create function corp_version_at(o uuid,e uuid,i uuid, at_date date) returns int
language sql stable security definer set search_path=pg_catalog as $$
 select a.version from (
   select r.version from legal_brain.corp_records r
   where (r.org_id,r.entity_id,r.id)=(o,e,i) and r.status='effective' and r.effective<=at_date
   order by r.effective desc,r.version desc limit 1
 ) a where legal_brain.corp_record_access(o,e,i,a.version)
$$;
revoke execute on function corp_version_at(uuid,uuid,uuid,date) from public;
grant execute on function corp_version_at(uuid,uuid,uuid,date) to legal_brain_app;

create function corp_complete(o uuid,e uuid,when_date date) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select legal_brain.allowed(o,e,null,'governance.review') and not exists(select from (
   select distinct on (r.id) r.id,r.version from legal_brain.corp_records r
   where (r.org_id,r.entity_id)=(o,e) and r.status='effective' and r.effective<=when_date
     and r.kind in ('shareholder','profile') order by r.id,r.effective desc,r.version desc
 ) a where not legal_brain.corp_record_access(o,e,a.id,a.version))
$$;
revoke execute on function corp_complete(uuid,uuid,date) from public;
grant execute on function corp_complete(uuid,uuid,date) to legal_brain_app;

create function corp_draft_access(o uuid,e uuid,d uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select not exists(select from legal_brain.corp_draft_sources r
  where (r.org_id,r.entity_id,r.document_id)=(o,e,d)
  and not legal_brain.corp_record_access(o,e,r.record_id,r.record_version))
$$;
-- Apply the provenance boundary to every legacy read, approval and download path.
create or replace function can_document(o uuid,e uuid,doc uuid,code text) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select exists(select 1 from legal_brain.documents a where (a.org_id,a.entity_id,a.id)=(o,e,doc)
 and a.archived_at is null and legal_brain.allowed(o,e,a.matter_id,code)
 and case when exists(select 1 from legal_brain.knowledge_sources s where
     (s.org_id,s.entity_id,s.document_id)=(o,e,doc))
 then code<>'document.write' and legal_brain.source_actor(o,e,doc)
 else not a.confidential or exists(select 1 from legal_brain.document_grants g
   where (g.org_id,g.entity_id,g.document_id,g.user_id)=(o,e,doc,legal_brain.actor())) end
 and legal_brain.corp_draft_access(o,e,doc))
$$;
revoke execute on function corp_draft_access(uuid,uuid,uuid) from public;

-- Check all effective ownership edges without disclosing intervening restricted entities.
create function corp_acyclic(o uuid,e uuid,r uuid, relationship text, asof date) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 with recursive latest as (
  select distinct on (p.entity_id,p.id) p.entity_id,p.related_entity,p.payload->>'relationship' as rel
  from legal_brain.corp_records p where p.org_id=o and p.kind='ownership' and p.status='effective' and p.effective<=asof
  order by p.entity_id,p.id,p.effective desc,p.version desc
 ), graph as (
  select case when rel='parent' then related_entity else entity_id end as src,
         case when rel='parent' then entity_id else related_entity end as dest
  from latest where rel in ('parent','subsidiary','branch','direct_ownership')
 ), reach(n) as (
  select case when relationship='parent' then e else r end
  union
  select dest from graph join reach on src=n
 )
 select legal_brain.allowed(o,e,null,'governance.write') and legal_brain.corp_peer(o,r)
  and e<>r and (relationship not in ('parent','subsidiary','branch','direct_ownership') or not exists(
   select from reach where n=case when relationship='parent' then r else e end))
$$;
revoke execute on function corp_acyclic(uuid,uuid,uuid,text,date) from public;
grant execute on function corp_acyclic(uuid,uuid,uuid,text,date) to legal_brain_app;

create function corp_proposal_count(o uuid,e uuid,t uuid) returns int
language sql stable security definer set search_path=pg_catalog as $$
 select count(*)::int from legal_brain.corp_records r where (r.org_id,r.entity_id,r.transaction_id)=(o,e,t)
 and r.status='candidate' and legal_brain.allowed(o,e,null,'governance.review')
$$;
revoke execute on function corp_proposal_count(uuid,uuid,uuid) from public;
grant execute on function corp_proposal_count(uuid,uuid,uuid) to legal_brain_app;

create function wp_sheet_access(o uuid,e uuid,w uuid,operation text) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select legal_brain.governance_online() and legal_brain.allowed(o,e,null,case operation when 'read' then 'workpaper.read' else 'workpaper.write' end)
 and exists(select from legal_brain.wp_sheets s where (s.org_id,s.entity_id,s.id)=(o,e,w)
 and (s.owner=legal_brain.actor() or (not s.archived and
  (operation='read' and (s.visibility in ('entity','organization')
    or s.visibility='department' and legal_brain.has_scope(o,e,null,s.department_id))
  or operation<>'owner' and s.visibility='shared' and exists(select from legal_brain.wp_collaborators c
   where (c.org_id,c.entity_id,c.sheet_id,c.member_id)=(o,e,w,legal_brain.actor())
   and (operation='read' or c.role='editor'))))))
$$;
create function wp_refs(o uuid,e uuid,bindings jsonb) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select not exists(select from jsonb_array_elements(bindings) b
  where not coalesce(case b->>'kind'
   when 'contract' then legal_brain.clm_access(o,e,(b->>'value')::uuid,'clm.read')
   when 'matter' then legal_brain.allowed(o,e,(b->>'value')::uuid,'matter.read')
   when 'proceeding' then legal_brain.lit_proceeding_access(o,e,split_part(b->>'value','/',1)::uuid,split_part(b->>'value','/',2)::uuid)
   when 'document' then legal_brain.corp_document(o,e,split_part(b->>'value','/',1)::uuid,split_part(b->>'value','/',2)::uuid)
   when 'entity' then legal_brain.corp_peer(o,(b->>'value')::uuid)
   when 'user' then legal_brain.clm_member(o,e,null,(b->>'value')::uuid,'workpaper.read')
   else false end,false))
$$;
create function wp_row_access(o uuid,e uuid,w uuid,i uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select legal_brain.wp_sheet_access(o,e,w,'read') and exists(select from legal_brain.wp_rows r join legal_brain.wp_versions v
  on (v.org_id,v.entity_id,v.sheet_id,v.row_id,v.version)=(r.org_id,r.entity_id,r.sheet_id,r.id,r.current_version)
  where (r.org_id,r.entity_id,r.sheet_id,r.id)=(o,e,w,i) and legal_brain.wp_refs(o,e,v.refs))
$$;

do $$
declare n text;
begin
 foreach n in array array['wp_sheets','wp_collaborators','wp_rows','wp_versions','wp_views','wp_batches','corp_transactions','corp_records','corp_events','corp_mail_links','corp_draft_sources','corp_reminders']
 loop execute format('alter table legal_brain.%I enable row level security',n); end loop;
end $$;
create policy wp_sheet_read on wp_sheets for select to legal_brain_app using(wp_sheet_access(org_id,entity_id,id,'read'));
create policy wp_sheet_insert on wp_sheets for insert to legal_brain_app with check(
 owner=legal_brain.actor() and allowed(org_id,entity_id,null,'workpaper.write') and
 (department_id is null or has_scope(org_id,entity_id,null,department_id)));
create policy wp_sheet_update on wp_sheets for update to legal_brain_app using(wp_sheet_access(org_id,entity_id,id,'owner'));
create policy wp_collab on wp_collaborators for all to legal_brain_app using(wp_sheet_access(org_id,entity_id,sheet_id,'owner'));
create policy wp_row_read on wp_rows for select to legal_brain_app using(wp_row_access(org_id,entity_id,sheet_id,id));
create policy wp_row_write on wp_rows for insert to legal_brain_app with check(wp_sheet_access(org_id,entity_id,sheet_id,'write'));
create policy wp_row_update on wp_rows for update to legal_brain_app using(
 wp_sheet_access(org_id,entity_id,sheet_id,'write') and wp_row_access(org_id,entity_id,sheet_id,id));
create policy wp_version_read on wp_versions for select to legal_brain_app using(
 wp_row_access(org_id,entity_id,sheet_id,row_id) and wp_refs(org_id,entity_id,refs));
create policy wp_version_write on wp_versions for insert to legal_brain_app with check(
 actor=legal_brain.actor() and wp_sheet_access(org_id,entity_id,sheet_id,'write') and wp_refs(org_id,entity_id,refs));
create policy wp_view on wp_views for all to legal_brain_app using(
 owner=legal_brain.actor() and wp_sheet_access(org_id,entity_id,sheet_id,'read'));
create policy wp_batch on wp_batches for all to legal_brain_app using(
 owner=legal_brain.actor() and wp_sheet_access(org_id,entity_id,sheet_id,'write'));
create function corp_transaction_access(o uuid,e uuid,t uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select legal_brain.governance_online() and legal_brain.allowed(o,e,null,'governance.read') and exists(
   select from legal_brain.corp_transactions a where (a.org_id,a.entity_id,a.id)=(o,e,t)
   and (not a.sensitive or legal_brain.allowed(o,e,null,'governance.sensitive'))
   and (a.state not in ('effective','registration_confirmed','closed') or exists(
       select from legal_brain.corp_events h where (h.org_id,h.entity_id,h.transaction_id)=(o,e,t)
       and h.state='registration_confirmed' and h.document_id is not null
       and legal_brain.corp_document(o,e,h.document_id,h.version_id))))
$$;
revoke execute on function corp_transaction_access(uuid,uuid,uuid) from public;
grant execute on function corp_transaction_access(uuid,uuid,uuid) to legal_brain_app;
create policy corp_transaction_read on corp_transactions for select to legal_brain_app using(corp_transaction_access(org_id,entity_id,id));
create policy corp_transaction_insert on corp_transactions for insert to legal_brain_app with check(
 owner=legal_brain.actor() and allowed(org_id,entity_id,null,'governance.write') and
 (not sensitive or allowed(org_id,entity_id,null,'governance.sensitive')));
create policy corp_transaction_update on corp_transactions for update to legal_brain_app using(
 allowed(org_id,entity_id,null,'governance.write') and (not sensitive or allowed(org_id,entity_id,null,'governance.sensitive')));
create policy corp_records_read on corp_records for select to legal_brain_app using(corp_record_access(org_id,entity_id,id,version));
create policy corp_records_write on corp_records for insert to legal_brain_app with check(
 proposed_by=legal_brain.actor() and status='candidate' and allowed(org_id,entity_id,null,'governance.write')
 and corp_document(org_id,entity_id,document_id,version_id) and (related_entity is null or corp_peer(org_id,related_entity))
 and (not corp_sensitive(kind) or allowed(org_id,entity_id,null,'governance.sensitive')));
create policy corp_records_review on corp_records for update to legal_brain_app using(
 corp_record_access(org_id,entity_id,id,version) and allowed(org_id,entity_id,null,'governance.review')
 and proposed_by<>legal_brain.actor() and status='candidate') with check(reviewed_by=legal_brain.actor());
create policy corp_event_read on corp_events for select to legal_brain_app using(
 corp_transaction_access(org_id,entity_id,transaction_id)
 and (document_id is null or corp_document(org_id,entity_id,document_id,version_id)));
create policy corp_event_insert on corp_events for insert to legal_brain_app with check(
 actor=legal_brain.actor() and allowed(org_id,entity_id,null,'governance.write') and
 exists(select from corp_transactions t where (t.org_id,t.entity_id,t.id)=(corp_events.org_id,corp_events.entity_id,corp_events.transaction_id))
 and (document_id is null or corp_document(org_id,entity_id,document_id,version_id)));

create policy corp_mail_read on corp_mail_links for select to legal_brain_app using(
 exists(select from corp_transactions t where (t.org_id,t.entity_id,t.id)=(corp_mail_links.org_id,corp_mail_links.entity_id,corp_mail_links.tx_id))
 and mail_source(org_id,entity_id,mailbox_id,message_id,message_revision));
create policy corp_mail_write on corp_mail_links for insert to legal_brain_app with check(
 owner=legal_brain.actor() and allowed(org_id,entity_id,null,'governance.write') and
 exists(select from corp_transactions t where (t.org_id,t.entity_id,t.id)=(corp_mail_links.org_id,corp_mail_links.entity_id,corp_mail_links.tx_id))
 and mail_source(org_id,entity_id,mailbox_id,message_id,message_revision));
create policy corp_mail_review on corp_mail_links for update to legal_brain_app using(
 owner<>legal_brain.actor() and state='candidate' and allowed(org_id,entity_id,null,'governance.review')
 and mail_source(org_id,entity_id,mailbox_id,message_id,message_revision)
 and exists(select from corp_transactions t where (t.org_id,t.entity_id,t.id)=(corp_mail_links.org_id,corp_mail_links.entity_id,corp_mail_links.tx_id)))
 with check(reviewer=legal_brain.actor() and state in ('confirmed','rejected'));
create policy corp_draft_sources_insert on corp_draft_sources for insert to legal_brain_app with check(
 legal_brain.can_document(org_id,entity_id,document_id,'document.write') and
 legal_brain.corp_record_access(org_id,entity_id,record_id,record_version));
grant insert on corp_draft_sources to legal_brain_app;
grant select,insert on corp_mail_links to legal_brain_app;
grant update(state,reviewer) on corp_mail_links to legal_brain_app;

create policy corp_reminder_read on corp_reminders for select to legal_brain_app using(
 corp_record_access(org_id,entity_id,record_id,version));
create policy corp_reminder_insert on corp_reminders for insert to legal_brain_app with check(
 actor=legal_brain.actor() and allowed(org_id,entity_id,null,'governance.review')
 and corp_record_access(org_id,entity_id,record_id,version));
grant select,insert on corp_reminders to legal_brain_app;
create function corp_deliver_reminder() returns text
language plpgsql security definer set search_path=pg_catalog as $$
declare reminder legal_brain.corp_reminders; live_session text; eligible boolean;
begin
 select r.* into reminder from legal_brain.corp_reminders r
 where r.state='pending' and r.run_at<=statement_timestamp() and exists(
  select from legal_brain.auth_sessions s where s.user_id=r.actor and s.revoked_at is null and s.expires_at>statement_timestamp())
 order by r.run_at,r.record_id limit 1 for update skip locked;
 if not found then return 'idle'; end if;
 select digest into live_session from legal_brain.auth_sessions s where s.user_id=reminder.actor and s.revoked_at is null
 and s.expires_at>statement_timestamp() order by s.expires_at desc limit 1;
 perform set_config('legal_brain.session',coalesce(live_session,''),true);
 perform set_config('legal_brain.org',reminder.org_id::text,true);
 perform set_config('legal_brain.entity',reminder.entity_id::text,true);
 perform set_config('legal_brain.matter','',true);
 eligible := legal_brain.actor()=reminder.actor
 and legal_brain.allowed(reminder.org_id,reminder.entity_id,null,'governance.review')
 and legal_brain.corp_version_at(reminder.org_id,reminder.entity_id,reminder.record_id,
     (statement_timestamp() at time zone 'Asia/Dubai')::date)=reminder.version;
 update legal_brain.corp_reminders set state=case when eligible then 'available' else 'cancelled' end
 where (org_id,entity_id,record_id,version)=(reminder.org_id,reminder.entity_id,reminder.record_id,reminder.version);
 return case when eligible then 'governance_reminder_available' else 'governance_reminder_cancelled' end;
end $$;
revoke execute on function corp_deliver_reminder() from public;
grant execute on function corp_deliver_reminder() to legal_brain_worker;

grant select,insert on wp_sheets,wp_rows,wp_versions,wp_views,wp_batches,corp_transactions,corp_records,corp_events to legal_brain_app;
grant select,insert,update,delete on wp_collaborators to legal_brain_app;
grant update(archived) on wp_sheets to legal_brain_app;
grant update(current_version) on wp_rows to legal_brain_app;
grant update(report) on wp_batches to legal_brain_app;
revoke select on wp_batches from legal_brain_app;
grant select(org_id,entity_id,sheet_id,id,owner,digest,payload,report,created_at) on wp_batches to legal_brain_app;
grant update(state,revision) on corp_transactions to legal_brain_app;
grant update(status,effective,reviewed_by) on corp_records to legal_brain_app;
revoke execute on function corp_peer(uuid,uuid),corp_document(uuid,uuid,uuid,uuid),corp_sensitive(text),
 corp_record_access(uuid,uuid,uuid,int),wp_sheet_access(uuid,uuid,uuid,text),wp_refs(uuid,uuid,jsonb),
 wp_row_access(uuid,uuid,uuid,uuid) from public;
grant execute on function corp_peer(uuid,uuid),corp_document(uuid,uuid,uuid,uuid),corp_sensitive(text),
 corp_record_access(uuid,uuid,uuid,int),wp_sheet_access(uuid,uuid,uuid,text),wp_refs(uuid,uuid,jsonb),
 wp_row_access(uuid,uuid,uuid,uuid) to legal_brain_app;
commit;
