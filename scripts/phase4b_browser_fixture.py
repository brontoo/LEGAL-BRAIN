"""Create fictional Phase 4B records and serve the authenticated local fixture."""
import os

from scripts.test_litigation import DATE, ROOT, Litigation, deadline_payload


def seed_workspace(existing=None):
    if existing is None:
        Litigation.setUpClass()
    test = existing or Litigation()
    case = test.case("Fictional Cedar payment dispute", department="Commercial")
    path = test.path(case)
    test.grant(case, "reviewer")
    ref = test.source(case, True)
    p = test.proceeding(case, reference="SYNTHETIC-CIV-001", year=2026)
    test.proceeding(case, level="appeal", parent=p["id"], reference="SYNTHETIC-APP-002")
    test.state(case,"pre_litigation",1)
    test.state(case,"active",2)
    test.entry(case,"party",{"title":"Fictional customer","role":"represented","capacity":"Fictional corporate respondent"})
    test.entry(case,"chronology",{"title":"Disputed invoice issued","date":DATE,"position":"alleged"},source=ref)
    ev=test.entry(case,"evidence",{"title":"Fictional opponent submission"},source=ref,proceeding=p["id"])
    test.entry(case,"claim",{"title":"Alleged non-payment","position":"alleged","relief":"Requested payment"},source=ref,proceeding=p["id"])
    test.entry(case,"defence",{"title":"Dispute over acceptance","position":"disputed","issue":"Acceptance record"},
               related=ev["id"],proceeding=p["id"])
    test.entry(case,"strategy",{"title":"Review acceptance before merits","position":"procedural","order":1,
        "details":"Confirm the represented party’s instructions and obtain acceptance documents."},related=ev["id"])
    hearing=test.entry(case,"hearing",{"title":"Synthetic directions hearing","date":"2027-01-12","time":"09:30",
        "location":"Fictional court room"},proceeding=p["id"])
    test.review(case,hearing)
    filing=test.entry(case,"filing",{"title":"Synthetic filing receipt","date":DATE,"receipt":"SYNTHETIC-R1"},source=ref,proceeding=p["id"])
    test.review(case,filing)
    test.state(case,"registered",1,p,filing)
    test.state(case,"active",2,p)
    judgment=test.entry(case,"judgment",{"title":"Fictional judgment","date":DATE,"finality":"reported_final",
        "eligibility":"reported_eligible","relief":"Recorded for engineering evaluation"},source=ref,proceeding=p["id"])
    test.review(case,judgment)
    test.state(case,"judgment_issued",3,p,judgment)
    appeal=test.call("GET",path).json()["proceedings"][1]
    test.entry(case,"appeal_ground",{"title":"Review proposed procedural ground","position":"candidate"},proceeding=appeal["id"],related=judgment["id"])
    enforcement=test.proceeding(case,level="enforcement",parent=p["id"],reference="SYNTHETIC-ENF-001")
    test.entry(case,"enforcement_action",{"title":"Review documentary basis for execution","date":DATE},
                source=ref,proceeding=enforcement["id"])
    test.entry(case,"expert",{"title":"Fictional expert appointment","assignment":"Review source accounting tables"},proceeding=p["id"])
    test.review(case,test.entry(case,"deadline",deadline_payload(),source=ref))
    test.entry(case,"counsel",{"title":"Fictional counsel","firm":"Synthetic Legal Chambers","assignment":"Review readiness","conflicts":"pending"})
    for kind,payload in (
        ("fee", {"title":"Fictional counsel invoice","amount":"8500.25","currency":"AED","basis":"invoiced"}),
        ("settlement", {"title":"Fictional proposed settlement","amount":"20000.00","currency":"AED","basis":"proposed"}),
        ("exposure", {"title":"Fictional adverse exposure estimate","amount":"27500.00","currency":"AED","basis":"estimate"}),
    ):
        test.review(case,test.entry(case,kind,payload,source=ref))
    test.call("POST",path+"/draft",{"title":"Fictional Cedar defence memorandum","document_type":"defence",
             "language":"ar","objective":"Review alleged payment and confirm the procedural record."},want=201)
    return test.client.app


if __name__ == "__main__":
    import uvicorn

    if not os.environ["PHASE3B_TEST_SOCKET"].startswith("/tmp/legal-phase3b-phase4b."):
        raise SystemExit("A disposable Phase 4B Unix socket is required")
    uvicorn.run(seed_workspace(), host="127.0.0.1", port=int(os.environ.get("PHASE4B_FIXTURE_PORT","8115")), access_log=False)
