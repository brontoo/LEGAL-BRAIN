"""Integration checks for original archive grants against disposable PostgreSQL only."""

import unittest
from types import SimpleNamespace

import psycopg
from fastapi.testclient import TestClient

from knowledge.provider import FOLDER, ProviderError
from scripts.inventory_approved_drive import inventory
from scripts.test_enterprise_foundation import database_params
from scripts.test_knowledge_administration import ARTICLE, seed_corpus, token
from scripts.test_knowledge_hub import app_fixture

PATH = "/enterprise/knowledge/owned-archive"


class OwnedArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ids, cls.connector = seed_corpus()
        cls.app, cls.store = app_fixture()
        cls.client = TestClient(cls.app)
        cls.tokens = {role: token(cls.client, role) for role in ("advisor","reader","other")}

    def headers(self, role):
        org,entity = ("org_b","entity_c") if role=="other" else ("org_a","entity_a")
        return {"Authorization":"Bearer "+self.tokens[role],"x-legal-brain-organization":str(self.ids[org]),
                "x-legal-brain-entity":str(self.ids[entity])}

    def test_owner_grant_revocation_and_model_boundary(self):
        with psycopg.connect(database_params("agent")) as conn:
            conn.execute("insert into legal_brain.owned_archive_ownership values ('legal_documents',%s,'fictional ownership')", (self.connector,))
            conn.execute("""insert into legal_brain.owned_archive_grants(connector,reader,family,authorization_ref)
                            values (%s,%s,'legal_documents','fictional approval')""", (self.connector,self.ids["reader"]))
        self.assertEqual(self.client.get(PATH).status_code,401)
        self.assertEqual(self.client.get(PATH,headers=self.headers("advisor")).json(),[])
        reader=self.headers("reader")
        self.assertEqual(self.client.get(PATH,headers=reader).json()[0]["family"],"legal_documents")
        root=f"{PATH}/{self.connector}"
        search=self.client.get(root+"/legal_documents",headers=reader,params={"q":"المادة ١٢"})
        self.assertEqual(search.status_code,200,search.text)
        original=search.json()["rows"]
        self.assertEqual(len(original),1)
        link=root+"/legal_documents/"+original[0]["source_id"]
        self.assertEqual(self.client.get(link,headers=reader).json()["text"],ARTICLE)
        self.assertEqual(self.client.get(link,headers=self.headers("other")).status_code,404)
        self.assertEqual(self.client.get(root+"/legal_contracts",headers=reader).status_code,404)
        self.assertEqual(self.client.get("/enterprise/knowledge/search",headers=reader,params={"q":"labour"}).json()["rows"],[])
        self.assertIsNotNone(self.client.get(link,headers=reader).json()["source_digest"])
        with psycopg.connect(database_params("agent")) as conn:
            conn.execute("update legal_brain.owned_archive_grants set revoked_at=now() where reader=%s",(self.ids["reader"],))
        self.assertEqual(self.client.get(link,headers=reader).status_code,404)


class DriveInventoryTests(unittest.TestCase):
    def test_nested_inventory_is_bounded_and_fails_closed(self):
        nested = SimpleNamespace(id="nested", drive="drive", parents=("root",), mime=FOLDER)
        file = SimpleNamespace(id="file", drive="drive", parents=("nested",), mime="application/pdf")
        folders = {"root":(nested,), "nested":(file,)}
        provider = SimpleNamespace(children=lambda folder, cursor: (folders[folder], None))
        self.assertEqual(inventory(provider,"root","drive",2),{"entries":2,"folders":1,"files":1})
        with self.assertRaisesRegex(ProviderError,"inventory_limit"):
            inventory(provider,"root","drive",1)
        file.drive = "other-drive"
        with self.assertRaisesRegex(ProviderError,"inventory_scope_changed"):
            inventory(provider,"root","drive",2)


if __name__=="__main__":
    unittest.main()
