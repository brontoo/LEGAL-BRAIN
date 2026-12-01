"""Rehearse containment and restoration using a populated disposable fixture database."""
import json
import os
from pathlib import Path

import psycopg
from fastapi.testclient import TestClient

from enterprise.database import Database
from scripts.test_enterprise_foundation import INGRESS, database_params
from scripts.test_knowledge_hub import app_fixture

RELATIONS = ("lit_matters", "lit_proceedings", "lit_entries", "lit_history", "lit_reminders")
ROOT = Path(__file__).resolve().parents[1] / "migrations"


def run():
    if not Path(os.environ["PHASE3B_TEST_SOCKET"]).resolve().name.startswith("legal-phase3b-phase4b."):
        raise RuntimeError("The populated Phase 4B synthetic socket is required")
    client=TestClient(app_fixture()[0])
    login=client.post("/enterprise/login",headers={"x-legal-brain-service":INGRESS},
                      json={"email":"advisor@example.invalid","password":"synthetic-password"})
    login.raise_for_status()
    headers={"authorization":"Bearer "+login.json()["session"]}
    org=client.get("/enterprise/session",headers=headers).json()["organizations"][0]
    headers.update({"x-legal-brain-organization":org["id"],"x-legal-brain-entity":org["entities"][0]["id"]})
    base="/enterprise/litigation/matters"
    before=client.get(base,headers=headers).json()["items"]
    assert before
    detail_url=base+"/"+before[0]["matter_id"]
    worker=Database(database_params("phase3b_worker"),worker=True)

    def privilege():
        with worker.transaction() as conn:
            return conn.execute("""select has_function_privilege(
                current_user,'legal_brain.lit_deliver_reminder()','EXECUTE') as enabled""").fetchone()["enabled"]

    with psycopg.connect(database_params("agent"),autocommit=True) as owner:
        assert owner.execute("select inet_server_addr() is null").fetchone()[0]
        retained={name:owner.execute(f"select count(*) from legal_brain.{name}").fetchone()[0] for name in RELATIONS}
        owner.execute((ROOT/"phase4b_litigation_quarantine.sql").read_text())
        try:
            assert not privilege()
            assert client.get(base,headers=headers).json()["items"]==[]
            assert client.get(detail_url,headers=headers).status_code==404
            assert retained=={name:owner.execute(f"select count(*) from legal_brain.{name}").fetchone()[0] for name in RELATIONS}
        finally:
            owner.execute((ROOT/"phase4b_litigation_restore.sql").read_text())
        assert privilege()
        assert client.get(base,headers=headers).json()["items"]==before
        assert client.get(detail_url,headers=headers).status_code==200
        assert retained=={name:owner.execute(f"select count(*) from legal_brain.{name}").fetchone()[0] for name in RELATIONS}
    return {"retained_rows":retained,"register_hidden_while_quarantined":True,"detail_denied_while_quarantined":True,
            "worker_permission_revoked_and_restored":True,"restored_register_and_detail":True}


if __name__=="__main__":
    print(json.dumps(run(),indent=2))
