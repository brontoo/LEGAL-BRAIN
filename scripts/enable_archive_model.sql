-- Enable the drafting archive for the open assistant
-- ============================================================================
-- Run once in the Supabase SQL editor (project owner). Idempotent for the
-- connector/ownership part; each run approves any not-yet-approved groups.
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
  evaluation_org    constant uuid := 'e8c74d75-008a-4d6e-bec8-245de43a6c56';
  evaluation_entity constant uuid := 'd27318de-488b-4f20-b4b2-c607fad76b22';
  model_name        constant text := 'gemini-3.8-flash';
  open_profile uuid;
  connector uuid;
  family text;
  grp record;
  digests text[];
  approved int := 0;
  already int := 0;
  skipped int := 0;
begin
  select id into open_profile
    from legal_brain.profiles
   where issuer = 'legal-brain-open' and subject = 'open';
  if open_profile is null then
    raise exception 'Open profile is missing; run scripts/open_access.sql first.';
  end if;

  select id into connector
    from legal_brain.knowledge_connectors
   where org_id = evaluation_org and entity_id = evaluation_entity
     and provider = 'legacy_archive'
   limit 1;

  if connector is null then
    insert into legal_brain.knowledge_connectors
      (id, org_id, entity_id, operator_id, sync_login, label, provider, state)
    values
      (gen_random_uuid(), evaluation_org, evaluation_entity, open_profile,
       'legal_brain_sync', 'Reviewed legal archive', 'legacy_archive', 'disconnected')
    returning id into connector;
  end if;

  foreach family in array array['legal_drafts','legal_contracts','legal_notices','legal_poa']
  loop
    insert into legal_brain.owned_archive_ownership (family, connector, ownership_ref)
    values (family, connector, 'owner-enrolled drafting archive')
    on conflict (family) do nothing;

    insert into legal_brain.owned_archive_grants (connector, reader, family, authorization_ref)
    values (connector, open_profile, family, 'open workspace')
    on conflict do nothing;

    insert into legal_brain.knowledge_principals
      (connector_id, org_id, entity_id, external_principal, user_id)
    values (connector, evaluation_org, evaluation_entity, open_profile::text, open_profile)
    on conflict do nothing;
  end loop;

  for grp in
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
         where a.connector = connector and a.family = grp.tbl and a.locator = grp.locator
           and a.revoked_at is null and a.expires_at > statement_timestamp()
      ) then
        already := already + 1;
        continue;
      end if;

      select array_agg(d order by n) into digests
        from (
          select u.id, u.n,
                 (select r.source_digest
                    from legal_brain.legacy_corpus_record(grp.tbl, u.id) r
                   limit 1) as d
            from unnest(grp.ids) with ordinality as u(id, n)
        ) rows;

      if digests is null or array_position(digests, null) is not null then
        skipped := skipped + 1;
        continue;
      end if;

      perform legal_brain.approve_archive_model(
        connector, grp.tbl, open_profile, grp.ids, digests,
        'drafting_precedent', null, 'owner-approved drafting archive',
        model_name, statement_timestamp() + interval '365 days');
      approved := approved + 1;
    exception when others then
      skipped := skipped + 1;
    end;
  end loop;

  raise notice 'connector=% approved=% already=% skipped=%', connector, approved, already, skipped;
end
$enable$;

commit;
