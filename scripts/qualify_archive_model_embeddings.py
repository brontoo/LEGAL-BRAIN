"""Replay every member of one approved original collection on a private authorized host."""

import argparse
import json
import math
import os
from pathlib import Path
from uuid import UUID

from knowledge.intelligence import check_vector, load_encoder, pinned_manifest


def main():
    import psycopg
    from psycopg.conninfo import conninfo_to_dict
    from psycopg.rows import dict_row

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approval", type=UUID)
    parser.add_argument("--activate", action="store_true")
    args = parser.parse_args()
    dsn = os.environ["LEGAL_BRAIN_MIGRATION_DSN"]
    if (conninfo_to_dict(dsn).get("sslmode") != "verify-full"
            or Path("/etc/codex/network-policy.json").exists()
            or os.environ.get("CODEX_CLOUD")):
        raise ValueError("authorized_host_and_verified_database_tls_required")
    config = pinned_manifest()
    if config is None:
        raise ValueError("pinned_e5_snapshot_required")
    model = load_encoder(*config)
    with psycopg.connect(dsn, row_factory=dict_row) as conn:
        if not args.activate:
            conn.execute("set transaction read only")
        rows = conn.execute("""
            select m.id,m.digest,r.source_digest,r.body,r.embedding::text as embedding
            from legal_brain.archive_model_members m join legal_brain.archive_model_approvals a on a.id=m.approval
            left join lateral legal_brain.legacy_corpus_record(a.family,m.source_id) r on true
            where a.id=%s and a.revoked_at is null and a.expires_at>statement_timestamp()
            order by m.id
        """, (args.approval,)).fetchall()
        scores = []
        for offset in range(0, len(rows), 4):
            batch = rows[offset:offset + 4]
            if any(not row["embedding"] or row["digest"] != row["source_digest"] for row in batch):
                raise ValueError("original_changed_or_missing_embedding")
            vectors = model.encode(["passage: " + row["body"] for row in batch], batch_size=4,
                                   normalize_embeddings=True, show_progress_bar=False).tolist()
            for row, vector in zip(batch, vectors, strict=True):
                old = check_vector(json.loads(row["embedding"]))
                scores.append(min(1.0, math.fsum(a * b for a, b in zip(old, check_vector(vector), strict=True))))
        qualified = bool(scores) and min(scores) >= 0.995
        if qualified and args.activate:
            conn.execute("""
                update legal_brain.archive_model_members m set qualified_manifest=%s
                where m.approval=%s and exists (select from legal_brain.archive_model_approvals a
                  where a.id=m.approval and a.revoked_at is null and a.expires_at>statement_timestamp())
            """, (config[1], args.approval))
        print(json.dumps({"rows_replayed": len(scores), "manifest": config[1], "compatible": qualified,
                          "minimum_cosine": round(min(scores), 6) if scores else None,
                          "activation_requested": args.activate}))
    return int(not qualified)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        raise SystemExit(f"Original vector qualification failed ({type(exc).__name__}).") from None
