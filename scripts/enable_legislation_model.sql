-- Approve the federal legislation family for model retrieval
-- ============================================================================
-- Run once in the Supabase SQL editor (project owner). Idempotent: re-running
-- only approves groups that are not yet approved, and reports a summary notice.
--
-- Provenance decision (recorded, not implied):
--   legal_reference  = https://uaelegislation.gov.ae/ar
--   authorization_ref = 'official portal reference, not an article deep link'
--
-- The official portals use opaque numeric ids, so a per-law deep link cannot be
-- derived from the corpus. This approves the family against the official portal
-- itself and records that fact; replace individual laws later with their exact
-- links by re-approving the affected group.
--
-- All variables are v_-prefixed: unprefixed names collide with column names.
-- ============================================================================
begin;
set local statement_timeout = '0';

do $enable$
declare
  v_org      constant uuid := 'e8c74d75-008a-4d6e-bec8-245de43a6c56';
  v_entity   constant uuid := 'd27318de-488b-4f20-b4b2-c607fad76b22';
  v_model    constant text := 'gemini-3.8-flash';
  v_ref      constant text := 'https://uaelegislation.gov.ae/ar';
  v_profile  uuid;
  v_conn     uuid;
  v_owner    uuid;
  v_group    record;
  v_digests  text[];
  v_approved int := 0;
  v_already  int := 0;
  v_skipped  int := 0;
begin
  select p.id into v_profile
    from legal_brain.profiles p
   where p.issuer = 'legal-brain-open' and p.subject = 'open';
  if v_profile is null then
    raise exception 'Open profile is missing; run scripts/open_access.sql first.';
  end if;

  -- Prefer the connector that already owns the family, then any legacy
  -- connector for this scope, then create one.
  select a.connector into v_owner
    from legal_brain.owned_archive_ownership a
   where a.family = 'legal_documents';

  if v_owner is not null then
    v_conn := v_owner;
  else
    select c.id into v_conn
      from legal_brain.knowledge_connectors c
     where c.org_id = v_org and c.entity_id = v_entity and c.provider = 'legacy_archive'
     limit 1;
  end if;

  if v_conn is null then
    insert into legal_brain.knowledge_connectors
      (id, org_id, entity_id, operator_id, sync_login, label, provider, state)
    values
      (gen_random_uuid(), v_org, v_entity, v_profile,
       'legal_brain_sync', 'Reviewed legal archive', 'legacy_archive', 'disconnected')
    returning id into v_conn;
  end if;

  insert into legal_brain.owned_archive_ownership (family, connector, ownership_ref)
  values ('legal_documents', v_conn, 'owner-enrolled federal legislation')
  on conflict (family) do nothing;

  select a.connector into v_owner
    from legal_brain.owned_archive_ownership a
   where a.family = 'legal_documents';
  if v_owner is distinct from v_conn then
    raise exception 'legal_documents is owned by connector %, not %', v_owner, v_conn;
  end if;

  insert into legal_brain.owned_archive_grants (connector, reader, family, authorization_ref)
  values (v_conn, v_profile, 'legal_documents', 'open workspace')
  on conflict do nothing;

  insert into legal_brain.knowledge_principals
    (connector_id, org_id, entity_id, external_principal, user_id)
  values (v_conn, v_org, v_entity, v_profile::text, v_profile)
  on conflict do nothing;

  for v_group in
    select document_name as title,
           coalesce(nullif(btrim(source_file),''), nullif(btrim(metadata->>'source_file'),'')) as locator,
           array_agg(id order by id) as ids
      from public.legal_documents
     where document_type = 'تشريع اتحادي'
     group by document_name,
              coalesce(nullif(btrim(source_file),''), nullif(btrim(metadata->>'source_file'),''))
    having coalesce(nullif(btrim(source_file),''), nullif(btrim(metadata->>'source_file'),'')) is not null
       and array_length(array_agg(id), 1) between 1 and 1000
     order by 1
  loop
    begin
      if exists (
        select 1 from legal_brain.archive_model_approvals a
         where a.connector = v_conn and a.family = 'legal_documents' and a.locator = v_group.locator
           and a.revoked_at is null and a.expires_at > statement_timestamp()
      ) then
        v_already := v_already + 1;
        continue;
      end if;

      select array_agg(d order by n) into v_digests
        from (
          select u.id, u.n,
                 (select r.source_digest
                    from legal_brain.legacy_corpus_record('legal_documents', u.id) r
                   limit 1) as d
            from unnest(v_group.ids) with ordinality as u(id, n)
        ) src;

      if v_digests is null or array_position(v_digests, null) is not null then
        v_skipped := v_skipped + 1;
        continue;
      end if;

      perform legal_brain.approve_archive_model(
        v_conn, 'legal_documents', v_profile, v_group.ids, v_digests,
        'official_legislation', v_ref,
        'official portal reference, not an article deep link',
        v_model, statement_timestamp() + interval '365 days');
      v_approved := v_approved + 1;
    exception when others then
      v_skipped := v_skipped + 1;
    end;
  end loop;

  raise notice 'legislation connector=% approved=% already=% skipped=%',
    v_conn, v_approved, v_already, v_skipped;
end
$enable$;

commit;
