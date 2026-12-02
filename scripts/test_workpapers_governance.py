"""Synthetic Phase 4D fixture and acceptance on the disposable Unix socket."""
from base64 import b64encode
from io import BytesIO
import unittest
import unicodedata
from uuid import uuid4

import psycopg
from openpyxl import Workbook, load_workbook
from pydantic import ValidationError

from scripts import test_contract_lifecycle as clm
from scripts.test_enterprise_foundation import database_params
from workpapers.domain import Sheet, visible_values

WP="/enterprise/workpapers"
CORP="/enterprise/corporate"
DATE="2026-11-01"
NOTICE="Fictional signed record for engineering tests."
REGISTERED="Fictional registration confirmation for engineering tests."
PROFILE={"name_ar":"شركة الأرز الاصطناعية","name_en":"Fictional Cedar LLC","legal_form":"llc",
         "registration_number":"SYNTHETIC-REG-01","authority":"Fictional Registrar","jurisdiction":"Synthetic jurisdiction",
         "legal_status":"active","license_number":"SYNTHETIC-L-01"}

def number(value):
    return {"op":"number","value":value}

def field(name):
    return {"op":"field","name":name}

def expression(op,*args):
    return {"op":op,"args":list(args)}

def columns():
    return [{"key":"task","label":"Task","kind":"text","required":True},
            {"key":"amount","label":"Amount","kind":"currency","restricted":True},
            {"key":"qty","label":"Quantity","kind":"decimal"},
            {"key":"computed","label":"Computed","kind":"formula","formula":expression("multiply",field("qty"),number("0.1"))}]

def book_data(rows):
    book=Workbook()
    ws=book.active
    ws.title="Fixture"
    for row in rows:
        ws.append(row)
    output=BytesIO()
    book.save(output)
    return b64encode(output.getvalue()).decode()


class Calculations(unittest.TestCase):
    def test_exact_decimal_missing_mixed_currency_and_zero(self):
        fields=columns()+[{"key":"a","label":"Input currency","kind":"currency"},
            {"key":"b","label":"Other currency","kind":"currency"},
            {"key":"sum_money","label":"Money sum","kind":"formula","formula":expression("sum",field("a"),field("b"))},
            {"key":"division","label":"Division","kind":"formula","formula":expression("divide",number("1"),number("0"))}]
        sheet=Sheet(title="Fixture",columns=fields)
        values,errors=visible_values(sheet.columns,{"task":"A","qty":"0.2","a":{"currency":"AED","amount":"1.1"},
                                                   "b":{"currency":"USD","amount":"2.2"}})
        self.assertEqual(values["computed"],"0.02")
        self.assertEqual(errors,{"sum_money":"mixed_currencies","division":"division_by_zero"})
        self.assertIsNone(visible_values(sheet.columns,{"task":"A"})[0]["computed"])

    def test_reject_cycle_arbitrary_operation_and_sensitive_dependency(self):
        for formula in (field("another"),{"op":"execute"},field("amount")):
            fields=columns()+[{"key":"another","label":"Another","kind":"formula","formula":formula}]
            with self.assertRaises(ValidationError):
                Sheet(title="Fixture",columns=fields)


class Governance(unittest.TestCase):
    setUpClass=classmethod(clm.Lifecycle.setUpClass.__func__)
    call=clm.Lifecycle.call

    def sheet(self,**kwargs):
        body={"title":"Synthetic legal assignments","columns":columns(),**kwargs}
        response=self.call("POST",WP+"/sheets",body,want=201).json()
        return WP+"/sheets/"+response["id"]

    def source(self,title="Fictional source",text=NOTICE,grant=True):
        created=self.call("POST","/enterprise/documents",{"title":title,"kind":"evidence","confidential":True},want=201).json()
        doc=created["id"]
        version=self.call("POST",f"/enterprise/documents/{doc}/versions",{
            "filename":"fictional.txt","mime_type":"text/plain","base64_content":b64encode(text.encode()).decode()},want=201).json()["id"]
        if grant:
            with psycopg.connect(database_params("agent")) as connection:
                connection.execute("insert into legal_brain.document_grants values (%s,%s,%s,%s)",
                    (self.ids["org_a"],self.ids["entity_a"],doc,self.ids["reviewer"]))
        return {"document":doc,"version":version,"page":1,"position":0,"quotation":text.splitlines()[0]}

    def start(self,title="Fictional governance change",kind="record_review",sensitive=False):
        return self.call("POST",CORP+"/transactions",{"title":title,"kind":kind,"sensitive":sensitive},want=201).json()["id"]

    def proposal(self,tx,kind,payload,source,title="Fictional evidence-backed record",**fields):
        return self.call("POST",CORP+"/records",{"kind":kind,"title":title,"transaction":tx,"payload":payload,"source":source,**fields},
                         want=201).json()

    def move(self,tx,state,expected,source=None,when=None,who="advisor",want=200):
        return self.call("POST",CORP+"/transactions/"+tx+"/transition",
                        {"expected":expected,"state":state,"reason":"Fictional review only","source":source,"effective":when},
                        who=who,want=want)

    def prepare(self,tx,registration,notary=None):
        revision=1
        for state,who,src in (("document_review","advisor",None),("pending_approval","advisor",None),("approved","reviewer",None)):
            self.move(tx,state,revision,who=who,source=src)
            revision+=1
        if notary:
            self.move(tx,"pending_notarization",revision)
            revision+=1
            self.move(tx,"notarized",revision,source=notary)
            revision+=1
        self.move(tx,"submitted",revision)
        revision+=1
        self.move(tx,"registration_confirmed",revision,source=registration,who="reviewer")
        return revision+1

    def test_01_workpaper_visibility_conflict_and_immutable_history(self):
        path=self.sheet(visibility="shared")
        self.call("GET",path,who="reader",want=404)
        self.call("POST",path+"/share",{"user":str(self.ids["reader"]),"role":"viewer"})
        first=self.call("POST",path+"/rows",{"data":{"task":"Fictional invoice","qty":"0.2",
                              "amount":{"currency":"AED","amount":"10.15"}}},want=201).json()
        rowpath=path+"/rows/"+first["id"]
        self.call("POST",rowpath,{"expected":1,"data":{"qty":"0.3"}})
        self.call("POST",rowpath,{"expected":1,"data":{"qty":"0.4"}},want=409)
        result=self.call("POST",path+"/query",{},who="reader").json()
        self.assertEqual(result["items"][0]["data"]["computed"],"0.03")
        after={"filters":[{"field":"qty","operator":"after","value":"0.10"}]}
        self.assertEqual(len(self.call("POST",path+"/query",after,who="reader").json()["items"]),1)
        after["filters"][0]["value"]="NaN"
        self.call("POST",path+"/query",after,who="reader",want=422)
        self.assertNotIn("amount",result["items"][0]["data"])
        self.call("POST",path+"/query",{"measure":"amount"},who="reader",want=422)
        self.call("POST",path+"/views",{"title":"Restricted sum","query":{"measure":"amount"}},who="reader",want=422)
        self.call("POST",path+"/views",{"title":"Own layout","widths":{"task":210}},who="reader",want=201)
        self.assertEqual(len(self.call("GET",path,who="reader").json()["views"]),1)
        self.assertEqual(len(self.call("GET",path).json()["views"]),0)
        self.call("POST",rowpath+"/restore",{"expected":2,"version":1})
        self.assertEqual([item["version"] for item in self.call("GET",rowpath+"/history").json()],[3,2,1])
        self.call("POST",path+"/export",{"format":"xlsx"},who="reader",want=403)
        self.call("GET",path,who="other",want=404)
        self.call("GET",path,who="stranger",want=404)
        self.call("POST",path+"/archive")
        self.call("GET",path,who="reader",want=404)
        self.call("POST",path+"/restore")

    def test_02_source_revocation_removes_row_from_search_and_export(self):
        ref=self.source()
        fields=[{"key":"title","label":"Title","kind":"text"},{"key":"proof","label":"Proof","kind":"document"}]
        path=self.sheet(columns=fields)
        row=self.call("POST",path+"/rows",{"data":{"title":"Fictional protected title","proof":ref["document"]+"/"+ref["version"]}},want=201).json()["id"]
        with psycopg.connect(database_params("agent")) as connection:
            connection.execute("delete from legal_brain.document_grants where document_id=%s and user_id=%s",
                              (ref["document"],self.ids["advisor"]))
        self.assertEqual(self.call("POST",path+"/query",{"search":"protected"}).json()["items"],[])
        self.assertEqual(self.call("GET",path+"/rows/"+row+"/history").json(),[])
        exported=self.call("POST",path+"/export",{"format":"xlsx"})
        workbook=load_workbook(BytesIO(exported.content))
        self.assertEqual(workbook.active.max_row,1)

    def test_03_workbook_review_retry_and_safe_downloads(self):
        path=self.sheet(columns=[{"key":"name","label":"Assignment","kind":"text","required":True},
                                      {"key":"deadline","label":"Deadline","kind":"date"}])
        upload={"filename":"synthetic.xlsx","base64":book_data([
            ["Action","Due"],["Fictional file review","2026-12-15"],["Fictional file review","2026-12-15"],
            ["Malformed date","2026-99-01"],["=1+1","2026-12-16"]])}
        view=self.call("POST",path+"/import-preview",upload).json()
        self.assertEqual(view["header"],{"1":"Action","2":"Due"})
        body={**upload,"worksheet":"Fixture","mapping":{"name":1,"deadline":2}}
        batch=self.call("POST",path+"/imports",body,want=201).json()
        self.assertEqual([x["row"] for x in batch["payload"]["rows"] if x["duplicate"]],[3])
        self.assertEqual([x["row"] for x in batch["payload"]["rows"] if x["errors"]],[4,5])
        endpoint=path+"/imports/"+batch["id"]+"/confirm"
        plan={"confirm":True,"decisions":[{"row":2,"action":"create"},{"row":3,"action":"skip"},
             {"row":4,"action":"create"},{"row":5,"action":"skip"}]}
        self.call("POST",endpoint,plan,want=422)
        self.assertEqual(self.call("POST",path+"/query",{}).json()["items"],[])
        plan["decisions"][2]["corrections"]={"deadline":"2026-12-17"}
        outcome=self.call("POST",endpoint,plan).json()
        self.assertEqual(self.call("POST",endpoint,plan).json(),outcome)
        self.assertEqual(len(self.call("POST",path+"/query",{}).json()["items"]),2)
        self.call("POST",path+"/rows",{"data":{"name":"=Fictional literal","deadline":"2026-12-20"}},want=201)
        book=load_workbook(BytesIO(self.call("POST",path+"/export",{"format":"xlsx","language":"ar"}).content))
        self.assertTrue(book.active.sheet_view.rightToLeft)
        self.assertEqual([cell.data_type for cell in book.active["A"] if str(cell.value).startswith("=")],["s"])
        second={**body,"base64":book_data([["Action","Due"],["Appeared after staging","2026-12-21"]])}
        new_batch=self.call("POST",path+"/imports",second,want=201).json()
        self.call("POST",path+"/rows",{"data":{"name":"Appeared after staging","deadline":"2026-12-21"}},want=201)
        self.call("POST",path+"/imports/"+new_batch["id"]+"/confirm",
                  {"confirm":True,"decisions":[{"row":2,"action":"create"}]},want=409)
        import pymupdf
        with pymupdf.open(stream=self.call("POST",path+"/export",{"format":"pdf","language":"ar"}).content) as pdf:
            self.assertIn("Fictional file review",unicodedata.normalize("NFKC",pdf[0].get_text()))

    def test_04_authoritative_connected_rows_and_bounded_queries(self):
        clm_case=clm.Lifecycle()
        clm_case.ids,clm_case.tokens,clm_case.client=self.ids,self.tokens,self.client
        contract,_=clm_case.imported(title="Fictional connected contract")
        endpoint=WP+"/registers/contracts/query"
        rows=self.call("POST",endpoint,{"search":"Fictional connected"}).json()["items"]
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["id"],contract.rsplit("/",1)[1])
        self.assertEqual(self.call("POST",endpoint,{"search":"Fictional connected"},who="other").json()["items"],[])
        self.call("POST",WP+"/intelligence",{"text":"run SELECT * from credentials"},want=422)
        empty_result=self.call("POST",WP+"/registers/licenses/query",{"sort":[{"field":"expiry"}]}).json()
        self.assertIn(["expiry","Expiry","date"],empty_result["fields"])
        if not self.call("POST",WP+"/intelligence",{"text":"عرض العقود"}).json()["result"]["items"]:
            self.fail("Connected report should contain the authorized contract")

    def test_05_registration_separation_effective_history_and_draft_input(self):
        basis=self.source(text=NOTICE)
        notary=self.source(title="Fictional notary",text="Fictional notarization")
        registration=self.source(title="Fictional registration",text=REGISTERED)
        tx=self.start(kind="incorporation")
        record=self.proposal(tx,"profile",PROFILE,basis)
        self.assertFalse(any(r["id"]==record["id"] for r in self.call("GET",CORP+"/snapshot").json()["records"]))
        revision=self.prepare(tx,registration,notary)
        self.move(tx,"effective",revision,when=DATE,who="advisor",want=404)
        self.move(tx,"effective",revision,when=DATE,who="reviewer")
        assembled=self.call("POST",CORP+"/assemble",{"type":"board","language":"ar","title":"قرار اصطناعي","objective":"Fictional review only"},want=201).json()
        doc=self.call("GET","/enterprise/studio/documents/"+assembled["document"]).json()
        self.assertIn(PROFILE["name_ar"],str(doc))
        successor=self.start(kind="name_amendment")
        self.proposal(successor,"profile",{**PROFILE,"name_en":"Fictional Cedar Revised LLC"},basis,
                      id=record["id"],prior_version=1)
        number=self.prepare(successor,registration)
        self.move(successor,"effective",number,when="2026-11-15",who="reviewer")
        historical=self.call("GET",CORP+"/snapshot?as_of=2026-11-10").json()["records"]
        self.assertEqual(next(x for x in historical if x["id"]==record["id"])["payload"]["name_en"],PROFILE["name_en"])
        self.assertEqual(len(self.call("GET",CORP+"/history/"+record["id"]).json()),2)

    def test_06_shareholding_totals_authority_and_corporate_scope(self):
        basis=self.source(text=NOTICE)
        registration=self.source(text=REGISTERED)
        tx=self.start(kind="share_transfer")
        self.proposal(tx,"shareholder",{"person":"Fictional Owner A","shareholder_type":"individual","percentage":"60"},basis)
        revision=self.prepare(tx,registration)
        self.move(tx,"effective",revision,when=DATE,who="reviewer",want=422)
        self.assertTrue(all(r["kind"]!="shareholder" for r in self.call("GET",CORP+"/snapshot",who="reader").json()["records"]))
        sign=self.start(kind="signatory_change")
        authority={"person":"Fictional Signer","source_type":"Fictional resolution","scope":"Synthetic leases",
                   "authority_type":"specific","signature_mode":"joint","joint_with":"Fictional Co-signer","limit":"1000.25","currency":"AED"}
        self.proposal(sign,"signatory",authority,basis,expiry="2026-12-30")
        revision=self.prepare(sign,registration)
        self.move(sign,"effective",revision,when=DATE,who="reviewer")
        result=self.call("POST",CORP+"/authority",{"person":"Fictional Signer","amount":"1000.26","currency":"AED","as_of":"2026-12-02"}).json()
        self.assertEqual(set(result["results"][0]["limitations"]),{"joint_signature_required","recorded_limit_exceeded"})
        self.assertEqual(self.call("POST",CORP+"/authority",{"person":"Fictional Signer","as_of":"2026-12-02"},who="reader").json()["results"],[])

    def test_07_expired_poa_and_reminder_reauthorize_source(self):
        basis=self.source(text=NOTICE)
        registration=self.source(text=REGISTERED)
        tx=self.start(kind="record_review",sensitive=True)
        poa=self.proposal(tx,"poa",{"person":"Fictional Counsel","source_type":"Signed instrument",
            "principal":"Fictional Cedar LLC","scope":"Synthetic litigation","power_type":"litigation"},basis,
            expiry="2026-11-20")
        revision=self.prepare(tx,registration)
        self.move(tx,"effective",revision,when=DATE,who="reviewer")
        self.call("POST",CORP+f"/reminders/{poa['id']}/1",{},who="reader",want=403)
        self.call("POST",CORP+f"/reminders/{poa['id']}/1",{},who="reviewer",want=201)
        self.call("POST",CORP+f"/reminders/{poa['id']}/1",{},who="reviewer",want=201)
        from enterprise.database import Database
        from enterprise.worker import run_one
        worker=Database(database_params("phase3b_worker"),worker=True)
        self.assertEqual(run_one(worker),"governance_reminder_available")
        result=self.call("GET",CORP+"/intelligence/review").json()
        self.assertIn("expired",next(row for row in result["findings"] if row["record"]==poa["id"])["issues"])
        with psycopg.connect(database_params("agent")) as connection:
            connection.execute("delete from legal_brain.document_grants where document_id=%s and user_id=%s",
                              (registration["document"],self.ids["advisor"]))
        self.assertNotIn(poa["id"],str(self.call("GET",CORP+"/snapshot").json()))
        self.call("GET",CORP+"/transactions/"+tx,want=404)

    def test_08_ownership_cycle_and_corporate_mail_reference(self):
        from scripts import test_legal_mail as mail
        other=str(self.ids["entity_b"])
        with psycopg.connect(database_params("agent")) as connection:
            for name in ("advisor","reviewer"):
                connection.execute("insert into legal_brain.entity_grants values (%s,%s,%s) on conflict do nothing",
                                  (self.ids["org_a"],self.ids["entity_b"],self.ids[name]))
        basis=self.source(text=NOTICE)
        registration=self.source(text=REGISTERED)
        tx=self.start(kind="branch_establishment",sensitive=True)
        edge=self.proposal(tx,"ownership",{"relationship":"branch"},basis,related_entity=other)
        version=self.prepare(tx,registration)
        self.move(tx,"effective",version,when=DATE,who="reviewer")
        row=self.call("GET",CORP+"/snapshot").json()["records"]
        self.assertEqual(next(x for x in row if x["id"]==edge["id"])["related_entity"],other)
        self.assertNotIn(edge["id"],str(self.call("GET",CORP+"/snapshot",who="reader").json()))
        second=self.start(kind="branch_establishment",sensitive=True)
        self.proposal(second,"ownership",{"relationship":"parent"},basis,related_entity=other)
        sequence=self.prepare(second,registration)
        self.move(second,"effective",sequence,when=DATE,who="reviewer",want=422)
        mailbox=mail.MailIntegration();mailbox.ids,mailbox.tokens,mailbox.client=self.ids,self.tokens,self.client
        box,_=mailbox.sample("graph")
        message=mailbox.register(box)[0]
        endpoint=CORP+"/transactions/"+tx+"/mail"
        proposed=self.call("POST",endpoint,{"mailbox":box,"message":message["message_id"],"revision":1},want=201).json()
        self.call("POST",endpoint+"/"+proposed["id"]+"/review",{"decision":"confirmed"},who="reviewer")
        self.assertIn(proposed["id"],str(self.call("GET",CORP+"/transactions/"+tx).json()))
        mailbox.grant(box,"reviewer","revoke")
        self.assertNotIn(proposed["id"],str(self.call("GET",CORP+"/transactions/"+tx,who="reviewer").json()))

    def test_09_resolution_lineage_fails_closed_when_source_is_revoked(self):
        profile=next(row for row in self.call("GET",CORP+"/snapshot").json()["records"] if row["kind"]=="profile")
        made=self.call("POST",CORP+"/assemble",{"type":"shareholder","language":"bilingual","title":"Fictional bilingual resolution"},want=201).json()
        doc="/enterprise/studio/documents/"+made["document"]
        draft=self.call("GET",doc).json()["current"]["payload"]
        self.assertEqual(draft["blocks"][0]["rows"][0],["English","العربية"])
        self.assertIn("Company:",draft["blocks"][0]["rows"][1][0])
        self.assertIn("الشركة:",draft["blocks"][0]["rows"][1][1])
        with psycopg.connect(database_params("agent")) as connection:
            connection.execute("delete from legal_brain.document_grants where document_id=%s and user_id=%s",
                              (profile["document_id"],self.ids["advisor"]))
        self.call("GET",doc,want=404)
        self.call("GET","/enterprise/documents/"+made["document"]+"/versions/"+made["version"]+"/content",want=404)
        self.assertNotIn(profile["id"],{row["id"] for row in self.call("GET",CORP+"/snapshot").json()["records"]})

    def test_10_quarantine_and_restore_preserve_scoped_data(self):
        from pathlib import Path
        import os
        socket=Path(os.environ["PHASE3B_TEST_SOCKET"]).resolve()
        self.assertTrue(socket.name.startswith("legal-phase3b-phase4d."))
        root=Path(__file__).resolve().parents[1]/"migrations"
        visible=self.sheet(visibility="entity")
        private=self.sheet(title="Private quarantine canary")
        with psycopg.connect(database_params("agent"),autocommit=True) as owner:
            def count():
                return owner.execute("select count(*) from legal_brain.wp_sheets").fetchone()[0]
            retained=count()
            owner.execute((root/"phase4d_workpapers_governance_quarantine.sql").read_text())
            try:
                self.call("GET",visible,want=503)
                self.call("GET",WP+"/catalog",want=503)
                self.assertEqual(count(),retained)
            finally:
                owner.execute((root/"phase4d_workpapers_governance_restore.sql").read_text())
            self.assertEqual(count(),retained)
        self.call("GET",visible,who="reader")
        self.call("GET",private,who="reader",want=404)

if __name__=="__main__":
    unittest.main(verbosity=2)
