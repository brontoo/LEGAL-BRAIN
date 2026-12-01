"""One fixture synchronization pass against a private disposable Unix-socket database."""

import argparse
import json
import os
from pathlib import Path
from uuid import UUID

from .fixture import archive
from .sync import Synchronizer


def main():
    import psycopg
    from psycopg.conninfo import conninfo_to_dict
    from psycopg.rows import dict_row

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--connector", type=UUID, required=True)
    parser.add_argument("--reconcile", action="store_true")
    parser.add_argument("--e5-model", type=Path)
    parser.add_argument("--e5-weights-sha256")
    args = parser.parse_args()
    dsn = os.environ["LEGAL_BRAIN_SYNC_DATABASE_URL"]
    config = conninfo_to_dict(dsn)
    host = Path(config.get("host", ""))
    if host.parent != Path("/tmp") or not host.name.startswith("legal-phase3"):
        parser.error("A private disposable Phase 3 Unix-socket database is required")
    if config.get("hostaddr") or not (host / f".s.PGSQL.{config.get('port', 5432)}").is_socket():
        parser.error("The disposable Unix socket was not found")
    with psycopg.connect(dsn, autocommit=True, row_factory=dict_row, connect_timeout=3) as conn:
        if not conn.execute("""
            select inet_server_addr() is null and not r.rolsuper and not r.rolbypassrls and not r.rolcreaterole
              and not pg_has_role(r.oid,n.nspowner,'MEMBER') as restricted
            from pg_roles r cross join pg_namespace n where r.rolname=session_user and n.nspname='legal_brain'
        """).fetchone()["restricted"]:
            parser.error("The synchronization role must be restricted")
        conn.execute("set role legal_brain_sync")
        conn.execute("set statement_timeout='8s'")
        encoder = None
        if args.e5_model or args.e5_weights_sha256:
            from .embedding import local_e5_encoder

            if not args.e5_model or not args.e5_weights_sha256:
                parser.error("Both the local E5 directory and a weights digest are required")
            encoder = local_e5_encoder(args.e5_model, args.e5_weights_sha256)
        result = Synchronizer(conn, archive(), args.connector, fixture_encoder=encoder).run(reconcile=args.reconcile)
        print(json.dumps(result))


if __name__ == "__main__":
    main()
