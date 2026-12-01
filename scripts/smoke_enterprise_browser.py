"""Chromium smoke for the synthetic local Phase 3B identity and database fixture."""
import argparse
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def run(base):
    if urlsplit(base).hostname not in ("localhost", "127.0.0.1"):
        raise ValueError("Use a loopback synthetic test instance")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path="/usr/bin/chromium", headless=True, args=["--no-sandbox"])
        context = browser.new_context(viewport={"width": 420, "height": 880})
        page = context.new_page()
        page.goto(base + "/workspace")
        expect(page).to_have_url(base + "/login")
        proxy = context.request
        assert proxy.get(base + "/api/archive/documents").status == 401
        assert proxy.post(base + "/api/enterprise/login", headers={"origin": "https://fixture.invalid"}, data={}).status == 403
        expect(page.locator("section.foundation")).to_have_attribute("dir", "rtl")
        page.get_by_role("button", name="English").click()
        expect(page.locator("section.foundation")).to_have_attribute("dir", "ltr")
        page.get_by_label("Email", exact=True).fill("advisor@example.invalid")
        page.get_by_label("Password", exact=True).fill("synthetic-password")
        page.get_by_role("button", name="Sign in", exact=True).click()
        expect(page).to_have_url(base + "/foundation")
        assert any(cookie["httpOnly"] and cookie["secure"] and cookie["sameSite"] == "Strict"
                   for cookie in context.cookies() if cookie["name"] == "__Host-lb_session")
        page.get_by_role("button", name="English").click()
        page.get_by_label("Organization", exact=True).select_option(label="Organization A")
        page.get_by_label("Legal entity", exact=True).select_option(label="entity_a")
        page.get_by_role("button", name="Apply scope").click()
        expect(page.get_by_role("link", name="الصياغة", exact=True)).to_be_visible()
        page.get_by_role("button", name="English").click()
        page.get_by_role("button", name="View matters").click()
        expect(page.get_by_text("Synthetic restricted matter", exact=True)).to_be_visible()
        page.get_by_label("Matter title").fill("Browser synthetic matter")
        page.get_by_role("button", name="Create matter").click()
        expect(page.get_by_role("status")).to_contain_text("Saved")
        response = proxy.get(base + "/api/archive/documents")
        assert response.ok
        assert "Authorized sample contractual evidence" in response.text()
        assert "Unauthorized sentinel" not in response.text()
        page.get_by_role("button", name="Sign out").click()
        expect(page).to_have_url(base + "/login")
        assert proxy.get(base + "/api/archive/documents").status == 401
        assert all(cookie["name"] != "__Host-lb_session" for cookie in context.cookies())
        browser.close()
    print("PASS: protected routes, anonymous proxy denial, CSRF origin check, RTL/LTR, synthetic sign-in, secure cookie, scoped matter and archive, sign-out")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    run(parser.parse_args().base_url.rstrip("/"))
