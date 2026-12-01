-- Execute only while the Studio API is withdrawn. Historic approvals and immutable data remain.
begin;
set local search_path=legal_brain,public;
revoke insert on studio_documents,studio_revisions,studio_ocr_transcriptions,studio_style_profiles from legal_brain_app;
drop policy studio_doc_read on studio_documents;
drop policy studio_revision_read on studio_revisions;
drop policy studio_transcription_read on studio_ocr_transcriptions;
drop policy studio_style_scope on studio_style_profiles;
create policy studio_blocked_mask on documents as restrictive for select to legal_brain_app
 using(not studio_mode(org_id,entity_id,id));
create policy studio_blocked_versions on document_versions as restrictive for select to legal_brain_app
 using(not studio_mode(org_id,entity_id,document_id));
commit;
