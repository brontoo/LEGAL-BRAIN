-- Apply as a migration owner on a reviewed database with pgvector available.
begin;
create extension if not exists vector;
create schema legal_brain;
revoke all on schema legal_brain from public;
create role legal_brain_app nologin noinherit nosuperuser nobypassrls;
create role legal_brain_worker nologin noinherit nosuperuser nobypassrls;
grant usage on schema legal_brain to legal_brain_app, legal_brain_worker;
set local search_path = legal_brain, public, extensions, pg_catalog;
alter default privileges in schema legal_brain revoke execute on functions from public;
-- PostgreSQL's global PUBLIC default cannot be reversed with a schema-level REVOKE.
-- Explicit function revocation appears before COMMIT.

create table organizations (
  id uuid primary key default gen_random_uuid(), name text not null check (length(name) between 1 and 160),
  created_at timestamptz not null default now()
);
create table profiles (
  id uuid primary key default gen_random_uuid(), issuer text not null, subject text not null,
  display_name text not null, enabled boolean not null default true, unique (issuer, subject),
  created_at timestamptz not null default now()
);
create table roles (id text primary key);
create table permissions (id text primary key);
create table role_permissions (
  role_id text references roles, permission_id text references permissions, primary key (role_id, permission_id)
);
create table memberships (
  org_id uuid references organizations, user_id uuid references profiles, role_id text not null references roles,
  active boolean not null default true, created_at timestamptz not null default now(), primary key (org_id,user_id)
);
create table entities (
  org_id uuid references organizations, id uuid not null default gen_random_uuid(), parent_id uuid,
  name text not null, created_at timestamptz not null default now(), primary key (org_id,id),
  foreign key (org_id,parent_id) references entities, check (parent_id is distinct from id)
);
create table departments (
  org_id uuid not null, entity_id uuid not null, id uuid not null default gen_random_uuid(), name text not null,
  primary key (org_id,entity_id,id), foreign key (org_id,entity_id) references entities
);
create table entity_grants (
  org_id uuid not null, entity_id uuid not null, user_id uuid not null,
  primary key (org_id,entity_id,user_id), foreign key (org_id,entity_id) references entities,
  foreign key (org_id,user_id) references memberships
);
create table department_grants (
  org_id uuid not null, entity_id uuid not null, department_id uuid not null, user_id uuid not null,
  primary key (org_id,entity_id,department_id,user_id),
  foreign key (org_id,entity_id,department_id) references departments,
  foreign key (org_id,user_id) references memberships
);
create table matters (
  org_id uuid not null, entity_id uuid not null, id uuid not null default gen_random_uuid(), department_id uuid,
  title text not null check(length(title) between 1 and 160),
  state text not null default 'open' check(state in ('open','closed','archived')),
  created_by uuid not null, created_at timestamptz not null default now(),
  primary key(org_id,entity_id,id), foreign key(org_id,entity_id) references entities,
  foreign key(org_id,entity_id,department_id) references departments,
  foreign key(org_id,created_by) references memberships
);
create table matter_grants (
  org_id uuid not null, entity_id uuid not null, matter_id uuid not null, user_id uuid not null,
  primary key(org_id,entity_id,matter_id,user_id), foreign key(org_id,entity_id,matter_id) references matters,
  foreign key(org_id,user_id) references memberships
);
create table documents (
  org_id uuid not null, entity_id uuid not null, id uuid not null default gen_random_uuid(), matter_id uuid,
  title text not null check(length(title) between 1 and 160),
  kind text not null check(kind in ('knowledge','operational','draft','evidence')),
  confidential boolean not null default true, archived_at timestamptz,
  created_by uuid not null, created_at timestamptz not null default now(),
  primary key(org_id,entity_id,id), foreign key(org_id,entity_id) references entities,
  foreign key(org_id,entity_id,matter_id) references matters,
  foreign key(org_id,created_by) references memberships
);
create table document_grants (
  org_id uuid not null, entity_id uuid not null, document_id uuid not null, user_id uuid not null,
  primary key(org_id,entity_id,document_id,user_id),
  foreign key(org_id,entity_id,document_id) references documents,
  foreign key(org_id,user_id) references memberships
);
create table document_versions (
  org_id uuid not null, entity_id uuid not null, document_id uuid not null, id uuid not null default gen_random_uuid(),
  sequence integer not null check(sequence>0), filename text not null, mime_type text not null,
  content bytea not null check(octet_length(content) between 1 and 1048576),
  byte_size integer generated always as (octet_length(content)) stored,
  digest text not null check(digest=encode(sha256(content),'hex')),
  created_by uuid not null, created_at timestamptz not null default now(), primary key(org_id,entity_id,document_id,id),
  foreign key(org_id,entity_id,document_id) references documents,
  foreign key(org_id,created_by) references memberships, unique(org_id,entity_id,document_id,sequence)
);
-- Links use an explicit target FK. Read policy requires access on both sides.
create table matter_documents (
  org_id uuid not null, entity_id uuid not null, matter_id uuid not null, document_id uuid not null,
  primary key(org_id,entity_id,matter_id,document_id),
  foreign key(org_id,entity_id,matter_id) references matters,
  foreign key(org_id,entity_id,document_id) references documents
);
create table knowledge_chunks (
  id bigint generated always as identity primary key, org_id uuid not null, entity_id uuid not null,
  document_id uuid not null, version_id uuid not null,
  family text not null check(family in ('legislation','drafts','contracts','notices','poa')),
  chunk_index integer not null check(chunk_index>=0), chunk_content text not null check(length(chunk_content) between 1 and 24000),
  metadata jsonb not null default '{}', embedding vector(1024),
  unique(org_id,entity_id,document_id,version_id,chunk_index),
  foreign key(org_id,entity_id,document_id,version_id) references document_versions
);
create index knowledge_chunks_family on knowledge_chunks(org_id,entity_id,family);
create table auth_sessions (
  digest text primary key check(digest ~ '^[0-9a-f]{64}$'), user_id uuid not null references profiles,
  created_at timestamptz not null default now(), expires_at timestamptz not null, revoked_at timestamptz
);
create index auth_sessions_user on auth_sessions(user_id);
create table conversations (
  org_id uuid not null, id uuid not null default gen_random_uuid(), entity_id uuid, matter_id uuid,
  user_id uuid not null, revision integer not null default 0, history jsonb not null default '[]',
  created_at timestamptz not null default now(), expires_at timestamptz not null default(now()+interval '30 minutes'),
  primary key(org_id,id), foreign key(org_id,user_id) references memberships,
  foreign key(org_id,entity_id) references entities, foreign key(org_id,entity_id,matter_id) references matters,
  check(matter_id is null or entity_id is not null), check(jsonb_typeof(history)='array')
);
create table draft_runs (
  org_id uuid not null, id uuid not null default gen_random_uuid(), entity_id uuid, matter_id uuid,
  user_id uuid not null, source_ids bigint[] not null check(cardinality(source_ids)<=4000),
  content_digest text not null check(content_digest ~ '^[0-9a-f]{64}$'),
  created_at timestamptz not null default now(), primary key(org_id,id),
  foreign key(org_id,user_id) references memberships, foreign key(org_id,entity_id) references entities,
  foreign key(org_id,entity_id,matter_id) references matters, check(matter_id is null or entity_id is not null)
);
create table corrections (
  org_id uuid not null, id uuid not null default gen_random_uuid(), entity_id uuid, matter_id uuid,
  user_id uuid not null, draft_id uuid not null, payload jsonb not null,
  edit_ratio double precision not null check(edit_ratio between 0 and 1), created_at timestamptz not null default now(),
  primary key(org_id,id), foreign key(org_id,user_id) references memberships,
  foreign key(org_id,entity_id) references entities, foreign key(org_id,entity_id,matter_id) references matters,
  foreign key(org_id,draft_id) references draft_runs,
  check(matter_id is null or entity_id is not null)
);
create table approvals (
  org_id uuid not null, entity_id uuid not null, document_id uuid not null, version_id uuid not null,
  id uuid not null default gen_random_uuid(), requester uuid not null, reviewer uuid, action text not null,
  status text not null default 'pending' check(status in ('pending','approved','rejected','changes_requested','cancelled')),
  reason_code text, created_at timestamptz not null default now(), decided_at timestamptz,
  primary key(org_id,id), unique(org_id,entity_id,document_id,version_id,requester,action),
  foreign key(org_id,entity_id,document_id,version_id) references document_versions,
  foreign key(org_id,requester) references memberships, foreign key(org_id,reviewer) references memberships,
  check(reviewer is distinct from requester), check((status='pending')=(decided_at is null))
);
create table audit_events (
  id bigint generated always as identity primary key, org_id uuid, user_id uuid, entity_id uuid, matter_id uuid,
  target_id uuid, request_id uuid not null, operation text not null,
  outcome text not null check(outcome in ('allow','denied','failed','queued','completed','cancelled')),
  happened_at timestamptz not null default now()
);
create index audit_by_scope on audit_events(org_id,happened_at desc);
create table jobs (
  id uuid primary key default gen_random_uuid(), org_id uuid not null, entity_id uuid not null,
  matter_id uuid, document_id uuid not null, version_id uuid not null, user_id uuid not null, session_digest text not null,
  idempotency_key uuid not null, state text not null default 'queued'
    check(state in ('queued','running','complete','failed','cancelled')),
  attempts integer not null default 0 check(attempts between 0 and 3),
  lease uuid, leased_until timestamptz, available_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  unique(org_id,user_id,idempotency_key), foreign key(org_id,user_id) references memberships,
  foreign key(session_digest) references auth_sessions,
  foreign key(org_id,entity_id,matter_id) references matters,
  foreign key(org_id,entity_id,document_id,version_id) references document_versions
);
create index jobs_pending on jobs(available_at,created_at) where state in ('queued','running');

insert into roles values ('administrator'),('advisor'),('reader'),('auditor');
insert into permissions values ('membership.manage'),('matter.read'),('matter.create'),('document.read'),('document.write'),
 ('document.download'),('archive.search'),('draft.generate'),('conversation.write'),('revision.write'),('revision.stats'),
 ('clause.analyze'),('skills.read'),('approval.request'),('approval.decide'),('audit.read'),('job.run');
insert into role_permissions select 'advisor',id from permissions where id not in ('membership.manage','audit.read');
insert into role_permissions values ('administrator','membership.manage'),('auditor','audit.read'),
 ('reader','matter.read'),('reader','document.read'),('reader','archive.search'),('reader','skills.read');

create function setting_uuid(key text) returns uuid language sql stable set search_path=pg_catalog
as $$ select nullif(current_setting(key,true),'')::uuid $$;
create function actor() returns uuid language sql stable security definer set search_path=pg_catalog as $$
 select p.id from legal_brain.auth_sessions s join legal_brain.profiles p on p.id=s.user_id
 where s.digest=current_setting('legal_brain.session',true) and s.revoked_at is null
 and s.expires_at>statement_timestamp() and p.enabled
$$;
create function mint_session(iss text, sub text, hash text, expires timestamptz) returns boolean
language plpgsql security definer set search_path=pg_catalog as $$
begin
 insert into legal_brain.auth_sessions(digest,user_id,expires_at)
 select hash,p.id,least(expires,now()+interval '30 minutes') from legal_brain.profiles p
 where p.issuer=iss and p.subject=sub and p.enabled and expires>now()
 and exists(select 1 from legal_brain.memberships m where m.user_id=p.id and m.active);
 return found;
end $$;
create function revoke_session() returns void language sql security definer set search_path=pg_catalog as $$
 update legal_brain.auth_sessions set revoked_at=now()
 where digest=current_setting('legal_brain.session',true) and user_id=legal_brain.actor() and revoked_at is null
$$;
create function capability(o uuid, code text) returns boolean language sql stable security definer set search_path=pg_catalog as $$
 select exists(select 1 from legal_brain.memberships m join legal_brain.role_permissions p on p.role_id=m.role_id
 where m.org_id=o and m.user_id=legal_brain.actor() and m.active and p.permission_id=code)
$$;
create function has_scope(o uuid, e uuid, m uuid, d uuid default null) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select exists(select 1 from legal_brain.memberships a where a.org_id=o and a.user_id=legal_brain.actor() and a.active)
 and (e is null or exists(select 1 from legal_brain.entity_grants g
   where (g.org_id,g.entity_id,g.user_id)=(o,e,legal_brain.actor())))
 and (m is null or exists(select 1 from legal_brain.matter_grants g join legal_brain.matters a
   on (g.org_id,g.entity_id,g.matter_id)=(a.org_id,a.entity_id,a.id)
   where (g.org_id,g.entity_id,g.matter_id,g.user_id)=(o,e,m,legal_brain.actor()) and
   (a.department_id is null or exists(select 1 from legal_brain.department_grants t
    where (t.org_id,t.entity_id,t.department_id,t.user_id)=(o,e,a.department_id,legal_brain.actor())))))
 and (d is null or exists(select 1 from legal_brain.department_grants g
   where (g.org_id,g.entity_id,g.department_id,g.user_id)=(o,e,d,legal_brain.actor())))
$$;
create function allowed(o uuid,e uuid,m uuid,code text) returns boolean
language sql stable set search_path=pg_catalog as $$
 select o=legal_brain.setting_uuid('legal_brain.org')
 and (legal_brain.setting_uuid('legal_brain.entity') is null or e=legal_brain.setting_uuid('legal_brain.entity'))
 and (legal_brain.setting_uuid('legal_brain.matter') is null or m=legal_brain.setting_uuid('legal_brain.matter'))
 and legal_brain.capability(o,code) and legal_brain.has_scope(o,e,m)
$$;
create function spaces() returns jsonb language sql stable security definer set search_path=pg_catalog as $$
 select jsonb_build_object('user_id',p.id,'name',p.display_name,'organizations',
  coalesce((select jsonb_agg(jsonb_build_object('id',o.id,'name',o.name,'role',m.role_id,
     'permissions',(select jsonb_agg(r.permission_id order by r.permission_id) from legal_brain.role_permissions r where r.role_id=m.role_id),
     'entities',coalesce((select jsonb_agg(jsonb_build_object('id',e.id,'name',e.name) order by e.name,e.id)
       from legal_brain.entity_grants g join legal_brain.entities e on (e.org_id,e.id)=(g.org_id,g.entity_id)
       where g.org_id=o.id and g.user_id=p.id),'[]'::jsonb)) order by o.name,o.id)
    from legal_brain.organizations o join legal_brain.memberships m on m.org_id=o.id
    where m.user_id=p.id and m.active),'[]'::jsonb))
 from legal_brain.profiles p where p.id=legal_brain.actor()
$$;
create function can_document(o uuid,e uuid,doc uuid,code text) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select exists(select 1 from legal_brain.documents a where (a.org_id,a.entity_id,a.id)=(o,e,doc)
 and a.archived_at is null and legal_brain.allowed(o,e,a.matter_id,code)
 and (not a.confidential or exists(select 1 from legal_brain.document_grants g
   where (g.org_id,g.entity_id,g.document_id,g.user_id)=(o,e,doc,legal_brain.actor()))))
$$;
create function audit(code text, result text, correlation uuid, target uuid default null) returns void
language sql security definer set search_path=pg_catalog as $$
 insert into legal_brain.audit_events(org_id,user_id,entity_id,matter_id,target_id,request_id,operation,outcome)
 values (legal_brain.setting_uuid('legal_brain.org'),legal_brain.actor(),
         legal_brain.setting_uuid('legal_brain.entity'),legal_brain.setting_uuid('legal_brain.matter'),
         target,correlation,left(code,64),result)
$$;
create function audit_grant_change() returns trigger
language plpgsql security definer set search_path=pg_catalog as $$
declare record_data jsonb;
begin
 record_data := to_jsonb(case when tg_op='DELETE' then old else new end);
 insert into legal_brain.audit_events(org_id,user_id,entity_id,matter_id,target_id,request_id,operation,outcome)
 values ((record_data->>'org_id')::uuid,legal_brain.actor(),(record_data->>'entity_id')::uuid,
 (record_data->>'matter_id')::uuid,(record_data->>'user_id')::uuid,gen_random_uuid(),tg_table_name||'.change','allow');
 return null;
end $$;
create trigger membership_audit after insert or update or delete on memberships
for each row execute function audit_grant_change();
create trigger matter_grant_audit after insert or delete on matter_grants
for each row execute function audit_grant_change();
create trigger entity_grant_audit after insert or delete on entity_grants
for each row execute function audit_grant_change();
create trigger department_grant_audit after insert or delete on department_grants
for each row execute function audit_grant_change();
create trigger document_grant_audit after insert or delete on document_grants
for each row execute function audit_grant_change();

create function create_matter(o uuid,e uuid,title text,dept uuid) returns uuid
language plpgsql security definer set search_path=pg_catalog as $$
declare result uuid;
begin
 if not coalesce(legal_brain.allowed(o,e,null,'matter.create') and legal_brain.has_scope(o,e,null,dept),false)
 then raise insufficient_privilege; end if;
 insert into legal_brain.matters(org_id,entity_id,title,department_id,created_by)
 values(o,e,title,dept,legal_brain.actor()) returning id into result;
 insert into legal_brain.matter_grants values(o,e,result,legal_brain.actor());
 return result;
end $$;
create function create_document(o uuid,e uuid,m uuid,title text,kind text,private boolean) returns uuid
language plpgsql security definer set search_path=pg_catalog as $$
declare result uuid;
begin
 if not coalesce(legal_brain.allowed(o,e,m,'document.write'),false) or kind='knowledge'
 then raise insufficient_privilege; end if;
 insert into legal_brain.documents(org_id,entity_id,matter_id,title,kind,confidential,created_by)
 values(o,e,m,title,kind,private,legal_brain.actor()) returning id into result;
 insert into legal_brain.document_grants values(o,e,result,legal_brain.actor());
 if m is not null then insert into legal_brain.matter_documents values(o,e,m,result); end if;
 return result;
end $$;
create function change_membership(o uuid,u uuid,r text,enabled boolean) returns boolean
language plpgsql security definer set search_path=pg_catalog as $$
begin
 if not coalesce(legal_brain.allowed(o,null,null,'membership.manage'),false)
 or u=legal_brain.actor() or r not in ('advisor','reader','auditor') then raise insufficient_privilege; end if;
 update legal_brain.memberships set role_id=r, active=enabled
 where org_id=o and user_id=u and role_id<>'administrator';
 return found;
end $$;
create function member_list(o uuid) returns table(user_id uuid,display_name text, role_id text,active boolean)
language sql stable security definer set search_path=pg_catalog as $$
 select m.user_id,p.display_name,m.role_id,m.active from legal_brain.memberships m
 join legal_brain.profiles p on p.id=m.user_id
 where m.org_id=o and legal_brain.allowed(o,null,null,'membership.manage') order by p.display_name,p.id limit 200
$$;

-- Authority and session tables are only accessed through narrowly granted functions.
do $$
declare name text;
begin
 foreach name in array array['organizations','profiles','roles','permissions','role_permissions','memberships','entities',
 'departments','entity_grants','department_grants','matters','matter_grants','documents','document_grants',
 'document_versions','matter_documents','knowledge_chunks','auth_sessions','conversations','draft_runs','corrections','approvals','audit_events','jobs']
 loop execute format('alter table legal_brain.%I enable row level security',name); end loop;
end $$;
create policy matters_read on matters for select to legal_brain_app using(allowed(org_id,entity_id,id,'matter.read'));
create policy documents_read on documents for select to legal_brain_app using(can_document(org_id,entity_id,id,'document.read'));
create policy version_read on document_versions for select to legal_brain_app using(can_document(org_id,entity_id,document_id,'document.read'));
create policy version_create on document_versions for insert to legal_brain_app with check(
 created_by=actor() and can_document(org_id,entity_id,document_id,'document.write'));
create policy links_read on matter_documents for select to legal_brain_app using(
 allowed(org_id,entity_id,matter_id,'matter.read') and can_document(org_id,entity_id,document_id,'document.read'));
create policy chunks_read on knowledge_chunks for select to legal_brain_app using(
 can_document(org_id,entity_id,document_id,'document.read') and can_document(org_id,entity_id,document_id,'archive.search'));
create policy conversation_owner on conversations for all to legal_brain_app using(
 user_id=actor() and expires_at>statement_timestamp() and allowed(org_id,entity_id,matter_id,'conversation.write')
 and entity_id is not distinct from setting_uuid('legal_brain.entity') and matter_id is not distinct from setting_uuid('legal_brain.matter'))
 with check(user_id=actor() and allowed(org_id,entity_id,matter_id,'conversation.write')
 and entity_id is not distinct from setting_uuid('legal_brain.entity') and matter_id is not distinct from setting_uuid('legal_brain.matter'));
create policy draft_read on draft_runs for select to legal_brain_app using(user_id=actor()
 and (allowed(org_id,entity_id,matter_id,'draft.generate') or allowed(org_id,entity_id,matter_id,'revision.write'))
 and entity_id is not distinct from setting_uuid('legal_brain.entity') and matter_id is not distinct from setting_uuid('legal_brain.matter'));
create policy draft_record on draft_runs for insert to legal_brain_app with check(user_id=actor()
 and allowed(org_id,entity_id,matter_id,'draft.generate')
 and entity_id is not distinct from setting_uuid('legal_brain.entity') and matter_id is not distinct from setting_uuid('legal_brain.matter'));
create policy correction_read on corrections for select to legal_brain_app using(user_id=actor() and allowed(org_id,entity_id,matter_id,'revision.stats'));
create policy correction_write on corrections for insert to legal_brain_app with check(user_id=actor() and allowed(org_id,entity_id,matter_id,'revision.write')
 and exists(select 1 from legal_brain.draft_runs d where d.org_id=corrections.org_id and d.id=corrections.draft_id
 and d.entity_id is not distinct from corrections.entity_id and d.matter_id is not distinct from corrections.matter_id));
create policy approvals_read on approvals for select to legal_brain_app using(can_document(org_id,entity_id,document_id,'document.read'));
create policy approvals_write on approvals for insert to legal_brain_app with check(
 requester=actor() and reviewer is null and status='pending' and can_document(org_id,entity_id,document_id,'approval.request'));
create policy approvals_decide on approvals for update to legal_brain_app using(
 status='pending' and requester<>actor() and can_document(org_id,entity_id,document_id,'approval.decide'))
 with check(reviewer=actor() and requester<>actor() and status in ('approved','rejected','changes_requested')
 and can_document(org_id,entity_id,document_id,'approval.decide'));
create policy audit_read on audit_events for select to legal_brain_app using(allowed(org_id,entity_id,matter_id,'audit.read'));
create policy jobs_read on jobs for select to legal_brain_app using(
 user_id=actor() and can_document(org_id,entity_id,document_id,'job.run'));
create policy jobs_enqueue on jobs for insert to legal_brain_app with check(
 user_id=actor() and session_digest=current_setting('legal_brain.session',true) and
 state='queued' and can_document(org_id,entity_id,document_id,'job.run'));
create policy jobs_cancel on jobs for update to legal_brain_app using(user_id=actor() and state in ('queued','running')
 and can_document(org_id,entity_id,document_id,'job.run')) with check(user_id=actor() and state='cancelled');

create function read_content(o uuid,e uuid,doc uuid,version uuid)
returns table(filename text,mime_type text,content bytea,digest text)
language sql stable security definer set search_path=pg_catalog as $$
 select v.filename,v.mime_type,v.content,v.digest from legal_brain.document_versions v
 where (v.org_id,v.entity_id,v.document_id,v.id)=(o,e,doc,version)
 and legal_brain.can_document(o,e,doc,'document.read')
 and legal_brain.can_document(o,e,doc,'document.download')
$$;

-- Separate worker authority. Only the fixed integrity-check command is supported.
create function claim_job() returns table(job_id uuid, lease_id uuid) language plpgsql security definer set search_path=pg_catalog as $$
begin
 update legal_brain.jobs set state='failed',lease=null,leased_until=null
 where state='running' and leased_until<now() and attempts>=3;
 return query
 with next_job as (select j.id from legal_brain.jobs j where j.attempts<3 and j.available_at<=now()
 and (j.state='queued' or (j.state='running' and j.leased_until<now()))
 order by j.created_at for update skip locked limit 1)
 update legal_brain.jobs j set state='running', lease=gen_random_uuid(),leased_until=now()+interval '30 seconds',
 attempts=j.attempts+1 from next_job n where j.id=n.id returning j.id,j.lease;
end $$;
create function complete_job(job uuid, lease_id uuid) returns text language plpgsql security definer set search_path=pg_catalog as $$
declare j legal_brain.jobs%rowtype; outcome text;
begin
 select * into j from legal_brain.jobs where id=job and state='running' and lease=lease_id and leased_until>now() for update;
 if not found then return 'stale'; end if;
 perform set_config('legal_brain.session',j.session_digest,true),set_config('legal_brain.org',j.org_id::text,true),
 set_config('legal_brain.entity',j.entity_id::text,true),set_config('legal_brain.matter',coalesce(j.matter_id::text,''),true);
 if j.user_id is distinct from legal_brain.actor()
 or not legal_brain.can_document(j.org_id,j.entity_id,j.document_id,'job.run') then outcome='cancelled';
 elsif exists(select 1 from legal_brain.document_versions v where
 (v.org_id,v.entity_id,v.document_id,v.id)=(j.org_id,j.entity_id,j.document_id,j.version_id)
 and v.digest=encode(sha256(v.content),'hex')) then outcome='complete';
 else outcome='failed'; end if;
 update legal_brain.jobs set state=outcome,lease=null,leased_until=null where id=j.id;
 perform legal_brain.audit('job.integrity',case when outcome='complete' then 'completed' else outcome end,job,j.document_id);
 return outcome;
end $$;

revoke all on all tables in schema legal_brain from public, legal_brain_app, legal_brain_worker;
revoke execute on all functions in schema legal_brain from public;
grant execute on function setting_uuid(text), actor(), mint_session(text,text,text,timestamptz), revoke_session(),
 capability(uuid,text), has_scope(uuid,uuid,uuid,uuid), allowed(uuid,uuid,uuid,text), spaces(),
 can_document(uuid,uuid,uuid,text), audit(text,text,uuid,uuid), create_matter(uuid,uuid,text,uuid),
 create_document(uuid,uuid,uuid,text,text,boolean), change_membership(uuid,uuid,text,boolean), member_list(uuid), read_content(uuid,uuid,uuid,uuid)
 to legal_brain_app;
grant execute on function claim_job(), complete_job(uuid,uuid) to legal_brain_worker;
grant select(id,org_id,entity_id,document_id,sequence,filename,mime_type,digest,byte_size,created_by,created_at)
 on document_versions to legal_brain_app;
grant select on matters, documents, matter_documents, knowledge_chunks, conversations,
 draft_runs, corrections, approvals, audit_events to legal_brain_app;
grant select(id,org_id,entity_id,matter_id,document_id,version_id,user_id,idempotency_key,state,attempts,created_at)
 on jobs to legal_brain_app;
grant insert on document_versions, conversations, draft_runs, corrections, approvals, jobs to legal_brain_app;
grant update(history,revision,expires_at) on conversations to legal_brain_app;
grant delete on conversations to legal_brain_app;
grant update(status,reason_code,reviewer,decided_at) on approvals to legal_brain_app;
grant update(state) on jobs to legal_brain_app;
-- Legacy records remain intact. Do not grant raw legacy surfaces to the enterprise role.
do $$
declare object_name text; routine regprocedure; database_role text;
begin
 foreach object_name in array array['legal_documents','legal_drafts','legal_contracts','legal_notices','legal_poa','draft_revisions']
 loop
   if to_regclass('public.'||object_name) is not null then
     execute format('alter table public.%I enable row level security',object_name);
     execute format('revoke all on public.%I from public',object_name);
     foreach database_role in array array['anon','authenticated'] loop
       if exists(select 1 from pg_roles where rolname=database_role) then
         execute format('revoke all on public.%I from %I',object_name,database_role);
       end if;
     end loop;
   end if;
 end loop;
 for routine in select p.oid::regprocedure from pg_proc p join pg_namespace n on n.oid=p.pronamespace
 where n.nspname='public' and p.proname=any(array['match_legal_documents','match_legal_drafts','match_legal_contracts',
 'match_legal_notices','match_legal_poa','archive_overview','archive_documents','archive_chunks',
 'hybrid_semantic_v1','hybrid_lexical_v1','hybrid_metadata_audit_v1'])
 loop
   execute format('revoke execute on function %s from public',routine);
   foreach database_role in array array['anon','authenticated'] loop
     if exists(select 1 from pg_roles where rolname=database_role) then
       execute format('revoke execute on function %s from %I',routine,database_role);
     end if;
   end loop;
 end loop;
end $$;
commit;
