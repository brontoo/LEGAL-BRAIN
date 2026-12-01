"""Fictional authenticated CLM browser acceptance and screenshots."""

import argparse
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def run(url,out):
    assert urlsplit(url).hostname in ("localhost","127.0.0.1")
    out.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(executable_path="/usr/bin/chromium",headless=True,args=["--no-sandbox"])
        ctx=browser.new_context(viewport={"width":1520,"height":1040},reduced_motion="reduce",accept_downloads=True)
        req=ctx.request
        origin={"origin":url}
        assert req.get(url+"/api/enterprise/clm/catalog").status==401
        assert req.post(url+"/api/enterprise/login",headers=origin,
                        data={"email":"advisor@example.invalid","password":"synthetic-password"}).ok
        org=req.get(url+"/api/enterprise/session").json()["organizations"][0]
        assert req.post(url+"/api/enterprise/selection",headers=origin,
                        data={"organization":org["id"],"entity":org["entities"][0]["id"]}).ok
        page=ctx.new_page()
        errors=[]
        page.on("pageerror",lambda exc:errors.append(str(exc)))
        page.goto(url+"/contracts")
        section=page.locator("section.clm")
        expect(section).to_have_attribute("dir","rtl")
        page.screenshot(path=str(out/"rtl-dashboard.png"))
        page.get_by_role("button",name="English",exact=True).click()
        expect(section).to_have_attribute("dir","ltr")
        expect(page.get_by_role("heading",name="Contract dashboard",exact=True)).to_be_visible()
        expect(page.get_by_text("AED",exact=True)).to_be_visible()
        page.screenshot(path=str(out/"contract-dashboard.png"))

        def button(label):
            page.get_by_role("button",name=label,exact=True).click()
        def picture(name):
            page.screenshot(path=str(out/(name+".png")))
        def open_contract(title):
            button("Register")
            expect(page.get_by_role("button",name=title,exact=True)).to_be_visible()
            button(title)
            expect(page.get_by_role("heading",name=title,exact=True)).to_be_visible()

        button("Requests")
        expect(page.get_by_role("heading",name="New contract request",exact=True)).to_be_visible()
        form=page.get_by_role("form",name="Contract intake",exact=True)
        form.get_by_label("Request title",exact=True).fill("Fictional procurement request")
        form.get_by_label("Business objective",exact=True).fill("Synthetic procurement request for browser acceptance.")
        picture("contract-intake")
        button("Submit request")
        expect(page.get_by_role("status")).to_contain_text("Request submitted")

        button("Register")
        expect(page.get_by_role("button",name="Fictional Harbour Office Lease",exact=True)).to_be_visible()
        picture("contract-register")
        with page.expect_download() as file:
            page.get_by_role("link",name="Excel",exact=True).click()
        assert file.value.suggested_filename=="contracts.xlsx"
        button("Lifecycle board")
        expect(page.get_by_role("button",name="Fictional Harbour Office Lease",exact=False)).to_be_visible()
        picture("contract-lifecycle-board")
        button("Table")
        open_contract("Fictional Harbour Office Lease")
        picture("contract-detail")
        for label,shot,expected in [
           ("Obligations","contract-obligations","Equipment handover record"),
           ("Financial schedule","contract-finance","Rent"),
           ("Renewal and notices","contract-renewals","Internal reminders"),
           ("Execution","contract-execution","Execution evidence"),
        ]:
            button(label)
            expect(page.get_by_text(expected,exact=True).filter(visible=True).first).to_be_visible()
            picture(shot)

        open_contract("Fictional Cedar Services")
        button("Negotiation")
        expect(page.get_by_text("Revised consideration",exact=True)).to_be_visible()
        picture("contract-negotiation")
        button("Compare versions")
        expect(page.get_by_role("region",name="Version comparison",exact=True)).to_be_visible()
        picture("contract-comparison")
        button("Approvals")
        expect(page.get_by_text("Legal",exact=True).first).to_be_visible()
        picture("contract-approvals")
        button("Office panel")
        office=page.get_by_role("region",name="Intelligent Legal Office")
        expect(office).to_be_visible()
        expect(office.get_by_text("المستشار بند",exact=True).last).to_be_visible()
        assert office.locator("img").count()==5
        assert office.locator("img").evaluate_all("nodes=>nodes.every(image=>image.complete&&image.naturalWidth>0)")
        button("Assign extraction")
        expect(office.get_by_text("Inspect actual findings",exact=True)).to_be_visible()
        picture("contract-specialist-profile")
        picture("contract-intelligent-office")
        button("Legal review")
        expect(page.get_by_role("button",name="Extract candidates",exact=True)).to_be_visible()
        picture("contract-legal-review")
        open_contract("Fictional Bilingual Referral")
        button("Documents and versions")
        expect(page.get_by_role("link",name="Open Drafting Studio",exact=True).first).to_be_visible()
        page.get_by_role("link",name="Open Drafting Studio",exact=True).first.click()
        expect(page.locator("section.studio").get_by_text("Fictional Bilingual Referral",exact=True).last).to_be_visible()
        picture("contract-drafting-studio")
        assert not errors,errors
        browser.close()
    print("PASS: connected bilingual contracts, register download, intake, board, authorized detail, execution, finance, negotiation, comparison, approvals, six office profiles, real extraction and Studio link")


if __name__=="__main__":
    arg=argparse.ArgumentParser()
    arg.add_argument("--base-url",required=True)
    arg.add_argument("--output",type=Path,required=True)
    options=arg.parse_args()
    run(options.base_url.rstrip("/"),options.output)
