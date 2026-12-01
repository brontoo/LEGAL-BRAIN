"""Compare Phase 3B raw-text lexical ranking with the Phase 3C managed research query."""

import argparse
import json
import math
import statistics
import time
from pathlib import Path

from fastapi.testclient import TestClient

from enterprise.database import Scope
from enterprise.identity import token_digest
from enterprise.scoped_data import CHUNKS
from knowledge.fixture import archive
from knowledge.sync import Synchronizer
from retrieval.normalization import normalize
from retrieval.query_analysis import references
from scripts.test_knowledge_hub import INGRESS, app_fixture, sync_connection


CASES = [
    ("development", "المادة ١٢", {("fixture-law-historical","12"),("fixture-law-current","12")}),
    ("development", "fictional payment register", {("fixture-law-current","12")}),
    ("held_out", "تسجل الاجور", {("fixture-law-historical","12")}),
    ("held_out", "الطعن ٩٩/٢٠٩٩", {("fixture-judgment",None)}),
    ("held_out", "العمولة", {("fixture-judgment",None)}),
    ("held_out", "unrepresented maritime provision", set()),
]


def scored(rows, relevant):
    if not relevant:
        return {"abstained":not rows}
    unique=list(dict.fromkeys(rows))[:5]
    relevance=[int(row in relevant) for row in unique]
    return {"recall_at_5":sum(relevance)/len(relevant),
            "precision_at_5":sum(relevance)/5,
            "reciprocal_rank":next((1/i for i,hit in enumerate(relevance,1) if hit),0.0),
            "ndcg_at_5":sum(hit/math.log2(i+1) for i,hit in enumerate(relevance,1))
                        /sum(1/math.log2(i+1) for i in range(1,len(relevant)+1))}


def run():
    cli=argparse.ArgumentParser()
    cli.add_argument("--output",required=True,type=Path)
    args=cli.parse_args()
    with sync_connection() as conn:
        conf=conn.execute("""select id,org_id,entity_id from legal_brain.knowledge_connectors where state='fixture'""").fetchone()
        timing=time.perf_counter()
        Synchronizer(conn,archive(),conf["id"]).run(reconcile=True)
        reindex_ms=(time.perf_counter()-timing)*1000
        mapping={str(row["document_id"]):row["external_id"] for row in conn.execute(
            "select document_id,external_id from legal_brain.knowledge_sources where state='ready'")}
        storage=conn.execute("""select sum(v.byte_size) as bytes from legal_brain.document_versions v
          join legal_brain.knowledge_sources s on (s.org_id,s.entity_id,s.document_id,s.current_version_id)
           =(v.org_id,v.entity_id,v.document_id,v.id) where s.state='ready'""").fetchone()["bytes"]
    app,store=app_fixture()
    with TestClient(app) as client:
        signed=client.post("/enterprise/login",headers={"x-legal-brain-service":INGRESS},
            json={"email":"advisor@example.invalid","password":"synthetic-password"})
        signed.raise_for_status()
        token=signed.json()["session"]
        headers={"authorization":"Bearer "+token,"x-legal-brain-organization":str(conf["org_id"]),
                 "x-legal-brain-entity":str(conf["entity_id"])}
        from uuid import uuid4

        _, access=store.get_access(token_digest(token),Scope(conf["org_id"],conf["entity_id"]),"archive.search",uuid4())
        cases=[]
        for split,query,relevant in CASES:
            refs=[ref.value for ref in references(query) if ref.kind=="article"]
            started=time.perf_counter()
            with access.transaction() as conn:
                raw=conn.execute(CHUNKS+"""
                    select document_id,metadata->'phase3c'->>'article' as article
                    from scoped where metadata ? 'phase3c' and
                     (to_tsvector('simple',document_name||' '||chunk_content) @@ plainto_tsquery('simple',%s)
                      or metadata#>>'{retrieval_v1,article_reference}'=any(%s))
                    order by id limit 5""", (normalize(query),refs)).fetchall()
            baseline_ms=(time.perf_counter()-started)*1000
            started=time.perf_counter()
            response=client.get("/enterprise/knowledge/search",headers=headers,params={"q":query,"limit":5})
            response.raise_for_status()
            enhanced_ms=(time.perf_counter()-started)*1000
            raw_rows=[(mapping[str(row["document_id"])],row["article"]) for row in raw]
            new_rows=[(mapping[row["document_id"]],row["passage"]["article"]) for row in response.json()["rows"]]
            assert all(key!="fixture-unauthorized" for key,_ in raw_rows+new_rows)
            cases.append({"split":split,"query":query,
                          "phase3b_lexical":{"elapsed_ms":round(baseline_ms,2),**scored(raw_rows,relevant)},
                          "phase3c_lexical_exact":{"elapsed_ms":round(enhanced_ms,2),**scored(new_rows,relevant)}})
    averages={}
    for method in ("phase3b_lexical","phase3c_lexical_exact"):
        averages[method]={metric:round(statistics.mean(item[method][metric] for item in cases if metric in item[method]),4)
                          for metric in ("recall_at_5","precision_at_5","reciprocal_rank","ndcg_at_5")}
    args.output.write_text(json.dumps({"fixture_only":True,"query_count":len(cases),
        "comparison":"same row-secured corpus and original texts; Phase 3B lexical branch shape vs Phase 3C HTTP",
        "timings_comparable":False,"semantic_model":"NOT_RUN","unauthorized_hits":0,
        "current_fixture_bytes":storage,"reconcile_elapsed_ms":round(reindex_ms,2),
        "aggregate":averages,"cases":cases},indent=2,ensure_ascii=False)+"\n")


if __name__ == "__main__":
    run()
