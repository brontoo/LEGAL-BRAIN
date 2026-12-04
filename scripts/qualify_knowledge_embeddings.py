"""Opt-in read-only replay of reviewed legacy chunks on the authorized host.

This process never emits source text, embeddings, credentials or identifiers.
An operator must review the resulting aggregate and corpus coverage separately.
"""

import argparse
import json
import math
import os
from statistics import mean
from uuid import UUID

from psycopg.conninfo import make_conninfo

from enterprise.database import Database, Scope
from enterprise.identity import token_digest
from knowledge.intelligence import check_vector, load_encoder, pinned_manifest


def measure(stored, replayed, minimum=0.995):
    if len(stored)!=len(replayed):
        raise ValueError("unequal_comparison_samples")
    scores = []
    rejected = 0
    for old,new in zip(stored,replayed,strict=True):
        try:
            check_vector(old)
            check_vector(new)
        except ValueError:
            rejected += 1
            continue
        scores.append(min(1.0,math.fsum(a*b for a,b in zip(old,new,strict=True))))
    return {"samples":len(stored),"normalization_rejected":rejected,"threshold":minimum,
            "mean_cosine":round(mean(scores),6) if scores else None,
            "minimum_cosine":round(min(scores),6) if scores else None,
            "meets_sample_gate":len(scores)>=8 and not rejected and all(s>=minimum for s in scores)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorized-host",action="store_true")
    parser.add_argument("--org",type=UUID,required=True)
    parser.add_argument("--entity",type=UUID,required=True)
    parser.add_argument("--version",type=UUID,action="append",required=True)
    args=parser.parse_args()
    if not args.authorized_host or not 1<=len(args.version)<=8:
        parser.error("An authorized host and 1 to 8 approved versions are required")
    if os.environ.get("CODEX_CLOUD") or os.environ.get("CODEX_CLOUD_ENVIRONMENT_ID") or os.path.exists("/etc/codex/network-policy.json"):
        parser.error("Run corpus replay outside Codex Cloud")
    config=pinned_manifest()
    if not config:
        parser.error("Configure and verify a pinned local snapshot")
    dsn=make_conninfo(os.environ["LEGAL_BRAIN_DATABASE_URL"],options="-c default_transaction_read_only=on")
    scope=Scope(args.org,args.entity)
    digest=token_digest(os.environ["LEGAL_BRAIN_COMPATIBILITY_SESSION"])
    store=Database(dsn)
    with store.transaction(digest,scope) as conn:
        if store.authorize(conn,scope,"archive.search") is None:
            raise PermissionError("archive access required")
        rows=conn.execute("""select id,chunk_content,embedding::text as embedding from legal_brain.knowledge_chunks
            where version_id=any(%s::uuid[]) and embedding_profile='legacy-model-unverified'
              and metadata#>'{phase3c,legacy_locator}' is not null and embedding is not null
            order by version_id,chunk_index limit 24""",(args.version,)).fetchall()
    if not rows:
        raise ValueError("no_authorized_sample")
    model=load_encoder(*config)
    replay=model.encode(["passage: "+r["chunk_content"] for r in rows],batch_size=4,
                        normalize_embeddings=True,show_progress_bar=False).tolist()
    with store.transaction(digest,scope) as conn:
        from enterprise.database import Access

        if store.authorize(conn,scope,"archive.search") is None or not Access.check_sources(conn,[r["id"] for r in rows]):
            raise PermissionError("source access changed")
    print(json.dumps(measure([json.loads(r["embedding"]) for r in rows],replay)|{
        "manifest_digest":config[1],"status":"sample_only_no_activation"}))


if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        # Provider libraries may put credentials or document fragments in exception messages.
        raise SystemExit(f"Compatibility replay failed ({type(exc).__name__}).") from None
