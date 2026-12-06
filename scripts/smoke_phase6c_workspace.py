"""Compare the release and candidate with the same disposable synthetic backend."""
import argparse
import re
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ROUTES = ("home", "chat", "library", "workspace", "contracts", "litigation",
          "corporate", "mail", "workpapers", "operations", "office", "foundation")
HEADINGS = {
    "home": "Legal workspace", "chat": "Legal Assistant", "library": "Legal Knowledge Hub",
    "workspace": "Drafting Studio", "contracts": "Contract management", "litigation": "Litigation",
    "corporate": "Corporate Affairs", "mail": "Legal Mail", "workpapers": "Workpapers",
    "operations": "Legal Operations", "office": "Intelligent Law Office", "foundation": "Legal workspace",
}


def route(name):
    return "/" if name == "home" else "/" + name


def login(context, origin, identity="advisor", choose=True):
    api = context.request
    response = api.post(origin + "/api/enterprise/login", headers={"origin": origin},
                        data={"email": identity+"@example.invalid", "password": "synthetic-password"})
    assert response.ok, response.status
    cookie = next(item for item in context.cookies() if item["name"].endswith("lb_session"))
    assert cookie["secure"] and cookie["httpOnly"] and cookie["sameSite"] == "Strict"
    if choose:
        session = api.get(origin + "/api/enterprise/session").json()
        org = next(org for org in session["organizations"] if org["name"] == "Organization A")
        entity = next(entity for entity in org["entities"] if entity["name"] == "Fictional Cedar Holdings")
        assert api.post(origin+"/api/enterprise/selection", headers={"origin": origin},
                        data={"organization": org["id"], "entity": entity["id"]}).ok
    return response.json()


def screenshot(page, destination, name):
    page.evaluate("document.fonts.ready")
    page.screenshot(path=str(destination / (name+".png")), full_page=True, animations="disabled")


def check_width(page):
    return page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 2")


def baseline(browser, origin, destination):
    context = browser.new_context(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
    page = context.new_page()
    page.goto(origin + "/")
    assert urlsplit(page.url).path == "/login"
    screenshot(page, destination, "before-public-entry")
    login(context, origin)
    for name in ROUTES:
        if name == "office":
            continue
        page.goto(origin+route(name), wait_until="domcontentloaded")
        screenshot(page, destination, name+"-ar")
    context.close()


def candidate(browser, origin, root):
    context = browser.new_context(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    assert page.goto(origin+"/").ok
    assert urlsplit(page.url).path == "/"
    expect(page.get_by_role("heading", name="مساحة العمل القانونية", exact=True)).to_be_visible()
    expect(page.locator("html")).to_have_attribute("dir", "rtl")
    expect(page.locator(".lb-register li")).to_have_count(0)
    screenshot(page, root, "after-public-entry")
    for path in ("/enterprise/documents", "/enterprise/knowledge/admin", "/enterprise/operations/people", "/enterprise/mail/register"):
        denied = context.request.get(origin+"/api"+path, headers={"x-legal-brain-user":"synthetic-owner"})
        assert denied.status == 401, (path, denied.status)
    forbidden = context.request.post(origin+"/api/enterprise/operations/requests", headers={"origin":origin}, data={"title":"Anonymous"})
    assert forbidden.status == 401
    page.get_by_role("navigation", name="التنقل الرئيسي").get_by_role("link", name="العقود", exact=True).click()
    expect(page.locator(".lb-explore")).to_be_visible()
    expect(page.get_by_role("link", name="تسجيل الدخول", exact=True)).to_have_count(0)
    expect(page.get_by_role("link", name="افتح مساحة العمل الخاصة")).to_be_visible()
    assert urlsplit(page.url).path == "/contracts"
    page.locator(".lb-view-tabs button").nth(1).click()
    expect(page.locator(".lb-preview-empty h2")).to_have_text("الالتزامات")
    expect(page.get_by_text("Fictional Harbour Office Lease")).to_have_count(0)
    screenshot(page, root, "after-public-contracts")
    # A user with one authorized entity reaches the real module without a scope picker.
    reader = browser.new_context()
    assert login(reader, origin, "reader", choose=False)["scope_ready"] is True
    rp = reader.new_page()
    assert rp.goto(origin+"/operations?view=calendar").ok
    assert urlsplit(rp.url).path == "/operations"
    expect(rp.locator(".ops-calendar")).to_be_visible()
    reader.close()
    login(context, origin)
    for language in ("ar", "en"):
        if language == "en":
            page.get_by_role("button", name="Switch to English").click()
            expect(page.locator("html")).to_have_attribute("lang", "en")
        for name in ROUTES:
            response = page.goto(origin+route(name),wait_until="domcontentloaded")
            assert response.ok, (name,response.status)
            assert urlsplit(page.url).path == route(name), page.url
            expect(page.locator("html")).to_have_attribute("lang",language)
            expect(page.locator(".lb-content h1").first).to_be_visible()
            expect(page.get_by_role("main")).to_have_count(1)
            if language == "en":
                expect(page.locator(".lb-content h1").first).to_contain_text(re.compile(HEADINGS[name], re.I))
            assert check_width(page), (name,language)
            if name == "home":
                expect(page.locator(".lb-register li").first).to_be_visible()
            if name == "office":
                expect(page.locator(".lb-employee")).to_have_count(10)
            screenshot(page,root,name+"-"+language)
            if name == "workspace":
                draft = page.locator(".studio-document-select select")
                expect(draft.locator("option").nth(1)).to_have_attribute("value",re.compile(r"^[0-9a-f-]{36}$"))
                draft.select_option(index=1)
                expect(page.locator(".studio-paper")).to_be_visible()
                screenshot(page,root,"studio-editor-"+language)
            if name == "library":
                page.goto(origin+"/library?view=admin")
                row = page.get_by_role("button",name="Fictional Federal Labour Record")
                expect(row).to_be_visible()
                row.click()
                expect(page.get_by_text("Fictional Federal Labour Record",exact=False).first).to_be_visible()
                screenshot(page,root,"knowledge-admin-"+language)
        page.goto(origin+"/office/deadline_controller",wait_until="domcontentloaded")
        screenshot(page,root,"deadline-officer-"+language)
        page.locator(".lb-office-notes .lb-button").click()
        expect(page.locator(".ops-office-roster figure")).to_have_count(10)
        page.locator(".ops-specialist button").click()
        expect(page.locator(".ops-columns").first).to_be_visible()
    records=context.request.get(origin+"/api/enterprise/documents").json()
    doc=next(record for record in records if record["kind"]!="draft")
    assert page.goto(origin+"/foundation?document="+doc["id"]).ok
    expect(page.locator(".lb-content h2").last).to_have_text(doc["title"])
    assert context.request.get(origin+"/api/enterprise/knowledge/search").ok
    assert context.request.get(origin+"/api/enterprise/operations/notifications").ok
    for width in (1920,1440,1280,768,390):
        page.set_viewport_size({"width":width,"height":950})
        for path in ("/","/workspace","/library","/operations","/mail","/workpapers"):
            page.goto(origin+path,wait_until="domcontentloaded")
            assert check_width(page), (width,path)
        page.goto(origin+"/")
        expect(page.locator(".lb-register li").first).to_be_visible()
        if width==390:
            page.get_by_role("button",name="Primary navigation").click()
            expect(page.get_by_role("navigation",name="Primary navigation")).to_be_visible()
            page.keyboard.press("Escape")
            expect(page.get_by_role("button",name="Primary navigation")).to_be_focused()
        screenshot(page,root,f"responsive-{width}-en")
    wrong_origin=context.request.post(origin+"/api/enterprise/logout", headers={"origin":"https://example.invalid"})
    assert wrong_origin.status==403
    assert context.request.post(origin+"/api/enterprise/logout",headers={"origin":origin}).ok
    assert context.request.get(origin+"/api/enterprise/documents").status==401
    page.goto(origin+"/operations")
    expect(page.locator(".lb-explore")).to_be_visible()
    assert not errors, errors
    context.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--before")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    assert all(urlsplit(url).hostname in {"localhost","127.0.0.1"} for url in (args.base,args.before) if url)
    args.output.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as playwright:
        chromium=playwright.chromium.launch(executable_path="/usr/bin/chromium",headless=True,args=["--no-sandbox"])
        if args.before:
            folder = args.output/"before"
            folder.mkdir(exist_ok=True)
            baseline(chromium,args.before,folder)
        folder = args.output/"after"
        folder.mkdir(exist_ok=True)
        candidate(chromium,args.base,folder)
        chromium.close()
    print("PASS: before/after capture, anonymous denial, authorized scope, module journeys, officer delegation and five responsive widths")
