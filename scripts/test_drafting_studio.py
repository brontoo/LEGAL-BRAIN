"""Synthetic reusable Phase 3D integration tests against an isolated PostgreSQL socket."""

import hashlib
from io import BytesIO
import json
import unittest
from unittest.mock import patch
from uuid import uuid4
from zipfile import ZipFile

import psycopg
from fastapi.testclient import TestClient

from knowledge.fixture import archive
from knowledge.provider import Change
from knowledge.sync import Synchronizer
from scripts.test_knowledge_hub import INGRESS, app_fixture, database_params, provision, sync_connection

BASE = "/enterprise/studio"


class StudioIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ids,cls.connector = provision()
        cls.drive = archive()
        cls.connection = sync_connection()
        cls.sync = Synchronizer(cls.connection,cls.drive,cls.connector)
        cls.sync.run(reconcile=True)
        cls.client = TestClient(app_fixture()[0])
        cls.tokens = {}
        for role in ("advisor","reviewer","stranger","reader","other"):
            response = cls.client.post("/enterprise/login",headers={"x-legal-brain-service":INGRESS},json={
                "email":role+"@example.invalid", "password":"synthetic-password"})
            cls.tokens[role]=response.json()["session"]

    @classmethod
    def tearDownClass(cls):
        cls.connection.close()

    def headers(self,role="advisor",matter=None):
        org,entity = {"other":("org_b","entity_c"),"stranger":("org_a","entity_b")}.get(role,("org_a","entity_a"))
        data = {"authorization":"Bearer "+self.tokens[role],"x-legal-brain-organization":str(self.ids[org]),
                "x-legal-brain-entity":str(self.ids[entity])}
        if matter:
            data["x-legal-brain-matter"]=str(self.ids[matter])
        return data

    def request(self,method,path,body=None,role="advisor",matter=None,want=200):
        response=self.client.request(method,path,headers=self.headers(role,matter),json=body)
        self.assertEqual(response.status_code,want,response.text[:360] if not response.is_success else str(response))
        return response

    def start(self,name="FICTIONAL drafting assignment",kind="defence",language="ar",matter=None,intake=None):
        value=self.request("POST",BASE+"/documents",{"title":name,"document_type":kind,"language":language,
                            "intake":intake or {}},matter=matter,want=201).json()
        return value["document"]["id"], value["current"]

    def edit(self,doc,prior,text=None,want=201,matter=None,candidate=None):
        payload=prior["payload"]
        if text is not None:
            payload["blocks"][0]["text"]=text
            payload["blocks"][0]["runs"]=[]
        body={"base":prior["id"],"base_digest":prior["digest"],"name":"Synthetic revision",
              "summary":"Checked fixture","draft":payload,"candidate":candidate}
        return self.request("POST",BASE+"/documents/"+doc+"/versions",body,want=want,matter=matter)

    def lookup(self,query="المادة ١٢"):
        return self.request("GET","/enterprise/knowledge/search?q="+query).json()["rows"][0]

    def anchor(self,block,row,quote,**more):
        return dict(block=block,chunk_id=row["id"],version_id=row["version_id"],page=row["passage"]["page"],
                    reference=row["passage"]["article"] or "",claim=quote,quote=quote,stance="supports",**more)

    def test_01_editing_scope_history_locks_and_compare(self):
        doc,a=self.start(intake={"represented":"شركة ألف الافتراضية","amount":"AED 700","facts":"2026-01-15 تسلّم افتراضي"})
        b=self.edit(doc,a,"شركة ألف الافتراضية تتمسك بمبلغ AED 700.").json()
        self.edit(doc,a,"Stale overwritten",want=409)
        self.assertNotEqual(a["digest"],b["digest"])
        self.assertEqual(a["payload"]["blocks"][1:],b["payload"]["blocks"][1:])
        query=f"?before={a['id']}&after={b['id']}"
        cmp=self.request("GET",BASE+"/documents/"+doc+"/compare"+query).json()
        self.assertEqual(len(cmp["changes"]),1)
        self.assertEqual(cmp["mode"],"APPLICATION_COMPARISON")
        b["payload"]["blocks"][0]["locked"]=True
        c=self.edit(doc,b).json()
        self.edit(doc,c,"Different while locked",want=409)
        for role in ("stranger","other","reader"):
            self.request("GET",BASE+"/documents/"+doc,role=role,want=404)
            self.request("GET",BASE+"/documents/"+doc+"/compare"+query,role=role,want=404)
        real=self.request("GET",BASE+"/documents/"+doc).json()
        self.assertEqual(real["current"]["sequence"],3)
        self.assertEqual(real["chronology"][0]["status"],"REQUIRES_LAWYER_CONFIRMATION")

    def test_02_exact_evidence_unsupported_contradiction_and_bad_page(self):
        doc,a=self.start()
        hit=self.lookup()
        block=a["payload"]["blocks"][0]["id"]
        quote=hit["chunk_content"].strip()
        text=quote+"\nThe disputed proposal does not follow automatically."
        ref=self.anchor(block,hit,quote)
        ref["claim"]="The disputed proposal does not follow automatically."
        ref["stance"]="contrary"
        a["payload"]["references"]=[ref]
        b=self.edit(doc,a,text).json()
        found=b["findings"][0]
        self.assertTrue(found["usable"])
        self.assertEqual(found["dimensions"]["proposition"],"SUPPORT_NOT_ESTABLISHED")
        self.assertEqual(found["dimensions"]["human_approval"],"NOT_APPROVED")
        review=self.request("POST",BASE+"/office",{"character":"inspector","operation":"opposing_review",
            "document":doc,"version":b["id"]}).json()
        self.assertTrue(any(entry["code"]=="contrary_or_limiting_evidence" for entry in review["output"]["checks"]))
        b["payload"]["references"][0]["page"]=99
        self.edit(doc,b,want=404)
        b["payload"]["references"][0]["page"]=hit["passage"]["page"]
        b["payload"]["references"][0]["version_id"]=str(uuid4())
        self.edit(doc,b,want=404)
        b["payload"]["references"][0]["version_id"]=hit["version_id"]
        b["payload"]["references"][0]["quote"]="fabricated evidence"
        c=self.edit(doc,b).json()
        self.assertFalse(c["hard_ready"])
        self.request("POST",f"/enterprise/documents/{doc}/versions/{c['id']}/approvals",{},want=409)

    def test_03_actual_approval_boundary_export_and_style(self):
        doc,a=self.start(kind="nda",language="en")
        a["payload"]["notes"]=[{"block":a["payload"]["blocks"][0]["id"],"kind":"internal_review",
                               "text":"Sensitive internal fixture marker"}]
        b=self.edit(doc,a,"Fictional supplier may use information for evaluation.").json()
        binary={"version":b["id"],"format":"docx","mode":"clean"}
        endpoint=BASE+"/documents/"+doc+"/export"
        self.request("POST",endpoint,binary,want=409)
        self.request("POST",endpoint,{**binary,"mode":"review"},role="other",want=404)
        self.request("POST",BASE+"/documents/"+doc+"/share",{"reviewer":str(self.ids["stranger"])},want=404)
        self.request("POST",BASE+"/documents/"+doc+"/share",{"reviewer":str(self.ids["reviewer"])})
        ticket=self.request("POST",f"/enterprise/documents/{doc}/versions/{b['id']}/approvals",{}).json()["id"]
        decision={"decision":"approved","reason":"verified"}
        self.request("POST","/enterprise/approvals/"+ticket,decision,want=404)
        self.request("POST","/enterprise/approvals/"+ticket,decision,role="reviewer")
        approved=self.request("POST",endpoint,binary)
        self.assertEqual(approved.headers["x-document-sha256"],hashlib.sha256(approved.content).hexdigest())
        with ZipFile(BytesIO(approved.content)) as file:
            self.assertNotIn(b"Sensitive internal fixture marker",file.read("word/document.xml"))
        notes=self.request("POST",endpoint,{**binary,"mode":"annotated"})
        with ZipFile(BytesIO(notes.content)) as file:
            self.assertIn(b"Sensitive internal fixture marker",file.read("word/document.xml"))
        style=self.request("POST",BASE+"/style/promote",{"document":doc,"version":b["id"],"base":0}).json()
        self.assertEqual(style["settings"]["register_style"],"formal")
        self.assertNotIn("Fictional",json.dumps(style))
        self.assertIsNone(self.request("GET",BASE+"/style",role="reviewer").json())
        self.request("POST",BASE+"/style",{"base":style["revision"],"enabled":False})
        c=self.edit(doc,b,"Revised synthetic confidential obligations.").json()
        self.request("POST",endpoint,binary,want=409)
        self.request("POST",endpoint,{**binary,"version":c["id"]},want=409)
        self.request("GET",f"/enterprise/documents/{doc}/versions/{b['id']}/content",want=404)
        self.request("POST",f"/enterprise/documents/{doc}/versions/{c['id']}/jobs",
                     {"idempotency_key":str(uuid4())},want=404)

    def test_04_office_delegation_template_contract_and_native_redline(self):
        doc,a=self.start(kind="referral",language="bilingual")
        self.assertEqual({part["direction"] for part in a["payload"]["blocks"]},{"rtl","ltr"})
        b=self.edit(doc,a,"The fictional principal owes AED 7,000.").json()
        action={"character":"inspector","operation":"contract_review","document":doc,"version":b["id"]}
        self.assertEqual(self.request("POST",BASE+"/office",action).json()["method"],"DETERMINISTIC")
        self.request("POST",BASE+"/office",{**action,"character":"library"},want=422)
        c=self.edit(doc,b,"The fictional principal owes AED 8,000.").json()
        file=self.request("POST",BASE+"/documents/"+doc+"/export",{"version":c["id"],"comparison_base":b["id"],
                           "format":"docx","mode":"tracked"})
        with ZipFile(BytesIO(file.content)) as package:
            xml=package.read("word/document.xml")
            for item in (b"<w:ins ",b"<w:del ",b"<w:delText>",b"7,000",b"8,000"):
                self.assertIn(item,xml)

    def test_05_generation_is_bound_and_section_isolated(self):
        doc,a=self.start(kind="opinion",language="en")
        b=self.edit(doc,a,"Keep parties unchanged. Keep AED 500.").json()
        block=b["payload"]["blocks"][0]["id"]
        candidate="Keep the fictional amount at AED 500."
        binding={"document":doc,"version":b["id"],"block":block,
                 "selection":"Keep AED 500.","intent":"terminology"}

        def fixture_stream(*args,**kwargs):
            yield "final", candidate

        with patch("main._stream_agent",fixture_stream):
            streamed=self.request("POST","/generate",{"prompt":"Fixture section","studio":binding})
        events=[json.loads(line.removeprefix("data: ")) for line in streamed.text.splitlines() if line.startswith("data: ")]
        mock_result=next(entry for entry in events if entry["type"]=="done")
        proposal={"session_id":mock_result["session_id"],"text":candidate,"block":block,"selection":binding["selection"]}
        b["payload"]["blocks"][1]["text"]="Forbidden collateral edit"
        self.edit(doc,b,"Keep parties unchanged. "+candidate,want=409,candidate=proposal)
        b["payload"]["blocks"][1]["text"]=""
        c=self.edit(doc,b,"Keep parties unchanged. "+candidate,candidate=proposal).json()
        self.assertEqual(c["payload"]["blocks"][1:],b["payload"]["blocks"][1:])
        self.request("POST","/generate",{"prompt":"Fixture section","studio":binding},want=409)

    def test_06_revocation_blocks_metadata_revision_review_and_export(self):
        self.drive.add("studio-revoke","nested",b"Independent fictional proof statement for studio.")
        self.sync.run()
        hit=self.lookup("independent fictional proof")
        doc,a=self.start(kind="opinion",language="en")
        text=hit["chunk_content"]
        a["payload"]["references"]=[self.anchor(a["payload"]["blocks"][0]["id"],hit,text)]
        b=self.edit(doc,a,text).json()
        self.request("GET",BASE+"/documents/"+doc)
        self.drive.acls["studio-revoke"]=[{"type":"group","role":"reader","emailAddress":"unknown@example.invalid"}]
        self.drive.events.append(Change("studio-revoke"))
        self.sync.run(jobs=0)
        self.request("GET",BASE+"/documents/"+doc,want=404)
        self.request("GET",BASE+"/documents/"+doc+"?version="+b["id"],want=404)
        self.request("POST",BASE+"/documents/"+doc+"/export",{"version":b["id"],"format":"pdf","mode":"review"},want=404)
        self.request("POST",BASE+"/office",{"character":"sealer","operation":"quality","document":doc,"version":b["id"]},want=404)
        self.assertNotIn(doc,[row["id"] for row in self.request("GET","/enterprise/documents").json()])
        self.sync.run()

    def test_07_concurrent_writes_have_one_winner(self):
        from concurrent.futures import ThreadPoolExecutor
        import copy

        doc, version = self.start(kind="opinion", language="en")
        def writer(mark):
            payload=copy.deepcopy(version["payload"])
            payload["blocks"][0]["text"]="Synthetic parallel edit "+mark
            return self.client.post(BASE+"/documents/"+doc+"/versions",headers=self.headers(),json={
                "base":version["id"],"base_digest":version["digest"],"name":mark,"draft":payload}).status_code
        with ThreadPoolExecutor(max_workers=2) as executor:
            codes=list(executor.map(writer,["a","b"]))
        self.assertEqual(sorted(codes),[201,409])
        self.assertEqual(self.request("GET",BASE+"/documents/"+doc).json()["current"]["sequence"],2)

    def test_08_vector_publication_uses_existing_scoped_profile(self):
        from enterprise.database import Scope
        from enterprise.identity import token_digest
        from enterprise.scoped_data import ScopedData

        self.drive.add("studio-vector","fixture-laws",b"Fictional compatibility-vector publication.")
        vector=[1.0]+[0.0]*1023
        worker=Synchronizer(self.connection,self.drive,self.connector,
                            fixture_encoder=lambda texts:[vector for _ in texts])
        worker.run()
        source=self.connection.execute("""select p.document_id from legal_brain.knowledge_sources p
            where external_id='studio-vector' and state='ready'""").fetchone()
        self.assertIsNotNone(source)
        def matches(actor, entity):
            _, access=app_fixture()[1].get_access(token_digest(self.tokens[actor]),
                Scope(self.ids["org_a"],self.ids[entity]),"archive.search",uuid4())
            return ScopedData(access).rpc("match_legal_documents",
                {"query_embedding":vector,"match_threshold":0.9,"match_count":8}).execute().data
        self.assertTrue(any("compatibility-vector" in row["chunk_content"] for row in matches("advisor","entity_a")))
        self.assertFalse(matches("stranger","entity_b"))
        self.drive.acls["studio-vector"]=[]
        self.drive.events.append(Change("studio-vector"))
        worker.run(jobs=0)
        self.assertFalse(any("compatibility-vector" in row["chunk_content"] for row in matches("advisor","entity_a")))

    def test_09_ocr_transcription_is_versioned_and_required_for_quote(self):
        from scripts.test_knowledge_parser import ARABIC, image_pdf, scan
        from functools import partial
        from knowledge.parser import parse
        import os

        self.drive.add("studio-ocr","nested",image_pdf(scan(ARABIC)),mime="application/pdf")
        worker = Synchronizer(self.connection,self.drive,self.connector,
                              parser=partial(parse,tessdata=os.environ.get("PHASE3C_TESSDATA")))
        worker.run()
        source=self.connection.execute("""select document_id,current_version_id from legal_brain.knowledge_sources
                where external_id='studio-ocr'""").fetchone()
        self.assertIsNotNone(source["current_version_id"])
        d,v=str(source["document_id"]),str(source["current_version_id"])
        path=BASE+f"/ocr/{d}/1"
        original=self.request("GET",path+"?version="+v).json()
        self.assertEqual(original["status"],"UNREVIEWED_OCR")
        self.assertTrue(self.request("GET",path+"/image?version="+v).content.startswith(b"\x89PNG"))
        self.request("GET",path+"?version="+v,role="other",want=404)
        quotation="نص تجريبي راجعه مستخدم الاختبار."
        edit={"version":v,"base":0,"corrected_text":quotation,"reason":"Fictional proof of history"}
        self.request("POST",path,edit,want=201)
        self.request("POST",path,edit,want=409)
        row=self.request("GET",path+"?version="+v).json()
        self.assertEqual(row["history"][0]["corrected_text"],quotation)
        self.assertEqual(row["original"],original["original"])
        with psycopg.connect(database_params("agent")) as conn:
            chunk=conn.execute("select id from legal_brain.knowledge_chunks where document_id=%s limit 1",(d,)).fetchone()[0]
        doc,a=self.start()
        anchor={"block":a["payload"]["blocks"][0]["id"],"version_id":v,"chunk_id":chunk,"quote":quotation,
                "claim":quotation,"page":1}
        a["payload"]["references"]=[anchor]
        b=self.edit(doc,a,quotation).json()
        self.assertFalse(b["findings"][0]["usable"])
        b["payload"]["references"][0]["transcription_revision"]=1
        c=self.edit(doc,b).json()
        self.assertTrue(c["findings"][0]["usable"])
        self.assertEqual(c["findings"][0]["dimensions"]["quotation"],"EXACT_REVIEWED_TRANSCRIPTION")
        self.request("POST",path,{**edit,"base":1},want=201)
        self.request("GET",BASE+"/documents/"+doc,want=404)


if __name__ == "__main__":
    unittest.main()
