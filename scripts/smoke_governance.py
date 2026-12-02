"""Real authenticated Phase 4D UI checks and captures on loopback."""
import argparse
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect,sync_playwright
from scripts.smoke_legal_mail import sign_in


def run(url,output,samples):
    assert urlsplit(url).hostname in ("localhost","127.0.0.1")
    output.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path="/usr/bin/chromium",headless=True,args=["--no-sandbox"])
        guest=browser.new_context()
        for route in ("/api/enterprise/workpapers/catalog","/api/enterprise/corporate/snapshot"):
            assert guest.request.get(url+route).status==401
        guest.close()
        page,_=sign_in(browser,url,"advisor")
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        app=page.locator("section.wp-center")
        def enter(route):
            page.goto(url+route)
            expect(app).to_have_attribute("dir","rtl")
            if route in ("/workpapers","/corporate"):
                picture(route[1:]+"-arabic")
            app.get_by_role("button",name="English",exact=True).click()
            expect(app).to_have_attribute("dir","ltr")
        def picture(name):
            page.screenshot(path=str(output/(name+".png")))
        def aside(label):
            app.locator("aside").get_by_role("button",name=label,exact=True).click()
        def heading(name):
            expect(app.get_by_role("heading",name=name,exact=True).first).to_be_visible()
        def button(name):
            app.get_by_role("button",name=name,exact=True).first.click()

        enter("/workpapers")
        heading("Workpapers overview")
        picture("workpapers-overview")
        aside("Litigation Register")
        expect(app.get_by_text("Fictional Cedar payment dispute",exact=True)).to_be_visible()
        picture("connected-litigation-register")
        aside("Legal Fees Register")
        expect(app.get_by_text("Fictional counsel invoice",exact=True)).to_be_visible()
        picture("legal-fees-register")
        button("Create workpaper")
        builder=app.get_by_role("form",name="Workpaper builder")
        builder.locator('[name="title"]').fill("Fictional browser sheet")
        field=builder.locator("fieldset").first
        field.get_by_label("Field key",exact=False).fill("quantity")
        field.get_by_label("Label",exact=True).fill("Quantity")
        field.locator("select").first.select_option("decimal")
        builder.get_by_role("button",name="Add column").click()
        second=builder.locator("fieldset").nth(1)
        second.get_by_label("Field key",exact=False).fill("computed")
        second.get_by_label("Label",exact=True).fill("Calculated")
        second.locator("select").first.select_option("formula")
        second.locator("select").nth(2).select_option("quantity")
        second.locator("input[list]").fill("0.1")
        second.get_by_role("button",name="Build formula").click()
        expect(second.locator("textarea")).to_have_value(
            '{"op":"multiply","args":[{"op":"field","name":"quantity"},{"op":"number","value":"0.1"}]}')
        picture("custom-workpaper-builder")
        second.locator("textarea").scroll_into_view_if_needed()
        picture("formula-configuration")
        builder.get_by_role("button",name="Save workpaper").click()
        heading("Fictional browser sheet")
        button("Add record")
        editor=app.get_by_role("form",name="Record editor")
        editor.get_by_label("Quantity",exact=True).fill("0.2")
        editor.get_by_role("button",name="Save record").click()
        expect(app.get_by_text("0.02",exact=True)).to_be_visible()
        aside("Fictional assignments worksheet")
        expect(app.get_by_text("Fictional file review",exact=True)).to_be_visible()
        app.get_by_text("Filters and analytics",exact=True).click()
        app.locator('select[name="group"]').select_option("status")
        app.locator('select[name="measure"]').select_option("calculated")
        button("Apply")
        expect(app.locator("meter")).to_have_count(3)
        app.get_by_role("region",name="Analytics").scroll_into_view_if_needed()
        picture("workpaper-analytics")
        app.get_by_text("Import Excel",exact=True).click()
        app.locator('input[type="file"]').set_input_files(str(samples/"workpaper-import.xlsx"))
        mapping=app.get_by_role("form",name="Import mapping")
        mapping.locator('select[name="task"]').select_option("1")
        mapping.locator('select[name="quantity"]').select_option("2")
        mapping.locator('select[name="status"]').select_option("3")
        mapping.scroll_into_view_if_needed()
        picture("excel-import-mapping")
        mapping.get_by_role("button",name="Validate import").click()
        review=app.get_by_role("form",name="Import review")
        expect(review.get_by_text("Duplicate",exact=True)).to_be_visible()
        expect(review.get_by_text("quantity · invalid_decimal")).to_be_visible()
        review.scroll_into_view_if_needed()
        picture("excel-import-validation")
        confirm=review.get_by_role("button",name="Confirm transactional import")
        if confirm.count():
            confirm.click()
        expect(review.get_by_text("Import report",exact=False)).to_be_visible()
        with page.expect_download() as file:
            button("Excel")
        assert file.value.suggested_filename=="legal-brain-register.xlsx"

        enter("/corporate")
        heading("Corporate dashboard")
        heading("Fictional Cedar Holdings")
        picture("corporate-dashboard")
        picture("individual-corporate-entity")
        for label,title,shot in [
            ("Ownership structure","Ownership structure","corporate-structure"),
            ("Trade licenses","Fictional Cedar trade license","trade-licenses"),
            ("Management appointments","Fictional general manager","manager-appointments"),
            ("Signing authority","Fictional joint signing mandate","signatory-authority"),
            ("Notarization register","Fictional instrument authentication","notarization-register"),
            ("Memoranda of association","Fictional memorandum of association","moa-documents"),
            ("Articles of association","Fictional articles of association","aoa-documents"),
            ("Powers of attorney","Fictional expired litigation power","powers-of-attorney")]:
            aside(label);heading(title)
            picture(shot)
        aside("Shareholder history")
        heading("Fictional Willow Holdings")
        button("Version history")
        heading("Historical versions")
        app.get_by_role("heading",name="Historical versions").scroll_into_view_if_needed()
        picture("shareholder-history")
        aside("Transactions")
        button("Fictional manager replacement awaiting registration")
        heading("Transaction history")
        expect(app.get_by_text("Notarized",exact=True).first).to_be_visible()
        app.get_by_role("heading",name="Transaction history").scroll_into_view_if_needed()
        picture("corporate-transaction-lifecycle")
        aside("Consistency review")
        button("Compare visible corporate records")
        expect(app.get_by_text("Possible license number discrepancy",exact=True)).to_be_visible()
        picture("corporate-discrepancy-review")
        enter("/corporate")
        aside("Intelligent Law Office")
        expect(app.locator(".wp-team button")).to_have_count(9)
        heading("ناظر السجلات")
        picture("records-officer-profile")
        with page.expect_response(lambda response:response.url.endswith("/corporate/intelligence/review")) as review_request:
            button("Assign corporate review to ناظر السجلات")
        assert review_request.value.ok
        expect(app.get_by_role("region",name="Inspectable findings")).to_be_visible()
        expect(app.get_by_text("Possible license number discrepancy",exact=True)).to_be_visible()
        expect(app.get_by_role("button",name="Assign corporate review to ناظر السجلات")).to_be_enabled()
        picture("intelligent-law-office")
        aside("Corporate resolutions")
        form=app.get_by_role("form",name="Assemble corporate draft")
        form.get_by_label("Draft title",exact=True).fill("Fictional browser resolution")
        form.locator('[name="language"]').select_option("bilingual")
        form.get_by_role("button",name="Create Studio draft").click()
        expect(app.get_by_role("link",name="Open created Studio document")).to_be_visible()
        picture("corporate-resolution-drafting")
        app.get_by_role("link",name="Open created Studio document").click()
        expect(page.locator("section.studio").get_by_text("Fictional browser resolution",exact=True).last).to_be_visible()
        picture("corporate-resolution-in-studio")

        page.set_viewport_size({"width":390,"height":844})
        for route in ("/","/chat","/workpapers","/corporate"):
            page.goto(url+route)
            expect(page.locator(".lb-mobile-navigation")).to_be_visible()
            assert page.locator(".lb-shell-content").evaluate("el=>el.clientWidth>=350"),route
        page.locator(".lb-mobile-navigation summary").click()
        expect(page.locator(".lb-mobile-navigation").get_by_role("link",name="أوراق العمل القانونية")).to_be_visible()
        picture("shared-mobile-navigation")
        assert not errors,errors
        browser.close()
    print("PASS: connected and custom workpapers, formula, analytics, import, export, governance views, ninth specialist, Studio and mobile navigation")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--base-url",required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--samples",type=Path,required=True)
    opts=parser.parse_args()
    run(opts.base_url.rstrip("/"),opts.output,opts.samples)
