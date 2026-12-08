-- Open-access provisioning (run once, as the project owner, in the Supabase SQL editor)
-- ============================================================================
-- Creates the hidden service identity used by POST /enterprise/open-session.
-- Visitors never see it: the gateway mints a short-lived session for it, so the
-- workspace opens without a sign-in screen.
--
-- The identity has the advisor role in the evaluation organization only.
-- Re-run is safe (idempotent). To revoke open access, set the profile's
-- enabled=false and remove LEGAL_BRAIN_OPEN_* from the backend.
-- ============================================================================
begin;
set local lock_timeout = '3s';

do $open$
declare
  evaluation_org    constant uuid := 'e8c74d75-008a-4d6e-bec8-245de43a6c56';
  evaluation_entity constant uuid := 'd27318de-488b-4f20-b4b2-c607fad76b22';
  open_profile uuid;
begin
  select p.id into open_profile
    from legal_brain.profiles p
   where p.issuer = 'legal-brain-open' and p.subject = 'open';

  if open_profile is null then
    insert into legal_brain.profiles (issuer, subject, display_name)
    values ('legal-brain-open', 'open', 'مساحة العمل المفتوحة')
    returning id into open_profile;
  end if;

  insert into legal_brain.organizations (id, name)
  values (evaluation_org, 'LEGAL BRAIN Evaluation')
  on conflict (id) do nothing;

  insert into legal_brain.entities (org_id, id, name)
  values (evaluation_org, evaluation_entity, 'Evaluation Entity')
  on conflict (org_id, id) do nothing;

  insert into legal_brain.memberships (org_id, user_id, role_id)
  values (evaluation_org, open_profile, 'advisor')
  on conflict (org_id, user_id) do nothing;

  insert into legal_brain.entity_grants (org_id, entity_id, user_id)
  values (evaluation_org, evaluation_entity, open_profile)
  on conflict (org_id, entity_id, user_id) do nothing;

  raise notice 'open-access profile ready: %', open_profile;
end
$open$;

commit;
