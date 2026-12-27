"""The Quality page in a real browser: an editor runs everything, a tester reads the result."""

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from tests.browser.test_callers import USER, callers_host, prepare
from tests.browser.test_display import _check_visual_contrast
from tests.browser.test_judges import check_accessible, reach

__all__ = ["callers_host"]
pytestmark = pytest.mark.browser


def open_quality(browser: Browser, host: dict, *, roles: str = "editor", **options):
    context = browser.new_context(ignore_https_errors=True, locale="en-US", **options)
    login = host["management"] + "/_test/login/" + USER
    assert context.request.get(login, params={"roles": roles, "target": "/quality"}).ok
    page = context.new_page()
    page.goto(host["ui"] + "/quality")
    return context, page


def part(page: Page, name: str) -> Locator:
    return page.get_by_role("region", name=name, exact=True)


@pytest.mark.parametrize(("theme", "width"), [("light", 1440), ("dark", 320)])
def test_an_editor_runs_everything_with_the_keyboard_and_a_tester_reads_the_result(
    browser: Browser, callers_host, theme, width
):
    look = {"color_scheme": theme, "viewport": {"width": width, "height": 900}}
    prepare(callers_host, "quality/new")
    context, page = open_quality(browser, callers_host, **look)

    def button(name: str) -> Locator:
        return part(page, "Result").get_by_role("button", name=name, exact=True)

    def check(page: Page) -> None:
        page.evaluate("scrollTo(0, 0)")
        check_accessible(page)
        _check_visual_contrast(page.locator("#caller-content"))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    try:
        result = part(page, "Result")
        says = result.get_by_role("status")
        expect(says).to_contain_text("Draft R14 is not run")
        expect(part(page, "Datasets")).to_contain_text("Nothing to run.")
        expect(part(page, "Simulated callers")).to_contain_text("The next run has 1 text caller.")

        reach(page, button("Run all on Draft R14")).press("Enter")
        dialog = page.get_by_role("alertdialog", name="Run all on Draft R14?")
        expect(dialog).to_contain_text("3 conversations, up to about 3 min")
        expect(dialog).to_contain_text("1 voice caller")
        check_accessible(page)
        reach(page, dialog.get_by_role("button", name="Start run")).press("Enter")
        expect(result).to_contain_text("0 of 3 done")
        prepare(callers_host, "quality/next")
        expect(result).to_contain_text("1 of 3 done", timeout=15_000)
        expect(button("Cancel run")).to_be_focused()
        page.keyboard.press("Enter")
        question = page.get_by_role("alertdialog", name="Cancel this run?")
        reach(page, question.get_by_role("button", name="Cancel run")).press("Enter")
        expect(says).to_contain_text("Draft R14 is not run")

        reach(page, button("Run all on Draft R14")).press("Enter")
        reach(page, dialog.get_by_role("button", name="Start run")).press("Enter")
        expect(button("Cancel run")).to_be_visible()
        prepare(callers_host, "quality/end")
        expect(says).to_contain_text("Draft R14 fails the gate", timeout=15_000)
        expect(result).to_contain_text("66%")
        expect(result).to_contain_text("1 of 1")
        expect(part(page, "Simulated callers")).to_contain_text("2 of 3 passed")
        check(page)

        failed = part(page, "Failed conversations")
        opener = failed.get_by_role("button", name="Open conversation with Booked hotel")
        reach(page, opener).press("Enter")
        transcript = page.get_by_role("dialog", name="Booked hotel")
        expect(transcript).to_contain_text("I need another day.")
        expect(transcript).to_contain_text("Nobody named the new date.")
        page.keyboard.press("Escape")
        expect(opener).to_be_focused()

        reading, tester = open_quality(browser, callers_host, roles="tester", **look)
        expect(part(tester, "Result")).to_contain_text("R13 fails the gate")
        expect(part(tester, "Result").get_by_role("button")).to_have_count(0)
        expect(part(tester, "Failed conversations").get_by_role("button")).to_have_count(1)
        reading.close()

        prepare(callers_host, "quality/change")
        page.reload()
        expect(says).to_contain_text("The result of Draft R14 is out of date")
        check(page)

        prepare(callers_host, "quality/fail")
        first_read, fresh = open_quality(browser, callers_host, **look)
        try:
            error = fresh.get_by_role("main").get_by_role("alert")
            expect(error).to_contain_text("Try again.")
            retry = error.get_by_role("button", name="Retry", exact=True)
            expect(retry).to_be_visible()
            expect(fresh.get_by_text("Nothing to run.", exact=False)).to_have_count(0)
            expect(fresh.get_by_role("button", name="Cancel run", exact=True)).to_have_count(0)
            prepare(callers_host, "quality/work")
            reach(fresh, retry).press("Enter")
            result = part(fresh, "Result")
            expect(result.get_by_role("status")).to_contain_text("out of date")
            expect(result.get_by_role("button", name="Run all on Draft R14")).to_be_visible()
        finally:
            first_read.close()
    finally:
        context.close()
