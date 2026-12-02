"""Capture the integrated product review using a private synthetic fixture."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from scripts.smoke_legal_mail import sign_in

parser=argparse.ArgumentParser()
parser.add_argument("--base-url", required=True)
parser.add_argument("--output", type=Path, required=True)
options=parser.parse_args()
url=options.base_url.rstrip("/")
if urlsplit(url).hostname not in ("localhost","127.0.0.1"):
    parser.error("use a private synthetic loopback URL")
output=options.output
output.mkdir(parents=True,exist_ok=True)
routes={"/":"dashboard","/chat":"legal-assistant","/library":"knowledge-hub","/workspace":"drafting-studio",
        "/contracts":"contract-management","/litigation":"litigation-center","/mail":"legal-mail","/foundation":"scope-and-identity"}
results=[]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path="/usr/bin/chromium",headless=True,args=["--no-sandbox"])
    anonymous=browser.new_page(viewport={"width":1440,"height":1000})
    anonymous.goto(url+"/mail")
    expect(anonymous).to_have_url(url+"/login")
    anonymous.screenshot(path=str(output/"authentication.png"))
    anonymous.close()
    page,_=sign_in(browser,url,"advisor")
    for route,label in routes.items():
        errors=[]
        def on_error(error):
            errors.append(str(error))
        page.on("pageerror",on_error)
        page.goto(url+route)
        expect(page).to_have_url(url+route)
        expect(page.locator(".lb-shell-content")).to_be_visible()
        page.locator(".lb-shell-content").wait_for(state="visible")
        rtl=page.locator("html").get_attribute("dir")
        nav=page.locator(".lb-shell-navigation a[aria-current='page']").count()
        page.screenshot(path=str(output/(label+".png")))
        english=page.get_by_role("button",name="English",exact=True)
        if english.count()==1 and english.is_visible():
            english.click()
            page.screenshot(path=str(output/(label+"-english.png")))
        page.set_viewport_size({"width":390,"height":844})
        dimensions=page.locator(".lb-shell-content").evaluate("el=>[el.clientWidth,el.scrollWidth]")
        results.append({"route":route,"root_direction":rtl,"sidebar_active_links":nav,"mobile_width":dimensions[0],
                        "mobile_scroll_width":dimensions[1],"page_errors":errors})
        page.set_viewport_size({"width":1530,"height":1050})
        page.remove_listener("pageerror",on_error)
    page.goto(url+"/mail")
    page.get_by_role("button",name="مكتب المحاماة الذكي",exact=True).click()
    expect(page.locator(".mail-team button")).to_have_count(8)
    page.screenshot(path=str(output/"intelligent-law-office.png"))
    browser.close()
(output/"ux-metrics.json").write_text(json.dumps(results,indent=2)+"\n")
