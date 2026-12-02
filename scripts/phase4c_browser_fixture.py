"""Serve the Phase 4C fictional browser dataset on loopback."""
import os
from pathlib import Path

from scripts.test_legal_mail import MailIntegration, ROOT


def seed_workspace(existing=None):
    if existing is None:
        MailIntegration.setUpClass()
    data=existing or MailIntegration()
    gmail=data.create("gmail",address="cedar-legal@example.invalid",label="Fictional Cedar Legal")
    graph=data.create("graph",address="harbour-legal@example.invalid",label="Fictional Harbour Legal")
    for box in (gmail,graph):
        data.grant(box)
        data.sync(box)
        data.sync(box)
    row=data.register(gmail)[0]
    path=data.message(row)
    followup=data.call("POST",path+"/followup",{"title":"Check corrected response date","due":"2026-12-11"},want=201).json()
    data.call("POST",path+"/records/"+followup["id"]+"/review",{"decision":"confirmed","reason":"Fictional date checked"},
              who="reviewer")
    created=data.call("POST","/enterprise/matters",{"title":"Fictional Cedar correspondence matter"},want=201).json()
    matter=created["id"]
    from scripts.test_litigation import Litigation
    lit=Litigation()
    lit.ids,lit.tokens,lit.client=data.ids,data.tokens,data.client
    lit.grant({"matter_id":matter},"reviewer")
    link=data.call("POST",path+"/link",{"kind":"matter","target":matter,"reason":"Fictional review linkage"},want=201).json()
    data.call("POST",path+"/records/"+link["id"]+"/review",{"decision":"confirmed","reason":"Fictional matter checked"},
              who="reviewer")
    attachment=next(a for a in data.call("GET",path).json()["attachments"] if a["state"]=="quarantined")
    data.call("POST",path+"/attachments/"+attachment["id"]+"/review",
              {"decision":"confirmed","reason":"Plain text fixture"},who="reviewer")
    return data.client.app


if __name__=="__main__":
    import uvicorn

    socket=Path(os.environ["PHASE3B_TEST_SOCKET"]).resolve()
    if socket.parent!=Path("/tmp") or not socket.name.startswith("legal-phase3b-phase4c."):
        raise SystemExit("A disposable Phase 4C Unix socket is required")
    uvicorn.run(seed_workspace(),host="127.0.0.1",port=int(os.environ.get("PHASE4C_FIXTURE_PORT","8117")),access_log=False)
