begin;
set local search_path=legal_brain,public;
insert into permissions(id) values ('studio.ocr.review'),('studio.style.write');
insert into role_permissions values ('advisor','studio.ocr.review'),('advisor','studio.style.write');

alter table draft_runs add column studio_context jsonb;

create table studio_documents (
  org_id uuid not null, entity_id uuid not null, document_id uuid not null,
  document_type text not null check(length(document_type) between 1 and 40),
  language text not null check(language in ('ar','en','bilingual')),
  template_version integer not null check(template_version>0),
  primary key(org_id,entity_id,document_id),
  foreign key(org_id,entity_id,document_id) references documents
);

create table studio_revisions (
  org_id uuid not null, entity_id uuid not null, document_id uuid not null, version_id uuid not null,
  name text not null check(length(name) between 1 and 100),
  summary text not null check(length(summary)<=240),
  payload jsonb not null check(jsonb_typeof(payload)='object' and octet_length(payload::text)<=550000),
  source_ids bigint[] not null check(cardinality(source_ids)<=4000),
  dependencies jsonb not null check(jsonb_typeof(dependencies)='array' and jsonb_array_length(dependencies)<=48),
  findings jsonb not null check(jsonb_typeof(findings)='array'),
  hard_ready boolean not null,
  primary key(org_id,entity_id,document_id,version_id),
  foreign key(org_id,entity_id,document_id) references studio_documents,
  foreign key(org_id,entity_id,document_id,version_id) references document_versions
);

create table studio_ocr_transcriptions (
  org_id uuid not null, entity_id uuid not null, document_id uuid not null, version_id uuid not null,
  page integer not null, revision integer not null check(revision>0),
  corrected_text text not null check(length(corrected_text) between 1 and 24000),
  reason text not null check(length(reason) between 1 and 240),
  reviewer uuid not null,
  created_at timestamptz not null default now(),
  primary key(org_id,entity_id,document_id,version_id,page,revision),
  foreign key(org_id,entity_id,document_id,version_id,page) references knowledge_pages,
  foreign key(org_id,reviewer) references memberships
);

create table studio_style_profiles (
  org_id uuid not null, user_id uuid not null, revision integer not null check(revision>0),
  settings jsonb not null check(jsonb_typeof(settings)='object' and octet_length(settings::text)<=4000),
  enabled boolean not null, created_at timestamptz not null default now(),
  primary key(org_id,user_id,revision),
  foreign key(org_id,user_id) references memberships
);

create function studio_mode(o uuid,e uuid,d uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
  select exists(select from legal_brain.studio_documents
    where (org_id,entity_id,document_id)=(o,e,d)
    and legal_brain.can_document(o,e,d,'document.read'))
$$;

-- Check exact upstream versions independently of downstream revision visibility. This function
-- handles only stored, immutable source IDs and offsets and returns an authorization predicate.
create function studio_sources_visible(o uuid,e uuid,d uuid,v uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
  select not exists(
    select from legal_brain.studio_revisions r where
    (r.org_id,r.entity_id,r.document_id,r.version_id)=(o,e,d,v) and (
      exists (select from unnest(r.source_ids) as ref(id) where not exists (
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

create function studio_document_visible(o uuid,e uuid,d uuid) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
  select not exists(select from legal_brain.studio_documents s where (s.org_id,s.entity_id,s.document_id)=(o,e,d))
  or coalesce((select legal_brain.studio_sources_visible(o,e,d,v.id) from legal_brain.document_versions v
               where (v.org_id,v.entity_id,v.document_id)=(o,e,d) order by v.sequence desc limit 1),true)
$$;

create function studio_current(o uuid,e uuid,d uuid,v uuid,needs_ready boolean default false) returns boolean
language sql stable security definer set search_path=pg_catalog as $$
 select coalesce(not legal_brain.studio_mode(o,e,d) or
  (v=(select id from legal_brain.document_versions
      where (org_id,entity_id,document_id)=(o,e,d) order by sequence desc limit 1)
   and legal_brain.studio_sources_visible(o,e,d,v)
   and (not needs_ready or exists(select from legal_brain.studio_revisions
     where (org_id,entity_id,document_id,version_id)=(o,e,d,v) and hard_ready))),false)
$$;

create function studio_share(o uuid,e uuid,d uuid,target uuid) returns boolean
language plpgsql security definer set search_path=pg_catalog as $$
begin
 if target is null or target=legal_brain.actor() or not coalesce(
  legal_brain.studio_mode(o,e,d) and legal_brain.can_document(o,e,d,'document.write') and exists(
    select from legal_brain.documents doc
      join legal_brain.memberships mem on (mem.org_id,mem.user_id)=(doc.org_id,target) and mem.active
      join legal_brain.role_permissions p on (p.role_id,p.permission_id)=(mem.role_id,'approval.decide')
      join legal_brain.entity_grants g on (g.org_id,g.entity_id,g.user_id)=(doc.org_id,doc.entity_id,target)
      left join legal_brain.matters m on (m.org_id,m.entity_id,m.id)=(doc.org_id,doc.entity_id,doc.matter_id)
    where (doc.org_id,doc.entity_id,doc.id)=(o,e,d) and doc.created_by=legal_brain.actor()
    and (doc.matter_id is null or exists(select from legal_brain.matter_grants mg
      where (mg.org_id,mg.entity_id,mg.matter_id,mg.user_id)=(o,e,doc.matter_id,target)))
    and (m.department_id is null or exists(select from legal_brain.department_grants dg
      where (dg.org_id,dg.entity_id,dg.department_id,dg.user_id)=(o,e,m.department_id,target)))),false)
 then return false; end if;
 insert into legal_brain.document_grants values(o,e,d,target) on conflict do nothing;
 return true;
end
$$;

alter table studio_documents enable row level security;
alter table studio_revisions enable row level security;
alter table studio_ocr_transcriptions enable row level security;
alter table studio_style_profiles enable row level security;
create policy studio_doc_read on studio_documents for select to legal_brain_app
 using(can_document(org_id,entity_id,document_id,'document.read'));
create policy studio_doc_create on studio_documents for insert to legal_brain_app
 with check(can_document(org_id,entity_id,document_id,'document.write'));
create policy studio_revision_read on studio_revisions for select to legal_brain_app
 using(can_document(org_id,entity_id,document_id,'document.read')
       and studio_sources_visible(org_id,entity_id,document_id,version_id));
create policy studio_revision_create on studio_revisions for insert to legal_brain_app
 with check(can_document(org_id,entity_id,document_id,'document.write'));
create policy studio_transcription_read on studio_ocr_transcriptions for select to legal_brain_app
 using(can_document(org_id,entity_id,document_id,'document.read')
       and current_knowledge_version(org_id,entity_id,document_id,version_id));
create policy studio_transcription_create on studio_ocr_transcriptions for insert to legal_brain_app with check(
 reviewer=actor() and capability(org_id,'studio.ocr.review')
 and can_document(org_id,entity_id,document_id,'document.read')
 and current_knowledge_version(org_id,entity_id,document_id,version_id));
create policy studio_style_scope on studio_style_profiles for all to legal_brain_app
 using(org_id=setting_uuid('legal_brain.org') and user_id=actor() and capability(org_id,'studio.style.write'))
 with check(org_id=setting_uuid('legal_brain.org') and user_id=actor() and capability(org_id,'studio.style.write'));

alter policy documents_read on documents using(
 can_document(org_id,entity_id,id,'document.read') and studio_document_visible(org_id,entity_id,id));
alter policy version_read on document_versions using(
 can_document(org_id,entity_id,document_id,'document.read')
 and current_knowledge_version(org_id,entity_id,document_id,id)
 and studio_sources_visible(org_id,entity_id,document_id,id));
alter policy version_create on document_versions with check(
 created_by=actor() and can_document(org_id,entity_id,document_id,'document.write')
 and studio_mode(org_id,entity_id,document_id)=(mime_type='application/vnd.legal-brain.studio+json'));
alter policy approvals_write on approvals with check(
 requester=actor() and reviewer is null and status='pending' and can_document(org_id,entity_id,document_id,'approval.request')
 and studio_current(org_id,entity_id,document_id,version_id,true));
alter policy approvals_decide on approvals using(
 status='pending' and requester<>actor() and can_document(org_id,entity_id,document_id,'approval.decide')
 and studio_current(org_id,entity_id,document_id,version_id,true)) with check(
 reviewer=actor() and requester<>actor() and status in ('approved','rejected','changes_requested')
 and can_document(org_id,entity_id,document_id,'approval.decide') and studio_current(org_id,entity_id,document_id,version_id,true));

revoke execute on function studio_mode(uuid,uuid,uuid),studio_sources_visible(uuid,uuid,uuid,uuid),
 studio_document_visible(uuid,uuid,uuid),studio_current(uuid,uuid,uuid,uuid,boolean),studio_share(uuid,uuid,uuid,uuid) from public;
grant execute on function studio_mode(uuid,uuid,uuid),studio_sources_visible(uuid,uuid,uuid,uuid),
 studio_document_visible(uuid,uuid,uuid),studio_current(uuid,uuid,uuid,uuid,boolean),studio_share(uuid,uuid,uuid,uuid) to legal_brain_app;
grant select,insert on studio_documents,studio_revisions,studio_ocr_transcriptions,studio_style_profiles to legal_brain_app;
commit;
