"""Browser acceptance and screenshot capture for the fictional Studio fixture."""

import argparse
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

BASE = "/api/enterprise/studio"
QUOTE = "A fictional payment register is required."


def run(url, out):
    if urlsplit(url).hostname not in ("localhost","127.0.0.1"):
        raise ValueError("fixture browser runs on loopback only")
    out.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path="/usr/bin/chromium",headless=True,args=["--no-sandbox"])
        context = browser.new_context(viewport={"width":1540,"height":1080},reduced_motion="reduce",accept_downloads=True)
        origin = {"origin":url}
        api = context.request
        assert api.get(url+BASE+"/catalog").status == 401
        assert api.post(url+"/api/enterprise/login",headers=origin,
                        data={"email":"advisor@example.invalid","password":"synthetic-password"}).ok
        organization = api.get(url+"/api/enterprise/session").json()["organizations"][0]
        assert api.post(url+"/api/enterprise/selection",headers=origin,
                        data={"organization":organization["id"],"entity":organization["entities"][0]["id"]}).ok
        page = context.new_page()
        errors = []
        page.on("pageerror",lambda error:errors.append(str(error)))
        assert page.goto(url+"/workspace").ok
        studio = page.locator("section.studio")
        expect(studio).to_have_attribute("dir","rtl")
        page.get_by_role("button",name="English",exact=True).click()
        expect(studio).to_have_attribute("dir","ltr")
        page.get_by_role("button",name="New document",exact=True).click()
        page.get_by_label("Document title",exact=True).fill("Fictional payment defence")
        page.get_by_label("Document type",exact=True).select_option("defence")
        page.get_by_label("Document language",exact=True).select_option("en")
        page.get_by_text("Assignment details",exact=True).click()
        page.get_by_label("Represented party",exact=True).fill("Fictional Trading LLC")
        page.get_by_role("button",name="Create draft",exact=True).click()
        editor = page.get_by_role("textbox",name="Section text",exact=True)
        expect(editor).to_be_visible()
        editor.fill("Fictional Trading LLC answers the synthetic claim. "+QUOTE)
        expect(page.get_by_role("status").filter(has_text="Saved")).to_be_visible(timeout=12000)
        page.get_by_label("Research query",exact=True).fill("المادة ١٢")
        page.get_by_role("button",name="Search",exact=True).click()
        expect(page.get_by_role("status").filter(has_text="authorized passages")).to_be_visible()
        page.get_by_role("button",name="Bilingual provision",exact=False).click()
        page.get_by_label("Exact passage",exact=True).fill(QUOTE)
        page.get_by_role("button",name="Link to section",exact=True).click()
        expect(page.get_by_role("status").filter(has_text="Saved")).to_be_visible(timeout=12000)
        page.locator(".studio-right").get_by_text("12",exact=True).click()
        expect(page.get_by_text("VERIFIED_EXACT_QUOTE",exact=True)).to_be_visible()
        page.screenshot(path=str(out/"drafting-studio-evidence.png"))
        page.get_by_role("button",name="Challenge draft",exact=True).click()
        expect(page.get_by_text("Review findings",exact=True)).to_be_visible()
        page.screenshot(path=str(out/"drafting-studio-review.png"))
        page.get_by_text("Version history",exact=True).click()
        compare = page.get_by_label("Version to compare",exact=True)
        choices = compare.locator("option").all()
        compare.select_option(choices[-1].get_attribute("value"))
        page.get_by_role("button",name="Compare versions",exact=True).click()
        expect(page.get_by_role("region",name="Version comparison")).to_be_visible()
        page.screenshot(path=str(out/"drafting-studio-comparison.png"))
        page.get_by_role("button",name="Close comparison",exact=True).click()
        page.get_by_text("Human approval and export",exact=True).click()
        expect(page.get_by_role("button",name="Clean PDF",exact=True)).to_be_disabled()
        for extension in ("DOCX","PDF"):
            with page.expect_download() as captured:
                page.get_by_role("button",name="Review "+extension,exact=True).click()
            captured.value.save_as(out/("exported-fixture."+extension.lower()))
        page.get_by_role("button",name="Legal Office",exact=True).click()
        office = page.get_by_role("region",name="The Legal Office",exact=True)
        expect(office).to_be_visible()
        names = ["أمين المكتبة","مُسوَدَّة أفندي","المفتش ثُغرة","سيبويه المُكشّر","المعلم أبو الختم"]
        for name in names:
            portrait = office.get_by_role("button",name=name,exact=False)
            expect(portrait).to_be_visible()
            assert portrait.locator("img").evaluate("(image)=>image.complete&&image.naturalWidth>0")
        page.get_by_role("button",name="أمين المكتبة",exact=False).click()
        page.get_by_role("button",name="Assign task",exact=True).click()
        expect(office.get_by_text("Recorded activity (2)",exact=True)).to_be_visible()
        office.get_by_text("research · SCOPED RESEARCH · FINDINGS AVAILABLE").last.click()
        page.screenshot(path=str(out/"intelligent-law-office.png"))
        assignments = {"drafter":"outline","inspector":"verify","polisher":"language","sealer":"quality"}
        for identifier,name in zip(("library","drafter","inspector","polisher","sealer"),names,strict=True):
            office.get_by_role("button",name=name,exact=False).click()
            expect(office.get_by_role("heading",name=name,exact=True)).to_be_visible()
            if identifier in assignments:
                operation = assignments[identifier]
                page.locator(".studio-task select").select_option(operation)
                page.get_by_role("button",name="Assign task",exact=True).click()
                finding = office.get_by_text(operation+" · DETERMINISTIC · FINDINGS AVAILABLE",exact=True)
                expect(finding).to_be_visible()
                finding.click()
            page.locator(".studio-profile").screenshot(path=str(out/("profile-"+identifier+".png")))
        page.get_by_role("button",name="Editor",exact=True).click()
        page.get_by_role("button",name="Focus",exact=True).click()
        expect(page.get_by_role("heading",name="Outline",exact=True)).to_have_count(0)
        expect(editor).to_be_visible()
        page.get_by_role("button",name="Focus",exact=True).click()
        page.set_viewport_size({"width":390,"height":844})
        expect(page.get_by_role("heading",name="Research and review",exact=True)).to_be_visible()
        assert not errors,errors
        browser.close()
    print("PASS: bilingual Studio, autosave, research, evidence, review, compare, review downloads, five profiles, assignment, focus and mobile")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--base-url",required=True)
    cli.add_argument("--output",required=True,type=Path)
    args=cli.parse_args()
    run(args.base_url.rstrip("/"),args.output)
