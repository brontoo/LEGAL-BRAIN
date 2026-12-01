"""Exercise the actual Litigation Center in Chromium using only synthetic records."""
import argparse
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def run(url, output):
    assert urlsplit(url).hostname in {"localhost","127.0.0.1"}
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path="/usr/bin/chromium",headless=True,args=["--no-sandbox"])
        ctx=browser.new_context(viewport={"width":1510,"height":1080},accept_downloads=True,reduced_motion="reduce")
        req=ctx.request
        assert req.get(url+"/api/enterprise/litigation/catalog").status==401
        page=ctx.new_page()
        page.goto(url+"/login")
        session=page.evaluate("""async () => {
          const send = (path, data) => fetch(path,{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(data)});
          const login = await send("/api/enterprise/login",{email:"advisor@example.invalid",password:"synthetic-password"});
          if (!login.ok) return login.status;
          const profile = await fetch("/api/enterprise/session");
          if (!profile.ok) return profile.status;
          const org = (await profile.json()).organizations[0];
          return (await send("/api/enterprise/selection",{organization:org.id,entity:org.entities[0].id})).status;
        }""")
        assert session==200,session
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(url+"/litigation")
        app=page.locator("section.litigation")
        expect(app).to_have_attribute("dir","rtl")
        expect(app.get_by_text("Synthetic directions hearing",exact=True)).to_be_visible()
        page.screenshot(path=str(output/"arabic-dashboard.png"))
        app.get_by_role("button",name="English",exact=True).click()
        expect(app).to_have_attribute("dir","ltr")
        def picture(name):
            page.screenshot(path=str(output/(name+".png")))
        def global_button(name):
            app.get_by_role("navigation",name="Litigation navigation").get_by_role("button",name=name,exact=True).click()
        def tab(name):
            app.get_by_role("navigation",name="Matter sections").get_by_role("button",name=name,exact=True).click()
        picture("litigation-dashboard")
        global_button("New matter")
        form=app.get_by_role("form",name="Matter intake")
        form.get_by_label("Matter title").fill("Fictional browser intake")
        form.get_by_label("Category").select_option("labour")
        form.get_by_label("Dispute description").fill("Fictional browser workflow for a labour dispute.")
        picture("matter-intake")
        form.get_by_role("button",name="Create matter").click()
        expect(app.get_by_role("heading",name="Fictional browser intake")).to_be_visible()
        global_button("Register")
        expect(app.get_by_role("button",name="Fictional Cedar payment dispute",exact=True)).to_be_visible()
        picture("litigation-register")
        with page.expect_download() as received:
            app.get_by_role("link",name="Excel",exact=True).click()
        assert received.value.suggested_filename=="litigation-register.xlsx"
        received.value.save_as(output/"synthetic-litigation-register.xlsx")
        app.get_by_role("button",name="Proceedings",exact=True).click()
        expect(app.get_by_text("Dubai · SYNTHETIC-APP-002",exact=True)).to_be_visible()
        picture("proceeding-register")
        app.get_by_role("button",name="Fictional Cedar payment dispute",exact=True).first.click()
        expect(app.get_by_role("heading",name="SYNTHETIC-APP-002",exact=True)).to_be_visible()
        picture("proceeding-relationship-tree")
        tab("Overview");picture("matter-detail")
        tab("Evidence room")
        app.get_by_role("button",name="Open source page 1",exact=True).first.click()
        expect(app.get_by_role("region",name="Evidence preview")).to_be_visible()
        expect(app.get_by_role("region",name="Evidence preview").locator("mark")).to_have_text("Fictional claimant alleges non-payment.")
        picture("evidence-room")
        app.get_by_text("Upload supporting document",exact=True).click()
        upload=app.get_by_role("form",name="Upload supporting document")
        upload.locator('input[type="file"]').set_input_files({"name":"fictional-browser-evidence.txt","mimeType":"text/plain",
            "buffer":b"Synthetic document uploaded during the browser check."})
        upload.get_by_role("button",name="Upload",exact=True).click()
        app.get_by_text("Uploaded files and identifiers",exact=True).click()
        expect(app.get_by_text("fictional-browser-evidence.txt",exact=True).first).to_be_visible()
        picture("uploaded-evidence")
        for name, title, shot in [
            ("Claims and defences","Alleged non-payment","claims-and-defences"),
            ("Litigation strategy","Review acceptance before merits","litigation-strategy"),
            ("Parties","Fictional customer","parties"),
            ("Chronology","Disputed invoice issued","chronology"),
            ("Hearings","Synthetic directions hearing","hearings"),
            ("Experts","Fictional expert appointment","expert-proceeding"),
            ("Judgments","Fictional judgment","judgment"),
            ("Appeals and cassation","Review proposed procedural ground","appeals"),
            ("Deadlines","Synthetic response date","deadlines"),
            ("Enforcement","Review documentary basis for execution","enforcement"),
            ("External counsel","Fictional counsel","external-counsel"),
            ("Legal fees","Fictional counsel invoice","legal-fees"),
            ("Settlement","Fictional proposed settlement","settlement"),
            ("Financial exposure","Fictional adverse exposure estimate","financial-exposure"),
        ]:
            tab(name)
            expect(app.get_by_role("heading",name=title,exact=True)).to_be_visible()
            picture(shot)
        tab("Intelligent Law Office")
        expect(app.locator(".lit-team button")).to_have_count(7)
        expect(app.locator(".lit-team .lit-placeholder")).to_have_count(2)
        expect(app.get_by_role("heading",name="أبو الدفوع",exact=True)).to_be_visible()
        form=app.get_by_role("form",name="Delegate source analysis")
        form.locator("select[name=purpose]").select_option("opponent_analysis")
        form.locator("select[name=evidence]").select_option(label="Fictional opponent submission")
        form.get_by_role("button",name="Assign analysis to أبو الدفوع").click()
        expect(app.get_by_text("المدعى عليها تدفع بعدم القبول.",exact=True)).to_be_visible()
        picture("intelligent-law-office")
        picture("litigation-specialist")
        tab("Opponent analysis")
        expect(app.get_by_text("المدعى عليها تدفع بعدم القبول.",exact=True)).to_be_visible()
        picture("opponent-analysis")
        tab("Pleadings and filings")
        expect(app.get_by_role("heading",name="Synthetic filing receipt",exact=True)).to_be_visible()
        picture("pleading-register")
        app.get_by_role("link",name="Open Drafting Studio").click()
        expect(page.locator("section.studio").get_by_text("Fictional Cedar defence memorandum",exact=True).last).to_be_visible()
        picture("drafting-studio-integration")
        page.set_viewport_size({"width":390,"height":844})
        page.goto(url+"/litigation");expect(app.get_by_role("heading",name="لوحة التقاضي")).to_be_visible()
        expect(app.get_by_text("Synthetic directions hearing",exact=True)).to_be_visible()
        layout=app.evaluate("""node => ({client:node.clientWidth, scroll:node.scrollWidth,
          overflow:[...node.querySelectorAll("*")].filter(el=>el.getBoundingClientRect().width>node.clientWidth)
          .map(el=>[el.localName,el.className?.toString(),el.getBoundingClientRect().width]).slice(0,12)})""")
        assert layout["scroll"]<=layout["client"]+1,layout
        picture("mobile-arabic-dashboard")
        assert not errors,errors
        browser.close()
    print("PASS: Arabic and English, mobile, intake, both registers, export, 15 matter views, actual opponent analysis and shared Studio")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--base-url",required=True)
    parser.add_argument("--output",type=Path,required=True)
    options=parser.parse_args()
    run(options.base_url.rstrip("/"),options.output)
