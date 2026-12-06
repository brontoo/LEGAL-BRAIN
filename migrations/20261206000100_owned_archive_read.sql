begin;
set local lock_timeout='3s';

-- A reviewed, revocable grant covers a family in a named archive. This is
-- human browsing only and grants no publication or model-context capability.
-- Each original family has one explicitly enrolled archive owner.
create table legal_brain.owned_archive_ownership (
  family text primary key check (family in ('legal_documents','legal_drafts','legal_contracts','legal_notices','legal_poa')),
  connector uuid not null references legal_brain.knowledge_connectors(id),
  ownership_ref text not null check (length(trim(ownership_ref)) between 1 and 300),
  unique (connector, family)
);
alter table legal_brain.owned_archive_ownership enable row level security;
revoke all on legal_brain.owned_archive_ownership from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker,legal_brain_sync;

create table legal_brain.owned_archive_grants (
  connector uuid not null references legal_brain.knowledge_connectors(id),
  reader uuid not null references legal_brain.profiles(id),
  family text not null,
  authorization_ref text not null check (length(trim(authorization_ref)) between 1 and 300),
  granted_at timestamptz not null default statement_timestamp(),
  revoked_at timestamptz,
  primary key (connector, reader, family),
  foreign key (connector, family) references legal_brain.owned_archive_ownership(connector, family)
);
alter table legal_brain.owned_archive_grants enable row level security;
revoke all on legal_brain.owned_archive_grants from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker,legal_brain_sync;

create function legal_brain.owned_archive_allowed(cid uuid, family_name text)
returns boolean language sql stable security definer set search_path=pg_catalog as $$
  select legal_brain.setting_uuid('legal_brain.entity') is not null
    and legal_brain.setting_uuid('legal_brain.matter') is null
    and exists (
      select from legal_brain.owned_archive_grants g
      join legal_brain.knowledge_connectors c on c.id=g.connector
      where (g.connector,g.family,g.reader)=(cid,family_name,legal_brain.actor())
        and g.revoked_at is null and c.provider='legacy_archive' and c.state='disconnected'
        and c.org_id=legal_brain.setting_uuid('legal_brain.org')
        and c.entity_id=legal_brain.setting_uuid('legal_brain.entity')
        and legal_brain.allowed(c.org_id,c.entity_id,null,'archive.search')
    )
$$;

create function legal_brain.owned_archive_families()
returns table(connector uuid,label text,family text)
language sql stable security definer set search_path=pg_catalog as $$
  select c.id,c.label,g.family from legal_brain.owned_archive_grants g
  join legal_brain.knowledge_connectors c on c.id=g.connector
  where g.reader=legal_brain.actor() and legal_brain.owned_archive_allowed(g.connector,g.family)
  order by c.label,c.id,g.family
$$;

create function legal_brain.owned_archive_search(cid uuid,family_name text,needle text,after_id bigint,row_limit int)
returns table(source_id text,title text,document_type text,article text,case_number text)
language plpgsql stable security definer set search_path=pg_catalog as $$
begin
  if family_name is null or family_name not in ('legal_documents','legal_drafts','legal_contracts','legal_notices','legal_poa')
     or not legal_brain.owned_archive_allowed(cid,family_name) then raise insufficient_privilege; end if;
  if needle is null or length(needle)>400 or after_id is null or after_id<0 or row_limit is null then
    raise invalid_parameter_value;
  end if;
  return query execute format(
    'select id::text, document_name, document_type, left(metadata->>''article'',80),
     left(coalesce(metadata->>''case_number'',metadata->>''case_no''),100)
     from public.%I where id>$1 and ($2='''' or strpos(
       legal_brain.normalize_legacy_search(coalesce(document_name,'''')||'' ''||coalesce(chunk_content,'''')||
         '' ''||coalesce(metadata->>''article'','''')||'' ''||coalesce(metadata->>''case_number'',metadata->>''case_no'','''')), $2)>0)
     order by id limit $3',family_name)
  using after_id,legal_brain.normalize_legacy_search(needle),least(greatest(row_limit,1),61);
end $$;

create function legal_brain.owned_archive_record(cid uuid,family_name text,record_id bigint)
returns jsonb language plpgsql stable security definer set search_path=pg_catalog as $$
declare result jsonb;
begin
  if not legal_brain.owned_archive_allowed(cid,family_name) then raise insufficient_privilege; end if;
  select jsonb_build_object('source_table','public.'||family_name,'source_id',record_id::text,
    'title',r.title,'document_type',r.source_type,'text',left(r.body,24000),'truncated',length(r.body)>24000,
    'source_digest',r.source_digest,'article',left(r.source_metadata->>'article',80),
    'case_number',left(coalesce(r.source_metadata->>'case_number',r.source_metadata->>'case_no'),100))
    into result from legal_brain.legacy_corpus_record(family_name,record_id) r;
  return result;
end $$;

revoke execute on function legal_brain.owned_archive_allowed(uuid,text),legal_brain.owned_archive_families(),
  legal_brain.owned_archive_search(uuid,text,text,bigint,int),legal_brain.owned_archive_record(uuid,text,bigint)
  from public,anon,authenticated,service_role,legal_brain_worker,legal_brain_sync;
grant execute on function legal_brain.owned_archive_allowed(uuid,text),legal_brain.owned_archive_families(),
  legal_brain.owned_archive_search(uuid,text,text,bigint,int),legal_brain.owned_archive_record(uuid,text,bigint) to legal_brain_app;
commit;
