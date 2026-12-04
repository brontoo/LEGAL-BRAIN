\set ON_ERROR_STOP on
begin transaction read only;
set local statement_timeout='2min';

-- Emit only counts and fingerprints. Run on the authorized database host.
-- Compare the complete result set before and after the additive migrations.
select count(*) as legacy_draft_revisions,
       encode(sha256(convert_to(coalesce(string_agg(
         encode(sha256(convert_to(to_jsonb(d)::text,'UTF8')),'hex'),' '
         order by encode(sha256(convert_to(to_jsonb(d)::text,'UTF8')),'hex')),''),'UTF8')),'hex') as record_fingerprint
from public.draft_revisions d;

select format(
 $statement$select %1$L as table_name,count(*) as records,count(embedding) as embeddings,
  encode(sha256(convert_to(coalesce(string_agg(
   encode(sha256(convert_to((to_jsonb(t)-'embedding')::text,'UTF8')
      ||coalesce(sha256(public.vector_send(embedding)),''::bytea)),'hex'),' ' order by id),''),'UTF8')),'hex') as rows_fingerprint
  from public.%2$I t$statement$,name,name)
from unnest(array['legal_documents','legal_drafts','legal_contracts','legal_notices','legal_poa']) as x(name)
\gexec

select c.relname as indexed_table,i.relname,indexes.indisvalid,indexes.indisready,
       md5(pg_get_indexdef(i.oid)) as definition_fingerprint
from pg_index indexes join pg_class c on c.oid=indexes.indrelid
join pg_class i on i.oid=indexes.indexrelid join pg_am am on am.oid=i.relam
join pg_namespace n on n.oid=c.relnamespace
where n.nspname='public' and am.amname='hnsw' order by c.relname,i.relname;

select role as grantee,resource,
       has_table_privilege(role,format('public.%I',resource),'SELECT') as raw_select_available
from unnest(array['anon','authenticated','legal_brain_app','legal_brain_worker']) as r(role)
cross join unnest(array['legal_documents','legal_drafts','legal_contracts','legal_notices','legal_poa','draft_revisions']) as t(resource)
order by role,resource;
rollback;
