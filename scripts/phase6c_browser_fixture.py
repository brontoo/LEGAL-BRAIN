"""Serve all existing workflows plus a fictional knowledge review catalogue."""
import argparse
import os
from pathlib import Path
from uuid import uuid4

import psycopg
import uvicorn

from scripts.phase5a_browser_fixture import prepare
from scripts.test_contract_lifecycle import Lifecycle
from scripts.test_enterprise_foundation import database_params
from scripts.test_knowledge_administration import ARTICLE, CONTRACT, VECTOR, ZERO


def application():
    app = prepare()
    ids = Lifecycle.ids
    connector = uuid4()
    with psycopg.connect(database_params("agent")) as conn:
        conn.execute("""insert into legal_brain.knowledge_connectors
          (id,org_id,entity_id,operator_id,sync_login,label,provider)
          values (%s,%s,%s,%s,'phase3c_sync','Fictional legacy collection','legacy_archive')""",
                     (connector,ids["org_a"],ids["entity_a"],ids["advisor"]))
        conn.execute("insert into legal_brain.corpus_curators values(%s,%s)", (connector,ids["advisor"]))
        conn.execute("""insert into public.legal_documents(document_name,document_type,chunk_content,metadata,source_file,embedding)
           values ('Fictional Federal Labour Record','federal',%s,'{"article":"12"}','synthetic-law.txt',%s::vector),
                  ('Fictional Court Record','judgment','Synthetic specimen judicial appeal.','{}','synthetic-ruling.txt',%s::vector)""",
                     (ARTICLE,VECTOR,ZERO))
        conn.execute("""insert into public.legal_contracts(document_name,document_type,chunk_content,source_file,embedding)
           values ('Fictional Private Contract','contract',%s,'synthetic-contract.txt',%s::vector)""", (CONTRACT,VECTOR))
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8160)
    args=parser.parse_args()
    socket=Path(os.environ["PHASE3B_TEST_SOCKET"]).resolve()
    if socket.parent != Path("/tmp") or not socket.name.startswith("legal-phase3b-phase4d."):
        raise SystemExit("Expected a disposable local fixture")
    uvicorn.run(application(),host="127.0.0.1",port=args.port,access_log=False)
