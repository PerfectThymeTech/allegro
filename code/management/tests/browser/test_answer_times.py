"""The time to the answer on the Quality page in a real browser."""

import re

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
        end_a_run(page, callers_host, "times", "earlier")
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
        # The live version was faster in one value and the same in the other.
        handover = rows.filter(has_text="With a handover")
        expect(handover).to_contain_text("No change")
        expect(handover).to_contain_text("2.0 s slower")
        expect(block).to_contain_text("Compared with run 2 on R13.")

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


@pytest.mark.parametrize("width", [1440, 320])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_an_editor_sets_limits_with_the_keyboard(browser: Browser, callers_host, theme, width):
    prepare(callers_host, "quality/new")
    look = {"color_scheme": theme, "viewport": {"width": width, "height": 900}}
    context, page = open_quality(browser, callers_host, **look)
    try:
        end_a_run(page, callers_host, "times", "limited")
        block = part(page, "Time to the answer")
        expect(block).to_contain_text(
            "Too slow: half of the answers with a handover came within 4.1 s, the limit is 4 s; "
            "90 % of the answers with a handover came within 8.4 s, the limit is 6 s. "
            "The limits without a handover weren't checked"
        )
        expect(block).to_contain_text("Limits of this run: with a handover, half within 4 s")
        # The slowest conversation of the missed limit follows the sentence, before the values.
        said = block.inner_text()
        assert said.index("Too slow") < said.index("Slowest with a handover")
        assert said.index("Slowest with a handover") < said.index("Slowest without a handover")

        limits = part(page, "Limits for the time to the answer")
        opener = limits.get_by_role("button", name="Set limits", exact=True)
        page.evaluate("scrollTo(0, 0)")
        reach(page, opener).press("Enter")
        form = page.get_by_role("dialog", name="Set limits")
        with_handover = form.get_by_role("group", name="With a handover", exact=True)
        most = with_handover.get_by_role("textbox", name="90 % of the answers within")
        reach(page, most).fill("61")
        reach(page, form.get_by_role("button", name="Save", exact=True)).press("Enter")
        expect(most).to_have_attribute("aria-invalid", "true")
        expect(most).to_have_accessible_description(re.compile("Use 0.5 to 60 seconds"))
        expect(most).to_be_focused()
        check_accessible(page, "[role=dialog]")
        assert form.evaluate("found => found.scrollWidth <= found.clientWidth")

        # Somebody else was faster: the entered values stay, and the others are shown.
        prepare(callers_host, "quality/limits")
        most.fill("7,5")
        blocks = form.get_by_role("switch", name="A missed limit blocks a release")
        reach(page, blocks).press("Space")
        expect(blocks).to_be_checked()
        reach(page, form.get_by_role("button", name="Save", exact=True)).press("Enter")
        expect(form.get_by_role("alert")).to_contain_text("half within 2.5 s and 90 % within 5 s")
        expect(most).to_have_value("7,5")
        check_accessible(page, "[role=dialog]")
        reach(page, form.get_by_role("button", name="Save", exact=True)).press("Enter")
        expect(form).to_have_count(0)
        expect(opener).to_be_focused()
        saved = limits.locator("[aria-live=polite]")
        expect(saved).to_have_text("Saved. The limits apply from the next run.")
        expect(limits).to_contain_text("half within 4 s and 90 % within 7.5 s")
        expect(limits).to_contain_text("A missed limit blocks a release.")
        # The run keeps the limits with which it started.
        expect(block).to_contain_text("the limit is 6 s")

        page.evaluate("scrollTo(0, 0)")
        check_accessible(page)
        _check_visual_contrast(page.locator("#caller-content"))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        reading, tester = open_quality(browser, callers_host, roles="tester", **look)
        read = part(tester, "Limits for the time to the answer")
        expect(read).to_contain_text("90 % within 7.5 s")
        expect(read.get_by_role("button")).to_have_count(0)
        reading.close()
    finally:
        context.close()
