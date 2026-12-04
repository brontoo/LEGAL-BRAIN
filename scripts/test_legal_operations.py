"""Synthetic Phase 5A migration, calendar, isolation and private worker acceptance."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC,date,datetime,timedelta
from uuid import uuid4
import unittest
from pathlib import Path

import psycopg
from fastapi.testclient import TestClient

from enterprise.database import Database
from enterprise.worker import run_one
from operations.calendar import calculate,next_occurrence,scheduled,window
from scripts.test_enterprise_foundation import database_params,seed
from scripts.test_knowledge_administration import token
from scripts.test_knowledge_hub import app_fixture

ROOT="/enterprise/operations"


def add_authority(conn,ids):
    document,version=uuid4(),uuid4()
    content=b"Fictional test authority. No actual legal period. For isolated workflow acceptance only."
    partition=(ids["org_a"],ids["entity_a"],document)
    conn.execute("""insert into legal_brain.documents(org_id,entity_id,id,title,kind,created_by,confidential)
      values(%s,%s,%s,'Fictional authority record','knowledge',%s,false)""",(*partition,ids["advisor"]))
    conn.execute("""insert into legal_brain.document_versions(org_id,entity_id,document_id,id,sequence,filename,mime_type,content,digest,created_by)
      values(%s,%s,%s,%s,1,'authority.txt','text/plain',%s,encode(sha256(%s),'hex'),%s)""",
      (*partition,version,content,content,ids["advisor"]))
    return document,version


def add_litigation(conn,ids):
    matter=(ids["org_a"],ids["entity_a"],ids["matter"])
    proceeding=uuid4()
    conn.execute("""insert into legal_brain.lit_matters(org_id,entity_id,matter_id,reference,title,category,advisor,created_by,profile)
      values(%s,%s,%s,'SYNTH-LIT','Fictional payment dispute','commercial',%s,%s,'{}')""",
      (*matter,ids["advisor"],ids["advisor"]))
    conn.execute("""insert into legal_brain.lit_proceedings(org_id,entity_id,matter_id,id,level,forum,reference,profile,created_by)
      values(%s,%s,%s,%s,'first_instance','Fictional court','SYNTH-HEARING','{}',%s)""",(*matter,proceeding,ids["advisor"]))
    entries=[]
    for text in ("Fictional directions hearing","Fictional evidence hearing"):
        import json
        entry=uuid4()
        conn.execute("""insert into legal_brain.lit_entries
          (org_id,entity_id,matter_id,id,proceeding_id,kind,document_id,version_id,status,payload,created_by)
          values(%s,%s,%s,%s,%s,'hearing',%s,%s,'confirmed',%s::jsonb,%s)""",
        (*matter,entry,proceeding,ids["document"],ids["version"],
         json.dumps({"title":text,"date":"2026-12-10","time":"10:00","timezone":"Asia/Dubai"}),ids["advisor"]))
        entries.append(entry)
    return entries


class CalendarArithmetic(unittest.TestCase):
    def test_synthetic_business_calendar_and_month_end(self):
        trigger=date(2026,12,4)
        holiday=date(2026,12,7)
        self.assertEqual(calculate(trigger,1,"business",{5,6},[holiday],False),date(2026,12,8))
        self.assertEqual(calculate(trigger,1,"business",{5,6},[holiday],True),trigger)
        january=scheduled(datetime(2026,1,31,9),"Asia/Dubai")
        february=next_occurrence(january,"Asia/Dubai","monthly",31)
        self.assertEqual(february.date(),date(2026,2,28))
        self.assertEqual(next_occurrence(february,"Asia/Dubai","monthly",31).date(),date(2026,3,31))

    def test_time_zone_boundaries_and_dst_ambiguity(self):
        self.assertEqual(scheduled(datetime(2026,12,5,1),"Asia/Dubai"),datetime(2026,12,4,21,tzinfo=UTC))
        for instant in (datetime(2026,3,8,2,30),datetime(2026,11,1,1,30)):
            with self.assertRaisesRegex(ValueError,"ambiguous"):
                scheduled(instant,"America/New_York")
        begin,end=window(date(2026,3,8),date(2026,3,9),"America/New_York")
        self.assertEqual(end-begin,timedelta(hours=23))


class OperationsIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ids=seed(database_params("agent"))
        with psycopg.connect(database_params("agent")) as conn:
            cls.document,cls.version=add_authority(conn,cls.ids)
            cls.hearings=add_litigation(conn,cls.ids)
        app,cls.store=app_fixture()
        cls.client=TestClient(app)
        cls.tokens={role:token(cls.client,role) for role in ("advisor","reviewer","reader","other")}
        cls.worker=Database(database_params("phase3b_worker"),worker=True)

    def headers(self,role="advisor"):
        org,entity=("org_b","entity_c") if role=="other" else ("org_a","entity_a")
        return {"authorization":"Bearer "+self.tokens[role],
                "x-legal-brain-organization":str(self.ids[org]),"x-legal-brain-entity":str(self.ids[entity])}

    def get(self,path,role="advisor",**params):
        return self.client.get(ROOT+path,headers=self.headers(role),params=params)

    def post(self,path,data,role="advisor",want=200):
        result=self.client.post(ROOT+path,headers=self.headers(role),json=data)
        self.assertEqual(result.status_code,want,result.text)
        return result.json()

    def task(self,title="Fictional review",**values):
        return self.post("/tasks",{"key":str(uuid4()),"title":title}|values,want=201)

    def action(self,item,action,role="advisor",want=200,**fields):
        return self.post(f"/items/{item['id']}/action",{"expected":item["revision"],"action":action}|fields,role,want)

    def agenda(self,role="advisor",**values):
        result=self.get("/agenda",role,**({"start":"2026-12-01","end":"2027-01-02"}|values))
        self.assertEqual(result.status_code,200,result.text)
        return result.json()

    def test_01_source_calendar_authorization_and_revisions(self):
        self.assertEqual(self.client.get(ROOT+"/agenda").status_code,401)
        sources=self.agenda(matter=str(self.ids["matter"]))["sources"]
        self.assertEqual(len(sources),2)
        self.assertEqual({row["basis"] for row in sources},{"appointment"})
        self.assertTrue(all(row["source_event_at"] for row in sources))
        self.assertEqual(self.agenda("other")["sources"],[])
        self.assertEqual(self.agenda("reader")["sources"],[])
        brief=self.get("/briefing",day="2026-12-10")
        self.assertEqual(brief.status_code,200,brief.text)
        self.assertEqual(len(brief.json()["hearings"]),2)
        self.assertEqual(len(brief.json()["conflicts"]),1)
        first=sources[0]
        values={"key":str(uuid4()),"title":"Fictional hearing preparation","matter":str(self.ids["matter"]),
                "origin":{"module":"litigation","id":first["id"],"version":first["version"]}}
        item=self.post("/tasks",values,want=201)
        self.assertEqual(self.post("/tasks",values,want=201)["id"],item["id"])
        with psycopg.connect(database_params("agent")) as conn:
            conn.execute("update legal_brain.lit_entries set revision=revision+1 where id=%s",(first["id"],))
        self.assertEqual(self.get(f"/items/{item['id']}").status_code,404)
        self.assertEqual(len(self.agenda()["sources"]),2)

    def test_02_dependencies_independent_completion_and_reopening(self):
        prerequisite=self.task("Fictional prerequisite")
        parent=self.task(assignee=str(self.ids["advisor"]),reviewer=str(self.ids["reviewer"]),approval_required=True)
        self.assertEqual(self.get(f"/items/{parent['id']}","other").status_code,404)
        self.post(f"/items/{parent['id']}/action",{"action":"assign","expected":1,"assignee":str(self.ids["other"])},want=404)
        parent=self.post(f"/items/{parent['id']}/dependencies",{"requires":prerequisite["id"],"expected":1},want=201)
        self.post(f"/items/{prerequisite['id']}/dependencies",{"requires":parent["id"],"expected":1},want=409)
        self.action(parent,"complete",want=409)
        self.assertEqual(self.action(prerequisite,"complete")["state"],"done")
        pending=self.action(parent,"submit")
        self.assertEqual(pending["state"],"review")
        self.action(pending,"approve",want=404)
        finished=self.action(pending,"approve",role="reviewer")
        self.assertEqual(finished["state"],"done")
        self.assertEqual(self.action(finished,"reopen")["state"],"open")
        self.assertEqual(len(self.get(f"/items/{parent['id']}").json()["history"]),5)

    def test_03_internal_request_sla_and_independent_closure(self):
        self.post("/policies/sla",{"category":"contract_review","hours":24},want=201)
        request=self.post("/requests",{"category":"contract_review","title":"Fictional business department intake",
                     "note":"Review a fictional agreement","key":str(uuid4())},role="reader",want=201)
        self.assertEqual(request["payload"]["sla"]["hours"],24)
        self.assertEqual(request["state"],"triage")
        assigned=self.action(request,"assign",assignee=str(self.ids["advisor"]),reviewer=str(self.ids["reviewer"]))
        started=self.action(assigned,"start")
        waiting=self.action(started,"submit")
        self.assertEqual(waiting["state"],"review")
        self.assertEqual(self.action(waiting,"approve",role="reviewer")["state"],"closed")

    def test_04_qualified_rule_calculation_and_revoked_evidence(self):
        authority={"document":str(self.document),"version":str(self.version)}
        rule=self.post("/policies/rules",{"label":"Fictional business rule","jurisdiction":"Synthetic only","authority":authority,"days":1,"method":"business","cutoff":"15:00",
          "calendar":{"zone":"Asia/Dubai","weekend":[5,6],"holidays":["2026-12-07"],"source":"Fictional approved fixture"}},
          want=201)
        self.post(f"/policies/rules/{rule['id']}/1/approve",{},want=404)
        payload={"title":"Fictional external deadline","key":str(uuid4()),"trigger":"Fictional event","trigger_date":"2026-12-04",
              "jurisdiction":"Synthetic only","days":1,"method":"business","assumptions":"No real law is used",
              "rule":rule["id"],"rule_version":1}
        self.post("/deadlines",{**payload,"days":3},want=422)
        candidate=self.post("/deadlines",payload,want=201)
        self.assertEqual(candidate["state"],"candidate")
        self.assertEqual(candidate["due_at"][:10],"2026-12-08")
        self.action(candidate,"confirm",role="reviewer",want=409)
        self.post(f"/policies/rules/{rule['id']}/1/approve",{},role="reviewer")
        self.action(candidate,"confirm",want=404)
        confirmed=self.action(candidate,"confirm",role="reviewer")
        self.assertEqual(confirmed["state"],"confirmed")
        self.assertEqual(datetime.fromisoformat(confirmed["due_at"]),datetime(2026,12,8,11,tzinfo=UTC))
        self.action(confirmed,"reschedule",due="2026-12-30T10:00",want=404)
        recalculated=self.action(confirmed,"recalculate",trigger_date="2026-12-05",assumptions="Changed synthetic trigger")
        self.assertEqual(recalculated["state"],"candidate")
        self.assertEqual(recalculated["due_at"][:10],"2026-12-08")
        with psycopg.connect(database_params("agent")) as conn:
            conn.execute("update legal_brain.documents set archived_at=now() where id=%s",(self.document,))
        self.assertEqual(self.get(f"/items/{confirmed['id']}").status_code,404)

    def test_05_reminder_dedupe_delivery_ack_and_stale_reschedule(self):
        task=self.task(due="2030-12-04T09:00:00+04:00",assignee=str(self.ids["advisor"]),recurring="weekly")
        values={"expected":1,"offsets":[0,-60]}
        path=f"/items/{task['id']}/reminders"
        first=self.post(path,values,want=201)
        self.assertEqual(first,self.post(path,values,want=201))
        with psycopg.connect(database_params("agent")) as conn:
            conn.execute("update legal_brain.ops_reminders set due_at=now()-interval '1 minute' where id=%s",(first[0]["id"],))
        self.assertEqual(run_one(self.worker),"available")
        inbox=self.get("/notifications").json()
        self.assertTrue(any(row["state"]=="available" for row in inbox))
        self.post(f"/notifications/{first[0]['id']}/acknowledge",{})
        revised=self.action(task,"reschedule",due="2030-12-05T09:00:00+04:00")
        with psycopg.connect(database_params("agent")) as conn:
            conn.execute("update legal_brain.ops_reminders set due_at=now()-interval '1 minute' where id=%s",(first[1]["id"],))
        self.assertEqual(run_one(self.worker),"cancelled")
        self.assertEqual(self.get("/notifications").json(),[])
        completed=self.action(revised,"complete")
        next_item=self.action(completed,"next")
        self.assertEqual(next_item["due_at"][:10],"2030-12-12")
        self.assertEqual(self.action(completed,"next")["id"],next_item["id"])

    def test_06_concurrent_writes_and_recipient_revocation(self):
        row=self.task(due="2026-12-10T10:00:00+04:00",assignee=str(self.ids["reviewer"]))
        path=f"/items/{row['id']}/action"
        def reschedule(day):
            return self.client.post(ROOT+path,headers=self.headers(),json={"expected":1,"action":"reschedule",
              "due":f"2026-12-{day}T10:00:00+04:00"}).status_code
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(reschedule,[11,12])),[200,409])
        notice=self.post(f"/items/{row['id']}/reminders",{"expected":2,"offsets":[0]},want=201)[0]
        with psycopg.connect(database_params("agent")) as conn:
            conn.execute("update legal_brain.ops_reminders set due_at=now()-interval '1 minute' where id=%s",(notice["id"],))
            conn.execute("delete from legal_brain.entity_grants where (org_id,entity_id,user_id)=(%s,%s,%s)",
                          (self.ids["org_a"],self.ids["entity_a"],self.ids["reviewer"]))
        self.assertEqual(run_one(self.worker),"cancelled")
        self.assertNotIn(notice["id"],str(self.get("/notifications","reviewer").json()))


    def test_07_worker_recovers_from_transient_failure(self):
        task=self.task(due="2030-12-10T12:00:00+04:00", assignee=str(self.ids["advisor"]))
        path=f"/items/{task['id']}/reminders"
        reminder=self.post(path,{"expected":1,"offsets":[0]},want=201)[0]
        with psycopg.connect(database_params("agent")) as conn:
            conn.execute("update legal_brain.ops_reminders set due_at=now()-interval '1 minute' where id=%s",(reminder["id"],))
            conn.execute("""create function legal_brain.ops_fixture_fail_once() returns trigger
              language plpgsql as $$ begin
                if new.state='available' and old.attempts=0 then
                  raise serialization_failure using message='Synthetic transient worker failure';
                end if;
                return new;
              end $$""")
            conn.execute("""create trigger ops_fixture_fail_once before update on legal_brain.ops_reminders
                          for each row execute function legal_brain.ops_fixture_fail_once()""")
        self.assertEqual(run_one(self.worker),"retry")
        self.assertEqual(run_one(self.worker),"idle")
        with psycopg.connect(database_params("agent")) as conn:
            conn.execute("update legal_brain.ops_reminders set retry_at=now() where id=%s",(reminder["id"],))
        self.assertEqual(run_one(self.worker),"available")
        self.assertEqual(run_one(self.worker),"idle")


    def test_08_operations_quarantine_restore_preserves_history_and_isolation(self):
        row=self.task(title="Fictional recovery record")
        folder=Path(__file__).resolve().parents[1]/"migrations"
        with psycopg.connect(database_params("agent"),autocommit=True) as owner:
            owner.execute((folder/"phase5a_legal_operations_quarantine.sql").read_text())
            try:
                self.assertIn(self.get(f"/items/{row['id']}").status_code,(404,503))
                self.assertEqual(run_one(self.worker),"idle")
                self.assertEqual(owner.execute("select count(*) from legal_brain.ops_history where item=%s",(row["id"],)).fetchone()[0],1)
            finally:
                owner.execute((folder/"phase5a_legal_operations_restore.sql").read_text())
        self.assertEqual(self.get(f"/items/{row['id']}").json()["item"]["title"],row["title"])
        self.assertEqual(self.get(f"/items/{row['id']}","other").status_code,404)


if __name__=="__main__":
    unittest.main()
