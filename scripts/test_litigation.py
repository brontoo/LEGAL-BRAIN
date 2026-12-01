"""Phase 4B synthetic acceptance on a disposable PostgreSQL socket."""
import base64
import unittest
from uuid import uuid4
from zipfile import ZipFile
from io import BytesIO

import psycopg

from litigation.domain import Deadline, candidates, deadline_result, finance_totals
from scripts import test_contract_lifecycle as clm_suite
from scripts.test_enterprise_foundation import database_params

ROOT = "/enterprise/litigation"
TEXT = "Fictional claimant alleges non-payment. المدعى عليها تدفع بعدم القبول. The court ordered a synthetic hearing."
QUOTE = "Fictional claimant alleges non-payment."
DATE = "2026-01-03"


class Domain(unittest.TestCase):
    def test_bilingual_offsets_and_no_merits_claim(self):
        findings = candidates(TEXT)
        self.assertEqual(len(findings), 3)
        self.assertEqual([row["labels"] for row in findings], [["claim"], ["defence"], ["procedure"]])
        for row in findings:
            self.assertTrue(TEXT[row["offset"]:].startswith(row["text"]))
            self.assertEqual(row["assessment"], "human_review_required")

    def test_calendar_uncertainty_holiday_and_trigger_inclusion(self):
        payload = deadline_payload()
        self.assertEqual(deadline_result(Deadline.model_validate(payload))["date"], "2026-01-06")
        payload["include_trigger"] = True
        self.assertEqual(deadline_result(Deadline.model_validate(payload))["date"], "2026-01-05")
        payload["suspended"] = True
        self.assertNotIn("date", deadline_result(Deadline.model_validate(payload)))
        payload["suspended"] = False
        payload["rule"]["units"] = "business_days"
        payload["rule"]["calendar_confirmed"] = True
        payload["rule"]["weekend"] = [5,6]
        payload["rule"]["holidays"] = ["2026-01-05"]
        self.assertEqual(deadline_result(Deadline.model_validate(payload))["date"], "2026-01-07")

    def test_finance_keeps_currency_direction_basis_and_status_separate(self):
        rows = [{"kind":"fee","status":s,"payload":{"amount":a,"currency":c,"direction":"payable","basis":b}}
                for s,a,c,b in [("confirmed","10.10","AED","invoiced"),("confirmed","0.20","AED","invoiced"),
                                ("confirmed","2.01","USD","paid"),("candidate","5","AED","invoiced")]]
        self.assertEqual(finance_totals(rows), {"AED":{"fee.invoiced.payable":"10.30"},"USD":{"fee.paid.payable":"2.01"}})


def deadline_payload():
    return {"title":"Synthetic response date","jurisdiction":"Fictional forum","rule_version":"fixture-rule-v1",
            "calendar_version":"fixture-calendar-v1","interpretation":"synthetic","purpose":"memorandum",
            "rule":{"trigger_date":"2026-01-04","trigger_event":"Fictional service","units":"calendar_days","offset":2}}


class Litigation(unittest.TestCase):
    setUpClass = classmethod(clm_suite.Lifecycle.setUpClass.__func__)
    call = clm_suite.Lifecycle.call

    def case(self, title="Fictional Cedar dispute", **values):
        return self.call("POST",ROOT+"/matters",{"title":title,"category":"commercial","description":"Synthetic dispute",
            "represented":"Fictional respondent","opponent":"Fictional claimant",**values}, want=201).json()

    def path(self, case):
        return ROOT+"/matters/"+case["matter_id"]

    def grant(self, case, *people):
        with psycopg.connect(database_params("agent")) as conn:
            for who in people:
                conn.execute("insert into legal_brain.matter_grants values (%s,%s,%s,%s) on conflict do nothing",
                             (self.ids["org_a"],self.ids["entity_a"],case["matter_id"],self.ids[who]))

    def document(self, case, text=TEXT):
        hdr = {"authorization":"Bearer "+self.tokens["advisor"],"x-legal-brain-organization":str(self.ids["org_a"]),
               "x-legal-brain-entity":str(self.ids["entity_a"]),"x-legal-brain-matter":case["matter_id"]}
        resp = self.client.post("/enterprise/documents",headers=hdr,json={"title":"Synthetic pleading bundle","kind":"evidence","confidential":True})
        self.assertEqual(resp.status_code,201,resp.text)
        doc = resp.json()["id"]
        version = self.client.post(f"/enterprise/documents/{doc}/versions",headers=hdr,
            json={"filename":"fictional.txt","mime_type":"text/plain","base64_content":base64.b64encode(text.encode()).decode()})
        self.assertEqual(version.status_code,201,version.text)
        return doc,version.json()["id"]

    def source(self, case, with_reviewer=False):
        doc,ver = self.document(case)
        if with_reviewer:
            with psycopg.connect(database_params("agent")) as conn:
                conn.execute("insert into legal_brain.document_grants values (%s,%s,%s,%s)",
                             (self.ids["org_a"],self.ids["entity_a"],doc,self.ids["reviewer"]))
        return {"document":doc,"version":ver,"page":1,"start":0,"quote":QUOTE}

    def entry(self, case, kind, payload, *, want=201, **kw):
        return self.call("POST",self.path(case)+"/entries",{"kind":kind,"payload":payload,**kw},want=want).json()

    def proceeding(self, case, **kw):
        return self.call("POST",self.path(case)+"/proceedings",
            {"level":"first_instance","forum":"dubai","reference":"FICTIONAL-"+uuid4().hex[:6],**kw},want=201).json()

    def review(self, case, record, who="reviewer", want=200, decision="confirmed"):
        return self.call("POST",self.path(case)+"/entries/"+record["id"]+"/review",
                         {"decision":decision,"reason":"Fictional dual-control record"},who=who,want=want)

    def state(self, case, target, expected, proceeding=None, record=None, want=200):
        return self.call("POST",self.path(case)+(f"/proceedings/{proceeding['id']}" if proceeding else "")+"/state",
            {"target":target,"expected":expected,"effective":DATE,"reason":"Fictional event","record":record and record["id"]},want=want)

    def test_01_intake_scope_and_matter_lifecycle(self):
        case = self.case()
        self.call("GET",self.path(case),who="other",want=404)
        self.call("GET",self.path(case),who="stranger",want=404)
        self.call("GET",self.path(case),who="reader",want=404)
        self.grant(case,"reader")
        self.call("GET",self.path(case),who="reader")
        self.call("POST",ROOT+"/matters",{"title":"Blocked"},who="reader",want=403)
        self.state(case,"pre_litigation",1)
        self.state(case,"closed",1,want=409)
        self.state(case,"closed",2)
        self.state(case,"reopened",3)

    def test_02_proceeding_tree_hides_restricted_ancestors(self):
        case = self.case()
        self.grant(case,"reader","reviewer")
        root = self.proceeding(case,restricted=True)
        child = self.proceeding(case,level="appeal",parent=root["id"])
        self.entry(case,"hearing",{"title":"Confidential hearing","date":DATE},proceeding=child["id"])
        detail = self.call("GET",self.path(case),who="reviewer").json()
        self.assertEqual(detail["proceedings"],[])
        self.assertEqual(detail["entries"],[])
        self.assertEqual(len(detail["history"]),1)
        result = self.call("GET",ROOT+"/matters?view=proceeding&forum=dubai",who="reviewer").json()
        self.assertNotIn(child["id"],str(result))
        self.assertEqual(self.call("GET",ROOT+"/matters?q="+child["reference"],who="reviewer").json()["items"],[])
        self.state(case,"closed",1,want=409)

    def test_03_exact_evidence_and_revocation_hide_derived_findings(self):
        case = self.case()
        self.grant(case,"reviewer")
        ref = self.source(case,True)
        self.entry(case,"evidence",{"title":"Bad quote"},source={**ref,"start":1},want=422)
        self.entry(case,"evidence",{"title":"Bad page"},source={**ref,"page":2},want=422)
        record = self.entry(case,"evidence",{"title":"Opponent pleading"},source=ref)
        report = self.call("POST",self.path(case)+"/analysis",{"evidence":record["id"],"purpose":"opponent_analysis"},want=201).json()
        self.assertEqual(len(report["payload"]["findings"]),3)
        self.assertEqual(report["anchor"]["literal_match"],True)
        self.call("GET",self.path(case)+"/evidence/"+record["id"],who="reviewer")
        self.entry(case,"strategy",{"title":"Dependent strategy"},related=report["id"])
        with psycopg.connect(database_params("agent")) as conn:
            conn.execute("delete from legal_brain.document_grants where document_id=%s and user_id=%s",
                         (ref["document"],self.ids["reviewer"]))
        self.call("GET",self.path(case)+"/evidence/"+record["id"],who="reviewer",want=404)
        result = self.call("GET",self.path(case),who="reviewer").json()
        self.assertEqual(result["entries"],[])
        self.assertNotIn("Dependent strategy",str(result))

    def test_04_filing_judgment_and_appeal_keep_independent_states(self):
        case = self.case()
        self.grant(case,"reviewer")
        ref = self.source(case,True)
        p = self.proceeding(case)
        self.state(case,"registered",1,p,want=409)
        filing = self.entry(case,"filing",{"title":"Fictional filing","date":DATE,"receipt":"TEST-01"},source=ref,proceeding=p["id"])
        self.review(case,filing,who="advisor",want=409)
        self.review(case,filing)
        self.state(case,"registered",1,p,filing)
        self.state(case,"active",2,p)
        judgment = self.entry(case,"judgment",{"title":"Fictional judgment","date":DATE},source=ref,proceeding=p["id"])
        self.review(case,judgment)
        self.state(case,"judgment_issued",3,p,judgment)
        self.state(case,"closed",4,p)
        appeal = self.proceeding(case,level="appeal",parent=p["id"])
        detail = self.call("GET",self.path(case)).json()
        self.assertEqual({p["id"]:"closed",appeal["id"]:"planned"},{r["id"]:r["state"] for r in detail["proceedings"]})

    def test_05_deadline_candidate_requires_independent_confirmation_and_durable_reminder(self):
        case = self.case()
        self.grant(case,"reviewer")
        ref = self.source(case,True)
        record = self.entry(case,"deadline",deadline_payload(),source=ref)
        self.assertEqual(record["payload"]["result"]["date"],"2026-01-06")
        self.review(case,record,who="advisor",want=409)
        self.review(case,record)
        from enterprise.database import Database
        from enterprise.worker import run_one
        store = Database(database_params("phase3b_worker"),worker=True)
        for _ in range(20):
            if run_one(store)=="litigation_reminder_available":
                break
        self.assertEqual(self.call("GET",self.path(case)).json()["reminders"][0]["state"],"available")
        uncertain = self.entry(case,"deadline",{**deadline_payload(),"suspended":True},source=ref)
        self.review(case,uncertain,want=409)

    def test_06_finance_settlement_and_formula_safe_export(self):
        case = self.case(title="=Fictional formula")
        self.grant(case,"reviewer","reader")
        line = self.entry(case,"settlement",{"title":"Fictional terms","amount":"100.10","currency":"AED","basis":"proposed"})
        self.assertEqual(self.call("GET",self.path(case),who="reader").json()["entries"],[])
        self.review(case,line)
        self.state(case,"pre_litigation",1)
        self.state(case,"settlement_review",2)
        self.state(case,"settled",3,record=line,want=409)
        agreement = self.entry(case,"settlement",{"title":"Fictional agreement","amount":"99.10","currency":"AED",
                               "basis":"agreed"},source=self.source(case,True))
        self.review(case,agreement)
        self.state(case,"settled",3,record=agreement)
        # The reporting record remains proposed commercial value even after internal review.
        self.assertEqual(self.call("GET",self.path(case)).json()["finance"]["AED"]["settlement.proposed.payable"],"100.10")
        self.assertIn("'=Fictional formula",self.call("GET",ROOT+"/export").text)
        with ZipFile(BytesIO(self.call("GET",ROOT+"/export?fmt=xlsx").content)) as book:
            self.assertIsNone(book.testzip())
        self.call("GET",ROOT+"/export",who="reader",want=403)

    def test_07_studio_and_executed_contract_links(self):
        case = self.case()
        draft = self.call("POST",self.path(case)+"/draft",{"title":"Fictional defence draft","document_type":"defence",
                          "language":"ar","objective":"Fictional response"},want=201).json()
        self.call("GET",f"/enterprise/studio/documents/{draft['document_id']}")
        clm = clm_suite.Lifecycle()
        clm.ids,clm.tokens,clm.client = self.ids,self.tokens,self.client
        contract, version = clm.imported()
        response = self.call("POST",self.path(case)+"/contract",{"contract":contract.rsplit("/",1)[1],
                             "version":version,"reason":"Fictional contract dispute"},want=201).json()
        self.assertEqual(response["contract_version"],version)

    def test_08_changed_deadline_supersedes_and_revoked_source_cancels_worker_delivery(self):
        case = self.case()
        self.grant(case,"reviewer")
        source = self.source(case,True)
        old = self.entry(case,"deadline",deadline_payload(),source=source)
        self.review(case,old)
        updated = deadline_payload()
        updated["rule"]["trigger_date"] = "2026-01-05"
        updated["calendar_version"] = "fixture-calendar-v2"
        replacement = self.entry(case,"deadline",updated,source=source,related=old["id"])
        self.review(case,replacement)
        self.review(case,replacement,want=409)
        detail = self.call("GET",self.path(case)).json()
        self.assertEqual({old["id"]:"superseded",replacement["id"]:"confirmed"},
                         {row["id"]:row["status"] for row in detail["entries"]})
        with psycopg.connect(database_params("agent")) as conn:
            conn.execute("delete from legal_brain.document_grants where document_id=%s and user_id=%s",
                         (source["document"],self.ids["reviewer"]))
        from enterprise.database import Database
        from enterprise.worker import run_one
        store = Database(database_params("phase3b_worker"),worker=True)
        for _ in range(8):
            if run_one(store)=="idle":
                break
        self.assertEqual({old["id"]:"cancelled",replacement["id"]:"cancelled"},
                {row["entry_id"]:row["state"] for row in self.call("GET",self.path(case)).json()["reminders"]})

    def test_09_enforcement_eligibility_and_duplicate_payment_reference(self):
        case=self.case()
        self.grant(case,"reviewer")
        original=self.proceeding(case)
        self.call("POST",self.path(case)+"/proceedings",{"level":"enforcement","forum":"dubai","reference":"SYNTHETIC-ENF",
                  "parent":original["id"]},want=409)
        ref=self.source(case,True)
        proof=self.entry(case,"judgment",{"title":"Fictional eligible judgment","date":DATE,"eligibility":"reported_eligible"},
                         source=ref,proceeding=original["id"])
        self.review(case,proof)
        enforcement=self.proceeding(case,level="enforcement",parent=original["id"])
        receipt={"title":"Fictional partial recovery","amount":"25.30","currency":"AED","basis":"received",
                 "direction":"receivable","component":"principal","transaction_reference":"FICTIONAL-RECEIPT-0001"}
        recovery=self.entry(case,"recovery",receipt,source=ref,proceeding=enforcement["id"])
        self.review(case,recovery)
        self.entry(case,"recovery",{**receipt,"transaction_reference":"fictional-receipt-0001"},source=ref,
                   proceeding=enforcement["id"],want=409)
        self.assertEqual(self.call("GET",self.path(case)).json()["finance"]["AED"]["recovery.received.receivable.principal"],"25.30")

    def test_10_private_matter_and_cross_matter_source_denied(self):
        case=self.case(confidentiality="assigned_only")
        self.grant(case,"reviewer")
        self.call("GET",self.path(case),who="reviewer",want=404)
        self.assertNotIn(case["reference"],self.call("GET",ROOT+"/matters",who="reviewer").text)
        another=self.case()
        self.entry(another,"evidence",{"title":"Cross-matter source blocked"},source=self.source(case),want=404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
