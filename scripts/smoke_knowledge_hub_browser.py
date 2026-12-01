"""Record browser evidence for the fictional Phase 3C workspace on loopback only."""

import argparse
import re
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def run(base, output):
    if urlsplit(base).hostname not in ("localhost","127.0.0.1"):
        raise ValueError("Use a local fixture server")
    output.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(executable_path="/usr/bin/chromium",headless=True,args=["--no-sandbox"])
        context=browser.new_context(viewport={"width":1510,"height":1050},reduced_motion="reduce",accept_downloads=True)
        request=context.request
        assert request.get(base+"/api/enterprise/knowledge/search").status==401
        origin={"origin":base}
        login=request.post(base+"/api/enterprise/login",headers=origin,
            data={"email":"advisor@example.invalid","password":"synthetic-password"})
        assert login.ok
        who=request.get(base+"/api/enterprise/session").json()
        org=who["organizations"][0]
        selection=request.post(base+"/api/enterprise/selection",headers=origin,
            data={"organization":org["id"],"entity":org["entities"][0]["id"]})
        assert selection.ok
        page=context.new_page()
        page.goto(base+"/library")
        expect(page.locator("section.knowledge-hub")).to_have_attribute("dir","rtl")
        expect(page.get_by_role("heading",name="مركز المعرفة القانونية")).to_be_visible()
        page.get_by_role("button",name="English").click()
        expect(page.locator("section.knowledge-hub")).to_have_attribute("dir","ltr")
        page.get_by_role("searchbox",name="Search text or reference").fill("المادة ١٢")
        page.get_by_role("button",name="Search",exact=True).click()
        expect(page.get_by_role("status")).to_contain_text("2 authorized passages")
        expect(page.get_by_text("SYNTHETIC hidden title")).to_have_count(0)
        page.screenshot(path=str(output/"knowledge-search.png"),full_page=True)
        page.get_by_role("button",name=re.compile("Bilingual provision")).click()
        viewer=page.get_by_role("region",name="Source preview")
        expect(viewer.locator("pre")).to_contain_text("A fictional payment register is required.")
        viewer.get_by_text("Verify quotation",exact=True).click()
        viewer.get_by_label("Claim",exact=True).fill("Synthetic observation")
        viewer.get_by_label("Quotation",exact=True).fill("A fictional payment register is required.")
        viewer.get_by_role("button",name="Verify",exact=True).click()
        expect(viewer.get_by_role("status")).to_contain_text("Quotation and reference match")
        with page.expect_download() as download:
            viewer.get_by_role("link",name="Download authorized original").click()
        assert download.value.suggested_filename
        page.screenshot(path=str(output/"knowledge-evidence.png"),full_page=True)
        assert page.get_by_role("link",name="Download authorized original").is_visible()
        browser.close()
    print("PASS: authenticated Arabic and English workspace, article search, hidden-source exclusion, page provenance, quotation and download")


if __name__ == "__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--base-url",required=True)
    cli.add_argument("--output",required=True,type=Path)
    args=cli.parse_args()
    run(args.base_url.rstrip("/"),args.output)
