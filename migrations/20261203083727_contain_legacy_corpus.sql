begin read write;
set local lock_timeout='3s';
set local search_path=pg_catalog,public,extensions;

do $contain$
declare
  table_name text;
  routine regprocedure;
  legacy_service_can_execute boolean;
  tables constant text[] := array[
    'legal_documents','legal_drafts','legal_contracts','legal_notices','legal_poa','draft_revisions'
  ];
  routines constant text[] := array[
    'archive_overview','archive_documents','archive_chunks','match_legal_documents',
    'match_legal_drafts','match_legal_contracts','match_legal_notices','match_legal_poa'
  ];
begin
  foreach table_name in array tables loop
    if to_regclass(format('public.%I',table_name)) is null then
      raise exception 'Missing expected corpus table %',table_name;
    end if;
    execute format('alter table public.%I enable row level security',table_name);
    execute format('revoke all on table public.%I from public,anon,authenticated',table_name);
    if has_table_privilege('anon',format('public.%I',table_name),'SELECT')
       or has_table_privilege('authenticated',format('public.%I',table_name),'SELECT')
       or has_any_column_privilege('anon',format('public.%I',table_name),'SELECT')
       or has_any_column_privilege('authenticated',format('public.%I',table_name),'SELECT') then
      raise exception 'Residual corpus access on %',table_name;
    end if;
  end loop;

  if (select count(*) from pg_proc where pronamespace='public'::regnamespace and proname=any(routines))<>8 then
    raise exception 'Unexpected legacy RPC signatures';
  end if;
  for routine in select oid::regprocedure from pg_proc
                 where pronamespace='public'::regnamespace and proname=any(routines)
  loop
    legacy_service_can_execute := has_function_privilege('service_role',routine::oid,'EXECUTE');
    if legacy_service_can_execute then
      execute format('grant execute on function %s to service_role',routine);
    end if;
    execute format('revoke execute on function %s from public,anon,authenticated',routine);
    if has_function_privilege('anon',routine::oid,'EXECUTE')
       or has_function_privilege('authenticated',routine::oid,'EXECUTE') then
      raise exception 'Residual RPC execution on %',routine;
    end if;
  end loop;
end
$contain$;

notify pgrst, 'reload schema';
commit;
