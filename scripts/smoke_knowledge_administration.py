"""Chromium acceptance for the actual English and Arabic administration UI."""

import argparse
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect,sync_playwright


def run(base,output):
    if urlsplit(base).hostname not in ("localhost","127.0.0.1"):
        raise ValueError("Use the disposable loopback fixture")
    output.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(executable_path="/usr/bin/chromium",headless=True,args=["--no-sandbox"])
        context=browser.new_context(viewport={"width":1510,"height":1050},reduced_motion="reduce")
        request=context.request
        assert request.get(base+"/api/enterprise/knowledge/admin").status==401
        origin={"origin":base}
        assert request.post(base+"/api/enterprise/login",headers=origin,
          data={"email":"advisor@example.invalid","password":"synthetic-password"}).ok
        who=request.get(base+"/api/enterprise/session").json()
        org=who["organizations"][0]
        assert request.post(base+"/api/enterprise/selection",headers=origin,
          data={"organization":org["id"],"entity":org["entities"][0]["id"]}).ok
        page=context.new_page()
        errors=[]
        page.on("pageerror",lambda exc:errors.append(str(exc)))
        page.goto(base+"/library")
        shell=page.locator("section.knowledge-hub")
        expect(shell).to_have_attribute("dir","rtl")
        page.get_by_role("button",name="إدارة المصادر").click()
        expect(page.get_by_role("heading",name="إدارة مصادر المعرفة")).to_be_visible()
        expect(page.get_by_text("المجموعات المطابقة 4")).to_be_visible()
        page.screenshot(path=str(output/"knowledge-admin-ar.png"),full_page=True)
        page.get_by_role("button",name="English").click()
        expect(shell).to_have_attribute("dir","ltr")
        page.get_by_role("button",name="Fictional Federal Labour Record").click()
        expect(page.get_by_role("region",name="Source-group detail")).to_be_visible()
        page.screenshot(path=str(output/"knowledge-group-en.png"),full_page=True)
        page.get_by_role("button",name="Add to review batch").click()
        review=page.locator("form").filter(has=page.get_by_role("button",name="Record decision"))
        review.locator('[name="trust"]').select_option("official")
        review.locator('[name="kind"]').select_option("federal_legislation")
        review.locator('[name="jurisdiction"]').select_option("uae_federal")
        review.locator('[name="confidentiality"]').select_option("public")
        review.locator('[name="completeness"]').select_option("complete")
        page.get_by_label("Provenance reference").fill("https://example.invalid/synthetic")
        page.get_by_role("button",name="Record decision").click()
        expect(page.get_by_text("Decision recorded.")).to_be_visible()
        page.get_by_role("button",name="Fictional Federal Labour Record").click()
        page.get_by_role("button",name="Add to review batch").click()
        review.locator('[name="action"]').select_option("published")
        page.get_by_label("Initial reader ID for publication").fill(who["user_id"])
        page.get_by_role("button",name="Record decision").click()
        expect(page.get_by_text("Decision recorded.")).to_be_visible()
        page.get_by_role("button",name="Legal research").click()
        page.get_by_role("searchbox",name="Search text or reference").fill("المادة ١٢")
        page.locator('[name="mode"]').select_option("hybrid")
        page.get_by_role("button",name="Search",exact=True).click()
        expect(page.get_by_text("Keyword and reference results.",exact=False)).to_be_visible()
        expect(page.get_by_text("Verified official legislation",exact=True)).to_be_visible()
        page.screenshot(path=str(output/"knowledge-research-fallback.png"),full_page=True)
        assert not errors, errors
        browser.close()
    print("PASS: anonymous denial, Arabic RTL, English LTR, review, publish, and lexical fallback")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--base",required=True)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    run(args.base,args.output)
