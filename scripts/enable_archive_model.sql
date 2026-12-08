-- Enable the drafting archive for the open assistant
-- ============================================================================
-- Run once in the Supabase SQL editor (project owner). Idempotent for the
-- connector/ownership part; each run approves any not-yet-approved groups.
--
-- NOTE: every PL/pgSQL variable is prefixed v_ on purpose. Unprefixed names
-- such as `family` or `connector` collide with column names inside INSERT
-- statements and raise 42702 (ambiguous column reference).
--
-- What it does
--   1. Ensures one legacy_archive connector for the evaluation org/entity.
--   2. Enrols the four drafting families (drafts, contracts, notices, POA)
--      as owned archive material and grants the open profile read access.
--   3. Approves every document group as `drafting_precedent` for the Gemini
--      model, so the agent can retrieve your own precedents as drafting style.
--
-- What it deliberately does NOT do
--   - No legislation approval: that classification requires a genuine HTTPS
--     authority reference per instrument, which the ingested corpus does not
--     carry. Approving it without one would fabricate provenance.
--   - No chunk publication into knowledge_chunks: legacy chunks are excluded
--     from model context by design (they keep their legacy_locator).
-- ============================================================================
begin;
set local statement_timeout = '0';

do $enable$
declare
  v_org      constant uuid := 'e8c74d75-008a-4d6e-bec8-245de43a6c56';
  v_entity   constant uuid := 'd27318de-488b-4f20-b4b2-c607fad76b22';
  v_model    constant text := 'gemini-3.8-flash';
  v_profile  uuid;
  v_conn     uuid;
  v_fam      text;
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

  select c.id into v_conn
    from legal_brain.knowledge_connectors c
   where c.org_id = v_org and c.entity_id = v_entity
     and c.provider = 'legacy_archive'
   limit 1;

  if v_conn is null then
    insert into legal_brain.knowledge_connectors
      (id, org_id, entity_id, operator_id, sync_login, label, provider, state)
    values
      (gen_random_uuid(), v_org, v_entity, v_profile,
       'legal_brain_sync', 'Reviewed legal archive', 'legacy_archive', 'disconnected')
    returning id into v_conn;
  end if;

  foreach v_fam in array array['legal_drafts','legal_contracts','legal_notices','legal_poa']
  loop
    insert into legal_brain.owned_archive_ownership (family, connector, ownership_ref)
    values (v_fam, v_conn, 'owner-enrolled drafting archive')
    on conflict (family) do nothing;

    insert into legal_brain.owned_archive_grants (connector, reader, family, authorization_ref)
    values (v_conn, v_profile, v_fam, 'open workspace')
    on conflict do nothing;

    insert into legal_brain.knowledge_principals
      (connector_id, org_id, entity_id, external_principal, user_id)
    values (v_conn, v_org, v_entity, v_profile::text, v_profile)
    on conflict do nothing;
  end loop;

  for v_group in
    select tbl, title, locator, ids
      from (
        select 'legal_drafts'::text as tbl, document_name as title,
               coalesce(nullif(btrim(source_file),''), nullif(btrim(metadata->>'source_file'),'')) as locator,
               array_agg(id order by id) as ids
          from public.legal_drafts
         group by document_name, coalesce(nullif(btrim(source_file),''), nullif(btrim(metadata->>'source_file'),''))
        union all
        select 'legal_contracts', document_name,
               coalesce(nullif(btrim(source_file),''), nullif(btrim(metadata->>'source_file'),'')),
               array_agg(id order by id)
          from public.legal_contracts
         group by document_name, coalesce(nullif(btrim(source_file),''), nullif(btrim(metadata->>'source_file'),''))
        union all
        select 'legal_notices', document_name,
               coalesce(nullif(btrim(source_file),''), nullif(btrim(metadata->>'source_file'),'')),
               array_agg(id order by id)
          from public.legal_notices
         group by document_name, coalesce(nullif(btrim(source_file),''), nullif(btrim(metadata->>'source_file'),''))
        union all
        select 'legal_poa', document_name,
               coalesce(nullif(btrim(source_file),''), nullif(btrim(metadata->>'source_file'),'')),
               array_agg(id order by id)
          from public.legal_poa
         group by document_name, coalesce(nullif(btrim(source_file),''), nullif(btrim(metadata->>'source_file'),''))
      ) groups
     where locator is not null
       and array_length(ids, 1) between 1 and 1000
     order by tbl, title
  loop
    begin
      if exists (
        select 1 from legal_brain.archive_model_approvals a
         where a.connector = v_conn and a.family = v_group.tbl and a.locator = v_group.locator
           and a.revoked_at is null and a.expires_at > statement_timestamp()
      ) then
        v_already := v_already + 1;
        continue;
      end if;

      select array_agg(d order by n) into v_digests
        from (
          select u.id, u.n,
                 (select r.source_digest
                    from legal_brain.legacy_corpus_record(v_group.tbl, u.id) r
                   limit 1) as d
            from unnest(v_group.ids) with ordinality as u(id, n)
        ) src;

      if v_digests is null or array_position(v_digests, null) is not null then
        v_skipped := v_skipped + 1;
        continue;
      end if;

      perform legal_brain.approve_archive_model(
        v_conn, v_group.tbl, v_profile, v_group.ids, v_digests,
        'drafting_precedent', null, 'owner-approved drafting archive',
        v_model, statement_timestamp() + interval '365 days');
      v_approved := v_approved + 1;
    exception when others then
      v_skipped := v_skipped + 1;
    end;
  end loop;

  raise notice 'connector=% approved=% already=% skipped=%', v_conn, v_approved, v_already, v_skipped;
end
$enable$;

commit;
