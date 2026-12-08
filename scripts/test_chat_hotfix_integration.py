"""Actual FastAPI/RLS chat tests against the guarded disposable Unix-socket fixture."""
import unittest
from unittest.mock import patch, Mock
from uuid import uuid4

import psycopg
from langchain_core.messages import AIMessage
from citations import CITATIONS_BEGIN, CITATIONS_END
from scripts import test_functional_recovery as recovery
from scripts.test_knowledge_administration import token
from scripts.test_enterprise_foundation import database_params


class ChatHotfix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        recovery.Recovery.setUpClass.__func__(cls)

    def headers(self, role="advisor", org="org_a", entity="entity_a"):
        return {"authorization": "Bearer " + token(self.client, role),
                "x-legal-brain-organization": str(self.ids[org]),
                "x-legal-brain-entity": str(self.ids[entity])}

    def test_first_followup_stale_cross_user_and_cross_org(self):
        headers = self.headers()
        correlation = str(uuid4())
        headers["x-request-id"] = correlation
        with patch("main._run_agent_collect", return_value=("Synthetic candidate", {"review": {"status":"failed","clean":False,"failed":True}}, {})) as generate:
            first = self.client.post("/chat", headers=headers, json={"prompt":"Synthetic first turn"})
            self.assertEqual(first.status_code, 200, first.text)
            self.assertEqual(first.headers["x-request-id"], correlation)
            session = first.json()["session_id"]
            self.assertEqual(first.json()["review"]["status"], "failed")
            self.assertEqual(first.json()["readiness"], "human_review_required")
            follow = self.client.post("/chat", headers=headers, json={"prompt":"Synthetic follow-up", "session_id":session})
            self.assertEqual(follow.status_code, 200, follow.text)
            self.assertEqual(follow.json()["session_id"], session)
            self.assertIn("Synthetic first turn", [m.content for m in generate.call_args.args[0]])
            for denied_headers, identifier in [
                (headers,str(uuid4())),
                (self.headers("reviewer"),session),
                (self.headers("other","org_b","entity_c"),session),
            ]:
                before = generate.call_count
                response = self.client.post("/chat", headers=denied_headers, json={"prompt":"Synthetic denied", "session_id":identifier})
                self.assertEqual(response.status_code,404,response.text)
                self.assertEqual(generate.call_count,before)
            fresh = self.client.post("/chat", headers=headers, json={"prompt":"Synthetic explicit recovery"})
            self.assertEqual(fresh.status_code,200,fresh.text)
            self.assertNotEqual(fresh.json()["session_id"],session)

    def test_failed_generation_does_not_append_a_partial_turn(self):
        headers = self.headers()
        with patch("main._run_agent_collect", return_value=("Synthetic seed", {}, {})):
            session = self.client.post("/chat", headers=headers,json={"prompt":"Synthetic seed"}).json()["session_id"]
        with patch("main._run_agent_collect", side_effect=RuntimeError("private failure")):
            response = self.client.post("/chat",headers=headers,json={"prompt":"Synthetic failed turn","session_id":session})
        self.assertEqual(response.status_code,503)
        self.assertEqual(response.json()["detail"],"generation_unavailable")
        with psycopg.connect(database_params("agent")) as conn:
            history = conn.execute("select history from legal_brain.conversations where id=%s",(session,)).fetchone()[0]
            self.assertEqual(len(history),1)

    def test_approved_digest_mismatch_blocks_model_retrieval(self):
        # Only the synthetic approval pin changes, never the original source.
        approval = self.approvals["legislation"]
        access = recovery.Recovery.access(self, self.session)
        self.assertTrue(recovery.Recovery.search(self, access, "legislation", "labour"))
        with psycopg.connect(database_params("agent")) as conn:
            digest = conn.execute("select digest from legal_brain.archive_model_members where approval=%s", (approval,)).fetchone()[0]
            conn.execute("update legal_brain.archive_model_members set digest=%s where approval=%s", ("0" * 64, approval))
        try:
            access = recovery.Recovery.access(self, self.session)
            self.assertEqual(recovery.Recovery.search(self, access, "legislation", "labour"), [])
        finally:
            with psycopg.connect(database_params("agent")) as conn:
                conn.execute("update legal_brain.archive_model_members set digest=%s where approval=%s", (digest, approval))

    def test_chat_graph_retrieval_quotes_review_and_delivery(self):
        article = recovery.ARTICLE
        def model(messages, **_):
            if getattr(messages[-1], "type", "") == "tool":
                return AIMessage(content=f'Synthetic analysis\n{article}\n{CITATIONS_BEGIN}\nL1 :: {article}\n{CITATIONS_END}')
            return AIMessage(content="", tool_calls=[{"name":"search_uae_legislation","args":{"query":"labour"},"id":"fixture-tool-call","type":"tool_call"}])
        with (patch("legal_agent._gemini_key", "synthetic-credential"),
              patch("legal_agent.GEMINI_MODEL", "synthetic-gemini"),
              patch("legal_agent.llm_with_tools", Mock(invoke=model)),
              patch("main.llm.invoke", return_value=AIMessage(content="[]"))):
            response = self.client.post("/chat", headers=self.headers(), json={"prompt":"Synthetic graph chat"})
        self.assertEqual(response.status_code,200,response.text)
        body = response.json()
        self.assertEqual(body["review"]["status"],"completed")
        self.assertFalse(body["review"]["failed"])
        self.assertTrue(body["citations"]["verified"],body)
        provenance = body["citations"]["verified"][0]["original_archive"]
        self.assertEqual(provenance["table"],"public.legal_documents")
        self.assertEqual(provenance["id"],str(self.originals["legislation"]))
        self.assertRegex(provenance["digest"],r"^[a-f0-9]{64}$")


if __name__ == "__main__":
    unittest.main()
