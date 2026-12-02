"""Capture and exercise the actual authenticated Legal Mail Center in Chromium."""
import argparse
import os
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

SUBJECT = "Fictional Cedar dispute — response requested"
REPLY = "Re: Cedar fixture review"


def sign_in(browser, url, role):
    context=browser.new_context(viewport={"width":1530,"height":1050},reduced_motion="reduce")
    page=context.new_page()
    page.goto(url+"/login")
    result=page.evaluate("""async role => {
      const post=(path,data)=>fetch(path,{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(data)});
      const login=await post("/api/enterprise/login",{email:role+"@example.invalid",password:"synthetic-password"});
      if(!login.ok)return login.status;
      const response=await fetch("/api/enterprise/session");
      if(!response.ok)return response.status;
      const org=(await response.json()).organizations[0];
      return (await post("/api/enterprise/selection",{organization:org.id,entity:org.entities[0].id})).status;
    }""",role)
    assert result==200,result
    page.goto(url+"/mail")
    app=page.locator("section.mail-center")
    expect(app).to_have_attribute("dir","rtl")
    app.get_by_role("button",name="English",exact=True).click()
    expect(app).to_have_attribute("dir","ltr")
    return page,app


def run(url, output, socket=None):
    assert urlsplit(url).hostname in ("localhost","127.0.0.1")
    output.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path="/usr/bin/chromium",headless=True,args=["--no-sandbox"])
        unauth=browser.new_context()
        assert unauth.request.get(url+"/api/enterprise/mail/register").status==401
        unauth.close()
        page,app=sign_in(browser,url,"advisor")
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        expect(app.get_by_role("button",name=SUBJECT,exact=True)).to_be_visible()
        expect(app.get_by_text("اتفاقية توريد اصطناعية — مراجعة العقد",exact=True)).to_be_visible()

        def picture(name):
            page.screenshot(path=str(output/(name+".png")))

        picture("correspondence-register")
        nav=app.get_by_role("navigation",name="Mail navigation")
        nav.get_by_role("button",name="Mailboxes",exact=True).click()
        app.locator("select").first.select_option(label="Fictional Harbour Legal")
        expect(app.get_by_text("harbour-legal@example.invalid",exact=True)).to_be_visible()
        app.get_by_role("button",name="Sync next batch").click()
        expect(app.get_by_role("status")).to_contain_text("Versions applied 0")
        picture("mailbox-consent-and-sync")

        nav.get_by_role("button",name="Daily briefing",exact=True).click()
        app.locator('input[type="date"]').fill("2026-12-11")
        expect(app.get_by_role("button",name="Check corrected response date",exact=True)).to_be_visible()
        picture("daily-briefing")
        app.get_by_role("button",name="Check corrected response date",exact=True).click()
        expect(app.get_by_role("heading",name=SUBJECT,exact=True)).to_be_visible()
        expect(app.get_by_text("Blocked",exact=True)).to_be_visible()
        app.get_by_role("button",name="Preview text",exact=True).click()
        expect(app.get_by_text("Fictional notice. No court filing.",exact=True)).to_be_visible()
        picture("message-and-attachment")

        app.locator(".mail-surface").first.get_by_role("button",name="Intelligent Law Office").click()
        expect(app.locator(".mail-team button")).to_have_count(8)
        expect(app.get_by_role("heading",name="ساعي البريد",exact=True)).to_be_visible()
        app.get_by_role("button",name="Assign analysis to ساعي البريد").click()
        expect(app.get_by_role("status")).to_contain_text("Findings available for review")
        expect(app.get_by_text("2026-12-11",exact=True).last).to_be_visible()
        picture("courier-delegation")
        picture("intelligent-law-office")
        app.get_by_role("button",name="Back to correspondence",exact=True).click()
        expect(app.get_by_text("Fictional review linkage",exact=True)).to_be_visible()
        app.get_by_text("Prepare reply",exact=True).click()
        template=app.get_by_role("form",name="Reply template")
        template.locator('[name="language"]').select_option("en")
        template.locator('[name="purpose"]').select_option("acknowledge")
        template.get_by_role("button",name="Load template").click()
        editor=app.get_by_role("form",name="Reply editor")
        expect(editor.locator('[name="body"]')).to_have_value("Dear Counsel,\n\nThank you for your message. We acknowledge receipt and will respond after our review.\n\nKind regards,\nLegal Department")
        editor.locator('[name="subject"]').fill(REPLY)
        picture("reply-editor")
        editor.get_by_role("button",name="Save immutable draft").click()
        app.get_by_role("button",name="Request approval",exact=True).click()
        expect(app.get_by_text("Pending",exact=True)).to_be_visible()
        picture("approval-request")

        reviewer,review=sign_in(browser,url,"reviewer")
        review.get_by_role("button",name=SUBJECT,exact=True).click()
        form=review.get_by_role("form",name="Review outbound draft")
        form.locator('[name="decision"]').select_option("confirmed")
        form.locator('[name="reason"]').fill("Fictional recipients and exact reply reviewed")
        form.get_by_role("button",name="Record decision").click()
        expect(review.get_by_text("Approved",exact=True)).to_be_visible()
        reviewer.screenshot(path=str(output/"independent-review.png"))

        page.bring_to_front()
        queue=app.get_by_role("button",name="Queue simulation",exact=True)
        expect(queue).to_be_visible(timeout=22000)
        queue.click()
        expect(app.get_by_text("Queued",exact=True)).to_be_visible()
        picture("queued-local-simulation")
        if socket:
            socket=socket.resolve()
            assert socket.parent==Path("/tmp") and socket.name.startswith("legal-phase3b-phase4c.")
            assert (socket/".s.PGSQL.55439").is_socket()
            repository=Path(__file__).resolve().parents[1]
            dsn=f"dbname=postgres user=phase3b_worker host={socket} port=55439"
            result=subprocess.run([repository/".venv/bin/python","-m","enterprise.worker"],
                env={**os.environ,"LEGAL_BRAIN_WORKER_DATABASE_URL":dsn},cwd=repository,check=True,capture_output=True,text=True)
            assert result.stdout.strip()=="mail_simulated",result.stdout
            receipt=app.get_by_text("Local simulation receipt",exact=False)
            expect(receipt).to_be_visible(timeout=22000)
            receipt.scroll_into_view_if_needed()
            picture("local-simulation-receipt")

        page.set_viewport_size({"width":390,"height":844})
        page.goto(url+"/mail")
        expect(app).to_have_attribute("dir","rtl")
        expect(app.get_by_role("button",name=SUBJECT,exact=True)).to_be_visible()
        assert app.evaluate("node => node.scrollWidth <= node.clientWidth + 1")
        picture("arabic-mobile-register")
        assert not errors,errors
        browser.close()
    print("PASS: Arabic and English register, mailboxes and incremental sync, briefing, attachment quarantine, eight profiles, real delegation, templates, independent review, simulation queue and mobile layout")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--base-url",required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--fixture-socket",type=Path)
    args=parser.parse_args()
    run(args.base_url.rstrip("/"),args.output,args.fixture_socket)
