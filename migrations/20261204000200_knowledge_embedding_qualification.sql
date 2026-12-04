begin;
set local lock_timeout='3s';

-- An operator records compatibility for an exact version and pinned encoder
-- after inspecting the separately approved evaluation. Never writes vectors.
create table legal_brain.corpus_embedding_qualifications (
 org_id uuid not null, entity_id uuid not null, document_id uuid not null, version_id uuid not null,
 manifest text not null check(manifest ~ '^[a-f0-9]{64}$'),
 report_digest text not null check(report_digest ~ '^[a-f0-9]{64}$'),
 recorded_at timestamptz not null default statement_timestamp(),
 primary key(org_id,entity_id,document_id,version_id,manifest),
 foreign key(org_id,entity_id,document_id,version_id) references legal_brain.document_versions
);
alter table legal_brain.corpus_embedding_qualifications enable row level security;
revoke all on legal_brain.corpus_embedding_qualifications from public,anon,authenticated,service_role,legal_brain_app,legal_brain_worker;
create policy visible_qualified_source on legal_brain.corpus_embedding_qualifications for select to legal_brain_app
 using(legal_brain.can_document(org_id,entity_id,document_id,'archive.search')
   and legal_brain.current_knowledge_version(org_id,entity_id,document_id,version_id));
grant select(org_id,entity_id,document_id,version_id,manifest)
 on legal_brain.corpus_embedding_qualifications to legal_brain_app;
commit;
