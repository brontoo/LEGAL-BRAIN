"""Fictional contract acceptance. The integration tests require an isolated Unix socket."""

import base64
from datetime import date
from decimal import Decimal
from io import BytesIO
import unittest
from uuid import uuid4
from zipfile import ZipFile

from clm.domain import CalendarRule, Financial, Passage, calculate_date, financial_amount, register_cell


CONTENT = """SYNTHETIC CONTRACT FOR ENGINEERING TESTS
1. Services
Fictional Supplier shall deliver the equipment by 2026-04-30.
2. Payment
Fictional Buyer shall pay AED 25,000 within 30 calendar days after acceptance.
3. Renewal
Notice must be given 30 calendar days before expiry.
"""
OBLIGATION="Fictional Supplier shall deliver the equipment by 2026-04-30."
PAYMENT="Fictional Buyer shall pay AED 25,000 within 30 calendar days after acceptance."
NOTICE="Notice must be given 30 calendar days before expiry."
ENDPOINT="/enterprise/clm"


class Calculations(unittest.TestCase):
    def money(self,**extra):
        passage=Passage(version=uuid4(),section="1",quote=PAYMENT,method="text_original")
        return Financial(source=passage,**dict(kind="fee",currency="AED",basis="100.10",**extra))

    def test_decimal_planned_and_conditional_amounts(self):
        self.assertEqual(financial_amount(self.money(periods=3))["nominal"],"300.30")
        projection=financial_amount(self.money(condition="accepted"))
        self.assertEqual(projection["conditional"],"100.10")
        self.assertIsNone(projection["committed"])
        self.assertIsNone(projection["confirmed_payment"])

    def test_commission_escalation_currency_precision(self):
        passage=Passage(version=uuid4(),section="1",quote=PAYMENT,method="text_original")
        line=Financial(source=passage,kind="commission",currency="KWD",basis="12345.678",
                       percentage="2.5",escalation="10",periods=2)
        self.assertEqual(financial_amount(line)["scheduled"],["308.642","339.506"])
        self.assertEqual(financial_amount(line)["nominal"],"648.148")
        self.assertEqual(financial_amount(line.model_copy(update={"currency":"JPY"}))["nominal"],"649")
        with self.assertRaises(ValueError):
            Financial(source=passage,kind="fee",currency="AED",basis=10.1)

    def test_calendar_leap_month_end_and_timezone(self):
        rule=CalendarRule(trigger_date=date(2024,1,31),trigger_event="fixed date",units="months",offset=1,end_of_month=True)
        computed=calculate_date(rule)
        self.assertEqual(computed["date"],"2024-02-29")
        self.assertTrue(computed["internal_reminder_at"].endswith("+04:00"))
        self.assertEqual(calculate_date(rule.model_copy(update={"trigger_date":date(2025,1,31)}))["date"],"2025-02-28")

    def test_business_days_holiday_and_ambiguous_terms(self):
        rule=CalendarRule(trigger_date=date(2026,1,2),trigger_event="acceptance",units="business_days",
                          offset=2,calendar_confirmed=True,weekend=[5,6],holidays=[date(2026,1,5)])
        self.assertEqual(calculate_date(rule)["date"],"2026-01-07")
        self.assertEqual(calculate_date(rule.model_copy(update={"offset":-2}))["date"],"2025-12-31")
        for change in ({"calendar_confirmed":False},{"trigger_date":None},{"conditional":True}):
            self.assertEqual(calculate_date(rule.model_copy(update=change))["status"],"requires_clarification")

    def test_safe_export_cells(self):
        for text in ("=1+1","  @SUM(A1)","-3","\tcontract"):
            self.assertTrue(register_cell(text).startswith("'"))
        self.assertEqual(register_cell("Ordinary title"),"Ordinary title")


class Lifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from scripts.test_knowledge_hub import INGRESS, app_fixture, provision
        cls.ids,_=provision()
        cls.client=TestClient(app_fixture()[0])
        cls.tokens={}
        for role in ("advisor","reviewer","reader","other","stranger"):
            response=cls.client.post("/enterprise/login",headers={"x-legal-brain-service":INGRESS},
                                    json={"email":role+"@example.invalid","password":"synthetic-password"})
            cls.tokens[role]=response.json()["session"]

    def call(self,method,path,json=None,who="advisor",want=200):
        org,entity={"other":("org_b","entity_c"),"stranger":("org_a","entity_b")}.get(who,("org_a","entity_a"))
        headers={"authorization":"Bearer "+self.tokens[who],"x-legal-brain-organization":str(self.ids[org]),
                 "x-legal-brain-entity":str(self.ids[entity])}
        url=path if path.startswith("/enterprise/") else ENDPOINT+path
        response=self.client.request(method,url,json=json,headers=headers)
        self.assertEqual(response.status_code,want,(method,path,response.status_code,response.text[:400]))
        return response

    def cp(self,text=None):
        return self.call("POST","/counterparties",{"name":text or "Fictional Group "+uuid4().hex[:6],
            "kind":"corporate","registration":uuid4().hex[:8],"jurisdiction":"Synthetic"},want=201).json()["id"]

    def contract(self,kind="draft",title="SYNTHETIC service contract",category="service",prepare=True):
        request=self.call("POST","/requests",{"title":title,"category":category,"department":"legal",
          "request_kind":kind,"objective":"Fictional test contract for controlled evaluation."},want=201).json()
        rp=f"/requests/{request['id']}/action"
        accepted=self.call("POST",rp,{"revision":request["revision"],"action":"accept"}).json()
        chosen=self.cp()
        revision=self.call("POST",rp,{"revision":accepted["revision"],"action":"convert","counterparty":chosen}).json()
        path="/contracts/"+revision["contract"]
        if prepare:
            self.call("POST",path+"/terms",{"revision":1,"terms":{"represented_party":"Fictional Buyer",
                "effective":"2026-01-01","commencement":"2026-01-02","expiry":"2026-12-20",
                "currency":"AED","basis":"fixed","nominal_value":"25000.10","approval_policy":"standard"}})
        return path

    def details(self,path,who="advisor"):
        return self.call("GET",path,who=who).json()

    def revision(self,path):
        return self.details(path)["contract"]["revision"]

    def state(self,path,state,want=200):
        return self.call("POST",path+"/state",{"revision":self.revision(path),"state":state,"reason":"Fictional scenario"},
                         want=want)

    def participant(self,path,who="reviewer",role="reviewer"):
        return self.call("POST",path+"/participants",{"revision":self.revision(path),"user":str(self.ids[who]),"role":role})

    @staticmethod
    def file(text=CONTENT):
        return {"filename":"synthetic.txt","mime":"text/plain","base64":base64.b64encode(text.encode()).decode()}

    def version(self,path,text=CONTENT):
        return self.call("POST",path+"/versions",{"revision":self.revision(path),"origin":"counterparty",
           "upload":self.file(text),"received_on":"2026-01-01"},want=201).json()["working_version"]

    def add(self,path,kind,payload,extra=None):
        return self.call("POST",path+"/entries",{"revision":self.revision(path),"kind":kind,kind:payload,
                                                **(extra or {})},want=201).json()
    def decide(self,path,record,action,who="advisor",want=200,**extra):
        return self.call("POST",path+"/entry-decision",{"entry":record["id"],"revision":record.get("revision",1),
             "action":action,"reason":"Fictional decision",**extra},who=who,want=want)

    def approval(self,path,stage,decision,who="advisor",want=200):
        return self.call("POST",path+"/approval",{"revision":self.revision(path),"stage":stage,"decision":decision},
                         who=who,want=want)

    def analysis(self,path,version):
        return self.call("POST",path+"/analysis",{"revision":self.revision(path),"version":version}).json()

    def sign(self,path,text=CONTENT):
        return self.call("POST",path+"/execution",{"revision":self.revision(path),"signed":self.file(text),
             "execution_date":"2026-04-03","method":"wet","signatory":"Fictional Person",
             "capacity":"Reported representative","authority_evidence":"Fictional board evidence",
             "evidence_note":"Fictional sample only"},want=201).json()

    def confirm_exec(self,path,reviewed=True,who="reviewer",want=200):
        return self.call("POST",path+"/execution/confirm",{"revision":self.revision(path),
           "review_note":"Reviewed fictional execution discrepancy","difference_reviewed":reviewed},who=who,want=want)

    def imported(self, title="SYNTHETIC imported agreement",category="service"):
        path=self.contract("register_signed",title=title,category=category)
        self.state(path,"pending_execution")
        proof=self.sign(path)
        self.participant(path)
        self.confirm_exec(path)
        self.state(path,"executed")
        self.state(path,"active")
        return path,proof["signed_version"]

    @staticmethod
    def ref(version,quote,section="1"):
        return {"version":version,"quote":quote,"section":section,"method":"text_original"}

    def test_01_intake_cancel_scope_and_concurrency(self):
        request=self.call("POST","/requests",{"title":"SYNTHETIC cancelled","category":"nda","department":"sales",
           "request_kind":"draft","objective":"Fictional"},who="reader",want=201).json()
        path="/requests/"+request["id"]+"/action"
        self.call("POST",path,{"revision":1,"action":"accept"},who="reader",want=404)
        self.call("POST",path,{"revision":1,"action":"cancel"},who="other",want=404)
        self.call("POST",path,{"revision":1,"action":"cancel"},who="reader")
        self.call("POST",path,{"revision":1,"action":"accept"},want=409)
        item=self.contract()
        self.state(item,"executed",409)
        self.state(item,"pending_execution",409)

    def test_02_studio_link_immutable_negotiation_compare(self):
        path=self.contract(category="office_lease")
        link=self.call("POST",path+"/draft",{"revision":self.revision(path),"language":"bilingual"}).json()
        studio=self.call("GET","/enterprise/studio/documents/"+link["studio_document"]).json()
        self.assertEqual(studio["current"]["id"],link["studio_version"])
        before=self.version(path)
        after=self.version(path,CONTENT.replace("25,000","27,000"))
        diff=self.call("GET",path+f"/compare?before={before}&after={after}").json()
        self.assertFalse(diff["exact_bytes"])
        self.assertEqual(len(diff["changes"]),1)
        self.call("GET",path+f"/compare?before={before}&after={after}",who="stranger",want=404)
        self.add(path,"round",{"title":"Fictional round","direction":"received","summary":"Commercial changes",
                              "decision":"open"},extra={"version":after})
        self.assertEqual(len(self.details(path)["versions"]),3)

    def test_03_clause_findings_gate_order_and_execution(self):
        path=self.contract()
        working=self.version(path)
        self.state(path,"legal_review")
        self.state(path,"internal_approval",409)
        report=self.analysis(path,working)
        self.assertEqual(report["character"],"contract_counsel")
        self.assertTrue(report["report"]["findings"])
        self.decide(path,{"id":report["entry"]},"confirm",risk="medium")
        self.participant(path)
        self.state(path,"internal_approval")
        self.approval(path,"commercial","request",want=409)
        self.approval(path,"legal","request")
        self.approval(path,"legal","approved",want=404)
        self.approval(path,"legal","approved",who="reviewer")
        self.approval(path,"commercial","request")
        self.approval(path,"commercial","approved",who="reviewer")
        self.state(path,"pending_execution")
        proof=self.sign(path,CONTENT.replace("25,000","26,000"))
        self.assertEqual(proof["comparison"],"changed_bytes")
        self.state(path,"executed",409)
        self.participant(path)
        self.confirm_exec(path,reviewed=False,want=409)
        self.confirm_exec(path,who="advisor",want=409)
        self.confirm_exec(path)
        self.state(path,"executed")
        self.state(path,"active")
        item=self.details(path)["contract"]
        self.assertEqual(item["approved_version"],working)
        self.assertEqual(item["executed_version"],proof["signed_version"])

    def test_04_stale_approval_after_material_revision(self):
        path=self.contract()
        old=self.version(path)
        self.state(path,"legal_review")
        outcome=self.analysis(path,old)
        self.decide(path,{"id":outcome["entry"]},"confirm",risk="low")
        self.participant(path)
        self.state(path,"internal_approval")
        ticket=self.approval(path,"legal","request").json()["id"]
        new=self.version(path,CONTENT.replace("Buyer","Client"))
        self.call("POST","/enterprise/approvals/"+ticket,{"decision":"approved","reason":"verified"},who="reviewer",want=404)
        selected=self.details(path)["contract"]
        self.assertEqual(selected["working_version"],new)
        self.assertIsNone(selected["approved_version"])

    def test_05_obligations_finance_deadlines_and_worker(self):
        from enterprise.database import Database
        from enterprise.worker import run_one
        from scripts.test_enterprise_foundation import database_params

        path,version=self.imported()
        record=self.add(path,"obligation",{"source":self.ref(version,OBLIGATION), "kind":"deliverable",
           "description":"Fictional delivery", "obligated":"Supplier","due":"2026-02-01","recurrence":"monthly"})
        self.decide(path,record,"confirm",want=422)
        item=self.add(path,"obligation",{"source":self.ref(version,OBLIGATION), "kind":"deliverable",
           "description":"Fictional signed delivery","obligated":"Supplier","owner":str(self.ids["advisor"]),
           "due":"2026-02-01","recurrence":"monthly"})
        confirmed=self.decide(path,item,"confirm").json()
        scheduled=self.decide(path,confirmed,"schedule").json()
        self.decide(path,scheduled,"schedule")
        self.assertEqual(len(self.details(path)["reminders"]),12)
        self.assertEqual(run_one(Database(database_params("phase3b_worker"),worker=True)),"reminder_available")
        self.decide(path,{**item,"revision":4},"complete",want=422)
        self.decide(path,{**item,"revision":4},"complete",completion_evidence="Fictional receipt 42")
        financial=self.add(path,"financial",{"source":self.ref(version,PAYMENT),"kind":"commission",
           "currency":"USD","basis":"25000.10","percentage":"3.5","periods":2,"condition":"accepted"})
        self.decide(path,financial,"confirm")
        date_entry=self.add(path,"date",{"source":self.ref(version,NOTICE),"purpose":"notice","basis":"contract",
           "rule":{"trigger_date":"2026-12-31","trigger_event":"expiry","units":"calendar_days","offset":-30}})
        self.decide(path,date_entry,"confirm")
        full=self.details(path)
        self.assertTrue(any(row["kind"]=="financial" and row["payload"]["calculation"]["nominal"]=="1750.00" for row in full["entries"]))
        self.participant(path,who="reader",role="reader")
        limited=self.details(path,"reader")
        self.assertIsNone(limited["contract"]["financial_terms"])
        self.assertFalse(any(row["kind"]=="financial" for row in limited["entries"]))
        dash=self.call("GET","/dashboard",who="reader").json()
        self.assertEqual(dash["grouped"]["portfolio"],[])
        self.call("GET","/export?format=xlsx",who="other")
        export=self.call("GET","/export?format=xlsx").content
        with ZipFile(BytesIO(export)) as data:
            self.assertIn(b"25000.10",data.read("xl/worksheets/sheet1.xml"))

    def test_06_linked_amendment_supersedes_obligation_without_overwriting(self):
        path,base=self.imported(title="SYNTHETIC parent")
        amended,version=self.imported(title="SYNTHETIC amendment",category="amendment")
        first=self.add(path,"obligation",{"source":self.ref(base,OBLIGATION), "kind":"deliverable",
             "description":"Original","obligated":"Supplier","owner":str(self.ids["advisor"])})
        first=self.decide(path,first,"confirm").json()
        relation=self.add(path,"relationship",{"target":amended.split("/")[-1],"relation":"amendment",
               "effective":"2026-04-01","note":"Fictional confirmed amendment"})
        self.decide(path,relation,"confirm")
        duplicate=self.add(path,"relationship",{"target":amended.split("/")[-1],"relation":"amendment",
               "effective":"2026-04-01","note":"Conflicting priority"})
        self.decide(path,duplicate,"confirm",want=409)
        second=self.add(path,"obligation",{"source":self.ref(version,OBLIGATION),"kind":"deliverable",
             "description":"Changed","obligated":"Supplier","owner":str(self.ids["advisor"])},
             extra={"source_contract":amended.split("/")[-1]})
        second=self.decide(path,second,"confirm").json()
        self.decide(path,first,"supersede",replacement=second["id"])
        item=self.details(path)
        self.assertEqual(item["contract"]["executed_version"],base)
        self.assertTrue(any(row["id"]==first["id"] and row["status"]=="superseded" for row in item["entries"]))

    def test_07_terminate_closeout_and_source_access_revocation(self):
        from scripts.test_enterprise_foundation import database_params
        import psycopg

        path,version=self.imported(title="SYNTHETIC termination")
        self.state(path,"terminated",409)
        record=self.add(path,"termination",{"source":self.ref(version,NOTICE),
                  "legal_date":"2026-10-01","note":"Fictional termination reviewed by legal"})
        self.decide(path,record,"confirm")
        self.state(path,"terminated")
        self.state(path,"closeout")
        self.state(path,"archived")
        data=self.details(path)
        raw=next(row for row in data["versions"] if row["id"]==version)
        with psycopg.connect(database_params("agent")) as conn:
            conn.execute("delete from legal_brain.document_grants where document_id=%s and user_id=%s",
                         (raw["document_id"],self.ids["advisor"]))
        data=self.details(path)
        self.assertIsNone(data["contract"]["executed_version"])
        self.assertFalse(data["entries"])
        self.assertIsNone(data["execution"])
        self.call("GET",path+"?nothing=1",who="other",want=404)

    def test_08_studio_clean_export_requires_full_clm_approval(self):
        path=self.contract(category="nda")
        started=self.call("POST",path+"/draft",{"revision":self.revision(path),"language":"en"}).json()
        dock="/enterprise/studio/documents/"+started["studio_document"]
        saved=self.call("GET",dock).json()["current"]
        saved["payload"]["blocks"][0]["text"]=CONTENT
        next_version=self.call("POST",dock+"/versions",{"base":saved["id"],"base_digest":saved["digest"],
              "name":"Synthetic terms","draft":saved["payload"]},want=201).json()["id"]
        linked=self.call("POST",path+"/versions",{"revision":self.revision(path),"origin":"studio",
                  "document":started["studio_document"],"version":next_version},want=201).json()["working_version"]
        self.state(path,"legal_review")
        report=self.analysis(path,linked)
        self.decide(path,{"id":report["entry"]},"confirm",risk="low")
        self.participant(path)
        self.state(path,"internal_approval")
        self.approval(path,"legal","request")
        self.approval(path,"legal","approved",who="reviewer")
        body={"version":next_version,"format":"docx","mode":"clean"}
        self.call("POST",dock+"/export",body,want=409)
        self.assertFalse(any(row["status"]=="approved" for row in self.call("GET",dock).json()["approvals"]))
        self.approval(path,"commercial","request")
        self.approval(path,"commercial","approved",who="reviewer")
        self.call("POST",dock+"/export",body,want=409)
        self.state(path,"pending_execution")
        self.assertTrue(self.call("POST",dock+"/export",body).content.startswith(b"PK"))


if __name__=="__main__":
    unittest.main()
