"""Local production-build browser regression with synthetic HTTP transport only."""
import json
import os
from pathlib import Path
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import urlopen
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
ORG, ENTITY, OTHER = (str(uuid4()) for _ in range(3))
state = {"expired": False, "stale": False, "requests": []}
profile = {"name":"Synthetic tester", "user_id":str(uuid4()), "organizations":[{
    "id":ORG,"name":"Synthetic organization","role":"advisor",
    "permissions":["conversation.write","draft.generate","studio.read","studio.write"],
    "entities":[{"id":ENTITY,"name":"Synthetic entity"},{"id":OTHER,"name":"Synthetic other entity"}]}]}


class Backend(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/enterprise/session":
            self.reply(401, {"detail":"session_required"}) if state["expired"] else self.reply(200,profile)
        elif self.path == "/health":
            self.reply(200,{"status":"ok"})
        else:
            self.reply(404,{"detail":"record_unavailable"})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        if self.path != "/chat":
            return self.reply(404,{"detail":"record_unavailable"})
        state["requests"].append(body)
        if state["stale"]:
            state["stale"] = False
            return self.reply(404,{"detail":"record_unavailable"})
        number = len(state["requests"])
        self.reply(200, {"response":f"Synthetic answer {number}","session_id":body.get("session_id") or str(uuid4()),
            "citations":{"verified":[],"has_evidence":False},"review":{"status":"failed","failed":True,"clean":False,"findings":[]},
            "readiness":"human_review_required"})


def main():
    backend = ThreadingHTTPServer(("127.0.0.1",18001), Backend)
    threading.Thread(target=backend.serve_forever,daemon=True).start()
    env = {**os.environ, "BACKEND_URL":"http://127.0.0.1:18001", "LEGAL_BRAIN_APP_ORIGIN":"http://localhost:13001"}
    log = (ROOT / "hotfix-browser-server.log").open("w",encoding="utf-8")
    process = subprocess.Popen(["node", "node_modules/next/dist/bin/next", "start", "-p", "13001", "-H", "127.0.0.1"],
        cwd=ROOT/"frontend",env=env,stdout=log,stderr=log,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    try:
        for _ in range(40):
            try:
                with urlopen("http://localhost:13001/",timeout=1): break
            except Exception:
                time.sleep(0.5)
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome",headless=True)
            context = browser.new_context()
            context.add_cookies([
                {"name":"__Host-lb_session","value":"a"*43,"domain":"localhost","path":"/","secure":True,"httpOnly":True},
                {"name":"__Host-lb_scope","value":ORG+"."+ENTITY,"domain":"localhost","path":"/","secure":True,"httpOnly":True},
                {"name":"lb_locale","value":"en","domain":"localhost","path":"/"},
            ])
            page = context.new_page()
            page.goto("http://localhost:13001/chat")
            field = page.locator("textarea")
            def send(text):
                field.fill(text); field.press("Enter")
            field.fill("Synthetic first")
            field.evaluate("el => { for (let i=0;i<2;i++) el.dispatchEvent(new KeyboardEvent('keydown', {key:'Enter', bubbles:true})); }")
            expect(page.get_by_text("Synthetic answer 1",exact=True)).to_be_visible()
            assert len(state["requests"]) == 1, "Double Enter started duplicate generation"
            assert "session_id" not in state["requests"][0]
            expect(page.get_by_text("This response is a candidate requiring human review.",exact=False)).to_be_visible()
            send("Synthetic followup")
            expect(page.get_by_text("Synthetic answer 2",exact=True)).to_be_visible()
            assert state["requests"][1].get("session_id")
            state["stale"] = True
            send("Synthetic stale")
            expect(page.get_by_text("record_unavailable",exact=True)).to_be_visible()
            assert len(state["requests"]) == 3
            send("Synthetic explicit recovery")
            expect(page.get_by_text("Synthetic answer 4",exact=True)).to_be_visible()
            assert "session_id" not in state["requests"][3]
            page.get_by_role("button",name="New conversation",exact=True).click()
            send("Synthetic new")
            expect(page.get_by_text("Synthetic answer 5",exact=True)).to_be_visible()
            assert "session_id" not in state["requests"][4]
            state["expired"] = True
            send("Synthetic expired")
            expect(page.get_by_text("session_required",exact=True)).to_be_visible()
            assert len(state["requests"]) == 5
            state["expired"] = False
            context.add_cookies([{"name":"__Host-lb_scope","value":ORG+"."+OTHER,"domain":"localhost","path":"/","secure":True,"httpOnly":True}])
            send("Synthetic changed scope")
            expect(page.get_by_text("Your session or workspace changed. Send your question as a new conversation.",exact=True)).to_be_visible()
            assert len(state["requests"]) == 5
            send("Synthetic explicit scope restart")
            expect(page.get_by_text("Synthetic answer 6",exact=True)).to_be_visible()
            assert "session_id" not in state["requests"][5]
            page.goto("http://localhost:13001/office")
            expect(page.locator("main")).to_be_visible()
            page.goto("http://localhost:13001/workspace")
            expect(page.locator("main")).to_be_visible()
            browser.close()
        print("PASS: local Chrome first/follow-up/stale/new/expired/scope-change/review-status and office/workspace navigation")
    finally:
        process.terminate(); process.wait(timeout=15)
        backend.shutdown(); backend.server_close(); log.close()


if __name__ == "__main__":
    main()
