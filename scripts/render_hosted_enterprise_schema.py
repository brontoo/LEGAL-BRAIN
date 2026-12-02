"""Render the reviewed Phase 3B–4D candidate for offline reconciliation."""

import sys
from hashlib import sha256
from pathlib import Path


MIGRATIONS = (
    ("phase3b_enterprise.sql", "107e3897d604a33753ee10e5793eba55615241686b89b365151e93aad167c753"),
    ("phase3c_knowledge.sql", "e52e9b08d869147b9e2d388e9dd36ac0c125b4c2b40167cc31344e4b0c0ac5f2"),
    ("phase3d_studio.sql", "1373c116d2c02eb7810513475bc5eb5d9ebfb59ad73f354405f9f6e638220f4f"),
    ("phase4a_contracts.sql", "0087558ccfa2f113b72bca3d0a6f575f541ab1cfa59ecf38b276dfb79ca8413e"),
    ("phase4b_litigation.sql", "c27db3aae9b8c6237d8850d4b1e1b575a4feb668d901fa9c8dd88d303ff9f19d"),
    ("phase4c_mail.sql", "28a44f0e17347d48dc384f9993d12f8c33bb6bd67dcc50b97d37c5a52a37f7d1"),
    ("phase4d_workpapers_governance.sql", "505250aa2c128566bf6c893f705f02015332be393e8d2a9c65a69b310540a625"),
)
LEGACY_QUARANTINE = "-- Legacy records remain intact. Do not grant raw legacy surfaces to the enterprise role."
PREFLIGHT = """
do $preflight$
declare corpus_table text;
begin
  if to_regnamespace('legal_brain') is not null
     or exists (select 1 from pg_roles where rolname in
        ('legal_brain_app', 'legal_brain_worker', 'legal_brain_sync')) then
    raise exception 'Enterprise schema or roles already exist. Reconcile before applying.';
  end if;
  if not exists (
    select 1 from pg_extension e join pg_namespace n on n.oid=e.extnamespace
    where e.extname='vector' and n.nspname='public'
  ) then
    raise exception 'Expected the existing pgvector extension in public.';
  end if;
  foreach corpus_table in array array[
    'legal_documents','legal_drafts','legal_contracts','legal_notices','legal_poa'
  ] loop
    if not exists (
      select 1 from pg_attribute a
      where a.attrelid=to_regclass(format('public.%I', corpus_table))
        and a.attname='embedding' and not a.attisdropped
        and a.atttypid='public.vector'::regtype and a.atttypmod=1024
    ) then
      raise exception 'Expected an existing vector(1024) corpus column on %.', corpus_table;
    end if;
  end loop;
end
$preflight$;
"""
PRIVATE_GRANTS = """
revoke all on schema legal_brain from public, anon, authenticated, service_role;
revoke all on all tables in schema legal_brain from public, anon, authenticated, service_role;
revoke all on all sequences in schema legal_brain from public, anon, authenticated, service_role;
revoke execute on all functions in schema legal_brain from public, anon, authenticated, service_role;
"""


def render():
    root = Path(__file__).resolve().parents[1]
    statements = [
        "-- Candidate only. Verify recovery, dependencies and approval before hosted application.",
        "begin;",
        "set local lock_timeout = '3s';",
        "set local statement_timeout = '30s';",
        PREFLIGHT.strip(),
    ]
    for name, expected in MIGRATIONS:
        source = (root / "migrations" / name).read_text(encoding="utf-8")
        if sha256(source.encode("utf-8")).hexdigest() != expected:
            raise ValueError(f"{name} changed and must be reviewed again")
        _, _, body = source.partition("begin;\n")
        body, tail = body.rsplit("\ncommit;", 1)
        if tail.strip():
            raise ValueError(f"Unexpected statements after COMMIT in {name}")
        if name == "phase3b_enterprise.sql":
            body, _ = body.split(LEGACY_QUARANTINE, 1)
            body = body.removeprefix("create extension if not exists vector;\n")
        statements.extend((f"-- {name} (SHA-256 {expected})", body.rstrip()))
    statements.extend((PRIVATE_GRANTS.strip(), "commit;"))
    return "\n\n".join(statements) + "\n"


if __name__ == "__main__":
    sys.stdout.buffer.write(render().encode("utf-8"))
