begin read write;
set local lock_timeout='3s';

create table legal_brain.legacy_corpus_group_members (
  connector_id uuid not null,
  external_id text not null,
  source_table text not null check(source_table in
    ('legal_documents','legal_drafts','legal_contracts','legal_notices','legal_poa')),
  source_id bigint not null,
  source_digest text not null check(source_digest ~ '^[0-9a-f]{64}$'),
  reviewer uuid not null references legal_brain.profiles,
  classification text not null check(classification in (
    'public_authority','verified_judicial','internal_reference','confidential_case'
  )),
  approved_at timestamptz not null default statement_timestamp(),
  revoked_at timestamptz,
  primary key(connector_id,external_id,source_table,source_id),
  foreign key(connector_id,external_id) references legal_brain.knowledge_sources
);
alter table legal_brain.legacy_corpus_group_members enable row level security;
revoke all on legal_brain.legacy_corpus_group_members
  from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker,legal_brain_sync;

-- A private review queue derived from raw metadata. No proposed classification
-- or grouping creates access.
create view legal_brain.legacy_corpus_review_candidates with (security_invoker=true) as
with originals as (
  select 'legal_documents' as family,id,document_name,document_type,metadata,source_file from public.legal_documents
  union all select 'legal_drafts',id,document_name,document_type,metadata,source_file from public.legal_drafts
  union all select 'legal_contracts',id,document_name,document_type,metadata,source_file from public.legal_contracts
  union all select 'legal_notices',id,document_name,document_type,metadata,source_file from public.legal_notices
  union all select 'legal_poa',id,document_name,document_type,metadata,source_file from public.legal_poa
), classified as (
  select family,id,document_name,title_kind,
    coalesce(nullif(btrim(source_file),''),nullif(btrim(metadata->>'source_file'),'')) as locator
  from originals cross join lateral (values(case
    when family='legal_documents' and metadata ? 'article' then 'public_authority_candidate'
    when family='legal_documents' and document_type ~* '(judg|court|حكم|أحكام|قضائي|تمييز|نقض)' then 'judicial_candidate'
    when family='legal_drafts' then 'internal_memorandum_candidate'
    when family='legal_contracts' then 'contract_candidate'
    when family='legal_notices' then 'notice_candidate'
    when family='legal_poa' then 'power_of_attorney_candidate'
    else 'unverified'
  end)) kind(title_kind)
)
select family as source_table,document_name as title,title_kind as proposed_classification,locator,
       array_agg(id order by id) as source_ids
from classified
group by family,document_name,title_kind,locator,
  case when locator is null or nullif(btrim(document_name),'') is null then id end;
revoke all on legal_brain.legacy_corpus_review_candidates
  from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker,legal_brain_sync;

create function legal_brain.reviewed_legacy_group_current(c uuid, source_key text)
returns boolean language sql stable set search_path=pg_catalog as $$
  select exists(select 1 from legal_brain.legacy_corpus_group_members g
                where (g.connector_id,g.external_id)=(c,source_key))
  and not exists (
    select 1 from legal_brain.legacy_corpus_group_members g
    left join lateral legal_brain.legacy_corpus_record(g.source_table,g.source_id) r on true
    where (g.connector_id,g.external_id)=(c,source_key)
      and (g.revoked_at is not null or r.source_digest is distinct from g.source_digest)
  )
$$;
revoke all on function legal_brain.reviewed_legacy_group_current(uuid,text)
  from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker,legal_brain_sync;

create or replace function legal_brain.source_actor(o uuid,e uuid,doc uuid)
returns boolean language sql stable security definer set search_path=pg_catalog as $$
  select exists(select 1 from legal_brain.knowledge_sources s
    join legal_brain.knowledge_connectors c on c.id=s.connector_id
    join legal_brain.knowledge_source_acl acl using(connector_id,external_id)
    join legal_brain.knowledge_principals p using(connector_id,external_principal)
    where (s.org_id,s.entity_id,s.document_id)=(o,e,doc) and s.state='ready'
      and (acl.expires_at is null or acl.expires_at>statement_timestamp()) and p.user_id=legal_brain.actor()
      and case
        when c.state='fixture' then s.permission_checked_at>statement_timestamp()-interval '15 minutes'
        when c.provider='legacy_archive' and c.state='disconnected' then
          legal_brain.reviewed_legacy_group_current(s.connector_id,s.external_id)
          or exists (
            select 1 from legal_brain.legacy_corpus_bindings b
            cross join lateral legal_brain.legacy_corpus_record(b.source_table,b.source_id) r
            where (b.connector_id,b.external_id)=(s.connector_id,s.external_id)
              and b.revoked_at is null and b.source_digest=r.source_digest
          )
        else false
      end
  )
$$;

-- The review manifest pins each selected source row. Public sources require an
-- authority reference. Internal sources use the recorded internal locator.
create function legal_brain.publish_reviewed_legacy_group(
  connector uuid, reviewer_id uuid, reader_id uuid, table_name text, record_ids bigint[],
  expected_digests text[], category text, classification text, evidence_reference text
) returns uuid language plpgsql set search_path=pg_catalog as $$
declare
  c legal_brain.knowledge_connectors%rowtype;
  r record;
  doc uuid := gen_random_uuid();
  ver uuid := gen_random_uuid();
  source_key text;
  source_title text;
  source_locator text;
  locator text;
  body text;
  exact_bytes bytea;
  group_digest text;
  family text;
  entry_count integer := cardinality(record_ids);
begin
  if entry_count is null or entry_count not between 1 and 1000
     or cardinality(expected_digests) is distinct from entry_count
     or entry_count<>(select count(distinct id) from unnest(record_ids) a(id)) then
    raise exception 'Review requires a unique and complete list of source IDs and digests';
  end if;
  family := case table_name when 'legal_documents' then 'legislation'
    when 'legal_drafts' then 'drafts' when 'legal_contracts' then 'contracts'
    when 'legal_notices' then 'notices' when 'legal_poa' then 'poa' end;
  if family is null or category is null or classification is null
     or category not in ('legislation','judicial','regulatory','memorandum','opinion',
        'contract','notice','corporate','template','commentary')
     or classification not in ('public_authority','verified_judicial','internal_reference','confidential_case')
     or (classification in ('public_authority','verified_judicial') and (
       table_name<>'legal_documents' or evidence_reference is null or length(evidence_reference)>500
       or evidence_reference !~ '^https://[^/?#@[:space:]]+(?:/[^[:space:]]*)?$'
       or (classification='verified_judicial' and category<>'judicial')
       or (classification='public_authority' and category not in ('legislation','regulatory')))) then
    raise exception 'Source classification and provenance must be approved';
  end if;
  select * into strict c from legal_brain.knowledge_connectors
    where id=connector and provider='legacy_archive' and state='disconnected' for update;
  if not exists (
    select 1 from legal_brain.entity_grants g join legal_brain.memberships m using(org_id,user_id)
    join legal_brain.profiles p on p.id=g.user_id join legal_brain.role_permissions rp on rp.role_id=m.role_id
    where (g.org_id,g.entity_id,g.user_id)=(c.org_id,c.entity_id,reviewer_id)
      and m.active and p.enabled and rp.permission_id='knowledge.review'
  ) or not exists (
    select 1 from legal_brain.entity_grants g join legal_brain.memberships m using(org_id,user_id)
    join legal_brain.profiles p on p.id=g.user_id
    where (g.org_id,g.entity_id,g.user_id)=(c.org_id,c.entity_id,reader_id) and m.active and p.enabled
  ) then
    raise insufficient_privilege;
  end if;

  body := '';
  for r in
    select ids.id,ids.ordinality as position,raw.*
    from unnest(record_ids) with ordinality ids(id,ordinality)
    left join lateral legal_brain.legacy_corpus_record(table_name,ids.id) raw on true
    order by ids.ordinality
  loop
    locator := coalesce(nullif(btrim(r.file_name),''),nullif(btrim(r.source_metadata->>'source_file'),''));
    if r.source_digest is null or r.source_digest is distinct from expected_digests[r.position]
       or nullif(btrim(r.title),'') is null or r.body is null or length(r.body) not between 1 and 24000
       or (entry_count>1 and locator is null) then
      raise exception 'A reviewed row is missing, changed, oversized, or lacks a grouping locator';
    end if;
    if r.position=1 then source_title:=r.title; source_locator:=locator;
    elsif r.title is distinct from source_title or locator is distinct from source_locator then
      raise exception 'A group must have one original title and source locator';
    end if;
    body := body || case when r.position=1 then '' else E'\n\n' end || r.body;
  end loop;
  if classification in ('internal_reference','confidential_case')
     and (source_locator is null or evidence_reference is distinct from source_locator) then
    raise exception 'Internal publication must use its genuine recorded locator';
  end if;
  exact_bytes := convert_to(body,'UTF8');
  if octet_length(exact_bytes)>16777216 then raise exception 'Reviewed group exceeds the scoped archive limit'; end if;
  group_digest := encode(sha256(convert_to(array_to_string(expected_digests,','),'UTF8')),'hex');
  source_key := 'public.'||table_name||':group:'||group_digest;

  insert into legal_brain.knowledge_roots values(connector,category,category) on conflict do nothing;
  insert into legal_brain.knowledge_principals(connector_id,org_id,entity_id,external_principal,user_id)
    values(connector,c.org_id,c.entity_id,reader_id::text,reader_id) on conflict do nothing;
  if not exists(select 1 from legal_brain.knowledge_principals
    where (connector_id,external_principal,user_id)=(connector,reader_id::text,reader_id)) then
    raise exception 'Source principal is already mapped to a different user';
  end if;
  insert into legal_brain.documents(org_id,entity_id,id,title,kind,confidential,created_by)
    values(c.org_id,c.entity_id,doc,left(source_title,160),'knowledge',true,reviewer_id);
  insert into legal_brain.document_versions(org_id,entity_id,document_id,id,sequence,filename,mime_type,content,digest,created_by)
    values(c.org_id,c.entity_id,doc,ver,1,'reviewed-corpus-extract.txt','text/plain',exact_bytes,
      encode(sha256(exact_bytes),'hex'),reviewer_id);
  insert into legal_brain.knowledge_sources(connector_id,org_id,entity_id,external_id,root_id,document_id,
    current_version_id,source_path,external_version,state,permission_checked_at)
    values(connector,c.org_id,c.entity_id,source_key,category,doc,ver,
      array_remove(array[source_locator,evidence_reference],null),group_digest,'ready',statement_timestamp());
  insert into legal_brain.knowledge_versions(connector_id,external_id,provider_version,org_id,entity_id,document_id,version_id)
    values(connector,source_key,group_digest,c.org_id,c.entity_id,doc,ver);
  insert into legal_brain.knowledge_source_acl(connector_id,external_id,external_principal)
    values(connector,source_key,reader_id::text);

  for r in
    select ids.id,ids.ordinality as position,raw.*
    from unnest(record_ids) with ordinality ids(id,ordinality)
    cross join lateral legal_brain.legacy_corpus_record(table_name,ids.id) raw
    order by ids.ordinality
  loop
    if r.source_digest is distinct from expected_digests[r.position] then
      raise exception 'Reviewed source changed during publication';
    end if;
    insert into legal_brain.legacy_corpus_group_members(
      connector_id,external_id,source_table,source_id,source_digest,reviewer,classification
    ) values(connector,source_key,table_name,r.id,r.source_digest,reviewer_id,classification);
    insert into legal_brain.knowledge_pages(org_id,entity_id,document_id,version_id,page,original_text,method,parser_version)
      values(c.org_id,c.entity_id,doc,ver,r.position,r.body,'legacy_chunk','1');
    insert into legal_brain.knowledge_chunks(org_id,entity_id,document_id,version_id,family,chunk_index,
      chunk_content,metadata,embedding,embedding_profile)
      values(c.org_id,c.entity_id,doc,ver,family,r.position-1,r.body,
        jsonb_build_object('document_type',r.source_type,'phase3c',jsonb_build_object(
          'kind',category,'title_normalized',lower(r.title),'page',r.position,'start',0,'end',length(r.body),
          'article',r.source_metadata->>'article','clause',null,'case_number',null,'classification',classification,
          'legacy_locator',jsonb_build_object('table','public.'||table_name,'id',r.id::text,'reference',evidence_reference)
        )),r.embedding,'legacy-model-unverified');
  end loop;
  return doc;
end
$$;
revoke all on function legal_brain.publish_reviewed_legacy_group(uuid,uuid,uuid,text,bigint[],text[],text,text,text)
  from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker,legal_brain_sync;
commit;
