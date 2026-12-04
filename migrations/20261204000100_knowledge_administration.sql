begin;
set local lock_timeout='3s';

-- Explicit enrollment is required in addition to an active scoped review capability.
create table legal_brain.corpus_curators (
 connector uuid references legal_brain.knowledge_connectors(id),
 user_id uuid references legal_brain.profiles(id),
 primary key(connector,user_id)
);

create table legal_brain.corpus_reviews (
 connector uuid references legal_brain.knowledge_connectors(id),
 source_key text not null,
 revision int not null check(revision>0),
 manifest text not null,
 status text not null check(status in ('approved','rejected','published','withdrawn')),
 metadata jsonb not null,
 document uuid,
 reviewer uuid not null references legal_brain.profiles(id),
 recorded_at timestamptz not null default statement_timestamp(),
 primary key(connector,source_key,revision)
);

create table legal_brain.corpus_acl_events (
 id bigint generated always as identity primary key,
 connector uuid not null references legal_brain.knowledge_connectors(id),
 document uuid not null,
 member uuid not null references legal_brain.profiles(id),
 actor_id uuid not null references legal_brain.profiles(id),
 granted boolean not null,
 recorded_at timestamptz not null default statement_timestamp()
);
create index corpus_acl_document on legal_brain.corpus_acl_events(connector,document,id desc);
alter table legal_brain.corpus_acl_events enable row level security;
revoke all on legal_brain.corpus_acl_events
 from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker,legal_brain_sync;

create table legal_brain.corpus_jobs (
 id uuid primary key default gen_random_uuid(),
 connector uuid not null references legal_brain.knowledge_connectors(id),
 actor_id uuid not null references legal_brain.profiles(id),
 session_digest text not null,
 request_key uuid not null,
 source_keys text[] not null check(cardinality(source_keys) between 1 and 100),
 completed int not null default 0,
 attempts int not null default 0,
 available_at timestamptz not null default now(),
 results jsonb not null default '[]',
 status text not null default 'queued' check(status in ('queued','complete','cancelled','failed')),
 created_at timestamptz not null default now(),
 unique(connector,actor_id,request_key)
);
create index corpus_job_pending on legal_brain.corpus_jobs(available_at,created_at) where status='queued';

alter table legal_brain.corpus_curators enable row level security;
alter table legal_brain.corpus_reviews enable row level security;
alter table legal_brain.corpus_jobs enable row level security;
revoke all on legal_brain.corpus_curators,legal_brain.corpus_reviews,legal_brain.corpus_jobs
 from public,anon,authenticated,service_role,legal_brain_app,legal_brain_sync,legal_brain_worker;

create function legal_brain.corpus_scope(cid uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select legal_brain.setting_uuid('legal_brain.entity') is not null
 and legal_brain.setting_uuid('legal_brain.matter') is null
 and exists(select from legal_brain.knowledge_connectors c
  join legal_brain.corpus_curators a on a.connector=c.id
  where c.id=cid and c.provider='legacy_archive' and c.state='disconnected'
  and a.user_id=legal_brain.actor() and legal_brain.allowed(c.org_id,c.entity_id,null,'knowledge.review'))
$$;

create view legal_brain.corpus_catalog as
select encode(sha256(convert_to(jsonb_build_array(source_table,source_ids)::text,'UTF8')),'hex') as key,
       source_table, title, proposed_classification, locator, source_ids
from legal_brain.legacy_corpus_review_candidates;
revoke all on legal_brain.corpus_catalog from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker;

create function legal_brain.corpus_inventory(cid uuid, after_key text, amount int,
 search text, class_filter text, jurisdiction_filter text, status_filter text, confidence_filter text)
returns jsonb language plpgsql stable security definer set search_path=pg_catalog as $$
declare result jsonb;
begin
 if not legal_brain.corpus_scope(cid) then raise insufficient_privilege; end if;
 with publications as materialized (
  select encode(sha256(convert_to(jsonb_build_array(m.source_table,array_agg(m.source_id order by m.source_id))
              ::text,'UTF8')),'hex') as key,s.document_id
  from legal_brain.legacy_corpus_group_members m
  join legal_brain.knowledge_sources s using(connector_id,external_id)
  where s.connector_id=cid and s.state='ready'
  group by m.source_table,s.document_id
 ), matching as materialized (
  select c.key,c.title,c.source_table,c.proposed_classification,cardinality(c.source_ids) as chunks,
   coalesce(r.status,case when p.document_id is not null then 'published' else 'pending' end) as status,
   r.metadata,r.revision,coalesce(r.document,p.document_id) as document
  from legal_brain.corpus_catalog c left join publications p on p.key=c.key left join lateral (
   select rv.status,rv.metadata,rv.revision,rv.document from legal_brain.corpus_reviews rv
   where rv.connector=cid and rv.source_key=c.key order by rv.revision desc limit 1
  ) r on true
  where (search='' or strpos(lower(c.title),lower(search))>0)
  and (class_filter='' or coalesce(r.metadata->>'kind',c.proposed_classification)=class_filter)
  and (jurisdiction_filter='' or coalesce(r.metadata->>'jurisdiction','unknown')=jurisdiction_filter)
  and (status_filter='' or coalesce(r.status,case when p.document_id is not null then 'published' else 'pending' end)=status_filter)
  and (confidence_filter='' or coalesce(r.metadata->>'trust','unverified')=confidence_filter)
 ), windowed as (
  select * from matching where key>after_key order by key limit least(greatest(amount,1),61)
 )
 select jsonb_build_object('total',(select count(*) from matching),'rows',
  coalesce((select jsonb_agg(to_jsonb(w) order by w.key) from windowed w),'[]')) into result;
 return result;
end $$;

create function legal_brain.corpus_connectors() returns table(id uuid,label text)
language sql stable security definer set search_path=pg_catalog as $$
 select c.id,c.label from legal_brain.knowledge_connectors c
 join legal_brain.corpus_curators a on a.connector=c.id and a.user_id=legal_brain.actor()
 where legal_brain.corpus_scope(c.id) order by c.label,c.id
$$;

-- The manifest is independent of client pagination and pins content and existing vectors.
create function legal_brain.corpus_snapshot(source_key text)
returns table(source_table text,title text,locator text,source_ids bigint[],digests text[],manifest text,
 completeness text,duplicate_count bigint,risk boolean,conflicting_references bigint)
language sql stable set search_path=pg_catalog as $$
 select c.source_table,c.title,c.locator,c.source_ids,m.digests,
  encode(sha256(convert_to(to_jsonb(m.digests)::text,'UTF8')),'hex'),
  case when cardinality(c.source_ids)>1000 or m.missing>0 or c.locator is null or nullif(trim(c.title),'') is null then 'incomplete' else 'candidate' end,
  m.count-m.distinct_bodies,c.source_table<>'legal_documents',m.conflicting_references
 from legal_brain.corpus_catalog c cross join lateral (
  select array_agg(raw.source_digest order by x.position) as digests,
    count(*) filter(where raw.body is null or nullif(trim(raw.body),'') is null or length(raw.body)>24000) as missing,
    count(*) as count,count(distinct sha256(convert_to(raw.body,'UTF8'))) as distinct_bodies,
    count(distinct (raw.source_metadata->>'article',sha256(convert_to(raw.body,'UTF8'))))
      filter(where raw.source_metadata->>'article' is not null)
      - count(distinct raw.source_metadata->>'article') as conflicting_references
  from (select * from unnest(c.source_ids) with ordinality a(id,position) order by position limit 1000) x
  left join lateral legal_brain.legacy_corpus_record(c.source_table,x.id) raw on true
 ) m where c.key=source_key
$$;

create function legal_brain.corpus_detail(cid uuid, source_key text, start_at int)
returns jsonb language plpgsql stable security definer set search_path=pg_catalog as $$
declare snap record; items jsonb; reviews jsonb; existing uuid; versions jsonb; readers jsonb; grants jsonb;
begin
 if not legal_brain.corpus_scope(cid) then raise insufficient_privilege; end if;
 select * into snap from legal_brain.corpus_snapshot(source_key);
 if not found then return null; end if;
 select coalesce(jsonb_agg(jsonb_build_object('id',x.id::text,'excerpt',left(raw.body,1200),
  'length',length(raw.body),'article',left(raw.source_metadata->>'article',80),
  'case_number',left(raw.source_metadata->>'case_number',80),'instrument_year',left(raw.source_metadata->>'instrument_year',10),
  'instrument_number',left(raw.source_metadata->>'instrument_number',80),
  'document_type',left(raw.source_type,80)) order by x.position),'[]') into items
 from (select * from unnest(snap.source_ids) with ordinality a(id,position)
       order by position offset greatest(start_at,0) limit 20) x
 left join lateral legal_brain.legacy_corpus_record(snap.source_table,x.id) raw on true;
 select coalesce(jsonb_agg(to_jsonb(r) order by r.revision desc),'[]') into reviews
 from (select revision, manifest,status,metadata,document,reviewer,recorded_at from legal_brain.corpus_reviews
  where connector=cid and corpus_reviews.source_key=corpus_detail.source_key order by revision desc limit 40) r;
 select s.document_id into existing from legal_brain.knowledge_sources s
 where s.connector_id=cid and s.external_id='public.'||snap.source_table||':group:'||
  encode(sha256(convert_to(array_to_string(snap.digests,','),'UTF8')),'hex');
 select coalesce(jsonb_agg(to_jsonb(v) order by v.sequence desc),'[]') into versions
 from (select id,sequence,created_at,digest from legal_brain.document_versions where document_id=existing
       order by sequence desc limit 30) v;
 select coalesce(jsonb_agg(p.user_id order by p.user_id),'[]') into readers
 from legal_brain.knowledge_source_acl a join legal_brain.knowledge_principals p using(connector_id,external_principal)
 join legal_brain.knowledge_sources s using(connector_id,external_id) where s.connector_id=cid and s.document_id=existing;
 select coalesce(jsonb_agg(to_jsonb(a) order by a.id desc),'[]') into grants
 from (select id,member,actor_id,granted,recorded_at from legal_brain.corpus_acl_events
   where connector=cid and document=existing order by id desc limit 40) a;
 return (to_jsonb(snap)-'digests'-'source_ids') || jsonb_build_object(
  'records',items,'record_count',cardinality(snap.source_ids),'history',reviews,
  'published_document',existing,'versions',versions,'readers',readers,'access_history',grants);
end $$;

create function legal_brain.corpus_decide(cid uuid, source_key text, pin text, expected int, decision text,
 meta jsonb, initial_reader uuid)
returns jsonb language plpgsql security definer set search_path=pg_catalog as $$
declare s record; old legal_brain.corpus_reviews%rowtype; doc uuid; person uuid:=legal_brain.actor();
 category text; classification text; evidence text; k text; trust text;
begin
 if not legal_brain.corpus_scope(cid) then raise insufficient_privilege; end if;
 perform pg_advisory_xact_lock(hashtextextended(cid::text||source_key,467));
 select * into old from legal_brain.corpus_reviews rv where rv.connector=cid and rv.source_key=corpus_decide.source_key
 order by rv.revision desc limit 1;
 if coalesce(old.revision,0)<>expected then raise unique_violation; end if;
 select * into s from legal_brain.corpus_snapshot(source_key);
 if not found then raise insufficient_privilege; end if;
 if s.manifest is distinct from pin then raise unique_violation; end if;

 if decision='withdrawn' then
  doc:=old.document;
  if old.status is distinct from 'published' then
   select s2.document_id into doc from legal_brain.knowledge_sources s2
   where s2.connector_id=cid and s2.state='ready' and s2.external_id='public.'||s.source_table||':group:'||
   encode(sha256(convert_to(array_to_string(s.digests,','),'UTF8')),'hex');
  end if;
  if doc is null then raise check_violation; end if;
  meta:=coalesce(old.metadata,'{}');
  delete from legal_brain.knowledge_source_acl a using legal_brain.knowledge_sources d
  where (d.connector_id,d.external_id)=(a.connector_id,a.external_id) and d.connector_id=cid and d.document_id=doc;
  update legal_brain.knowledge_sources set state='quarantined',reason='curator_withdrawal'
   where connector_id=cid and document_id=doc;
 elsif decision='published' then
  if old.status is distinct from 'approved' or old.manifest is distinct from pin then raise check_violation; end if;
  meta:=old.metadata;
  k:=meta->>'kind'; trust:=meta->>'trust'; evidence:=meta->>'provenance';
  category:=case when k in ('federal_legislation','local_legislation') then 'legislation'
   when k in ('regulation','ministerial_decision') then 'regulatory'
   when k in ('judgment','judicial_principle') then 'judicial'
   when k in ('contract','notice','memorandum') then k else 'template' end;
  classification:=case trust when 'official' then 'public_authority' when 'judicial' then 'verified_judicial'
   when 'internal' then case when meta->>'confidentiality'='confidential' then 'confidential_case' else 'internal_reference' end end;
  if classification is null or initial_reader is null or meta->>'completeness' is distinct from 'complete'
     or s.completeness='incomplete' or (trust in ('official','judicial') and meta->>'confidentiality' is distinct from 'public')
     or (trust='internal' and meta->>'confidentiality'='public') then raise check_violation; end if;
  if (trust='official' and category not in ('legislation','regulatory')) or
     (trust='judicial' and category<>'judicial') then raise check_violation; end if;

  doc:=legal_brain.publish_reviewed_legacy_group(cid,person,initial_reader,s.source_table,s.source_ids,s.digests,
   category,classification,case when trust='internal' then s.locator else evidence end);
  insert into legal_brain.knowledge_metadata_reviews(org_id,entity_id,document_id,version_id,revision,metadata,reviewer)
   select org_id,entity_id,doc,current_version_id,1,meta||'{"reviewed":true}'::jsonb,person
   from legal_brain.knowledge_sources where connector_id=cid and document_id=doc;
 elsif decision='corrected' then
  if old.status is distinct from 'published' or old.manifest is distinct from pin
   or not (meta->>'kind' is not distinct from old.metadata->>'kind'
     and meta->>'trust' is not distinct from old.metadata->>'trust'
     and meta->>'confidentiality' is not distinct from old.metadata->>'confidentiality'
     and meta->>'provenance' is not distinct from old.metadata->>'provenance') then raise check_violation; end if;
  doc:=old.document;
  perform pg_advisory_xact_lock(hashtextextended(doc::text,34));
  insert into legal_brain.knowledge_metadata_reviews(org_id,entity_id,document_id,version_id,revision,metadata,reviewer)
   select org_id,entity_id,doc,current_version_id,(select coalesce(max(r.revision),0)+1
    from legal_brain.knowledge_metadata_reviews r where r.document_id=doc and r.version_id=v.current_version_id),
    meta||'{"reviewed":true}'::jsonb,person from legal_brain.knowledge_sources v where v.connector_id=cid and v.document_id=doc;
  decision:='published';
 elsif decision not in ('approved','rejected') or old.status='published' then
  raise check_violation;
 end if;
 insert into legal_brain.corpus_reviews(connector,source_key,revision,manifest,status,metadata,document,reviewer)
 values(cid,source_key,expected+1,pin,decision,meta,doc,person);
 return jsonb_build_object('revision',expected+1,'status',decision,'document',doc);
end $$;

create function legal_brain.corpus_access(cid uuid, doc uuid, member uuid, allow_grant boolean)
returns void language plpgsql security definer set search_path=pg_catalog as $$
declare s legal_brain.knowledge_sources%rowtype;
begin
 if not legal_brain.corpus_scope(cid) then raise insufficient_privilege; end if;
 select * into s from legal_brain.knowledge_sources where connector_id=cid and document_id=doc for update;
 if not found or (allow_grant and s.state<>'ready') then raise insufficient_privilege; end if;
 if allow_grant then
  if not exists(select from legal_brain.entity_grants g join legal_brain.memberships m using(org_id,user_id)
      join legal_brain.profiles p on p.id=g.user_id
      where (g.org_id,g.entity_id,g.user_id)=(s.org_id,s.entity_id,member) and m.active and p.enabled) then
   raise insufficient_privilege;
  end if;
  insert into legal_brain.knowledge_principals values(cid,s.org_id,s.entity_id,member::text,member)
   on conflict do nothing;
  if not exists(select from legal_brain.knowledge_principals where
     (connector_id,external_principal,user_id)=(cid,member::text,member)) then raise insufficient_privilege; end if;
  insert into legal_brain.knowledge_source_acl values(cid,s.external_id,member::text,null) on conflict do nothing;
 else
  delete from legal_brain.knowledge_source_acl a using legal_brain.knowledge_principals p
  where (a.connector_id,a.external_id,p.user_id)=(cid,s.external_id,member)
    and (p.connector_id,p.external_principal)=(a.connector_id,a.external_principal);
 end if;
 insert into legal_brain.corpus_acl_events(connector,document,member,actor_id,granted)
 values(cid,doc,member,legal_brain.actor(),allow_grant);
end $$;

create function legal_brain.corpus_enqueue(cid uuid, keys text[], idem uuid)
returns uuid language plpgsql security definer set search_path=pg_catalog as $$
declare task uuid;
begin
 if not legal_brain.corpus_scope(cid) then raise insufficient_privilege; end if;
 insert into legal_brain.corpus_jobs(connector,actor_id,session_digest,source_keys,request_key)
 values(cid,legal_brain.actor(),current_setting('legal_brain.session'),keys,idem) on conflict do nothing returning id into task;
 if task is null then
  select id into task from legal_brain.corpus_jobs where connector=cid and actor_id=legal_brain.actor()
   and request_key=idem and source_keys=keys;
  if task is null then raise unique_violation; end if;
 end if;
 return task;
end $$;

create function legal_brain.corpus_job(cid uuid, task uuid, cancel boolean)
returns jsonb language plpgsql security definer set search_path=pg_catalog as $$
declare j legal_brain.corpus_jobs%rowtype;
begin
 if not legal_brain.corpus_scope(cid) then raise insufficient_privilege; end if;
 select * into j from legal_brain.corpus_jobs where id=task and connector=cid and actor_id=legal_brain.actor() for update;
 if not found then raise insufficient_privilege; end if;
 if cancel and j.status='queued' then
  update legal_brain.corpus_jobs set status='cancelled' where id=task;
  j.status:='cancelled';
 end if;
 return jsonb_build_object('id',j.id,'completed',j.completed,'total',cardinality(j.source_keys),
  'status',j.status,'results',j.results,'attempts',j.attempts);
end $$;

-- SKIP LOCKED and a single transaction protect the bounded checkpoint from worker interruption.
create function legal_brain.corpus_run_one() returns text language plpgsql security definer set search_path=pg_catalog as $$
declare j legal_brain.corpus_jobs%rowtype; c record; s record; item jsonb;
begin
 select * into j from legal_brain.corpus_jobs where status='queued' and available_at<=now()
 order by available_at,created_at for update skip locked limit 1;
 if not found then return 'idle'; end if;
 select org_id,entity_id into c from legal_brain.knowledge_connectors where id=j.connector;
 perform set_config('legal_brain.session',j.session_digest,true),set_config('legal_brain.org',c.org_id::text,true),
  set_config('legal_brain.entity',c.entity_id::text,true),set_config('legal_brain.matter','',true);
 if legal_brain.actor() is distinct from j.actor_id or not legal_brain.corpus_scope(j.connector) then
  update legal_brain.corpus_jobs set status='cancelled',results='[]' where id=j.id;
  return 'cancelled';
 end if;
 begin
  select * into s from legal_brain.corpus_snapshot(j.source_keys[j.completed+1]);
  item:=jsonb_build_object('key',j.source_keys[j.completed+1],'completeness',coalesce(s.completeness,'missing'),
    'duplicates',s.duplicate_count,'sensitive_candidate',s.risk,'conflicting_references',s.conflicting_references);
  update legal_brain.corpus_jobs set completed=completed+1,attempts=0,available_at=now(),results=results||item,
   status=case when completed+1=cardinality(source_keys) then 'complete' else 'queued' end where id=j.id;
 exception when deadlock_detected or lock_not_available or serialization_failure or query_canceled then
  update legal_brain.corpus_jobs set attempts=attempts+1,available_at=now()+interval '15 seconds'*(attempts+1),
   status=case when attempts>=2 then 'failed' else 'queued' end where id=j.id;
  return 'retry';
 end;
 return 'checked';
end $$;

revoke execute on function legal_brain.corpus_scope(uuid),legal_brain.corpus_connectors(),
 legal_brain.corpus_inventory(uuid,text,int,text,text,text,text,text),legal_brain.corpus_snapshot(text),
 legal_brain.corpus_detail(uuid,text,int),legal_brain.corpus_decide(uuid,text,text,int,text,jsonb,uuid),
 legal_brain.corpus_access(uuid,uuid,uuid,boolean),legal_brain.corpus_enqueue(uuid,text[],uuid),
 legal_brain.corpus_job(uuid,uuid,boolean),legal_brain.corpus_run_one()
 from public,anon,authenticated,service_role,legal_brain_worker,legal_brain_app,legal_brain_sync;
grant execute on function legal_brain.corpus_scope(uuid),legal_brain.corpus_connectors(),
 legal_brain.corpus_inventory(uuid,text,int,text,text,text,text,text),
 legal_brain.corpus_detail(uuid,text,int),legal_brain.corpus_decide(uuid,text,text,int,text,jsonb,uuid),
 legal_brain.corpus_access(uuid,uuid,uuid,boolean),legal_brain.corpus_enqueue(uuid,text[],uuid),
 legal_brain.corpus_job(uuid,uuid,boolean) to legal_brain_app;
grant execute on function legal_brain.corpus_run_one() to legal_brain_worker;
commit;
