"""Isolated corpus administration, review, ranking and worker acceptance."""

import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
import psycopg
from psycopg.rows import dict_row

from enterprise.database import Database, Scope
from enterprise.identity import token_digest
from enterprise.scoped_data import ScopedData
from enterprise.worker import run_one
from scripts.test_enterprise_foundation import INGRESS, database_params, seed
from scripts.test_knowledge_hub import app_fixture


ROOT = "/enterprise/knowledge"
ADMIN = ROOT + "/admin"
VECTOR = "[1" + ",0"*1023 + "]"
ZERO = "[0,1" + ",0"*1022 + "]"
ARTICLE = "المادة ١٢ تمنح سجلا اصطناعيا. Fictional labour entitlement."
CONTRACT = "Fictional internal contract – indemnity and synthetic obligations."


def seed_corpus():
    ids = seed(database_params("agent"))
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
        conn.execute("""insert into public.legal_notices(document_name,chunk_content)
           values('Fictional incomplete record','Synthetic notice without a locator.')""")
    return ids,connector


def token(client, role):
    res = client.post("/enterprise/login",headers={"x-legal-brain-service":INGRESS},
                      json={"email":role+"@example.invalid","password":"synthetic-password"})
    if res.status_code != 200:
        raise AssertionError(res.text)
    return res.json()["session"]


class CorpusIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ids,cls.connector = seed_corpus()
        app,_ = app_fixture()
        cls.client = TestClient(app)
        cls.tokens = {role:token(cls.client,role) for role in ("advisor","reviewer","reader","other")}
        cls.base = ADMIN+"/"+str(cls.connector)

    def headers(self, role="advisor"):
        org,entity = ("org_b","entity_c") if role=="other" else ("org_a","entity_a")
        return {"authorization":"Bearer "+self.tokens[role],"x-legal-brain-organization":str(self.ids[org]),
                "x-legal-brain-entity":str(self.ids[entity])}

    def get(self, path, role="advisor", **params):
        return self.client.get(path,headers=self.headers(role),params=params)

    def post(self,path,payload,role="advisor"):
        return self.client.post(path,headers=self.headers(role),json=payload)

    def selection(self, title):
        rows=self.get(self.base,q=title).json()["rows"]
        self.assertEqual(len(rows),1,rows)
        key=rows[0]["key"]
        detail=self.get(f"{self.base}/groups/{key}").json()
        return {"key":key,"manifest":detail["manifest"],"revision":rows[0]["revision"] or 0},detail

    def decision(self, action, items, **fields):
        return self.post(self.base+"/decisions",{"action":action,"items":items,**fields})

    def metadata(self, **fields):
        return dict(kind="federal_legislation",jurisdiction="uae_federal",trust="official",
                    provenance="https://example.invalid/synthetic",confidence="high",completeness="complete",
                    confidentiality="public",currency="unknown",instrument_number="999",instrument_year=2099) | fields

    def search(self, role="advisor", **params):
        res=self.get(ROOT+"/search",role,**params)
        self.assertEqual(res.status_code,200,res.text)
        return res.json()

    def test_01_keyset_and_scope(self):
        self.assertEqual(self.client.get(self.base).status_code,401)
        self.assertEqual(self.get(self.base,"reviewer").status_code,404)
        self.assertEqual(self.get(self.base,"other").status_code,404)
        self.assertEqual(self.get(ADMIN).json()[0]["id"],str(self.connector))
        self.assertEqual(self.get(ADMIN,"reviewer").json(),[])
        first=self.get(self.base,limit=2).json()
        self.assertEqual(first["total"],4)
        second=self.get(self.base,limit=2,cursor=first["next_cursor"]).json()
        self.assertFalse({r["key"] for r in first["rows"]}&{r["key"] for r in second["rows"]})
        with psycopg.connect(database_params("phase3b_runtime"),autocommit=True) as conn:
            conn.execute("set role legal_brain_app")
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute("select * from legal_brain.corpus_catalog")
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute("select * from public.legal_documents")

    def test_02_review_publish_cite_filter_revoke(self):
        item,detail=self.selection("Federal")
        self.assertIn(ARTICLE,detail["records"][0]["excerpt"])
        self.assertEqual(detail["records"][0]["proposal"]["verification"],"unverified")
        self.assertEqual(self.decision("published",[item],reader=str(self.ids["reader"])).status_code,409)
        approved=self.decision("approved",[item|{"metadata":self.metadata()}])
        self.assertEqual(approved.status_code,200,approved.text)
        self.assertEqual(self.decision("approved",[item|{"metadata":self.metadata()}]).status_code,409)
        published=self.decision("published",[item|{"revision":1}],reader=str(self.ids["advisor"]))
        self.assertEqual(published.status_code,200,published.text)
        doc=published.json()[0]["document"]
        response=self.search(q="law no. 999 of 2099",group=True)
        self.assertEqual(response["rows"][0]["document_id"],doc)
        hit=response["rows"][0]
        self.assertTrue(hit["exact"])
        self.assertEqual(hit["authority_status"],"official")
        self.assertFalse(self.search(q="law no. 999 of 2001")["rows"])
        self.assertEqual(self.search(q="المادة ١٢")["rows"][0]["id"],hit["id"])
        self.assertEqual(self.search(q="labour entitlement",office="litigation_strategist")["rows"][0]["id"],hit["id"])
        self.assertEqual(self.search(q="labour entitlement",office="mail_courier")["rows"],[])
        payload={"chunk_id":hit["id"],"version_id":hit["version_id"],"quote":ARTICLE,"claim":"synthetic"}
        verify=self.post(ROOT+"/verify",payload)
        self.assertEqual(verify.status_code,200,verify.text)
        self.assertEqual(verify.json()["anchor"]["legacy_locator"]["table"],"public.legal_documents")
        self.assertEqual(self.post(ROOT+"/verify",payload,"reader").status_code,404)
        acl=f"{self.base}/documents/{doc}/access"
        self.assertEqual(self.post(acl,{"user":str(self.ids["other"]),"grant":True}).status_code,404)
        self.assertEqual(self.post(acl,{"user":str(self.ids["reader"]),"grant":True}).status_code,200)
        self.assertEqual(self.post(ROOT+"/verify",payload,"reader").status_code,200)
        self.assertEqual(self.post(acl,{"user":str(self.ids["reader"]),"grant":False}).status_code,200)
        self.assertEqual(self.post(ROOT+"/verify",payload,"reader").status_code,404)
        self.assertEqual(self.get(ROOT+f"/documents/{doc}/page/1","reader").status_code,404)

    def test_03_fallback_batch_changed_pin_and_worker(self):
        self.assertEqual(self.search(q="labour entitlement",mode="hybrid")["retrieval_mode"],"lexical")
        private,_=self.selection("Private")
        incomplete,_=self.selection("incomplete")
        wrong=incomplete|{"manifest":"a"*64}
        self.assertEqual(self.decision("rejected",[private,wrong]).status_code,409)
        self.assertEqual(self.selection("Private")[0]["revision"],0)
        task={"keys":[private["key"],incomplete["key"]],"request_key":str(uuid4())}
        started=self.post(self.base+"/jobs",task)
        self.assertEqual(started.status_code,202,started.text)
        jid=started.json()["id"]
        self.assertEqual(self.post(self.base+"/jobs",task).json()["id"],jid)
        worker=Database(database_params("phase3b_worker"),worker=True)
        self.assertEqual(run_one(worker),"checked")
        self.assertEqual(run_one(worker),"checked")
        status=self.get(f"{self.base}/jobs/{jid}").json()
        self.assertEqual((status["completed"],status["status"]),(2,"complete"))
        self.assertTrue(any(entry["completeness"]=="incomplete" for entry in status["results"]))
        restarted=self.post(self.base+"/jobs",task|{"request_key":str(uuid4())}).json()["id"]
        self.assertEqual(self.post(f"{self.base}/jobs/{restarted}/cancel",{}).json()["status"],"cancelled")
        meta=self.metadata(kind="contract",trust="internal",confidentiality="confidential")
        self.assertEqual(self.decision("approved",[private|{"metadata":meta}]).status_code,200)
        self.assertEqual(self.decision("published",[private|{"revision":1}],reader=str(self.ids["advisor"])).status_code,200)
        self.assertTrue(self.search(q="synthetic obligations",office="contract_counsel")["rows"])
        appstore=self.client.app.state.enterprise_store
        _,access=appstore.get_access(token_digest(self.tokens["advisor"]),Scope(self.ids["org_a"],self.ids["entity_a"]),
                                     "archive.search",uuid4())
        args={"p_family":"contracts","p_query":"synthetic obligations","p_references":[],"p_limit":20}
        self.assertTrue(ScopedData(access).rpc("hybrid_lexical_v1",args).execute().data)
        self.assertEqual(ScopedData(access,model_context=True).rpc("hybrid_lexical_v1",args).execute().data,[])


    def test_04_vector_candidates_use_version_and_permissions(self):
        rows=self.search(q="labour entitlement")["rows"]
        self.assertTrue(rows)
        hit=rows[0]
        with psycopg.connect(database_params("agent")) as conn:
            conn.execute("""insert into legal_brain.corpus_embedding_qualifications
              (org_id,entity_id,document_id,version_id,manifest,report_digest)
              values (%s,%s,%s,%s,%s,%s)""",(self.ids["org_a"],self.ids["entity_a"],hit["document_id"],
                                           hit["version_id"],"a"*64,"b"*64))
        with patch.dict(os.environ,{"LEGAL_BRAIN_KNOWLEDGE_E5_PATH":"/synthetic","LEGAL_BRAIN_KNOWLEDGE_E5_MANIFEST":"a"*64}), \
                patch("knowledge.intelligence.encode_query",return_value=VECTOR) as encoder:
            semantic=self.search(q="semantic fixture unrelated wording",mode="semantic")
            self.assertEqual(semantic["retrieval_mode"],"semantic")
            self.assertEqual([row["id"] for row in semantic["rows"]],[hit["id"]])
            hybrid=self.search(q="labour entitlement",mode="hybrid")
            self.assertEqual(hybrid["retrieval_mode"],"hybrid")
            self.assertEqual(hybrid["rows"][0]["semantic_rank"],1)
            before=encoder.call_count
            self.assertEqual(self.search("reader",q="labour entitlement",mode="hybrid")["rows"],[])
            self.assertEqual(encoder.call_count,before)


    def test_05_retrieval_benchmark(self):
        from knowledge.evaluation import evaluate

        candidates=self.search(q="labour entitlement")["rows"]
        self.assertTrue(candidates)
        hit=candidates[0]
        questions=json.loads((Path(__file__).resolve().parents[1]/"docs/enterprise-legal-os/phase3c-plus/proposed-questions.json").read_text())
        examples=[
            ("ar-article","ar","المادة ١٢","lexical"),
            ("ar-diacritics","ar","المَادَّة ١٢","lexical"),
            ("ar-text","ar","سجلا اصطناعيا","lexical"),
            ("en-reference","en","law no. 999 of 2099","lexical"),
            ("en-passage","en","labour entitlement","lexical"),
            ("en-fallback","en","fictional labour","hybrid"),
        ]
        synthetic=[{"id":i,"language":lang,"query":q,"mode":mode,"expected":[str(hit["id"])],
                    "status":"synthetic_verified"} for i,lang,q,mode in examples]

        def retrieve(case):
            result=self.search(q=case["query"],mode=case["mode"])
            return result["rows"],result["retrieval_mode"]

        def verify(_case, row):
            res=self.post(ROOT+"/verify",{"chunk_id":row["id"],"version_id":row["version_id"],
                         "quote":row["chunk_content"],"claim":"synthetic fixture"})
            return {"authorized":res.status_code==200,
                    "exact":res.status_code==200 and res.json()["evidence"]["quotation"]=="VERIFIED_EXACT_QUOTE"}

        result=evaluate(questions+synthetic,retrieve,verify,k=5)
        self.assertEqual((result["proposed_not_scored"],result["scored"]),(100,6))
        self.assertEqual(result["failure_counts"],{})
        if os.environ.get("PHASE3C_PLUS_BENCHMARK_REPORT"):
            Path(os.environ["PHASE3C_PLUS_BENCHMARK_REPORT"]).write_text(json.dumps(result,indent=2)+"\n")

    def test_06_published_metadata_history_and_withdrawal(self):
        item, before=self.selection("Federal")
        denied=self.decision("corrected",[item|{"metadata":self.metadata(trust="internal")}])
        self.assertEqual(denied.status_code,409)
        corrected=self.decision("corrected",[item|{"metadata":self.metadata(note="Synthetic metadata correction")}])
        self.assertEqual(corrected.status_code,200,corrected.text)
        updated,after=self.selection("Federal")
        self.assertEqual(after["history"][0]["metadata"]["note"],"Synthetic metadata correction")
        self.assertEqual(before["versions"][0]["id"],after["versions"][0]["id"])
        self.assertEqual([item["granted"] for item in after["access_history"]],[False,True])
        self.assertEqual(self.decision("withdrawn",[updated]).status_code,200)
        self.assertEqual(self.search(q="labour entitlement")["rows"],[])
        self.assertEqual(self.get(ROOT+f"/documents/{after['published_document']}").status_code,404)

    def test_07_catalog_at_target_size_and_revoked_worker(self):
        with psycopg.connect(database_params("agent")) as conn:
            conn.execute("""insert into public.legal_notices (document_name,chunk_content,source_file)
                select 'Synthetic inventory entry '||i,'Synthetic inventory body','fixture-'||i
                from generate_series(1,3053) i""")
        result=self.get(self.base,limit=60).json()
        self.assertEqual((result["total"],len(result["rows"])),(3057,60))
        task=self.post(self.base+"/jobs",{"keys":[result["rows"][0]["key"]],"request_key":str(uuid4())}).json()["id"]
        with psycopg.connect(database_params("agent")) as conn:
            conn.execute("delete from legal_brain.corpus_curators where connector=%s",(self.connector,))
        worker=Database(database_params("phase3b_worker"),worker=True)
        self.assertEqual(run_one(worker),"cancelled")
        self.assertEqual(self.get(f"{self.base}/jobs/{task}").status_code,404)
        with psycopg.connect(database_params("agent")) as conn:
            self.assertEqual(conn.execute("select status,results from legal_brain.corpus_jobs where id=%s",(task,)).fetchone(),
                             ("cancelled",[]))


class ModelChecks(unittest.TestCase):
    def test_compatibility_checks_norm_and_geometry(self):
        from scripts.qualify_knowledge_embeddings import measure

        vector=json.loads(VECTOR)
        offset=json.loads(ZERO)
        self.assertTrue(measure([vector]*8,[vector]*8)["meets_sample_gate"])
        self.assertFalse(measure([vector]*8,[offset]*8)["meets_sample_gate"])
        self.assertEqual(measure([[0]*1024],[offset])["normalization_rejected"],1)
        self.assertFalse(measure([vector],[vector])["meets_sample_gate"])


if __name__=="__main__":
    unittest.main()
