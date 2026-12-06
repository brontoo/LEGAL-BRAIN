"""Execute the scoped engine against original-schema synthetic data on disposable PostgreSQL."""

from datetime import UTC, datetime, timedelta
import json
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, ToolMessage
import psycopg
from psycopg.rows import dict_row

from enterprise.database import ResourceDenied, Scope, current_access
from enterprise.identity import token_digest
from enterprise.scoped_data import MATCH, ScopedData
from knowledge.fixture import archive
from knowledge.provider import DriveAPI
from knowledge.sync import Synchronizer
from scripts.test_enterprise_foundation import database_params
from scripts.test_knowledge_administration import ARTICLE, VECTOR, seed_corpus, token
from scripts.test_knowledge_hub import app_fixture, sync_connection


class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ids, cls.connector = seed_corpus()
        app, cls.store = app_fixture()
        cls.client = TestClient(app)
        cls.session = token(cls.client, "advisor")
        cls.reader = token(cls.client, "reader")
        cls.scope = Scope(cls.ids["org_a"], cls.ids["entity_a"])
        cls.approvals = {}
        cls.originals = {}
        with psycopg.connect(database_params("agent"), row_factory=dict_row) as conn:
            for tool, family in MATCH.items():
                table = tool[6:]
                if family not in ("legislation", "contracts"):
                    conn.execute(f"""insert into public.{table}(document_name,document_type,chunk_content,source_file,embedding)
                        values (%s,'synthetic','Synthetic beryllium acceptance marker','synthetic-record.txt',%s::vector)""",
                        (f"Synthetic {family}", VECTOR))
                row = conn.execute(f"""
                    select d.id,r.source_digest from public.{table} d
                    cross join lateral legal_brain.legacy_corpus_record(%s,d.id) r
                    where r.file_name is not null order by id limit 1
                """, (table,)).fetchone()
                cls.originals[family] = row["id"]
                conn.execute("insert into legal_brain.owned_archive_ownership values (%s,%s,'synthetic ownership')",
                             (table, cls.connector))
                for reader in ("advisor", "reader"):
                    conn.execute("""insert into legal_brain.owned_archive_grants(connector,family,reader,authorization_ref)
                        values (%s,%s,%s,'synthetic human access')""", (cls.connector, table, cls.ids[reader]))
                cls.approvals[family] = conn.execute("""
                  select legal_brain.approve_archive_model(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) as id
                """, (cls.connector, table, cls.ids["advisor"], [row["id"]], [row["source_digest"]],
                      "official_legislation" if family == "legislation" else "drafting_precedent",
                      "https://example.invalid/law" if family == "legislation" else None,
                      "synthetic provider approval", "synthetic-gemini", datetime.now(UTC) + timedelta(hours=1))).fetchone()["id"]

    def access(self, raw):
        return self.store.get_access(token_digest(raw), self.scope, None, uuid4())[1]

    def search(self, access, family, query):
        with patch("legal_agent._gemini_key", "synthetic-credential"), patch("legal_agent.GEMINI_MODEL", "synthetic-gemini"):
            return ScopedData(access, model_context=True).rpc("hybrid_lexical_v1", {
                "p_family": family, "p_query": query, "p_references": [], "p_limit": 20,
            }).execute().data

    def test_five_read_only_families_and_provenance(self):
        for family, query in (("legislation", "labour"), ("contracts", "indemnity"),
                              ("drafts", "beryllium"), ("notices", "beryllium"), ("poa", "beryllium")):
            with self.subTest(family=family):
                access = self.access(self.session)
                rows = self.search(access, family, query)
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["metadata"]["owned_original"]["id"], str(self.originals[family]))
                self.assertTrue(access.valid())

    def test_original_vectors_require_exact_manifest(self):
        manifest = "a" * 64
        access = self.access(self.session)
        args = {"p_family":"contracts", "p_embedding":json.loads(VECTOR), "p_limit":10, "p_threshold":0.99}
        with (patch("legal_agent._gemini_key", "synthetic-credential"),
              patch("legal_agent.GEMINI_MODEL", "synthetic-gemini"),
              patch("knowledge.intelligence.pinned_manifest", return_value=("unused", manifest))):
            adapter = ScopedData(access, model_context=True)
            self.assertEqual(adapter.rpc("hybrid_semantic_v1", args).execute().data, [])
            with psycopg.connect(database_params("agent")) as owner:
                owner.execute("update legal_brain.archive_model_members set qualified_manifest=%s where approval=%s",
                              (manifest, self.approvals["contracts"]))
            rows = adapter.rpc("hybrid_semantic_v1", args).execute().data
            self.assertEqual(rows[0]["similarity"], 1.0)
            self.assertEqual(rows[0]["metadata"]["owned_original"]["id"], str(self.originals["contracts"]))
            with patch("knowledge.intelligence.pinned_manifest", return_value=("unused", "b"*64)):
                self.assertEqual(adapter.rpc("hybrid_semantic_v1", args).execute().data, [])

    def test_z_deny_wrong_model_anonymous_and_revoked_sources(self):
        access = self.access(self.session)
        row = self.search(access, "legislation", "labour")[0]
        with patch("legal_agent._gemini_key", "synthetic-credential"), patch("legal_agent.GEMINI_MODEL", "other-gemini"):
            self.assertEqual(ScopedData(access, model_context=True).rpc("hybrid_lexical_v1", {
                "p_family": "legislation", "p_query": "labour", "p_references": [], "p_limit": 20,
            }).execute().data, [])
        from legal_agent import ensure_model_access

        context = current_access.set(access)
        try:
            with patch("legal_agent.GEMINI_MODEL", "other-gemini"), self.assertRaises(ResourceDenied):
                ensure_model_access()
        finally:
            current_access.reset(context)
        self.assertEqual(self.client.post("/chat", json={"prompt": "labour"}).status_code, 401)
        with psycopg.connect(database_params("agent")) as owner:
            with owner.transaction():
                owner.execute("update legal_brain.archive_model_approvals set revoked_at=now() where id=%s",
                              (self.approvals["legislation"],))
            self.assertFalse(access.valid())
            self.assertEqual(self.search(self.access(self.reader), "legislation", "labour"), [])
            with self.access(self.reader).transaction() as conn:
                self.assertTrue(conn.execute("select legal_brain.owned_archive_allowed(%s,'legal_documents') as ok",
                                             (self.connector,)).fetchone()["ok"])
                self.assertFalse(self.access(self.reader).check_sources(conn, [row["id"]]))

    def test_genuine_graph_tools_stages_and_citation_with_stub_model_boundary(self):
        def model(messages):
            if not any(isinstance(item, ToolMessage) for item in messages):
                return AIMessage(content="", tool_calls=[{"id": "fixture-tool", "name": "search_uae_legislation",
                                                          "args": {"query": "المادة 12 labour"}}])
            self.assertIn(ARTICLE, messages[-1].content)
            return AIMessage(content="# Synthetic memorandum\n" + ARTICLE +
                             "\n[[الأسانيد]]\nL1 :: " + ARTICLE + "\n[[/الأسانيد]]")
        headers = {"authorization": "Bearer " + self.session,
                   "x-legal-brain-organization": str(self.scope.organization),
                   "x-legal-brain-entity": str(self.scope.entity)}
        with (patch("legal_agent._gemini_key", "synthetic-credential"),
              patch("legal_agent.GEMINI_MODEL", "synthetic-gemini"),
              patch("legal_agent.llm_with_tools", Mock(invoke=model)),
              patch("main.llm.invoke", return_value=AIMessage(content='{"findings":[]}')),
              patch("main._redraft", None)):
            result = self.client.post("/generate", headers=headers, json={"prompt":"Synthetic labour memorandum"})
        self.assertEqual(result.status_code, 200)
        frames = [json.loads(line[6:]) for line in result.text.splitlines() if line.startswith("data: ")]
        stages = {f.get("stage") for f in frames if f["type"] == "stage"}
        self.assertTrue({"legislation","drafting","verifying","polish","review","seal"} <= stages, frames)
        final = next(f for f in frames if f["type"] == "done")
        self.assertIn(ARTICLE, final["document"])
        self.assertNotIn("# Synthetic memorandum", final["document"])
        citations = next(f["report"] for f in frames if f["type"] == "citations")
        self.assertEqual(citations["verified"][0]["original_archive"]["id"], str(self.originals["legislation"]))

    def test_hosted_drive_revision_acl_and_scan_boundary(self):
        fixture = archive()
        root = "fixture-laws"
        file = fixture.add("restoration-probe", root, b"Fictional approved Drive source")
        with psycopg.connect(database_params("agent"), row_factory=dict_row) as conn:
            connector = conn.execute("""insert into legal_brain.knowledge_connectors
                (org_id,entity_id,operator_id,sync_login,label,provider,drive_id,state)
                values(%s,%s,%s,'phase3c_sync','Synthetic hosted path','google_drive',%s,'active')
                returning id""", (self.scope.organization, self.scope.entity, self.ids["advisor"], fixture.drive)).fetchone()["id"]
            conn.execute("insert into legal_brain.knowledge_roots values(%s,%s,'legislation')", (connector, root))
            conn.execute("insert into legal_brain.knowledge_principals values(%s,%s,%s,%s,%s)",
                         (connector, self.scope.organization, self.scope.entity, "advisor@example.invalid", self.ids["advisor"]))
        adapter = DriveAPI(None, fixture.drive)
        methods = ("info", "start", "children", "changes", "permissions", "download")
        for method in methods:
            setattr(adapter, method, getattr(fixture, method))
        with sync_connection() as conn:
            worker = Synchronizer(conn, adapter, connector, scanner=lambda _mime, _data: "clean")
            worker.run()
            def source():
                return conn.execute("""select state,current_version_id from legal_brain.knowledge_sources
                    where connector_id=%s and external_id=%s""", (connector, file)).fetchone()
            first = source()
            self.assertEqual(first["state"], "ready")
            worker.run()
            self.assertEqual(first, source())
            fixture.add(file, root, b"Fictional updated Drive source")
            worker.run()
            self.assertNotEqual(first["current_version_id"], source()["current_version_id"])
            fixture.add(file, root, b"Fictional rejected source")
            worker.scanner = lambda _mime, _data: "unavailable"
            worker.run()
            self.assertEqual(source()["state"], "quarantined")


if __name__ == "__main__":
    unittest.main()
