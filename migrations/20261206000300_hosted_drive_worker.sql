begin;
set local lock_timeout='3s';

alter table legal_brain.knowledge_connectors drop constraint knowledge_connectors_state_check;
alter table legal_brain.knowledge_connectors add constraint knowledge_connectors_state_check
  check (state in ('fixture','disconnected') or (state='active' and provider='google_drive'));

create function legal_brain.guard_sync_activation()
returns trigger language plpgsql set search_path=pg_catalog as $$
begin
  if old.provider='google_drive' and new.state is distinct from old.state and new.state<>'disconnected'
      and session_user=old.sync_login then
    raise insufficient_privilege;
  end if;
  return new;
end $$;
revoke execute on function legal_brain.guard_sync_activation() from public;
create trigger guard_sync_activation before update of state on legal_brain.knowledge_connectors
  for each row execute function legal_brain.guard_sync_activation();

alter policy sync_connectors on legal_brain.knowledge_connectors
  using (sync_login=session_user and provider in ('fixture','google_drive'))
  with check (sync_login=session_user and provider in ('fixture','google_drive'));

create or replace function legal_brain.sync_connector(c uuid)
returns boolean language sql stable security definer set search_path=pg_catalog as $$
 select exists(select from legal_brain.knowledge_connectors
   where id=c and sync_login=session_user and state in ('fixture','active'))
$$;
create or replace function legal_brain.sync_entity(o uuid,e uuid)
returns boolean language sql stable security definer set search_path=pg_catalog as $$
 select exists(select from legal_brain.knowledge_connectors
   where (org_id,entity_id)=(o,e) and sync_login=session_user and state in ('fixture','active'))
$$;
create or replace function legal_brain.sync_document(o uuid,e uuid,doc uuid)
returns boolean language sql stable security definer set search_path=pg_catalog as $$
 select exists(select from legal_brain.knowledge_sources s join legal_brain.knowledge_connectors c on c.id=s.connector_id
   where (s.org_id,s.entity_id,s.document_id)=(o,e,doc) and c.sync_login=session_user
     and c.state in ('fixture','active'))
$$;
create or replace function legal_brain.source_actor(o uuid,e uuid,doc uuid)
returns boolean language sql stable security definer set search_path=pg_catalog as $$
  select exists(select 1 from legal_brain.knowledge_sources s
    join legal_brain.knowledge_connectors c on c.id=s.connector_id
    join legal_brain.knowledge_source_acl acl using(connector_id,external_id)
    join legal_brain.knowledge_principals p using(connector_id,external_principal)
    where (s.org_id,s.entity_id,s.document_id)=(o,e,doc) and s.state='ready'
      and (acl.expires_at is null or acl.expires_at>statement_timestamp()) and p.user_id=legal_brain.actor()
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

create or replace function legal_brain.sync_summary(o uuid) returns table(connector uuid,label text,state text,last_sync timestamptz,
 pending bigint,ready bigint,quarantined bigint)
language sql stable security definer set search_path=pg_catalog as $$
 select c.id,c.label,c.state,c.last_sync_at,
 (select count(*) from legal_brain.knowledge_work w where w.connector_id=c.id and w.attempts<3),
 (select count(*) from legal_brain.knowledge_sources s where s.connector_id=c.id and s.state='ready'
  and s.permission_checked_at>statement_timestamp()-interval '15 minutes' and c.state in ('fixture','active')),
 (select count(*) from legal_brain.knowledge_sources s where s.connector_id=c.id and s.state<>'ready')
 from legal_brain.knowledge_connectors c where c.org_id=o and legal_brain.allowed(o,null,null,'knowledge.admin')
$$;
commit;
