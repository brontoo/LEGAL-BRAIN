-- Run with psql as an authorized operator after the owner creates a confirmed
-- Supabase Auth user and sets their own credential. Pass owner_auth_id,
-- owner_name and auth_issuer as psql variables. This grants the advisor role
-- in the evaluation organization only.
\set ON_ERROR_STOP on
begin read write;
set local lock_timeout='3s';
set local search_path=pg_catalog,pg_temp;
select pg_advisory_xact_lock(hashtextextended('legal_brain_evaluation_owner',0));

create temporary table owner_request (auth_id uuid, display_name text, issuer text) on commit drop;
insert into owner_request values (:'owner_auth_id', :'owner_name', :'auth_issuer');

do $activate$
declare
  request owner_request%rowtype;
  evaluation_org constant uuid := 'e8c74d75-008a-4d6e-bec8-245de43a6c56';
  evaluation_entity constant uuid := 'd27318de-488b-4f20-b4b2-c607fad76b22';
  profile_id uuid;
begin
  select * into strict request from owner_request;
  if request.issuer !~ '^https://[a-z0-9]{20}\.supabase\.co/auth/v1$'
     or length(btrim(request.display_name)) not between 1 and 160
     or not exists (select 1 from auth.users u
                  where u.id=request.auth_id and u.email_confirmed_at is not null) then
    raise exception 'A confirmed owner Auth user, name and exact HTTPS issuer are required.';
  end if;

  select p.id into profile_id from legal_brain.profiles p
   where (p.issuer,p.subject)=(request.issuer,request.auth_id::text) and p.enabled;
  if exists(select 1 from legal_brain.organizations where id=evaluation_org)
     and not exists(select 1 from legal_brain.memberships
                    where org_id=evaluation_org and user_id=profile_id
                      and active and role_id='advisor') then
    raise exception 'The evaluation organization already has a different owner or inactive membership.';
  end if;

  if profile_id is null then
    insert into legal_brain.profiles(issuer,subject,display_name)
      values(request.issuer,request.auth_id::text,btrim(request.display_name))
      returning id into profile_id;
  end if;
  insert into legal_brain.organizations(id,name) values(evaluation_org,'LEGAL BRAIN Evaluation')
    on conflict(id) do nothing;
  insert into legal_brain.entities(org_id,id,name) values(evaluation_org,evaluation_entity,'Evaluation Entity')
    on conflict(org_id,id) do nothing;
  insert into legal_brain.memberships(org_id,user_id,role_id) values(evaluation_org,profile_id,'advisor')
    on conflict(org_id,user_id) do nothing;
  insert into legal_brain.entity_grants(org_id,entity_id,user_id)
    values(evaluation_org,evaluation_entity,profile_id)
    on conflict(org_id,entity_id,user_id) do nothing;
end
$activate$;
commit;
