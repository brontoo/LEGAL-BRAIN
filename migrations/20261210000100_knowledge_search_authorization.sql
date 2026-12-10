begin;
set local lock_timeout = '3s';

-- Knowledge Hub search checks the same protected source/version boundary as the
-- row policies, but once per source instead of replaying a whole source digest
-- check for each chunk. This function does not grant raw archive access.
create function legal_brain.knowledge_search_chunks()
returns table(id bigint, document_id uuid, version_id uuid, document_name text,
              chunk_content text, search_text text, org_id uuid, entity_id uuid,
              embedding public.vector, passage jsonb, review jsonb, updated_at timestamptz)
language sql stable security definer set search_path=pg_catalog as $$
  with sources as materialized (
    select s.org_id,s.entity_id,s.document_id,s.current_version_id,s.updated_at,d.title
    from legal_brain.knowledge_sources s
    join legal_brain.documents d on (d.org_id,d.entity_id,d.id)=(s.org_id,s.entity_id,s.document_id)
    where s.org_id=legal_brain.setting_uuid('legal_brain.org')
      and (legal_brain.setting_uuid('legal_brain.entity') is null
           or s.entity_id=legal_brain.setting_uuid('legal_brain.entity'))
      and d.kind='knowledge' and s.state='ready'
      and legal_brain.can_document(s.org_id,s.entity_id,s.document_id,'document.read')
      and legal_brain.can_document(s.org_id,s.entity_id,s.document_id,'archive.search')
      and not legal_brain.studio_mode(s.org_id,s.entity_id,s.document_id)
      and legal_brain.studio_document_visible(s.org_id,s.entity_id,s.document_id)
  ), visible as materialized (
    select s.*,coalesce(r.metadata,'{}'::jsonb) as review
    from sources s
    join lateral (
      select v.id from legal_brain.document_versions v
      where (v.org_id,v.entity_id,v.document_id)=(s.org_id,s.entity_id,s.document_id)
      order by v.sequence desc limit 1
    ) version on version.id=s.current_version_id
    left join lateral (
      select m.metadata from legal_brain.knowledge_metadata_reviews m
      where (m.org_id,m.entity_id,m.document_id,m.version_id)=
            (s.org_id,s.entity_id,s.document_id,s.current_version_id)
      order by m.revision desc limit 1
    ) r on true
    where legal_brain.studio_sources_visible(s.org_id,s.entity_id,s.document_id,s.current_version_id)
  )
  select c.id,c.document_id,c.version_id,s.title,c.chunk_content,c.search_text,
         c.org_id,c.entity_id,c.embedding,c.metadata->'phase3c',s.review,s.updated_at
  from visible s join legal_brain.knowledge_chunks c
    on (c.org_id,c.entity_id,c.document_id,c.version_id)=
       (s.org_id,s.entity_id,s.document_id,s.current_version_id)
  where c.metadata ? 'phase3c'
$$;
revoke execute on function legal_brain.knowledge_search_chunks()
  from public,anon,authenticated,service_role,legal_brain_worker,legal_brain_sync;
grant execute on function legal_brain.knowledge_search_chunks() to legal_brain_app;

commit;
