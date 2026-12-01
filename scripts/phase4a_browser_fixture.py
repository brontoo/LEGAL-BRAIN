"""Seed and serve the isolated fictional contract workflow for browser acceptance."""

import os

from scripts.test_contract_lifecycle import Lifecycle, OBLIGATION, PAYMENT, NOTICE, CONTENT
from scripts.test_knowledge_hub import archive, sync_connection, Synchronizer


def setup():
    Lifecycle.setUpClass()
    case=Lifecycle()
    with sync_connection() as connection:
        connector=connection.execute("select id from legal_brain.knowledge_connectors limit 1").fetchone()["id"]
        Synchronizer(connection,archive(),connector).run(reconcile=True)

    active,version=case.imported(title="Fictional Harbour Office Lease",category="office_lease")
    obligation=case.add(active,"obligation",{"source":case.ref(version,OBLIGATION),"kind":"deliverable",
        "description":"Equipment handover record","obligated":"Fictional Supplier","beneficiary":"Fictional Buyer",
        "owner":str(case.ids["advisor"]),"due":"2026-04-30","recurrence":"monthly"})
    confirmed=case.decide(active,obligation,"confirm").json()
    case.decide(active,confirmed,"schedule")
    finance=case.add(active,"financial",{"source":case.ref(version,PAYMENT),"kind":"rent","currency":"AED",
        "basis":"25000.10","periods":4,"escalation":"2.50","condition":"Fictional acceptance"})
    case.decide(active,finance,"confirm")
    deadline=case.add(active,"date",{"source":case.ref(version,NOTICE),"purpose":"notice","basis":"contract",
        "rule":{"trigger_date":"2026-12-31","trigger_event":"expiry","units":"calendar_days","offset":-30}})
    case.decide(active,deadline,"confirm")

    pending=case.contract(title="Fictional Cedar Services")
    first=case.version(pending)
    current=case.version(pending,CONTENT.replace("25,000","27,000"))
    case.add(pending,"round",{"title":"Revised consideration","direction":"received","received_on":"2026-11-15",
        "summary":"Fictional counterparty requested revised consideration.","positions":"Review payment after acceptance.",
        "decision":"open"},extra={"version":current})
    case.state(pending,"legal_review")
    reviewed=case.analysis(pending,current)
    case.decide(pending,{"id":reviewed["entry"]},"confirm",risk="medium")
    case.participant(pending)
    case.state(pending,"internal_approval")
    case.approval(pending,"legal","request")

    drafting=case.contract(title="Fictional Bilingual Referral",category="referral")
    case.call("POST",drafting+"/draft",{"revision":case.revision(drafting),"language":"bilingual",
        "instructions":"Fictional referral and commission example for review."})
    return Lifecycle.client.app


if __name__=="__main__":
    import uvicorn

    location=os.environ["PHASE3B_TEST_SOCKET"]
    if not location.startswith("/tmp/legal-phase3b-phase4a."):
        raise SystemExit("A disposable Phase 4A Unix socket is required")
    uvicorn.run(setup(),host="127.0.0.1",port=8114,access_log=False)
