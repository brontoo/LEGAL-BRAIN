"""Verify a local, fictional-data build has no authentication UI or live API access."""

import argparse
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def run(base, chromium):
    assert urlsplit(base).hostname in {"localhost", "127.0.0.1"}, "Use a loopback fixture"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chromium, args=["--no-sandbox"])
        context = browser.new_context()
        page = context.new_page()
        page.goto(base + "/")
        expect(page.locator("body")).to_have_attribute("data-demo", "true")
        page.get_by_role("button", name="Switch to English").click()
        expect(page.locator("html")).to_have_attribute("lang", "en")

        def check_no_login():
            expect(page.locator('a[href^="/login"], form input[type="password"]')).to_have_count(0)

        for module in ("library", "contracts", "litigation", "corporate", "mail", "workpapers", "operations"):
            response = page.goto(base + "/" + module)
            assert response.ok and urlsplit(page.url).path == "/" + module
            expect(page.locator(".lb-public-sample h2")).to_be_visible()
            check_no_login()
            for tab in page.locator(".lb-view-tabs button").all():
                tab.click()
                page.locator(".lb-public-sample summary").click()
                expect(page.locator(".lb-public-sample details p")).to_be_visible()

        for route in ("/chat", "/workspace", "/library?view=sample-archive", "/office", "/office/deadline_controller"):
            response = page.goto(base + route)
            assert response.ok and urlsplit(page.url).path == urlsplit(route).path
            check_no_login()
        expect(page.get_by_role("link", name="Open sample workspace")).to_be_visible()
        page.goto(base + "/office")
        expect(page.locator(".lb-employee")).to_have_count(10)
        for route in ("/login", "/foundation"):
            page.goto(base + route)
            assert urlsplit(page.url).path == "/"
            check_no_login()

        primary_headers = {"Host":"legal-brain-six.vercel.app"}
        for path in ("/", "/api/health"):
            rejected = context.request.get(base + path, headers=primary_headers, max_redirects=0)
            assert rejected.status == 503 and rejected.json()["detail"] == "workspace_configuration_invalid"
        health = context.request.get(base + "/api/health")
        assert health.json() == {"status": "demo", "backend_connected": False, "fictional": True}
        for method, route in (
            ("GET", "enterprise/documents"),
            ("GET", "enterprise/knowledge/admin"),
            ("GET", "enterprise/mail/register"),
            ("GET", "enterprise/operations/people"),
            ("POST", "enterprise/login"),
            ("POST", "enterprise/operations/requests"),
        ):
            response = context.request.fetch(base + "/api/" + route, method=method,
                                             headers={"Authorization": "Bearer " + "a" * 43})
            assert response.status == 403 and response.headers["x-legal-brain-mode"] == "demo"
        assert context.request.post(base + "/api/chat", data={}).json()["demo"] is True
        assert "event-stream" in context.request.post(base + "/api/generate", data={}).headers["content-type"]
        browser.close()
    print("PASS: public module views, fictional samples, ten office profiles and isolated APIs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://localhost:4108")
    parser.add_argument("--chromium", default="/usr/bin/chromium")
    args = parser.parse_args()
    run(args.base, args.chromium)
