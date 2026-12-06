"""Hosted read-only Drive entry point for a restricted synchronization login."""

import json
import os
from pathlib import Path
import socket
import struct
from uuid import UUID

from .provider import DriveAPI, ProviderError, connect_readonly
from .sync import Synchronizer


class ClamdScanner:
    """Send one bounded file over a private local ClamAV Unix socket."""

    def __init__(self, path):
        self.path = Path(path)
        if not self.path.is_absolute() or not self.path.is_socket():
            raise ProviderError("private_scanner_socket_required")

    def __call__(self, _mime, data):
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as stream:
                stream.settimeout(15)
                stream.connect(str(self.path))
                stream.sendall(b"zINSTREAM\0")
                for offset in range(0, len(data), 65536):
                    block = data[offset:offset + 65536]
                    stream.sendall(struct.pack("!I", len(block)) + block)
                stream.sendall(b"\0\0\0\0")
                with stream.makefile("rb") as reader:
                    return "clean" if reader.read(1024) == b"stream: OK\0" else "rejected"
        except OSError:
            return "unavailable"


def run_hosted(connector, *, reconcile=False):
    import psycopg
    from psycopg.conninfo import conninfo_to_dict
    from psycopg.rows import dict_row

    dsn = os.environ["LEGAL_BRAIN_SYNC_DATABASE_URL"]
    config = conninfo_to_dict(dsn)
    if not config.get("host") or config.get("sslmode") != "verify-full" or config.get("hostaddr"):
        raise ProviderError("verified_database_tls_required")
    credentials = Path(os.environ["LEGAL_BRAIN_DRIVE_CREDENTIALS"])
    if not credentials.is_file() or credentials.stat().st_mode & 0o077:
        raise ProviderError("private_drive_credentials_required")

    with psycopg.connect(dsn, autocommit=True, row_factory=dict_row, connect_timeout=5) as conn:
        if not conn.execute("""
            select inet_server_addr() is not null and not r.rolsuper and not r.rolbypassrls
               and not r.rolcreaterole and not r.rolcreatedb and not r.rolreplication
               and not pg_has_role(r.oid,n.nspowner,'MEMBER')
               and not pg_has_role(r.oid,'legal_brain_app','MEMBER')
               and not pg_has_role(r.oid,'legal_brain_worker','MEMBER')
               and pg_has_role(r.oid,'legal_brain_sync','MEMBER') as restricted
            from pg_roles r cross join pg_namespace n where r.rolname=session_user and n.nspname='legal_brain'
        """).fetchone()["restricted"]:
            raise ProviderError("restricted_sync_login_required")
        conn.execute("set role legal_brain_sync")
        conn.execute("set statement_timeout='12s'")
        row = conn.execute("""
            select drive_id from legal_brain.knowledge_connectors
            where id=%s and provider='google_drive' and state='active'
        """, (connector,)).fetchone()
        if row is None:
            raise ProviderError("connector_disconnected")
        scanner = ClamdScanner(os.environ["LEGAL_BRAIN_DRIVE_CLAMD_SOCKET"])
        with connect_readonly(credentials, row["drive_id"]) as service:
            return Synchronizer(conn, DriveAPI(service, row["drive_id"]), connector, scanner=scanner).run(
                reconcile=reconcile
            )


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reconcile", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(run_hosted(UUID(os.environ["LEGAL_BRAIN_DRIVE_CONNECTOR_ID"]), reconcile=args.reconcile)))
    except ProviderError as exc:
        parser.exit(1, f"Drive synchronization unavailable ({exc.reason}).\n")
    except Exception as exc:
        parser.exit(1, f"Drive synchronization failed ({type(exc).__name__}).\n")


if __name__ == "__main__":
    main()
