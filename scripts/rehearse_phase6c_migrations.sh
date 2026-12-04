#!/usr/bin/env bash
# Prove preservation against fictional records on a fresh private Unix socket.
set -euo pipefail
if [ "$#" -ne 1 ]; then
  printf 'Usage: %s /absolute/path/to/postgresql/bin\n' "$0" >&2
  exit 2
fi
pgbin=$(realpath "$1")
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
socket=$(scripts/bootstrap_governance_fixture.sh "$pgbin")
trap '"$pgbin/pg_ctl" -D "$socket/data" -m fast -w stop >/dev/null 2>&1' EXIT
psql=("$pgbin/psql" -X -U agent -h "$socket" -p 55439 postgres -v ON_ERROR_STOP=1)
"${psql[@]}" -f migrations/20261202235331_hosted_approved_corpus_bridge.sql \
  -f migrations/20261203083727_contain_legacy_corpus.sql \
  -f migrations/20261203083728_group_reviewed_legacy_corpus.sql \
  -f migrations/20261203083729_index_reviewed_legacy_search.sql >"$socket/preflight.log" 2>&1
"${psql[@]}" <<'SQL'
select format(
  'insert into public.%I(document_name,chunk_content,embedding) values
   (''Fictional preservation fixture'',''نص اصطناعي / Synthetic passage'', (''[1,''||repeat(''0,'',1022)||''0]'')::public.vector)',
  relation)
from unnest(array['legal_documents','legal_drafts','legal_contracts','legal_notices','legal_poa']) as r(relation)
\gexec
insert into public.draft_revisions(generated_text,corrected_text) values
  ('Synthetic original one','Synthetic revision one'), ('Synthetic original two','Synthetic revision two');
SQL
sha256sum -c docs/enterprise-legal-os/phase5a/migrations.sha256
"${psql[@]}" -Atf scripts/phase3c_plus_preservation.sql >"$socket/before.txt"
"${psql[@]}" -f migrations/20261204000100_knowledge_administration.sql \
  -f migrations/20261204000200_knowledge_embedding_qualification.sql \
  -f migrations/20261204000300_legal_operations.sql >"$socket/candidate.log" 2>&1
"${psql[@]}" -Atf scripts/phase3c_plus_preservation.sql >"$socket/after.txt"
diff -u "$socket/before.txt" "$socket/after.txt"
"${psql[@]}" -Atc "select count(distinct p.proname)=8 and bool_and(
    not has_function_privilege('anon',p.oid,'execute') and not has_function_privilege('authenticated',p.oid,'execute'))
  from pg_proc p join pg_namespace n on n.oid=p.pronamespace
  where n.nspname='public' and p.proname=any(array['match_legal_documents','match_legal_drafts',
    'match_legal_contracts','match_legal_notices','match_legal_poa','archive_overview','archive_chunks','archive_documents'])" |
  grep -qx t
printf 'PASS: fictional rows, vectors, two revisions, five HNSW definitions and legacy access protections preserved. Logs in %s\n' "$socket"
