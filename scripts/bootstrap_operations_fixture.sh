#!/usr/bin/env bash
# Apply Phase 5A only to a newly provisioned, Unix-socket synthetic fixture.
set -euo pipefail
if [ "$#" -ne 1 ]; then
    printf 'Usage: %s /absolute/path/to/postgresql/bin\n' "$0" >&2
    exit 2
fi
pgbin=$(realpath "$1")
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
socket=$("$root/scripts/bootstrap_knowledge_intelligence_fixture.sh" "$pgbin")
stop_on_failure() {
    "$pgbin/pg_ctl" -D "$socket/data" -m fast -w stop >/dev/null 2>&1 || true
    printf 'Phase 5A fixture migration failed. See %s/operations.log\n' "$socket" >&2
}
trap stop_on_failure ERR
"$pgbin/psql" -X -U agent -h "$socket" -p 55439 postgres -v ON_ERROR_STOP=1 \
    -f "$root/migrations/20261204000300_legal_operations.sql" >"$socket/operations.log" 2>&1
printf '%s\n' "$socket"
