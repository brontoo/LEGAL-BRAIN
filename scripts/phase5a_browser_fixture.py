"""Serve the integrated synthetic app with linked Phase 5A operations records."""

import argparse
import os
from pathlib import Path
from uuid import uuid4

import psycopg
import uvicorn

from scripts.phase4d_browser_fixture import seed
from scripts.test_contract_lifecycle import Lifecycle
from scripts.test_enterprise_foundation import database_params
from scripts.test_legal_operations import ROOT, add_litigation


def prepare():
    app = seed()
    ids = Lifecycle.ids
    with psycopg.connect(database_params("agent")) as conn:
        conn.execute("update legal_brain.profiles set display_name='Fictional legal advisor' where id=%s", (ids["advisor"],))
        # Phase 4B already seeds a separate matter. Add the original shared fixture's hearing.
        add_litigation(conn, ids)
    headers = {
        "authorization": "Bearer " + Lifecycle.tokens["advisor"],
        "x-legal-brain-organization": str(ids["org_a"]),
        "x-legal-brain-entity": str(ids["entity_a"]),
    }

    def create(path, data):
        response = Lifecycle.client.post(ROOT + path, headers=headers, json=data)
        if response.status_code != 201:
            raise RuntimeError(f"Synthetic operations seed failed on {path}: {response.status_code} {response.text}")
        return response.json()

    create("/policies/sla", {"category": "contract_review", "hours": 24})
    create("/requests", {"key": str(uuid4()), "title": "Fictional department review request",
                          "category": "contract_review", "note": "Review the synthetic procurement conditions."})
    create("/tasks", {"key": str(uuid4()), "title": "Fictional hearing bundle review",
                       "assignee": str(ids["advisor"]), "priority": "high", "due": "2026-12-09T14:00:00"})
    create("/deadlines", {"key": str(uuid4()), "title": "Fictional filing date awaiting review",
                           "trigger": "Synthetic internal scenario", "trigger_date": "2026-12-09",
                           "jurisdiction": "Fictional", "method": "calendar", "days": 2,
                           "assumptions": "No actual court periods are applied."})
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8155)
    args = parser.parse_args()
    socket = Path(os.environ["PHASE3B_TEST_SOCKET"]).resolve()
    if socket.parent != Path("/tmp") or not socket.name.startswith("legal-phase3b-phase4d."):
        raise SystemExit("Expected a disposable local Phase 5A fixture")
    uvicorn.run(prepare(), host="127.0.0.1", port=args.port, access_log=False)
