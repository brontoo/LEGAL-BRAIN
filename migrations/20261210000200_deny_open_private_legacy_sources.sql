begin;
set local lock_timeout='3s';

create or replace function legal_brain.source_actor(o uuid,e uuid,doc uuid)
returns boolean language sql stable security definer set search_path=pg_catalog as $$
  select exists(select 1 from legal_brain.knowledge_sources s
    join legal_brain.knowledge_connectors c on c.id=s.connector_id
    join legal_brain.knowledge_source_acl acl using(connector_id,external_id)
    join legal_brain.knowledge_principals p using(connector_id,external_principal)
    where (s.org_id,s.entity_id,s.document_id)=(o,e,doc) and s.state='ready'
      and (acl.expires_at is null or acl.expires_at>statement_timestamp()) and p.user_id=legal_brain.actor()
      -- The open-access profile is shared by unsigned visitors. An ACL can
      -- never make a private reviewed legacy group visible to that identity.
      and not (
        c.provider='legacy_archive'
        and exists(select from legal_brain.profiles f where f.id=p.user_id
                   and (f.issuer,f.subject)=('legal-brain-open','open'))
        and exists(select from legal_brain.legacy_corpus_group_members g
                   where (g.connector_id,g.external_id)=(s.connector_id,s.external_id)
                     and g.classification in ('internal_reference','confidential_case'))
      )
      and case
        when c.state in ('fixture','active') then s.permission_checked_at>statement_timestamp()-interval '15 minutes'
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

commit;
