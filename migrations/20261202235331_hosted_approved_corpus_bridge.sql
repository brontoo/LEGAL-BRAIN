begin;
set local lock_timeout='3s';

create table legal_brain.legacy_corpus_bindings (
  connector_id uuid not null,
  external_id text not null,
  source_table text not null check(source_table='legal_documents'),
  source_id bigint not null,
  source_digest text not null check(source_digest ~ '^[0-9a-f]{64}$'),
  public_reference text not null check(length(public_reference) between 9 and 500),
  reviewer uuid not null references legal_brain.profiles,
  approved_at timestamptz not null default statement_timestamp(),
  revoked_at timestamptz,
  primary key(connector_id,external_id),
  foreign key(connector_id,external_id) references legal_brain.knowledge_sources
);
alter table legal_brain.legacy_corpus_bindings enable row level security;
revoke all on legal_brain.legacy_corpus_bindings from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker,legal_brain_sync;

create function legal_brain.legacy_corpus_record(table_name text, record_id bigint)
returns table(title text, body text, source_type text, source_metadata jsonb,
              file_name text, source_digest text, embedding public.vector)
language plpgsql stable set search_path=pg_catalog as $$
begin
  if table_name is null or table_name not in (
    'legal_documents','legal_drafts','legal_contracts','legal_notices','legal_poa'
  ) then
    raise exception 'Unknown corpus family';
  end if;
  return query execute format(
    'select document_name,chunk_content,document_type,metadata,source_file,
     encode(sha256(convert_to(jsonb_build_array(id,document_name,chunk_content,
       document_type,metadata,source_file)::text,''UTF8'')
       || coalesce(sha256(public.vector_send(embedding)),''''::bytea)),''hex''),embedding
     from public.%I where id=$1',table_name) using record_id;
end
$$;
revoke all on function legal_brain.legacy_corpus_record(text,bigint)
from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker,legal_brain_sync;

-- Keep the existing ACL and freshness semantics for the local fixture path.
create or replace function legal_brain.source_actor(o uuid,e uuid,doc uuid)
returns boolean language sql stable security definer set search_path=pg_catalog as $$
 select exists(select 1 from legal_brain.knowledge_sources s
 join legal_brain.knowledge_connectors c on c.id=s.connector_id
 join legal_brain.knowledge_source_acl acl using(connector_id,external_id)
 join legal_brain.knowledge_principals p using(connector_id,external_principal)
 where (s.org_id,s.entity_id,s.document_id)=(o,e,doc) and s.state='ready'
 and (acl.expires_at is null or acl.expires_at>statement_timestamp())
 and p.user_id=legal_brain.actor()
 and case
   when c.state='fixture' then s.permission_checked_at>statement_timestamp()-interval '15 minutes'
   when c.provider='legacy_archive' and c.state='disconnected' then exists (
     select 1 from legal_brain.legacy_corpus_bindings b
     cross join lateral legal_brain.legacy_corpus_record(b.source_table,b.source_id) r
     where (b.connector_id,b.external_id)=(s.connector_id,s.external_id)
       and b.revoked_at is null and b.source_digest=r.source_digest
   )
   else false
 end)
$$;

-- Operator-only publication. The reviewed digest binds approval to the exact
-- record. The reference is the public authority the reviewer checked.
create function legal_brain.publish_reviewed_legacy_chunk(
  connector uuid, reviewer_id uuid, reader_id uuid, record_id bigint,
  expected_digest text, public_reference text, category text
) returns uuid language plpgsql set search_path=pg_catalog as $$
declare
  c legal_brain.knowledge_connectors%rowtype;
  r record;
  doc uuid := gen_random_uuid();
  ver uuid := gen_random_uuid();
  source_key text := 'public.legal_documents:'||record_id::text;
  content_bytes bytea;
  locator jsonb;
begin
  if category is null or category not in ('legislation','judicial','regulatory')
    or public_reference is null
    or public_reference !~ '^https://[^/?#@[:space:]]+(?:/[^[:space:]]*)?$' then
    raise exception 'Review must attest a published authority with an HTTPS reference';
  end if;
  select * into strict c from legal_brain.knowledge_connectors
   where id=connector and provider='legacy_archive' and state='disconnected' for update;
  if not exists (
    select 1 from legal_brain.entity_grants g join legal_brain.memberships m using(org_id,user_id)
    join legal_brain.profiles p on p.id=g.user_id
    join legal_brain.role_permissions rp on rp.role_id=m.role_id
    where (g.org_id,g.entity_id,g.user_id)=(c.org_id,c.entity_id,reviewer_id)
      and m.active and p.enabled and rp.permission_id='knowledge.review'
  ) or not exists (
    select 1 from legal_brain.entity_grants g join legal_brain.memberships m using(org_id,user_id)
    join legal_brain.profiles p on p.id=g.user_id
    where (g.org_id,g.entity_id,g.user_id)=(c.org_id,c.entity_id,reader_id) and m.active and p.enabled
  ) then
    raise insufficient_privilege;
  end if;
  select * into strict r from legal_brain.legacy_corpus_record('legal_documents',record_id);
  if r.source_digest is distinct from expected_digest or length(r.body) not between 1 and 24000
     or nullif(btrim(r.title),'') is null then
    raise exception 'Reviewed source changed or cannot be represented safely';
  end if;
  content_bytes := convert_to(r.body,'UTF8');
  locator := jsonb_build_object('table','public.legal_documents','id',record_id::text,'reference',public_reference);

  insert into legal_brain.knowledge_roots(connector_id,external_id,category)
    values(connector,category,category) on conflict do nothing;
  insert into legal_brain.knowledge_principals(connector_id,org_id,entity_id,external_principal,user_id)
    values(connector,c.org_id,c.entity_id,reader_id::text,reader_id) on conflict do nothing;
  if not exists(select 1 from legal_brain.knowledge_principals
    where (connector_id,external_principal,user_id)=(connector,reader_id::text,reader_id)) then
    raise exception 'Source principal is already mapped to a different user';
  end if;
  insert into legal_brain.documents(org_id,entity_id,id,title,kind,confidential,created_by)
    values(c.org_id,c.entity_id,doc,left(r.title,160),'knowledge',true,reviewer_id);
  insert into legal_brain.document_versions(org_id,entity_id,document_id,id,sequence,filename,mime_type,content,digest,created_by)
    values(c.org_id,c.entity_id,doc,ver,1,'corpus-'||record_id||'.txt','text/plain',content_bytes,
      encode(sha256(content_bytes),'hex'),reviewer_id);
  insert into legal_brain.knowledge_sources(connector_id,org_id,entity_id,external_id,root_id,document_id,
      current_version_id,source_path,external_version,state,permission_checked_at)
    values(connector,c.org_id,c.entity_id,source_key,category,doc,ver,
      array[source_key,public_reference],r.source_digest,'ready',statement_timestamp());
  insert into legal_brain.knowledge_versions(connector_id,external_id,provider_version,org_id,entity_id,document_id,version_id)
    values(connector,source_key,r.source_digest,c.org_id,c.entity_id,doc,ver);
  insert into legal_brain.knowledge_source_acl(connector_id,external_id,external_principal)
    values(connector,source_key,reader_id::text);
  insert into legal_brain.legacy_corpus_bindings(connector_id,external_id,source_table,source_id,source_digest,public_reference,reviewer)
    values(connector,source_key,'legal_documents',record_id,r.source_digest,public_reference,reviewer_id);
  -- The section index is internal. It does not assert an original page number.
  insert into legal_brain.knowledge_pages(org_id,entity_id,document_id,version_id,page,original_text,method,parser_version)
    values(c.org_id,c.entity_id,doc,ver,1,r.body,'legacy_chunk','1');
  insert into legal_brain.knowledge_chunks(org_id,entity_id,document_id,version_id,family,chunk_index,
      chunk_content,metadata,embedding,embedding_profile)
    values(c.org_id,c.entity_id,doc,ver,'legislation',0,r.body,
      jsonb_build_object('document_type',r.source_type,'phase3c',
        jsonb_build_object('kind',category,'title_normalized',lower(r.title),'page',1,'start',0,'end',length(r.body),
          'article',r.source_metadata->>'article','clause',null,'case_number',null,
          'legacy_locator',locator)),r.embedding,'legacy-model-unverified');
  return doc;
end
$$;
revoke all on function legal_brain.publish_reviewed_legacy_chunk(uuid,uuid,uuid,bigint,text,text,text)
from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker,legal_brain_sync;
commit;
