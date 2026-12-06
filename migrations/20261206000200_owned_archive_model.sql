begin;
set local lock_timeout='3s';

create table legal_brain.archive_model_approvals (
  id uuid primary key default gen_random_uuid(),
  connector uuid not null,
  family text not null,
  reviewer uuid not null references legal_brain.profiles(id),
  locator text not null,
  classification text not null check (classification in ('official_legislation','judicial_decision',
    'administrative_regulatory','drafting_precedent')),
  legal_reference text,
  authorization_ref text not null check (length(btrim(authorization_ref)) between 1 and 300),
  gemini_model text not null check (gemini_model ~ '^[a-zA-Z0-9._-]{1,100}$'),
  approved_at timestamptz not null default statement_timestamp(),
  expires_at timestamptz not null,
  revoked_at timestamptz,
  foreign key (connector,family) references legal_brain.owned_archive_ownership(connector,family)
);
create table legal_brain.archive_model_members (
  id bigint generated always as identity primary key,
  approval uuid not null references legal_brain.archive_model_approvals(id),
  source_id bigint not null,
  digest text not null check (digest ~ '^[0-9a-f]{64}$'),
  qualified_manifest text check (qualified_manifest ~ '^[0-9a-f]{64}$'),
  unique (approval,source_id)
);
alter table legal_brain.archive_model_approvals enable row level security;
alter table legal_brain.archive_model_members enable row level security;
revoke all on legal_brain.archive_model_approvals,legal_brain.archive_model_members
  from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker,legal_brain_sync;

-- Owner-run approval, independently recorded from human read grants. The supplied
-- digest array must correspond to the source snapshot actually reviewed.
create function legal_brain.approve_archive_model(cid uuid, family_name text, reviewer_id uuid,
  ids bigint[], digests text[], source_class text, reference text, decision_ref text,
  model_name text, expires timestamptz)
returns uuid language plpgsql set search_path=pg_catalog as $$
declare approval_id uuid; locator text; title text; item record; source_locator text;
begin
  if cardinality(ids) is null or cardinality(ids) not between 1 and 1000
    or cardinality(ids) is distinct from cardinality(digests)
    or cardinality(ids)<>(select count(distinct i) from unnest(ids) ids(i))
    or expires is null or expires<=statement_timestamp()
    or source_class is null
    or (case family_name when 'legal_documents' then source_class not in
      ('official_legislation','judicial_decision','administrative_regulatory')
      or reference is null or length(reference)>500 or reference !~ '^https://[^/?#@[:space:]]+(/[^[:space:]]*)?$'
      else source_class<>'drafting_precedent' end)
    then raise invalid_parameter_value; end if;

  if not exists(select from legal_brain.owned_archive_ownership a
    join legal_brain.knowledge_connectors c on c.id=a.connector
    join legal_brain.entity_grants g on (g.org_id,g.entity_id)=(c.org_id,c.entity_id)
    join legal_brain.memberships m on (m.org_id,m.user_id)=(g.org_id,g.user_id)
    join legal_brain.profiles p on p.id=m.user_id
    join legal_brain.role_permissions rp on rp.role_id=m.role_id
    where (a.connector,a.family,g.user_id)=(cid,family_name,reviewer_id)
      and c.provider='legacy_archive' and c.state='disconnected'
      and m.active and p.enabled and rp.permission_id='knowledge.review')
    then raise insufficient_privilege; end if;

  for item in select x.source_id,x.n,r.* from unnest(ids) with ordinality x(source_id,n)
      left join lateral legal_brain.legacy_corpus_record(family_name,x.source_id) r on true order by x.n
  loop
    source_locator := coalesce(nullif(btrim(item.file_name),''),nullif(btrim(item.source_metadata->>'source_file'),''));
    if source_locator is null or nullif(btrim(item.title),'') is null or item.source_id<=0
      or length(item.title)>500 or item.body is null or length(item.body) not between 1 and 24000
      or item.source_digest is null or item.source_digest is distinct from digests[item.n]
      or (item.n>1 and (source_locator is distinct from locator or item.title is distinct from title))
      then raise invalid_parameter_value; end if;
    locator := source_locator;
    title := item.title;
  end loop;
  insert into legal_brain.archive_model_approvals(connector,family,reviewer,locator,classification,
    legal_reference,authorization_ref,gemini_model,expires_at)
    values(cid,family_name,reviewer_id,locator,source_class,
      case when family_name='legal_documents' then reference end,decision_ref,model_name,expires)
    returning id into approval_id;
  insert into legal_brain.archive_model_members(approval,source_id,digest)
    select approval_id,i,d from unnest(ids,digests) x(i,d);
  return approval_id;
end $$;

create function legal_brain.audit_archive_model_approval()
returns trigger language plpgsql set search_path=pg_catalog as $$
begin
  if tg_op='UPDATE' and (old.revoked_at is not null or new.revoked_at is null
       or (to_jsonb(old)-'revoked_at') is distinct from (to_jsonb(new)-'revoked_at')) then
    raise invalid_parameter_value;
  end if;
  insert into legal_brain.audit_events(org_id,entity_id,user_id,target_id,request_id,operation,outcome)
    select c.org_id,c.entity_id,new.reviewer,new.id,gen_random_uuid(),
      case when tg_op='INSERT' then 'archive.model.approve' else 'archive.model.revoke' end,'allow'
    from legal_brain.knowledge_connectors c where c.id=new.connector;
  return new;
end $$;
revoke execute on function legal_brain.audit_archive_model_approval() from public,anon,authenticated,service_role;
create trigger audit_archive_model_approval before insert or update on legal_brain.archive_model_approvals
  for each row execute function legal_brain.audit_archive_model_approval();

create function legal_brain.archive_model_candidates(family_name text, model_name text, needle text,
  refs jsonb, query_vector public.vector, manifest text, threshold double precision, row_limit int)
returns table(id bigint,document_name text,chunk_content text,metadata jsonb,similarity double precision)
language sql stable security definer set search_path=pg_catalog as $$
  with terms as (
    select to_tsquery('simple',string_agg(quote_literal(term),' | ')) as query
    from (select distinct term from unnest(tsvector_to_array(to_tsvector('simple',
      legal_brain.normalize_legacy_search(left(needle,2000))))) term where length(term)>=3 order by term limit 48) tokens
  ), permitted as materialized (
    select a.*,m.id as member_id,m.source_id,m.digest
    from legal_brain.archive_model_approvals a
    join legal_brain.archive_model_members m on m.approval=a.id
    where a.family=family_name and a.gemini_model=model_name and a.revoked_at is null
      and a.expires_at>statement_timestamp()
      and (query_vector is null or m.qualified_manifest=manifest)
      and legal_brain.owned_archive_allowed(a.connector,a.family)
  ), candidates as materialized (
    select p.*,r.title,r.body,r.source_metadata,
      case when query_vector is not null and r.embedding is not null
      then least(1.0,1-(r.embedding operator(public.<=>) query_vector)) end as score,
      ts_rank(to_tsvector('simple',legal_brain.normalize_legacy_search(r.title||' '||r.body)),
        terms.query) as rank,
      exists(select from jsonb_array_elements(case when jsonb_typeof(refs)='array' then refs else '[]'::jsonb end) ref
        where legal_brain.normalize_legacy_search(case ref->>'kind'
          when 'article' then r.source_metadata->>'article'
          when 'case' then coalesce(r.source_metadata->>'case_number',r.source_metadata->>'case_no')
          when 'clause' then r.source_metadata->>'clause'
          else coalesce(r.source_metadata->>'law_number',r.source_metadata->>'instrument_id')
        end)=legal_brain.normalize_legacy_search(ref->>'value')) as exact
    from permitted p cross join terms cross join lateral legal_brain.legacy_corpus_record(p.family,p.source_id) r
    where r.source_digest=p.digest
  ), ranked as (
    select distinct on (source_id) * from candidates
    where case when query_vector is null then exact or rank>0 else score>=threshold end
    order by source_id,approved_at desc,member_id desc
  )
  select -member_id,title,body,jsonb_build_object('owned_original',
    jsonb_build_object('table','public.'||family,'id',source_id::text,'digest',digest,'approval',id),
    'retrieval_v1',jsonb_build_object('source_class',classification,'classification_verified',true,
      'official_url',legal_reference,'source_document_id','owned:'||approval_id_ref,
      'content_checksum',digest,'article_reference',left(source_metadata->>'article',100),
      'clause_reference',left(source_metadata->>'clause',100),
      'instrument_id',left(coalesce(source_metadata->>'law_number',source_metadata->>'instrument_id'),100))),
    score
  from (select ranked.*,family||':'||encode(sha256(convert_to(locator,'UTF8')),'hex') as approval_id_ref from ranked) q
  order by case when query_vector is null then exact end desc,score desc,rank desc,member_id
  limit least(greatest(row_limit,0),100)
$$;

create function legal_brain.archive_model_has_vectors(model_name text, manifest text)
returns boolean language sql stable security definer set search_path=pg_catalog as $$
  select exists(select from legal_brain.archive_model_members m
    join legal_brain.archive_model_approvals a on a.id=m.approval
    where m.qualified_manifest=manifest and a.gemini_model=model_name
      and a.revoked_at is null and a.expires_at>statement_timestamp()
      and legal_brain.owned_archive_allowed(a.connector,a.family))
$$;

create function legal_brain.archive_model_sources_valid(ids bigint[], model_name text default null)
returns boolean language sql stable security definer set search_path=pg_catalog as $$
  select not exists(select from unnest(ids) as input(id) where not exists(
    select from legal_brain.archive_model_members m
    join legal_brain.archive_model_approvals a on a.id=m.approval
    cross join lateral legal_brain.legacy_corpus_record(a.family,m.source_id) r
    where -m.id=input.id and m.digest=r.source_digest
      and (model_name is null or a.gemini_model=model_name)
      and a.revoked_at is null and a.expires_at>statement_timestamp()
      and legal_brain.owned_archive_allowed(a.connector,a.family)
  ))
$$;

revoke execute on function legal_brain.approve_archive_model(uuid,text,uuid,bigint[],text[],text,text,text,text,timestamptz),
  legal_brain.archive_model_candidates(text,text,text,jsonb,public.vector,text,double precision,int),
  legal_brain.archive_model_has_vectors(text,text),legal_brain.archive_model_sources_valid(bigint[],text)
  from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker,legal_brain_sync;
grant execute on function legal_brain.archive_model_candidates(text,text,text,jsonb,public.vector,text,double precision,int),
  legal_brain.archive_model_has_vectors(text,text),legal_brain.archive_model_sources_valid(bigint[],text) to legal_brain_app;
create or replace function legal_brain.studio_sources_visible(o uuid,e uuid,d uuid,v uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
  select not exists(
    select from legal_brain.studio_revisions r where
    (r.org_id,r.entity_id,r.document_id,r.version_id)=(o,e,d,v) and (
      not legal_brain.archive_model_sources_valid(array(
          select id from unnest(r.source_ids) as ref(id) where id<0))
      or exists (select from unnest(r.source_ids) as ref(id) where id>=0 and not exists (
        select from legal_brain.knowledge_chunks c
        where c.id=ref.id and c.org_id=o and c.entity_id=e
          and legal_brain.can_document(o,e,c.document_id,'document.read')
          and legal_brain.can_document(o,e,c.document_id,'archive.search')
          and legal_brain.current_knowledge_version(o,e,c.document_id,c.version_id)
          and c.version_id=(select dv.id from legal_brain.document_versions dv
            where (dv.org_id,dv.entity_id,dv.document_id)=(o,e,c.document_id)
            order by dv.sequence desc limit 1)))
      or exists (select from jsonb_to_recordset(r.dependencies) as x(document uuid,version uuid,page integer,review integer)
        where not exists (select from legal_brain.document_versions dv
          where (dv.org_id,dv.entity_id,dv.document_id,dv.id)=(o,e,x.document,x.version)
           and legal_brain.can_document(o,e,x.document,'document.read')
           and legal_brain.current_knowledge_version(o,e,x.document,x.version)
           and dv.id=(select last.id from legal_brain.document_versions last
             where (last.org_id,last.entity_id,last.document_id)=(o,e,x.document)
             order by last.sequence desc limit 1)
           and (x.page is null or x.review=(select max(t.revision) from legal_brain.studio_ocr_transcriptions t
             where (t.org_id,t.entity_id,t.document_id,t.version_id,t.page)=(o,e,x.document,x.version,x.page)))))
    ))
$$;

commit;
