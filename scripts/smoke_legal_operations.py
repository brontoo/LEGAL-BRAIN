"""Capture Chromium evidence for the scoped, synthetic Phase 5A workflow."""

import argparse
from pathlib import Path
import re
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def run(base, output):
    if urlsplit(base).hostname not in ("localhost", "127.0.0.1"):
        raise ValueError("Expected an isolated loopback preview")
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path="/usr/bin/chromium", headless=True, args=["--no-sandbox"])
        context = browser.new_context(viewport={"width": 1510, "height": 1030}, reduced_motion="reduce")
        request = context.request
        assert request.get(base + "/api/enterprise/operations/people").status == 401
        page = context.new_page()
        page.goto(base + "/operations")
        assert urlsplit(page.url).path == "/login", page.url
        origin = {"origin": base}
        assert request.post(base + "/api/enterprise/login", headers=origin, data={
            "email": "advisor@example.invalid", "password": "synthetic-password",
        }).ok
        who = request.get(base + "/api/enterprise/session").json()
        org = who["organizations"][0]
        assert request.post(base + "/api/enterprise/selection", headers=origin, data={
            "organization": org["id"], "entity": org["entities"][0]["id"],
        }).ok
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base + "/operations")
        shell = page.locator("main.ops")
        expect(shell).to_have_attribute("dir", "rtl")
        nav = shell.get_by_role("navigation")
        shell.get_by_label("التاريخ", exact=True).fill("2026-12-10")
        nav.get_by_role("button", name="التقويم", exact=True).click()
        expect(shell.get_by_role("link", name="Fictional directions hearing")).to_be_visible()
        page.screenshot(path=str(output / "calendar-ar.png"), full_page=True)
        shell.get_by_role("button", name="English", exact=True).click()
        expect(shell).to_have_attribute("dir", "ltr")
        shell.get_by_role("button", name="Week", exact=True).click()
        expect(shell.locator(".ops-calendar-week > section")).to_have_count(7)
        shell.get_by_role("button", name="Day", exact=True).click()
        expect(shell.locator(".ops-calendar-day > section")).to_have_count(1)
        expect(shell.get_by_role("link", name="Fictional directions hearing")).to_have_attribute("href", re.compile(r"^/litigation\?matter=[0-9a-f-]{36}$"))
        page.screenshot(path=str(output / "daily-agenda-en.png"), full_page=True)
        hearing_url=shell.get_by_role("link", name="Fictional directions hearing").get_attribute("href")
        source_page=context.new_page()
        assert source_page.goto(base+hearing_url).ok
        assert urlsplit(source_page.url).path=="/litigation"
        source_page.close()
        shell.get_by_role("button", name="Timeline", exact=True).click()
        expect(shell.locator(".ops-calendar-timeline")).to_be_visible()
        nav.get_by_role("button", name="Team tasks", exact=True).click()
        shell.get_by_role("button", name="New task", exact=True).click()
        form = shell.get_by_role("region", name="Create operations record")
        form.locator('[name="title"]').fill("Fictional Chromium acceptance task")
        form.locator('[name="assignee"]').select_option(who["user_id"])
        form.locator('[name="due"]').fill("2026-12-12T11:00")
        form.get_by_role("button", name="Save record", exact=True).click()
        expect(shell.get_by_text("Recorded successfully.")).to_be_visible()
        shell.get_by_role("button", name="Kanban", exact=True).click()
        expect(shell.locator(".ops-kanban").get_by_role("button", name="Fictional Chromium acceptance task")).to_be_visible()
        page.screenshot(path=str(output / "team-kanban-en.png"), full_page=True)
        shell.locator(".ops-kanban").get_by_role("button", name="Fictional Chromium acceptance task").click()
        details=shell.get_by_role("region",name="Item details")
        details.get_by_role("button",name="Schedule in-app reminders").click()
        expect(shell.get_by_text("Recorded successfully.")).to_be_visible()
        nav.get_by_role("button",name="Notifications",exact=True).click()
        expect(shell.get_by_role("button",name="Fictional Chromium acceptance task")).to_have_count(2)
        page.screenshot(path=str(output / "notifications-en.png"),full_page=True)
        nav.get_by_role("button", name="Legal requests", exact=True).click()
        shell.get_by_role("button", name="New request", exact=True).click()
        form = shell.get_by_role("region", name="Create operations record")
        form.locator('[name="title"]').fill("Fictional Chromium service request")
        form.locator('[name="category"]').select_option("contract_review")
        form.locator('[name="note"]').fill("Synthetic intake acceptance.")
        form.get_by_role("button", name="Save record", exact=True).click()
        expect(shell.get_by_role("button", name="Fictional Chromium service request")).to_be_visible()
        page.screenshot(path=str(output / "service-desk-en.png"), full_page=True)
        nav.get_by_role("button", name="Deadline review", exact=True).click()
        shell.get_by_role("button", name="Fictional filing date awaiting review").click()
        expect(shell.get_by_role("region", name="Item details")).to_contain_text("No actual court periods are applied.")
        page.screenshot(path=str(output / "deadline-review-en.png"), full_page=True)
        nav.get_by_role("button", name="Intelligent Law Office", exact=True).click()
        expect(shell.locator(".ops-office-roster figure")).to_have_count(10)
        for portrait in shell.locator(".ops-office-roster img").all():
            expect(portrait).to_be_visible()
            portrait.evaluate("image => image.decode()")
        expect(shell.get_by_role("heading", name="حارس الميعاد")).to_be_visible()
        expect(shell.get_by_role("heading", name="Upcoming hearings")).to_have_count(0)
        page.screenshot(path=str(output / "office-ten-employees-en.png"), full_page=True)
        shell.get_by_role("button", name="Run scoped operations briefing").click()
        expect(shell.get_by_role("heading", name="Upcoming hearings")).to_be_visible()
        expect(shell.get_by_role("link", name="Fictional directions hearing").first).to_be_visible()
        page.screenshot(path=str(output / "delegated-briefing-en.png"), full_page=True)
        shell.get_by_role("button", name="العربية", exact=True).click()
        expect(shell.get_by_role("heading", name="الجلسات المقبلة")).to_be_visible()
        page.screenshot(path=str(output / "delegated-briefing-ar.png"), full_page=True)
        page.set_viewport_size({"width": 430, "height": 900})
        nav.get_by_role("button", name="التقويم", exact=True).click()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "Workspace overflows the mobile viewport"
        page.screenshot(path=str(output / "calendar-ar-mobile.png"), full_page=True)
        assert not errors, errors
        browser.close()
    print("PASS: authentication, bidirectional calendar, task, notifications, request, evidence review, ten portraits, actual delegation and mobile navigation")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.base, args.output)
