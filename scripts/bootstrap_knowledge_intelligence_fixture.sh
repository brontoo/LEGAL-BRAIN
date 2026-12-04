#!/usr/bin/env bash
# Prepare a fresh disposable Phase 3C+ PostgreSQL fixture. Does not accept a remote DSN.
set -euo pipefail

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s /absolute/path/to/postgresql/bin\n' "$0" >&2
    exit 2
fi

pgbin=$(realpath "$1")
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
socket=$("$root/scripts/bootstrap_governance_fixture.sh" "$pgbin")
stop_on_failure() {
    "$pgbin/pg_ctl" -D "$socket/data" -m fast -w stop >/dev/null 2>&1 || true
    printf 'Fixture migration failed. See %s/knowledge-intelligence.log\n' "$socket" >&2
}
trap stop_on_failure ERR

"$pgbin/psql" -X -U agent -h "$socket" -p 55439 postgres -v ON_ERROR_STOP=1 \
    -f "$root/migrations/20261202235331_hosted_approved_corpus_bridge.sql" \
    -f "$root/migrations/20261203083727_contain_legacy_corpus.sql" \
    -f "$root/migrations/20261203083728_group_reviewed_legacy_corpus.sql" \
    -f "$root/migrations/20261203083729_index_reviewed_legacy_search.sql" \
    -f "$root/migrations/20261204000100_knowledge_administration.sql" \
    -f "$root/migrations/20261204000200_knowledge_embedding_qualification.sql" \
    >"$socket/knowledge-intelligence.log" 2>&1
printf '%s\n' "$socket"
