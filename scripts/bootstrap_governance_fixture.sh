#!/usr/bin/env bash
# Provision a fresh, loopback-free PostgreSQL/pgvector fixture. No external DSN is accepted.
set -euo pipefail

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s /absolute/path/to/postgresql/bin\n' "$0" >&2
    exit 2
fi
pgbin=$(realpath "$1")
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
for command in initdb pg_ctl psql; do
    [ -x "$pgbin/$command" ] || { printf 'Missing PostgreSQL command %s\n' "$command" >&2; exit 2; }
done
socket=$(mktemp -d /tmp/legal-phase3b-phase4d.XXXXXX)
stop_on_failure() {
    "$pgbin/pg_ctl" -D "$socket/data" -m fast -w stop >/dev/null 2>&1 || true
    printf 'Fixture setup failed. See %s\n' "$socket" >&2
}
trap stop_on_failure ERR
"$pgbin/initdb" --no-locale --encoding=UTF8 --auth-local=trust --auth-host=reject --username=agent -D "$socket/data" >"$socket/init.log"
"$pgbin/pg_ctl" -D "$socket/data" -l "$socket/server.log" -o "-c listen_addresses='' -k $socket -p 55439" -w start >&2
psql=("$pgbin/psql" -X -U agent -h "$socket" -p 55439 postgres -v ON_ERROR_STOP=1)
"${psql[@]}" -c 'create role anon; create role authenticated; create role service_role bypassrls;' >"$socket/migrations.log"
"${psql[@]}" -f "$repo/schema.sql" \
    -f "$repo/migrations/phase2a_hybrid_retrieval.sql" -f "$repo/migrations/phase3b_enterprise.sql" \
    -f "$repo/migrations/phase3c_knowledge.sql" -f "$repo/migrations/phase3d_studio.sql" \
    -f "$repo/migrations/phase4a_contracts.sql" -f "$repo/migrations/phase4b_litigation.sql" -f "$repo/migrations/phase4c_mail.sql" -f "$repo/migrations/phase4d_workpapers_governance.sql" \
    >>"$socket/migrations.log" 2>&1
"${psql[@]}" -c 'create role phase3b_runtime login noinherit; create role phase3b_worker login noinherit;
    create role phase3c_sync login noinherit; grant legal_brain_app to phase3b_runtime;
    grant legal_brain_worker to phase3b_worker; grant legal_brain_sync to phase3c_sync;' >>"$socket/migrations.log"
test "$("${psql[@]}" -Atc 'select inet_server_addr() is null')" = t
printf '%s\n' "$socket"
