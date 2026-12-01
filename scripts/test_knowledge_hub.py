"""Phase 3C integration fixture. Only a fresh, private local Unix socket is allowed."""

import os
import unittest
from unittest.mock import Mock
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from enterprise.database import Database, ResourceDenied, Scope
from enterprise.identity import token_digest
from enterprise.worker import run_one
from enterprise.scoped_data import ScopedData
from knowledge.fixture import archive
from knowledge.provider import Change, DriveAPI, ProviderError
from knowledge.sync import Synchronizer
from scripts.test_enterprise_foundation import INGRESS, SyntheticIdentity, database_params, seed


def provision():
    owner = database_params("agent")
    ids = seed(owner)
    connector = uuid4()
    with psycopg.connect(owner) as conn:
        conn.execute("""insert into legal_brain.knowledge_connectors(id,org_id,entity_id,operator_id,sync_login,label,
            provider,drive_id,state) values(%s,%s,%s,%s,'phase3c_sync','Fictional Shared Drive','fixture',
            'synthetic-shared-drive','fixture')""", (connector, ids["org_a"], ids["entity_a"], ids["advisor"]))
        for root, category in [("fixture-laws", "legislation"), ("fixture-judgments", "judicial")]:
            conn.execute("insert into legal_brain.knowledge_roots values(%s,%s,%s)", (connector, root, category))
        for member in ("advisor", "reviewer"):
            conn.execute("insert into legal_brain.knowledge_principals values(%s,%s,%s,%s,%s)",
                        (connector, ids["org_a"], ids["entity_a"], member+"@example.invalid", ids[member]))
    return ids, connector


def sync_connection():
    conn = psycopg.connect(database_params("phase3c_sync"), autocommit=True, row_factory=dict_row)
    conn.execute("set role legal_brain_sync")
    conn.execute("set statement_timeout='8s'")
    return conn


def app_fixture():
    import main

    os.environ["LEGAL_BRAIN_INGRESS_KEY"] = INGRESS
    store = Database(database_params("phase3b_runtime"))
    main.app.state.enterprise_identity = SyntheticIdentity()
    main.app.state.enterprise_store = store
    return main.app, store


class DriveContract(unittest.TestCase):
    def test_discovery_changes_and_scoped_permissions_with_fake_transport(self):
        service = Mock()
        service.files.return_value.list.return_value.execute.return_value = {
            "nextPageToken": "second", "files": [{"id":"fixture","name":"SYNTHETIC","mimeType":"text/plain","parents":["root"], "driveId":"shared"}]}
        service.changes.return_value.list.return_value.execute.return_value = {
            "newStartPageToken":"next", "changes":[{"fileId":"fixture","changeType":"file","removed":True}]}
        service.permissions.return_value.list.return_value.execute.return_value = {"permissions":[{"type":"group"}]}
        adapter = DriveAPI(service, "shared")
        rows, token = adapter.children("root")
        self.assertEqual((rows[0].id, token),("fixture","second"))
        settings = service.files.return_value.list.call_args.kwargs
        self.assertEqual(settings["driveId"],"shared")
        self.assertTrue(settings["includeItemsFromAllDrives"])
        self.assertEqual(adapter.changes("first").changes,(Change("fixture",True,True),))
        self.assertEqual(list(adapter.permissions("fixture")),[{"type":"group"}])
        service.files.return_value.get.return_value.execute.side_effect = TimeoutError
        adapter.wait=Mock()
        with self.assertRaisesRegex(ProviderError,"provider_retry_exhausted"):
            adapter.info("fixture")
        self.assertEqual(adapter.wait.call_count,2)
        from googleapiclient.errors import HttpError
        from httplib2 import Response

        rate_limited = HttpError(Response({"status":"429"}), b'{"error":{"message":"Retry later"}}')
        service.files.return_value.get.return_value.execute.side_effect = [rate_limited, rate_limited,
            {"id":"fixture","name":"Synthetic","mimeType":"text/plain","driveId":"shared"}]
        adapter.wait.reset_mock()
        self.assertEqual(adapter.info("fixture").id,"fixture")
        self.assertEqual(adapter.wait.call_count,2)


class KnowledgeIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ids, cls.connector = provision()
        cls.drive = archive()
        cls.conn = sync_connection()
        cls.addClassCleanup(cls.conn.close)
        cls.sync = Synchronizer(cls.conn, cls.drive, cls.connector)
        cls.sync.run()
        app, cls.store = app_fixture()
        cls.client = TestClient(app)
        cls.tokens = {}
        for role in ("advisor","reviewer","reader","other","administrator"):
            res = cls.client.post("/enterprise/login", headers={"x-legal-brain-service":INGRESS},
                json={"email":role+"@example.invalid","password":"synthetic-password"})
            if res.status_code != 200:
                raise AssertionError(res.text)
            cls.tokens[role] = res.json()["session"]

    def headers(self, role="advisor"):
        other = role == "other"
        result = {"authorization":"Bearer "+self.tokens[role],
                  "x-legal-brain-organization":str(self.ids["org_b" if other else "org_a"])}
        if role != "administrator":
            result["x-legal-brain-entity"] = str(self.ids["entity_c" if other else "entity_a"])
        return result

    def active(self, identity):
        return self.conn.execute("select * from legal_brain.knowledge_sources where external_id=%s",(identity,)).fetchone()

    def rows(self, role="advisor", **params):
        result = self.client.get("/enterprise/knowledge/search", headers=self.headers(role), params=params)
        self.assertEqual(result.status_code,200,result.text)
        return result.json()["rows"]

    def add_temporary(self, identity):
        self.drive.add(identity, "nested", ("SYNTHETIC temporary "+identity+"\nArticle 92\nSample evidence.").encode())
        self.sync.run()
        return self.active(identity)

    def test_01_recursive_paginated_scope_and_read_paths(self):
        rows = self.rows(q="المادة ١٢")
        self.assertEqual(len(rows),2)
        self.assertTrue(all(row["exact"] for row in rows))
        self.assertTrue(self.rows(q="الطعن ٩٩/٢٠٩٩",category="judicial"))
        self.assertEqual(self.rows("other"),[])
        self.assertNotIn("hidden title",str(self.rows()))
        self.assertIsNone(self.active("fixture-outside"))
        row = rows[0]
        doc, version = row["document_id"],row["version_id"]
        original = self.client.get(f"/enterprise/documents/{doc}/versions/{version}/content",headers=self.headers())
        self.assertEqual(original.status_code,200,original.text)
        self.assertEqual(self.client.get(f"/enterprise/knowledge/documents/{doc}/page/1",headers=self.headers()).status_code,200)
        self.assertEqual(self.client.get(f"/enterprise/knowledge/documents/{doc}",headers=self.headers("other")).status_code,404)
        hidden=self.active("fixture-unauthorized")["document_id"]
        self.assertEqual(self.client.get(f"/enterprise/knowledge/documents/{hidden}/page/1",headers=self.headers()).status_code,404)
        self.assertEqual(self.client.get("/enterprise/knowledge/connectors",headers=self.headers("administrator")).status_code,200)

    def test_02_integrity_wrong_reference_and_historical_review(self):
        row = next(row for row in self.rows(q="المادة ١٢") if "تاريخي" in row["document_name"])
        data = {"chunk_id":row["id"],"version_id":row["version_id"],"claim":"Synthetic",
                "quote":"تسجل الأجور في دفتر افتراضي.","reference":"١٢"}
        verified = self.client.post("/enterprise/knowledge/verify",headers=self.headers(),json=data)
        self.assertEqual(verified.status_code,200,verified.text)
        self.assertEqual(verified.json()["evidence"]["quotation"],"VERIFIED_EXACT_QUOTE")
        self.assertEqual(verified.json()["evidence"]["semantics"],"NOT_ASSESSED")
        bad = self.client.post("/enterprise/knowledge/verify",headers=self.headers(),
                   json=data|{"quote":"fabricated","reference":"14"})
        self.assertEqual(bad.json()["evidence"]["quotation"],"QUOTE_NOT_EXACT")
        self.assertEqual(bad.json()["evidence"]["reference"],"REFERENCE_MISMATCH")
        self.assertEqual(self.client.post("/enterprise/knowledge/verify",headers=self.headers(),json=data|{"version_id":str(uuid4())}).status_code,404)
        endpoint = f"/enterprise/knowledge/documents/{row['document_id']}/review"
        review = {"version_id":row["version_id"],"jurisdiction":"uae_federal","effective_from":"2000-01-01",
                  "effective_to":"2010-01-01"}
        self.assertEqual(self.client.post(endpoint,headers=self.headers(),json=review).status_code,201)
        self.assertTrue(self.rows(q="المادة ١٢",jurisdiction="uae_federal",as_of="2005-01-01"))
        self.assertFalse(self.rows(q="المادة ١٢",jurisdiction="uae_federal",as_of="2010-01-01"))

    def test_03_replay_rename_modify_and_immutable_history(self):
        first = self.add_temporary("replay")
        self.drive.update("replay",name="SYNTHETIC renamed")
        self.drive.events.append(Change("replay"))
        self.sync.run()
        current = self.active("replay")
        self.assertEqual(current["current_version_id"],first["current_version_id"])
        self.assertEqual(current["source_path"][-1],"SYNTHETIC renamed")
        self.drive.add("replay","nested",b"SYNTHETIC changed sample.")
        self.sync.run()
        latest = self.active("replay")
        self.assertNotEqual(latest["current_version_id"],first["current_version_id"])
        self.assertEqual(self.client.get("/enterprise/documents/{}/versions/{}/content".format(
            first["document_id"], first["current_version_id"]),headers=self.headers()).status_code,404)
        detail=self.client.get(f"/enterprise/knowledge/documents/{latest['document_id']}",headers=self.headers()).json()
        self.assertEqual(len(detail["versions"]),2)

    def test_04_durable_pending_revocation_retained_chat_draft_job(self):
        source = self.add_temporary("revoke")
        row = next(row for row in self.rows(q="revoke") if row["document_id"]==str(source["document_id"]))
        scope = Scope(self.ids["org_a"],self.ids["entity_a"])
        store=self.store
        digest=token_digest(self.tokens["advisor"])
        from enterprise.conversations import retrieve, append, record_draft
        _, access=store.get_access(digest,scope,"conversation.write",uuid4())
        chat=retrieve(access,None)
        access.include_sources([row["id"]])
        append(access,chat,"synthetic","fictional answer",6)
        _, draft_access=store.get_access(digest,scope,"draft.generate",uuid4())
        draft_access.include_sources([row["id"]])
        draft_id=record_draft(draft_access,"synthetic output")
        doc, version = source["document_id"], source["current_version_id"]
        job=self.client.post(f"/enterprise/documents/{doc}/versions/{version}/jobs",headers=self.headers(),
                            json={"idempotency_key":str(uuid4())})
        self.assertEqual(job.status_code,200,job.text)
        worker = Database(database_params("phase3b_worker"),worker=True)
        with worker.transaction() as connection:
            lease = connection.execute("select * from legal_brain.claim_job()").fetchone()
        self.assertEqual(str(lease["job_id"]),job.json()["id"])
        pending = self.client.post(f"/enterprise/documents/{doc}/versions/{version}/jobs",headers=self.headers(),
                                   json={"idempotency_key":str(uuid4())})
        self.assertEqual(pending.status_code,200,pending.text)
        self.drive.acls["revoke"]=[{"type":"group","role":"reader","emailAddress":"unknown@example.invalid"}]
        self.drive.events.append(Change("revoke"))
        self.sync.run(jobs=0)
        self.assertEqual(self.active("revoke")["state"],"pending")
        self.assertFalse(access.valid())
        with self.assertRaises(ResourceDenied):
            retrieve(access,str(chat["id"]))
        revoked=self.client.post("/revisions",headers=self.headers(),json={
            "generated_text":"synthetic output","corrected_text":"edited synthetic output","session_id":draft_id})
        self.assertEqual(revoked.status_code,404)
        with worker.transaction() as connection:
            finished = connection.execute("select legal_brain.complete_job(%s,%s) as outcome",
                (lease["job_id"],lease["lease_id"])).fetchone()
        self.assertEqual(finished["outcome"],"cancelled")
        self.assertEqual(run_one(worker),"cancelled")
        self.assertEqual(self.client.get(f"/enterprise/documents/{doc}/versions/{version}/content",headers=self.headers()).status_code,404)
        self.sync.run()
        self.assertEqual(self.active("revoke")["state"],"quarantined")

    def test_05_scope_exit_deletion_expiry_and_retry(self):
        first=self.add_temporary("moved")
        self.drive.update("moved",parents=("fixture-unapproved",))
        self.sync.run()
        self.assertEqual(self.active("moved")["state"],"out_of_scope")
        self.assertEqual(self.client.get(f"/enterprise/knowledge/documents/{first['document_id']}",headers=self.headers()).status_code,404)
        self.drive.delete("moved")
        self.sync.run()
        self.assertEqual(self.active("moved")["state"],"deleted")
        self.drive.add("partial","nested",b"SYNTHETIC complete file")
        self.drive.failed_download.add("partial")
        self.sync.run()
        self.assertEqual(self.active("partial")["reason"],"partial_download")
        self.drive.failed_download.clear()
        self.sync.run()
        self.assertEqual(self.active("partial")["state"],"ready")
        self.conn.execute("""update legal_brain.knowledge_sources set permission_checked_at=now()-interval '16 minutes'
                              where external_id='partial'""")
        self.assertFalse(self.rows(q="complete file"))
        self.drive.add("cursor-change","nested",b"SYNTHETIC fresh cursor content")
        self.drive.minimum_cursor=len(self.drive.events)
        self.sync.run()
        self.assertEqual(self.active("cursor-change")["state"],"ready")

    def test_06_embedding_space_and_connector_disconnect(self):
        source=self.add_temporary("vector")
        chunk = self.conn.execute("select id from legal_brain.knowledge_chunks where document_id=%s limit 1",
                                  (source["document_id"],)).fetchone()["id"]
        with psycopg.connect(database_params("agent")) as owner:
            owner.execute("update legal_brain.knowledge_chunks set embedding=%s::vector,embedding_profile='incompatible' where id=%s",
                          ("[1"+",0"*1023+"]",chunk))
        _, access=self.store.get_access(token_digest(self.tokens["advisor"]), Scope(self.ids["org_a"],self.ids["entity_a"]),
                                      "draft.generate",uuid4())
        rows=ScopedData(access).rpc("match_legal_documents",
              {"query_embedding":[1]+[0]*1023,"match_threshold":0.9,"match_count":100}).execute().data
        self.assertNotIn(chunk,{row["id"] for row in rows})
        self.sync.disconnect()
        try:
            self.assertEqual(self.rows(),[])
        finally:
            self.conn.execute("update legal_brain.knowledge_connectors set state='fixture',cursor=null where id=%s",
                              (self.connector,))
        self.sync.run()


if __name__ == "__main__":
    unittest.main()
