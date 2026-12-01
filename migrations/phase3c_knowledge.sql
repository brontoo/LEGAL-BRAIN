begin;
set local search_path = legal_brain, public, extensions, pg_catalog;
create role legal_brain_sync nologin noinherit nosuperuser nobypassrls;
grant usage on schema legal_brain to legal_brain_sync;

create table knowledge_connectors (
 id uuid primary key default gen_random_uuid(), org_id uuid not null, entity_id uuid not null,
 operator_id uuid not null, sync_login name not null, label text not null check(length(label) between 1 and 120),
 provider text not null check(provider in ('google_drive','fixture','local_upload','legacy_archive')),
 drive_id text, state text not null default 'disconnected' check(state in ('fixture','disconnected')),
 check(state<>'fixture' or provider='fixture'),
 cursor text, last_scan_at timestamptz, last_sync_at timestamptz,
 unique(id,org_id,entity_id), foreign key(org_id,entity_id) references entities,
 foreign key(org_id,operator_id) references memberships
);
create table knowledge_roots (
 connector_id uuid references knowledge_connectors, external_id text, category text not null,
 primary key(connector_id,external_id),
 check(category in ('legislation','judicial','regulatory','memorandum','opinion','contract','notice','corporate','template','commentary'))
);
create table knowledge_principals (
 connector_id uuid references knowledge_connectors, org_id uuid not null, entity_id uuid not null,
 external_principal text not null, user_id uuid not null,
 primary key(connector_id,external_principal),
 foreign key(connector_id,org_id,entity_id) references knowledge_connectors(id,org_id,entity_id),
 foreign key(org_id,user_id) references memberships
);
create table knowledge_sources (
 connector_id uuid not null, org_id uuid not null, entity_id uuid not null,
 external_id text not null, root_id text, document_id uuid, current_version_id uuid,
 source_path text[] not null default '{}', provider_modified text, provider_mime text, external_version text,
 state text not null check(state in ('pending','ready','deleted','out_of_scope','unreachable','quarantined')),
 reason text, permission_checked_at timestamptz, updated_at timestamptz not null default now(),
 primary key(connector_id,external_id), unique(document_id),
 foreign key(connector_id,org_id,entity_id) references knowledge_connectors(id,org_id,entity_id),
 foreign key(connector_id,root_id) references knowledge_roots(connector_id,external_id),
 foreign key(org_id,entity_id,document_id) references documents,
 foreign key(org_id,entity_id,document_id,current_version_id) references document_versions,
 check(state<>'ready' or (document_id is not null and current_version_id is not null and permission_checked_at is not null))
);
create table knowledge_source_acl (
 connector_id uuid not null, external_id text not null, external_principal text not null,expires_at timestamptz,
 primary key(connector_id,external_id,external_principal),
 foreign key(connector_id,external_id) references knowledge_sources,
 foreign key(connector_id,external_principal) references knowledge_principals
);
create table knowledge_versions (
 connector_id uuid not null, external_id text not null, provider_version text not null,
 org_id uuid not null, entity_id uuid not null, document_id uuid not null, version_id uuid not null,
 captured_at timestamptz not null default now(),
 primary key(connector_id,external_id,provider_version),
 foreign key(connector_id,external_id) references knowledge_sources,
 foreign key(connector_id,org_id,entity_id) references knowledge_connectors(id,org_id,entity_id),
 foreign key(org_id,entity_id,document_id,version_id) references document_versions
);
create table knowledge_work (
 connector_id uuid references knowledge_connectors, external_id text not null,
 generation uuid not null default gen_random_uuid(), removed boolean not null,
 attempts integer not null default 0 check(attempts between 0 and 3), last_error text,
 primary key(connector_id,external_id)
);
create table knowledge_pages (
 org_id uuid not null, entity_id uuid not null, document_id uuid not null, version_id uuid not null,
 page integer not null check(page > 0), original_text text not null check(length(original_text)<=250000),
 method text not null, parser_version text not null, processed_at timestamptz not null default now(),
 primary key(org_id,entity_id,document_id,version_id,page),
 foreign key(org_id,entity_id,document_id,version_id) references document_versions
);
create table knowledge_metadata_reviews (
 org_id uuid not null, entity_id uuid not null, document_id uuid not null, version_id uuid not null,
 revision integer not null check(revision>0), metadata jsonb not null,
 reviewer uuid not null, reviewed_at timestamptz not null default now(),
 primary key(org_id,entity_id,document_id,version_id,revision),
 foreign key(org_id,entity_id,document_id,version_id) references document_versions,
 foreign key(org_id,reviewer) references memberships
);
create table knowledge_relationships (
 org_id uuid not null, entity_id uuid not null, document_id uuid not null, version_id uuid not null,
 target_document_id uuid not null, target_version_id uuid not null,
 kind text not null check(kind in ('amends','repeals','replaces','implements','interprets','cites','applies','distinguishes','relates_to')),
 primary key(org_id,entity_id,document_id,version_id,target_document_id,target_version_id,kind),
 foreign key(org_id,entity_id,document_id,version_id) references document_versions,
 foreign key(org_id,entity_id,target_document_id,target_version_id) references document_versions
);
-- Extend the immutable Phase 3B store. Its ordinary HTTP upload retains the old limit.
alter table document_versions drop constraint document_versions_content_check;
alter table document_versions add check(octet_length(content) between 1 and 16777216);
alter table knowledge_chunks add column embedding_profile text not null default 'e5-large-v1';
alter table knowledge_chunks add column search_text text;
create index knowledge_search_text on knowledge_chunks using gin (to_tsvector('simple',coalesce(search_text,chunk_content)));
create index knowledge_source_document on knowledge_sources(org_id,entity_id,document_id);
insert into permissions values ('knowledge.review'),('knowledge.admin');
insert into role_permissions values ('advisor','knowledge.review'),('administrator','knowledge.admin');

create function sync_connector(c uuid) returns boolean language sql stable security definer set search_path=pg_catalog as $$
 select exists(select 1 from legal_brain.knowledge_connectors where id=c and sync_login=session_user)
$$;
create function sync_entity(o uuid,e uuid) returns boolean language sql stable security definer set search_path=pg_catalog as $$
 select exists(select 1 from legal_brain.knowledge_connectors where org_id=o and entity_id=e and sync_login=session_user and state='fixture')
$$;
create function sync_document(o uuid,e uuid,doc uuid) returns boolean language sql stable security definer set search_path=pg_catalog as $$
 select exists(select 1 from legal_brain.knowledge_sources s join legal_brain.knowledge_connectors c on c.id=s.connector_id
 where (s.org_id,s.entity_id,s.document_id)=(o,e,doc) and c.sync_login=session_user and c.state='fixture')
$$;
create function source_actor(o uuid,e uuid,doc uuid) returns boolean language sql stable security definer set search_path=pg_catalog as $$
 select exists(select 1 from legal_brain.knowledge_sources s
 join legal_brain.knowledge_connectors c on c.id=s.connector_id
 join legal_brain.knowledge_source_acl acl using(connector_id,external_id)
 join legal_brain.knowledge_principals p using(connector_id,external_principal)
 where (s.org_id,s.entity_id,s.document_id)=(o,e,doc) and s.state='ready'
 and c.state='fixture' and s.permission_checked_at>statement_timestamp()-interval '15 minutes'
 and (acl.expires_at is null or acl.expires_at>statement_timestamp())
 and p.user_id=legal_brain.actor())
$$;
create or replace function can_document(o uuid,e uuid,doc uuid,code text) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select exists(select 1 from legal_brain.documents a where (a.org_id,a.entity_id,a.id)=(o,e,doc)
 and a.archived_at is null and legal_brain.allowed(o,e,a.matter_id,code)
 and case when exists(select 1 from legal_brain.knowledge_sources s where
     (s.org_id,s.entity_id,s.document_id)=(o,e,doc))
 then code<>'document.write' and legal_brain.source_actor(o,e,doc)
 else not a.confidential or exists(select 1 from legal_brain.document_grants g
   where (g.org_id,g.entity_id,g.document_id,g.user_id)=(o,e,doc,legal_brain.actor())) end)
$$;
create function current_knowledge_version(o uuid,e uuid,doc uuid,v uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select not exists(select 1 from legal_brain.knowledge_sources s where (s.org_id,s.entity_id,s.document_id)=(o,e,doc)
                   and s.current_version_id is distinct from v)
$$;
-- Version details are distinct from an authorized source's minimal history.
alter policy version_read on document_versions using(
 can_document(org_id,entity_id,document_id,'document.read')
 and current_knowledge_version(org_id,entity_id,document_id,id));
create function source_history(o uuid,e uuid,doc uuid)
returns table(id uuid,sequence integer,created_at timestamptz)
language sql stable security definer set search_path=pg_catalog as $$
 select v.id,v.sequence,v.created_at from legal_brain.document_versions v
 where (v.org_id,v.entity_id,v.document_id)=(o,e,doc)
 and legal_brain.can_document(o,e,doc,'document.read')
 order by sequence desc limit 150
$$;
revoke execute on function source_history(uuid,uuid,uuid) from public;
grant execute on function source_history(uuid,uuid,uuid) to legal_brain_app;
-- A superseded passage is invisible even via direct RLS queries and cached Source IDs.
alter policy chunks_read on knowledge_chunks using(
 can_document(org_id,entity_id,document_id,'document.read') and can_document(org_id,entity_id,document_id,'archive.search')
 and current_knowledge_version(org_id,entity_id,document_id,version_id));

alter table knowledge_connectors enable row level security;
create policy sync_connectors on knowledge_connectors for all to legal_brain_sync using(sync_login=session_user)
 with check(sync_login=session_user and state in ('fixture','disconnected'));
create policy app_connectors on knowledge_connectors for select to legal_brain_app using(allowed(org_id,null,null,'knowledge.admin'));

do $$
declare relation text;
begin
 foreach relation in array array['knowledge_roots','knowledge_principals','knowledge_sources','knowledge_source_acl','knowledge_versions','knowledge_work']
 loop
  execute format('alter table legal_brain.%I enable row level security',relation);
  execute format('create policy sync_bound on legal_brain.%I for all to legal_brain_sync using(legal_brain.sync_connector(connector_id)) with check(legal_brain.sync_connector(connector_id))',relation);
 end loop;
end $$;
create policy app_sources on knowledge_sources for select to legal_brain_app using(
 can_document(org_id,entity_id,document_id,'document.read'));
create policy app_versions on knowledge_versions for select to legal_brain_app using(
 can_document(org_id,entity_id,document_id,'document.read'));
create policy app_roots on knowledge_roots for select to legal_brain_app using(
 exists(select 1 from legal_brain.knowledge_connectors c where c.id=connector_id));
alter table knowledge_pages enable row level security;
create policy page_read on knowledge_pages for select to legal_brain_app using(
 can_document(org_id,entity_id,document_id,'document.read') and current_knowledge_version(org_id,entity_id,document_id,version_id));
create policy sync_pages on knowledge_pages for all to legal_brain_sync
 using(sync_document(org_id,entity_id,document_id)) with check(sync_document(org_id,entity_id,document_id));

alter table knowledge_metadata_reviews enable row level security;
create policy review_read on knowledge_metadata_reviews for select to legal_brain_app using(
 can_document(org_id,entity_id,document_id,'document.read') and current_knowledge_version(org_id,entity_id,document_id,version_id));
create policy review_insert on knowledge_metadata_reviews for insert to legal_brain_app with check(
 reviewer=actor() and can_document(org_id,entity_id,document_id,'knowledge.review')
 and can_document(org_id,entity_id,document_id,'document.read')
 and current_knowledge_version(org_id,entity_id,document_id,version_id));
alter table knowledge_relationships enable row level security;
create policy relation_read on knowledge_relationships for select to legal_brain_app using(
 can_document(org_id,entity_id,document_id,'document.read') and can_document(org_id,entity_id,target_document_id,'document.read')
 and current_knowledge_version(org_id,entity_id,document_id,version_id)
 and current_knowledge_version(org_id,entity_id,target_document_id,target_version_id));

create policy sync_documents_read on documents for select to legal_brain_sync using(sync_document(org_id,entity_id,id));
create policy sync_documents_insert on documents for insert to legal_brain_sync with check(
 kind='knowledge' and confidential and matter_id is null and sync_entity(org_id,entity_id));
create policy sync_documents_title on documents for update to legal_brain_sync using(sync_document(org_id,entity_id,id))
 with check(kind='knowledge' and confidential and sync_document(org_id,entity_id,id));
create policy sync_versions_read on document_versions for select to legal_brain_sync using(sync_document(org_id,entity_id,document_id));
create policy sync_versions_insert on document_versions for insert to legal_brain_sync with check(sync_document(org_id,entity_id,document_id));
create policy sync_chunks on knowledge_chunks for all to legal_brain_sync
 using(sync_document(org_id,entity_id,document_id)) with check(sync_document(org_id,entity_id,document_id));

-- The old Phase 3B download stays guarded and serves only the current managed version.
create or replace function read_content(o uuid,e uuid,doc uuid,version uuid)
returns table(filename text,mime_type text,content bytea,digest text)
language sql stable security definer set search_path=pg_catalog as $$
 select v.filename,v.mime_type,v.content,v.digest from legal_brain.document_versions v
 where (v.org_id,v.entity_id,v.document_id,v.id)=(o,e,doc,version)
 and legal_brain.can_document(o,e,doc,'document.read')
 and legal_brain.can_document(o,e,doc,'document.download')
 and legal_brain.current_knowledge_version(o,e,doc,version)
$$;
create function sync_summary(o uuid) returns table(connector uuid,label text,state text,last_sync timestamptz,
 pending bigint,ready bigint,quarantined bigint)
language sql stable security definer set search_path=pg_catalog as $$
 select c.id,c.label,c.state,c.last_sync_at,
 (select count(*) from legal_brain.knowledge_work w where w.connector_id=c.id and w.attempts<3),
 (select count(*) from legal_brain.knowledge_sources s where s.connector_id=c.id and s.state='ready'
  and s.permission_checked_at>statement_timestamp()-interval '15 minutes' and c.state='fixture'),
 (select count(*) from legal_brain.knowledge_sources s where s.connector_id=c.id and s.state<>'ready')
 from legal_brain.knowledge_connectors c where c.org_id=o and legal_brain.allowed(o,null,null,'knowledge.admin')
$$;
revoke execute on function sync_connector(uuid),sync_entity(uuid,uuid),sync_document(uuid,uuid,uuid),
 source_actor(uuid,uuid,uuid),current_knowledge_version(uuid,uuid,uuid,uuid),sync_summary(uuid) from public;
grant execute on function sync_connector(uuid),sync_entity(uuid,uuid),sync_document(uuid,uuid,uuid) to legal_brain_sync;
grant execute on function current_knowledge_version(uuid,uuid,uuid,uuid),sync_summary(uuid) to legal_brain_app;
grant select(id,org_id,entity_id,label,provider,state,last_scan_at,last_sync_at) on knowledge_connectors to legal_brain_app;
grant select on knowledge_roots,knowledge_sources,knowledge_versions,knowledge_pages,knowledge_metadata_reviews,knowledge_relationships to legal_brain_app;
grant insert on knowledge_metadata_reviews to legal_brain_app;
grant select on knowledge_connectors,knowledge_roots,knowledge_principals to legal_brain_sync;
grant update(cursor,last_scan_at,last_sync_at,state) on knowledge_connectors to legal_brain_sync;
grant select,insert,update on knowledge_sources,knowledge_versions,knowledge_pages,knowledge_work,knowledge_source_acl to legal_brain_sync;
grant delete on knowledge_work,knowledge_source_acl to legal_brain_sync;
grant select,insert on documents,document_versions,knowledge_chunks to legal_brain_sync;
grant update(title) on documents to legal_brain_sync;
commit;
