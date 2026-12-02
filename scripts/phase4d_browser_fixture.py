"""Integrated local synthetic demo and reproducible downloadable Phase 4D samples."""
import argparse
import os
from pathlib import Path

import psycopg
import uvicorn

from scripts.phase4a_browser_fixture import setup
from scripts.phase4b_browser_fixture import seed_workspace as seed_litigation
from scripts.phase4c_browser_fixture import seed_workspace as seed_mail
from scripts.test_contract_lifecycle import Lifecycle
from scripts.test_enterprise_foundation import database_params
from scripts.test_legal_mail import MailIntegration
from scripts.test_litigation import Litigation
from scripts.test_workpapers_governance import CORP, WP, Governance, PROFILE, book_data


def authorized_fixture(cls):
    instance=cls()
    instance.ids,instance.tokens,instance.client=Lifecycle.ids,Lifecycle.tokens,Lifecycle.client
    return instance


def seed_governance(test,output):
    with psycopg.connect(database_params("agent")) as connection:
        for name in ("advisor","reviewer"):
            connection.execute("insert into legal_brain.entity_grants values (%s,%s,%s) on conflict do nothing",
                              (test.ids["org_a"],test.ids["entity_b"],test.ids[name]))
        connection.execute("update legal_brain.entities set name='Fictional Cedar Services Branch' where (org_id,id)=(%s,%s)",
                           (test.ids["org_a"],test.ids["entity_b"]))
        connection.execute("update legal_brain.entities set name='Fictional Cedar Holdings' where (org_id,id)=(%s,%s)",
                           (test.ids["org_a"],test.ids["entity_a"]))
    source=test.source("Fictional bilingual company instruments",
        "Fictional constitutional and authority packet\nCompany: Fictional Cedar LLC\nالشركة: شركة الأرز الاصطناعية\nLicense: SYNTHETIC-L-02\nManager: Fictional Morgan\nانتهاء: 2027-01-15")
    registration=test.source("Fictional corporate registration evidence","Fictional approval of registration for engineering only")
    notarized=test.source("Fictional notarization receipt","Fictional authentication receipt for engineering only")
    tx=test.start("Fictional Cedar governance registration",kind="incorporation",sensitive=True)
    test.proposal(tx,"profile",{**PROFILE,"capital_shares":1000,"legal_form":"holding"},source,title="Fictional Cedar Holdings")
    test.proposal(tx,"ownership",{"relationship":"branch"},source,title="Fictional Cedar branch",related_entity=str(test.ids["entity_b"]))
    partners=[]
    for name in ("Fictional Willow Holdings","Fictional River Partners"):
        partners.append(test.proposal(tx,"shareholder",{"person":name,"shareholder_type":"corporate","percentage":"50",
          "shares":500,"share_class":"Ordinary"},source,title=name))
    test.proposal(tx,"license",{"number":"SYNTHETIC-L-02","license_kind":"trade_license","authority":"Fictional Registrar",
        "activities":"Fictional legal engineering tests","issue":"2026-09-01"},source,
        title="Fictional Cedar trade license",expiry="2027-01-15")
    test.proposal(tx,"appointment",{"person":"Fictional Morgan","position":"General manager","source_type":"Board resolution",
        "restrictions":"Authority must be checked separately"},source,title="Fictional general manager",expiry="2027-03-01")
    test.proposal(tx,"appointment",{"person":"Fictional Rania","position":"Branch manager","source_type":"Board resolution"},
        source,title="Fictional branch manager")
    test.proposal(tx,"signatory",{"person":"Fictional Morgan","source_type":"Board resolution","scope":"Synthetic service agreements",
        "authority_type":"specific","signature_mode":"joint","joint_with":"Fictional Rania","limit":"50000.25","currency":"AED"},
        source,title="Fictional joint signing mandate")
    test.proposal(tx,"moa",{"instrument":"original"},source,title="Fictional memorandum of association")
    test.proposal(tx,"aoa",{"instrument":"original"},source,title="Fictional articles of association")
    test.proposal(tx,"authentication",{"authority":"Fictional Notary","instrument_number":"SYNTHETIC-INSTRUMENT-1","authenticated":"2026-10-15",
        "authentication_code":"SYNTHETIC-AUTH-CODE","kind":"original"},notarized,title="Fictional instrument authentication")
    test.proposal(tx,"poa",{"person":"Fictional Counsel","source_type":"Fictional authentication","principal":"Fictional Cedar LLC",
        "scope":"Synthetic court review","power_type":"litigation"},source,title="Fictional expired litigation power",expiry="2026-11-19")
    test.proposal(tx,"obligation",{"basis":"internal_action","owner":"Fictional Legal Desk"},source,title="Review Cedar license renewal",expiry="2027-01-14")
    revision=test.prepare(tx,registration,notarized)
    test.move(tx,"effective",revision,when="2026-11-01",who="reviewer")
    change=test.start("Fictional share transfer to holding company",kind="share_transfer")
    for row,value in zip(partners,("60","40")):
        test.proposal(change,"shareholder",{**row["payload"],"percentage":value,"shares":int(value)*10},source,title=row["title"],
                      id=row["id"],prior_version=1)
    revised=test.prepare(change,registration)
    test.move(change,"effective",revised,when="2026-11-15",who="reviewer")
    pending=test.start("Fictional manager replacement awaiting registration",kind="manager_replacement")
    test.proposal(pending,"appointment",{"person":"Fictional Amina","position":"General manager","source_type":"Proposed resolution"},
                  source,title="Proposed fictional manager replacement")
    for state,who,ref in (("document_review","advisor",None),("pending_approval","advisor",None),("approved","reviewer",None),
                          ("pending_notarization","advisor",None),("notarized","advisor",notarized)):
        revision=test.call("GET",CORP+"/transactions/"+pending).json()["transaction"]["revision"]
        test.move(pending,state,revision,source=ref,who=who)
    if output:
        for language,kind,title in (("ar","board","قرار مجلس إدارة اصطناعي"),("bilingual","shareholder","Fictional bilingual shareholder resolution")):
            draft=test.call("POST",CORP+"/assemble",{"type":kind,"language":language,"title":title,
                  "objective":"مراجعة داخلية اصطناعية" if language=="ar" else "Fictional internal review"},want=201).json()
            for format in ("docx","pdf"):
                exported=test.call("POST",f"/enterprise/studio/documents/{draft['document']}/export",
                    {"version":draft["version"],"format":format,"mode":"review"})
                (output/f"resolution-{language}.{format}").write_bytes(exported.content)
        (output/"corporate-governance-ar.pdf").write_bytes(test.call("POST",CORP+"/export",{"format":"pdf","language":"ar"}).content)
        (output/"corporate-transaction-history.pdf").write_bytes(
              test.call("POST",CORP+"/transactions/"+tx+"/export",{"format":"pdf","language":"en"}).content)


def seed_workpapers(test,output):
    columns=[{"key":"task","label":"Assignment","kind":"text","required":True},
             {"key":"quantity","label":"Quantity","kind":"decimal"},
             {"key":"status","label":"Status","kind":"status","options":["Open","In review","Completed"]},
             {"key":"calculated","label":"Calculated","kind":"formula",
              "formula":{"op":"multiply","args":[{"op":"field","name":"quantity"},{"op":"number","value":"0.1"}]}}]
    path=test.sheet(title="Fictional assignments worksheet",visibility="entity",columns=columns)
    for title,number,status in (("Fictional file review","0.2","Open"),("مراجعة السجل الاصطناعي","2.05","In review"),
                               ("Fictional validation item","1.10","Completed")):
        test.call("POST",path+"/rows",{"data":{"task":title,"quantity":number,"status":status}},want=201)
    if output:
        (output/"custom-workpaper.xlsx").write_bytes(test.call("POST",path+"/export",{"format":"xlsx","language":"ar",
          "query":{"group":"status","measure":"calculated"}}).content)
        (output/"litigation-register.xlsx").write_bytes(test.call("POST",WP+"/registers/litigation/export",{"format":"xlsx"}).content)
        (output/"workpaper-import.xlsx").write_bytes(__import__("base64").b64decode(book_data([
            ["Assignment","Quantity","Status"],["Fictional incoming record",2,"Open"],["Fictional incoming record",2,"Open"],
            ["Fictional invalid value","invalid","In review"]])))


def seed(output=None,baseline=False):
    app=setup()
    seed_litigation(authorized_fixture(Litigation))
    seed_mail(authorized_fixture(MailIntegration))
    if not baseline:
        test=authorized_fixture(Governance)
        if output:
            output.mkdir(parents=True,exist_ok=True)
        seed_governance(test,output)
        seed_workpapers(test,output)
    return app


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8121)
    parser.add_argument("--samples",type=Path)
    parser.add_argument("--baseline",action="store_true")
    opts=parser.parse_args()
    socket=Path(os.environ["PHASE3B_TEST_SOCKET"]).resolve()
    suffix="phase4c." if opts.baseline else "phase4d."
    if socket.parent!=Path("/tmp") or not socket.name.startswith("legal-phase3b-"+suffix):
        raise SystemExit("A disposable synthetic database socket is required")
    uvicorn.run(seed(opts.samples,opts.baseline),host="127.0.0.1",port=opts.port,access_log=False)
