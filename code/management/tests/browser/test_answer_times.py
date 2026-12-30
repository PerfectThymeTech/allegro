"""The time to the answer on the Quality page in a real browser."""

import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.test_callers import callers_host, prepare
from tests.browser.test_display import _check_visual_contrast
from tests.browser.test_judges import check_accessible, reach
from tests.browser.test_quality import open_quality, part

__all__ = ["callers_host"]
pytestmark = pytest.mark.browser


def end_a_run(page: Page, host: dict, *steps: str) -> None:
    page.get_by_role("button", name="Run all on Draft R14", exact=True).click()
    page.get_by_role("alertdialog").get_by_role("button", name="Start run").click()
    expect(part(page, "Result")).to_contain_text("0 of 3 done")
    for step in (*steps, "end"):
        prepare(host, f"quality/{step}")
    expect(part(page, "Result")).to_contain_text("fails the gate", timeout=15_000)


@pytest.mark.parametrize("width", [1440, 320])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_a_reader_finds_the_slowest_conversation_with_the_keyboard(
    browser: Browser, callers_host, theme, width
):
    prepare(callers_host, "quality/new")
    look = {"color_scheme": theme, "viewport": {"width": width, "height": 900}}
    context, page = open_quality(browser, callers_host, **look)
    try:
        end_a_run(page, callers_host, "times")
        block = part(page, "Time to the answer")
        expect(block.get_by_role("heading", name="Time to the answer")).to_be_visible()
        # The page has the same rows as a table and as a list, and shows one of them.
        rows = block.get_by_role("row" if width > 640 else "listitem")
        assert block.get_by_role("table").count() == (width > 640)
        assert block.get_by_role("list").count() == (width <= 640)
        for name, values in {
            "With a handover": ("4.1 s", "8.4 s", "12"),
            "Without a handover": ("Too few answers", "3"),
        }.items():
            for value in values:
                expect(rows.filter(has_text=name)).to_contain_text(value)
        expect(block).to_contain_text("1 turn has no time")
        expect(block).to_contain_text("2 of the times are estimated")

        name = "Open conversation with Booked hotel, slowest with a handover"
        opener = block.get_by_role("button", name=name, exact=True)
        page.evaluate("scrollTo(0, 0)")
        reach(page, opener).press("Enter")
        opened = page.get_by_role("dialog", name="Booked hotel")
        expect(opened).to_contain_text("0.9 s")
        expect(opened).to_contain_text("8.9 s, in turn 1")
        check_accessible(page)
        assert opened.evaluate("found => found.scrollWidth <= found.clientWidth")
        page.keyboard.press("Escape")
        expect(opened).to_have_count(0)
        expect(opener).to_be_focused()

        page.evaluate("scrollTo(0, 0)")
        check_accessible(page)
        _check_visual_contrast(page.locator("#caller-content"))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    finally:
        context.close()


def test_a_run_from_before_the_times_were_kept_says_not_measured(browser: Browser, callers_host):
    prepare(callers_host, "quality/new")
    context, page = open_quality(browser, callers_host)
    try:
        end_a_run(page, callers_host)
        block = part(page, "Time to the answer")
        expect(block).to_contain_text("Time to the answer: not measured.")
        expect(block.get_by_role("button")).to_have_count(0)
    finally:
        context.close()
