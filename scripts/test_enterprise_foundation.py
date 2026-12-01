"""Opt-in local integration suite. Only a fresh Unix-socket Phase 3B test database is accepted.

Run as PYTHONPATH=. .venv/bin/python scripts/test_enterprise_foundation.py -v.
Provide PHASE3B_TEST_SOCKET pointing to a private /tmp/legal-phase3b-* socket directory.
"""

import itertools
import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import jwt
import psycopg
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from enterprise.database import Database, Scope
from enterprise.identity import InvalidIdentity, Principal, SupabaseIdentity, token_digest
from enterprise.scoped_data import ScopedData
from enterprise.worker import run_one


ISSUER = "https://phase3b.invalid/auth/v1"
INGRESS = "phase3b-synthetic-ingress-configuration"


class SyntheticIdentity:
    def login(self, email, password):
        if password != "synthetic-password":
            raise InvalidIdentity()
        return Principal(ISSUER, email, datetime.now(UTC) + timedelta(minutes=5))


def database_params(user):
    socket = Path(os.environ["PHASE3B_TEST_SOCKET"]).resolve()
    if socket.parent != Path("/tmp") or not socket.name.startswith("legal-phase3b-"):
        raise RuntimeError("An isolated Phase 3B test socket is required")
    if not (socket / ".s.PGSQL.55439").is_socket():
        raise RuntimeError("Local test socket is missing")
    return f"dbname=postgres user={user} host={socket} port=55439"


def seed(admin):
    ids = {key: uuid4() for key in (
        "org_a", "org_b", "entity_a", "entity_b", "entity_c", "advisor", "reviewer",
        "stranger", "reader", "administrator", "revoked", "auditor", "other", "matter", "document", "version", "hidden",
        "hidden_version", "department", "department_matter",
    )}
    i = ids
    with psycopg.connect(admin) as conn:
        assert conn.execute("select inet_server_addr() is null").fetchone()[0]
        if conn.execute("select count(*) from legal_brain.profiles").fetchone()[0]:
            raise RuntimeError("Integration tests require a fresh database")
        conn.execute("insert into legal_brain.organizations(id,name) values (%s,'Organization A'),(%s,'Organization B')",
                     (i["org_a"], i["org_b"]))
        for key, role, entity in (
            ("advisor", "advisor", "entity_a"), ("reviewer", "advisor", "entity_a"),
            ("stranger", "advisor", "entity_b"), ("reader", "reader", "entity_a"),
            ("administrator", "administrator", None), ("revoked", "advisor", "entity_a"),
            ("auditor", "auditor", "entity_a"), ("other", "advisor", "entity_c"),
        ):
            org = i["org_b" if key == "other" else "org_a"]
            conn.execute("insert into legal_brain.profiles(id,issuer,subject,display_name) values(%s,%s,%s,%s)",
                         (i[key], ISSUER, key + "@example.invalid", key))
            conn.execute("insert into legal_brain.memberships(org_id,user_id,role_id) values(%s,%s,%s)",
                         (org, i[key], role))
            if entity:
                conn.execute("insert into legal_brain.entities(org_id,id,name) values(%s,%s,%s) on conflict do nothing",
                             (org, i[entity], entity))
                conn.execute("insert into legal_brain.entity_grants values(%s,%s,%s)", (org, i[entity], i[key]))
        conn.execute("""insert into legal_brain.matters(org_id,entity_id,id,title,created_by)
                        values(%s,%s,%s,'Synthetic restricted matter',%s)""",
                     (i["org_a"], i["entity_a"], i["matter"], i["advisor"]))
        conn.execute("insert into legal_brain.departments values(%s,%s,%s,'Restricted department')",
                     (i["org_a"], i["entity_a"], i["department"]))
        conn.execute("""insert into legal_brain.matters(org_id,entity_id,id,department_id,title,created_by)
                        values(%s,%s,%s,%s,'Synthetic department matter',%s)""",
                     (i["org_a"], i["entity_a"], i["department_matter"], i["department"], i["advisor"]))
        conn.execute("insert into legal_brain.matter_grants values(%s,%s,%s,%s)",
                     (i["org_a"], i["entity_a"], i["department_matter"], i["reader"]))
        for key in ("advisor", "reviewer", "auditor", "revoked"):
            conn.execute("insert into legal_brain.matter_grants values(%s,%s,%s,%s)",
                         (i["org_a"], i["entity_a"], i["matter"], i[key]))
        for doc, version, text in (
            ("document", "version", "Authorized sample contractual evidence."),
            ("hidden", "hidden_version", "Unauthorized sentinel source."),
        ):
            scope = (i["org_a"], i["entity_a"], i["matter"])
            conn.execute("""insert into legal_brain.documents(org_id,entity_id,matter_id,id,title,kind,created_by)
                        values(%s,%s,%s,%s,%s,'knowledge',%s)""", (*scope, i[doc], text, i["advisor"]))
            conn.execute("""insert into legal_brain.document_versions(org_id,entity_id,document_id,id,sequence,
                filename,mime_type,content,digest,created_by)
                values(%s,%s,%s,%s,1,'sample.txt','text/plain',%s,encode(sha256(%s),'hex'),%s)""",
                (*scope[:2], i[doc], i[version], text.encode(), text.encode(), i["advisor"]))
            conn.execute("""insert into legal_brain.knowledge_chunks(org_id,entity_id,document_id,version_id,family,
                   chunk_index,chunk_content,embedding) values(%s,%s,%s,%s,'contracts',0,%s,%s::vector)""",
                (*scope[:2], i[doc], i[version], text, "[1" + ",0"*1023 + "]"))
            if doc == "document":
                for key in ("advisor", "reviewer", "revoked"):
                    conn.execute("insert into legal_brain.document_grants values(%s,%s,%s,%s)",
                                 (*scope[:2], i[doc], i[key]))
    return i


class Authentication(unittest.TestCase):
    def test_jwt_signature_algorithm_issuer_audience_and_expiration(self):
        private = ec.generate_private_key(ec.SECP256R1())
        provider = SupabaseIdentity(ISSUER, "synthetic-publishable-key")
        provider.keys = SimpleNamespace(get_signing_key_from_jwt=lambda _: SimpleNamespace(
            key=private.public_key(), algorithm_name="ES256"))
        now = int(datetime.now(UTC).timestamp())
        base = {"iss": ISSUER, "sub": "subject", "aud": "authenticated", "role": "authenticated",
                "iat": now, "exp": now + 120}
        def sign(claims, key=private, algorithm="ES256"):
            return jwt.encode(claims, key, algorithm=algorithm, headers={"kid": "fixture"})
        self.assertEqual(provider.verify(sign(base)).subject, "subject")
        for updates in ({"exp": now - 1}, {"iss": "https://untrusted.invalid/auth/v1"},
                        {"aud": "other"}, {"role": "service_role"}):
            with self.subTest(updates=updates), self.assertRaises(InvalidIdentity):
                provider.verify(sign(base | updates))
        with self.assertRaises(InvalidIdentity):
            provider.verify(sign(base, ec.generate_private_key(ec.SECP256R1())))
        with self.assertRaises(InvalidIdentity):
            provider.verify(sign(base, "s" * 32, "HS256"))


class Foundation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import main

        cls.i = seed(database_params("agent"))
        cls.store = Database(database_params("phase3b_runtime"))
        cls.app = main.app
        cls.app.state.enterprise_store = cls.store
        cls.app.state.enterprise_identity = SyntheticIdentity()
        cls.client = TestClient(cls.app)
        cls.env = patch.dict(os.environ, {"LEGAL_BRAIN_INGRESS_KEY": INGRESS})
        cls.env.start()
        cls.addClassCleanup(cls.env.stop)
        cls.tokens = {role: cls.login(role) for role in (
            "advisor", "reviewer", "reader", "stranger", "other", "administrator", "auditor", "revoked")}

    @classmethod
    def login(cls, role):
        res = cls.client.post("/enterprise/login", headers={"x-legal-brain-service": INGRESS},
            json={"email": role+"@example.invalid","password":"synthetic-password"})
        if res.status_code != 200:
            raise AssertionError(f"synthetic login failed {res.status_code} {res.text}")
        return res.json()["session"]

    def headers(self, role="advisor", org="org_a", entity="entity_a", matter=None):
        fields = {"authorization": f"Bearer {self.tokens[role]}",
                  "x-legal-brain-organization": str(self.i[org])}
        if entity:
            fields["x-legal-brain-entity"] = str(self.i[entity])
        if matter:
            fields["x-legal-brain-matter"] = str(self.i[matter])
        return fields

    def test_anonymous_direct_debug_and_service_bearer(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})
        for path in ("/", "/docs", "/openapi.json"):
            self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.get("/archive/documents").status_code, 401)
        self.assertEqual(self.client.post("/generate", headers={"authorization": "Bearer ordinary-service-token"},
                                          json={"prompt": "sample"}).status_code, 401)
        self.assertEqual(self.client.post("/enterprise/login", json={"email":"anon@example.invalid","password":"synthetic-password"}).status_code, 401)

    def test_forged_tenant_entity_matter_role_and_department(self):
        self.assertEqual(self.client.get("/enterprise/matters",headers=self.headers(org="org_b",entity="entity_c")).status_code,403)
        self.assertEqual(self.client.get("/enterprise/matters",headers=self.headers(entity="entity_b")).status_code,403)
        self.assertEqual(self.client.get("/enterprise/matters",headers=self.headers("reader",matter="matter")).status_code,403)
        self.assertEqual(self.client.get("/enterprise/matters",headers=self.headers("reader",matter="department_matter")).status_code,403)
        forged = self.headers("reader",entity=None) | {"x-role":"administrator", "x-legal-brain-role":"administrator"}
        self.assertEqual(self.client.get("/enterprise/members",headers=forged).status_code,403)
        self.assertEqual(self.client.get("/enterprise/matters",headers=self.headers("administrator",entity=None)).status_code,403)
        self.assertTrue(self.client.get("/enterprise/matters",headers=self.headers(matter="matter")).json())

    def test_feature_flag_matrix_sse_and_bound_correction(self):
        flags = ("ENABLE_LEGAL_SKILLS","ENABLE_HYBRID_LEGAL_RETRIEVAL","ENABLE_CLAUSE_INTELLIGENCE",
                 "ENABLE_CLAUSE_ROLE_V2","ENABLE_CLAUSE_PRECISION_V3")
        for switches in itertools.product((False,True), repeat=len(flags)):
            with self.subTest(flags=switches), patch.dict(os.environ, dict(zip(flags,
                    ("true" if value else "false" for value in switches)))):
                frames = [("citations", {"verified":[]}), ("final", "Synthetic document.")]
                with patch("main._stream_agent", return_value=iter(frames)):
                    response = self.client.post("/generate", headers=self.headers(), json={"prompt":"Draft a sample."})
                self.assertEqual(response.status_code,200,response.text)
                self.assertIn("text/event-stream",response.headers["content-type"])
                result = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
                self.assertIn("citations",{frame["type"] for frame in result})
                self.assertEqual(result[-1]["type"],"done",result)
                draft_id = result[-1]["session_id"]
                clause = self.client.post("/analyze/clauses",headers=self.headers(),
                    json={"document_text":"1 Buyer shall pay Seller."})
                self.assertEqual(clause.status_code,200 if switches[2] else 404,clause.text)
        correction = {"generated_text":"Synthetic document.","corrected_text":"Edited synthetic document.",
                      "session_id":draft_id}
        self.assertEqual(self.client.post("/revisions",headers=self.headers("reviewer"),json=correction).status_code,404)
        self.assertEqual(self.client.post("/revisions",headers=self.headers(),
             json=correction|{"generated_text":"A different draft."}).status_code,404)
        self.assertEqual(self.client.post("/revisions",headers=self.headers(),json=correction).status_code,200)
        self.assertEqual(self.client.get("/revisions/stats",headers=self.headers()).status_code,200)

    def test_expired_session_and_cached_source_revocation(self):
        from enterprise import conversations
        from enterprise.database import ResourceDenied

        session = self.login("advisor")
        with psycopg.connect(database_params("agent")) as owner:
            owner.execute("update legal_brain.auth_sessions set expires_at=now()-interval '1 second' where digest=%s",
                          (token_digest(session),))
        self.assertEqual(self.client.get("/enterprise/session",headers={"authorization":f"Bearer {session}"}).status_code,401)
        scope = Scope(self.i["org_a"],self.i["entity_a"])
        _, access = self.store.get_access(token_digest(self.tokens["advisor"]),scope,"conversation.write",uuid4())
        record = conversations.retrieve(access,None)
        ScopedData(access).rpc("match_legal_contracts",{"query_embedding":[1]+[0]*1023,
                      "match_threshold":0.7,"match_count":3}).execute()
        conversations.append(access,record,"synthetic","bound response",4)
        grant = (self.i["org_a"],self.i["entity_a"],self.i["document"],self.i["advisor"])
        with psycopg.connect(database_params("agent")) as owner:
            owner.execute("delete from legal_brain.document_grants where (org_id,entity_id,document_id,user_id)=(%s,%s,%s,%s)",grant)
        try:
            self.assertFalse(access.valid())
            with self.assertRaises(ResourceDenied):
                conversations.retrieve(access,str(record["id"]))
        finally:
            with psycopg.connect(database_params("agent")) as owner:
                owner.execute("insert into legal_brain.document_grants values(%s,%s,%s,%s)",grant)

    def test_organization_membership_administration_and_revoked_access(self):
        admin = self.headers("administrator", entity=None)
        public_profile = self.client.get("/enterprise/session",headers=self.headers()).json()
        self.assertEqual(public_profile["user_id"],str(self.i["advisor"]))
        denied = self.client.post("/enterprise/members",headers=admin,json={
            "user_id":str(self.i["administrator"]), "role":"reader","active":False})
        self.assertIn(denied.status_code,(403,404))
        own = self.client.get("/enterprise/members",headers=admin)
        self.assertEqual(own.status_code,200)
        self.assertNotIn(str(self.i["other"]),own.text)
        result = self.client.post("/enterprise/members",headers=admin,json={
            "user_id":str(self.i["revoked"]), "role":"advisor","active": False})
        self.assertEqual(result.status_code,200)
        self.assertEqual(self.client.get("/archive/overview",headers=self.headers("revoked")).status_code,403)

    def test_storage_versioning_download_and_cross_tenant(self):
        doc, version = self.i["document"], self.i["version"]
        path = f"/enterprise/documents/{doc}/versions/{version}/content"
        self.assertEqual(self.client.get(path, headers=self.headers()).status_code,200)
        self.assertEqual(self.client.get(path, headers=self.headers("other", "org_b","entity_c")).status_code,404)
        self.assertEqual(self.client.get(path, headers=self.headers("reader")).status_code,403)
        hidden = self.i["hidden"]
        self.assertEqual(self.client.get(f"/enterprise/documents/{hidden}/versions", headers=self.headers()).status_code,404)
        bad = {"filename":"../secret.txt","mime_type":"text/plain","base64_content":"dGVzdA=="}
        self.assertEqual(self.client.post(f"/enterprise/documents/{doc}/versions",headers=self.headers(),json=bad).status_code,400)
        from enterprise.database import ResourceDenied
        with self.assertRaises(ResourceDenied):
            with self.store.transaction(token_digest(self.tokens["advisor"]),
                                        Scope(self.i["org_a"],self.i["entity_a"])) as conn:
                conn.execute("select content from legal_brain.document_versions")

    def test_scoped_archive_vector_lexical_and_untrusted_tool_scope(self):
        res = self.client.get("/archive/chunks", headers=self.headers())
        self.assertEqual(res.status_code,200)
        self.assertIn("Authorized sample contractual evidence",res.text)
        self.assertNotIn("Unauthorized sentinel",res.text)
        scope = Scope(self.i["org_a"],self.i["entity_a"])
        _, access = self.store.get_access(token_digest(self.tokens["advisor"]),scope,"draft.generate",uuid4())
        client = ScopedData(access)
        result = client.rpc("match_legal_contracts",{"query_embedding":[1]+[0]*1023,"match_threshold":0.7,"match_count":3}).execute().data
        self.assertEqual(len(result),1)
        self.assertIn("Authorized sample",result[0]["chunk_content"])
        lexical = {"p_family":"contracts","p_query":"sentinel","p_limit":30,"p_references":[],"p_filters":{}}
        self.assertEqual(client.rpc("hybrid_lexical_v1",lexical).execute().data,[])
        from enterprise.database import ResourceDenied
        with self.assertRaises(ResourceDenied):
            client.rpc("untrusted_requested_write",{}).execute()

    def test_session_ownership_and_logout(self):
        headers = self.headers()
        with patch("main._run_agent_collect",return_value=("Fictional synthetic answer",[],{})):
            chat = self.client.post("/chat",headers=headers,json={"prompt":"synthetic prompt"})
            self.assertEqual(chat.status_code,200,chat.text)
            session = chat.json()["session_id"]
            forbidden = self.client.post("/chat",headers=self.headers("reviewer"),json={"prompt":"test","session_id":session})
            self.assertEqual(forbidden.status_code,404)
            self.assertEqual(self.client.post("/chat",headers=headers,json={"prompt":"next","session_id":session}).status_code,200)
        token = self.login("advisor")
        logout = {"authorization": f"Bearer {token}"}
        self.assertEqual(self.client.post("/enterprise/logout",headers=logout).status_code,200)
        self.assertEqual(self.client.get("/enterprise/session",headers=logout).status_code,401)

    def test_successful_scoped_upload_concurrency_and_version_bound_approval(self):
        res = self.client.post("/enterprise/documents",headers=self.headers(matter="matter"),
                               json={"title":"Approval fixture","kind":"draft"})
        self.assertEqual(res.status_code,201,res.text)
        doc = res.json()["id"]
        with psycopg.connect(database_params("agent")) as conn:
            conn.execute("insert into legal_brain.document_grants values(%s,%s,%s,%s)",
                (self.i["org_a"],self.i["entity_a"],doc,self.i["reviewer"]))
        def upload(_):
            return self.client.post(f"/enterprise/documents/{doc}/versions",headers=self.headers(matter="matter"),
                    json={"filename":"draft.txt","mime_type":"text/plain","base64_content":"dGVzdA=="})
        first = upload(0)
        self.assertEqual(first.status_code,201,first.text)
        version = first.json()["id"]
        endpoint = f"/enterprise/documents/{doc}/versions/{version}/approvals"
        requested = self.client.post(endpoint,headers=self.headers(matter="matter"))
        self.assertEqual(requested.status_code,200,requested.text)
        self.assertEqual(self.client.post(endpoint,headers=self.headers(matter="matter")).json(),requested.json())
        approval = f"/enterprise/approvals/{requested.json()['id']}"
        decision = {"decision":"approved","reason":"verified"}
        self.assertEqual(self.client.post(approval,headers=self.headers(matter="matter"),json=decision).status_code,404)
        self.assertEqual(self.client.post(approval,headers=self.headers("reviewer",matter="matter"),json=decision).status_code,200)
        with ThreadPoolExecutor(max_workers=2) as pool:
            uploaded = list(pool.map(upload, (1,2)))
        self.assertEqual(sorted(x.json()["sequence"] for x in uploaded),[2,3])
        self.assertEqual(self.client.post(endpoint,headers=self.headers(matter="matter")).status_code,409)
        approvals = self.client.get("/enterprise/approvals",headers=self.headers(matter="matter")).json()
        self.assertFalse(approvals[0]["current_version"])

    def test_worker_rechecks_permissions_and_idempotency(self):
        path = f"/enterprise/documents/{self.i['document']}/versions/{self.i['version']}/jobs"
        key = {"idempotency_key":str(uuid4())}
        token = self.login("advisor")
        headers = self.headers() | {"authorization":f"Bearer {token}"}
        first = self.client.post(path,headers=headers,json=key)
        self.assertEqual(first.status_code,200,first.text)
        self.assertEqual(first.json()["id"],self.client.post(path,headers=headers,json=key).json()["id"])
        worker = Database(database_params("phase3b_worker"),worker=True)
        self.client.post("/enterprise/logout",headers=headers)
        self.assertEqual(run_one(worker),"cancelled")
        second = self.client.post(path,headers=self.headers(),json={"idempotency_key":str(uuid4())})
        self.assertEqual(second.status_code,200)
        self.assertEqual(run_one(worker),"complete")
        self.assertEqual(self.client.get(f"/enterprise/jobs/{second.json()['id']}",headers=self.headers()).json()["state"],"complete")

    def test_rls_direct_role_and_integrity_constraints(self):
        with psycopg.connect(database_params("agent"),autocommit=True) as conn:
            conn.execute("set role anon")
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute("select * from legal_brain.documents")
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute("select public.archive_overview()")
            conn.execute("reset role")
            with self.assertRaises(psycopg.errors.ForeignKeyViolation):
                conn.execute("insert into legal_brain.entity_grants values(%s,%s,%s)",
                             (self.i["org_a"],self.i["entity_c"],self.i["advisor"]))
        self.assertEqual(self.client.get("/enterprise/audit",headers=self.headers("advisor")).status_code,403)
        audit = self.client.get("/enterprise/audit",headers=self.headers("auditor"))
        self.assertEqual(audit.status_code,200)
        self.assertNotIn("synthetic prompt",audit.text)
        self.assertNotIn(self.tokens["advisor"],audit.text)


if __name__ == "__main__":
    unittest.main()
