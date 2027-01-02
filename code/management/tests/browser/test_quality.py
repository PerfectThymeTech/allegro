"""The Quality page in a real browser: an editor runs everything, a tester reads the result."""

import re

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from tests.browser.test_callers import (
    USER,
    callers_host,
    erasures,
    peaks,
    prepare,
    stored_recordings,
)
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
    answers = stored_recordings(page)
    peaks(answers)

    def button(name: str) -> Locator:
        return part(page, "Result").get_by_role("button", name=name, exact=True)

    def check(page: Page) -> None:
        page.evaluate("scrollTo(0, 0)")
        check_accessible(page)
        _check_visual_contrast(page.locator("#caller-content"))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    def play(opener: Locator) -> None:
        """Hear the call that the button opens, with nothing but the keyboard."""
        reach(page, opener).press("Enter")
        opened = page.get_by_role("dialog", name="Booked hotel")
        player = opened.get_by_role("group", name="Recording", exact=True).locator("audio")
        reach(page, player).press("Space")
        page.wait_for_function("document.querySelector('.caller-recording audio').currentTime > 0")
        check_accessible(page)
        assert opened.evaluate("found => found.scrollWidth <= found.clientWidth")
        page.keyboard.press("Escape")
        expect(opened).to_have_count(0)
        expect(opener).to_be_focused()

    try:
        result = part(page, "Result")
        says = result.get_by_role("status")
        expect(says).to_contain_text("Draft R14 is not run")
        expect(part(page, "Datasets")).to_contain_text("Nothing to run.")
        expect(part(page, "Simulated callers")).to_contain_text(
            "The next run has 1 text caller and 2 voice callers."
        )

        reach(page, button("Run all on Draft R14")).press("Enter")
        dialog = page.get_by_role("alertdialog", name="Run all on Draft R14?")
        expect(dialog).to_contain_text("3 conversations, up to about 13 min")
        expect(dialog).to_contain_text("2 calls, at most 12 min.")
        expect(dialog).to_contain_text("1 caller with both channels")
        expect(dialog).to_contain_text("No verdict for Worried Anna: the run can pass")
        at_once = dialog.get_by_role("group", name="Calls at the same time", exact=True)
        one, two = (at_once.get_by_role("button", name=name, exact=True) for name in "12")
        expect(one).to_have_attribute("aria-pressed", "true")
        expect(two).to_have_attribute("aria-pressed", "false")
        reach(page, two).press("Enter")
        expect(two).to_have_attribute("aria-pressed", "true")
        expect(one).to_have_attribute("aria-pressed", "false")
        expect(dialog).to_contain_text("3 conversations, up to about 7 min")
        expect(dialog).to_contain_text("2 calls, at most 6 min.")
        record = dialog.get_by_role("checkbox", name="Record the calls", exact=True)
        expect(record).to_have_accessible_description("The recordings are deleted after 30 days.")
        expect(record).not_to_be_checked()
        reach(page, record).press("Space")
        expect(record).to_be_checked()
        check_accessible(page)
        assert dialog.evaluate("found => found.scrollWidth <= found.clientWidth")
        reach(page, dialog.get_by_role("button", name="Start run")).press("Enter")
        expect(result).to_contain_text("0 of 3 done")
        prepare(callers_host, "quality/next")
        expect(result).to_contain_text("1 of 3 done", timeout=15_000)
        expect(button("Cancel run")).to_be_focused()
        page.keyboard.press("Enter")
        question = page.get_by_role("alertdialog", name="Cancel this run?")
        expect(question).to_contain_text("A call ends at once")
        check_accessible(page)
        reach(page, question.get_by_role("button", name="Cancel run")).press("Enter")
        expect(says).to_contain_text("Draft R14 is not run")

        reach(page, button("Run all on Draft R14")).press("Enter")
        # Both choices were for that run only.
        expect(one).to_have_attribute("aria-pressed", "true")
        expect(record).not_to_be_checked()
        reach(page, record).press("Space")
        expect(record).to_be_checked()
        reach(page, dialog.get_by_role("button", name="Start run")).press("Enter")
        expect(button("Cancel run")).to_be_visible()
        expect(part(page, "Recorded calls")).to_have_count(0)
        prepare(callers_host, "quality/end")
        expect(says).to_contain_text("Draft R14 fails the gate", timeout=15_000)
        expect(result).to_contain_text("33%")
        expect(result).to_contain_text("1 of 1")
        for line in (
            "Pass rate of the last runs: first 67%, last 33%, lowest 33%, highest 67%",
            "Response time of the last runs: first 1.2 s, last 1.8 s, lowest 1.2 s, highest 1.8 s",
        ):
            expect(result.get_by_role("img", name=line, exact=True)).to_be_visible()
        expect(result.get_by_text("95 % of the voice turns are faster")).to_be_visible()
        expect(part(page, "Simulated callers")).to_contain_text("1 of 3 passed")
        check(page)

        failed = part(page, "Failed conversations")
        rows = failed.get_by_role("listitem")
        dataset_case = rows.filter(has_text="Nobody named the new date.")
        opener = dataset_case.get_by_role("button", name="Open conversation with Booked hotel")
        reach(page, opener).press("Enter")
        transcript = page.get_by_role("dialog", name="Booked hotel")
        expect(transcript).to_contain_text("I need another day.")
        expect(transcript).to_contain_text("Nobody named the new date.")
        expect(transcript).not_to_contain_text("Longest wait for a sound")
        page.keyboard.press("Escape")
        expect(opener).to_be_focused()

        caller = rows.filter(has_text="Nobody confirmed the booking.").get_by_role("button")
        expect(caller).to_have_accessible_name("Open conversation with Booked hotel, Voice")
        expect(rows.get_by_text("Voice", exact=True)).to_have_count(1)
        reach(page, caller).press("Enter")
        expect(transcript.get_by_role("list", name="Messages").locator("time")).to_have_count(2)
        # Two more judges have a result here, but only Turn-taking measures the call.
        expect(transcript.get_by_text("Longest wait for a sound: 5.4 s")).to_have_count(1)
        expect(transcript.get_by_role("link", name="Open caller")).to_have_attribute(
            "href", f"/callers?caller=caller-{2:032x}"
        )
        page.keyboard.press("Escape")
        expect(caller).to_be_focused()
        play(caller)
        # No judge failed the second call, so only the list of recorded calls has it.
        recorded = part(page, "Recorded calls").get_by_role("listitem")
        expect(recorded).to_have_count(2)
        play(recorded.last.get_by_role("button"))

        calls = part(page, "Recorded calls")
        offered = calls.get_by_role("button", name="Delete recordings", exact=True)
        erasures(page, 204)
        reach(page, offered).press("Enter")
        question = page.get_by_role("dialog", name="Delete the recordings?")
        check_accessible(page)
        sure = question.get_by_role("button", name="Delete recordings", exact=True)
        reach(page, sure).press("Enter")
        expect(calls).to_contain_text("The recordings were deleted.")
        expect(offered).to_be_focused()
        check(page)
        answers.update(status=404, json={"code": "not_found"})
        prepare(callers_host, "quality/past")
        reach(page, recorded.last.get_by_role("button")).press("Enter")
        gone = transcript.get_by_role("group", name="Recording", exact=True)
        expect(gone).to_have_text("The recording can no longer be played.")
        page.keyboard.press("Escape")

        # Without a run of the live version there is nothing to compare with yet.
        how = "To see what is new, choose Live R13 and run all once."
        expect(failed).to_contain_text(how)
        reach(page, button("Live R13")).press("Enter")
        expect(says).to_contain_text("R13 is not run")
        expect(button("Live R13")).to_be_focused()
        reach(page, button("Run all on R13")).press("Enter")
        question = page.get_by_role("alertdialog", name="Run all on R13?")
        reach(page, question.get_by_role("button", name="Start run")).press("Enter")
        expect(says).to_contain_text("R13 passes the gate")
        reach(page, button("Draft R14")).press("Enter")
        expect(says).to_contain_text("Draft R14 fails the gate")
        expect(result).to_contain_text("Pass rate of Live R13")
        expect(result).to_contain_text("100%")
        expect(result).to_contain_text("67 points lower, worse than Live R13")
        expect(result).to_contain_text("0.6 s higher, worse than Live R13")
        expect(result).to_contain_text("Response time of Live R13")
        expect(failed).to_contain_text("New in your draft")
        expect(failed).not_to_contain_text(how)
        check(page)
        named = "Open conversation with Booked hotel, New in your draft"
        reach(page, dataset_case.get_by_role("button", name=named, exact=True)).press("Enter")
        expect(transcript).to_contain_text("The caller hears the new date.")
        check_accessible(page)
        assert transcript.evaluate("found => found.scrollWidth <= found.clientWidth")
        reach(page, transcript.get_by_role("link", name="Open dataset")).press("Enter")
        expect(page).to_have_url(re.compile(r"/datasets/?\?dataset=dataset-0+1$"))
        page.goto(callers_host["ui"] + "/quality")

        reading, tester = open_quality(browser, callers_host, roles="tester", **look)
        expect(part(tester, "Result")).to_contain_text("R13 fails the gate")
        expect(part(tester, "Result").get_by_role("button")).to_have_count(0)
        expect(part(tester, "Failed conversations").get_by_role("button")).to_have_count(2)
        expect(part(tester, "Recorded calls").get_by_role("listitem")).to_have_count(2)
        expect(tester.get_by_role("button", name="Delete recordings")).to_have_count(0)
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


def test_a_run_with_advisory_judges_has_no_rate_and_opens_what_one_failed(
    browser: Browser, callers_host
):
    for step in ("quality/new", "quality/advise"):
        prepare(callers_host, step)
    context, page = open_quality(browser, callers_host)
    try:
        result, failed = part(page, "Result"), part(page, "Failed conversations")
        result.get_by_role("button", name="Run all on Draft R14", exact=True).click()
        page.get_by_role("alertdialog").get_by_role("button", name="Start run").click()
        expect(result).to_contain_text("0 of 3 done")
        prepare(callers_host, "quality/end")
        expect(result.get_by_role("status")).to_contain_text("no verdict", timeout=15_000)
        expect(result).to_contain_text("3 without a verdict")
        expect(result).not_to_contain_text("0%")
        expect(part(page, "Simulated callers")).not_to_contain_text("0 of")

        name = "Open conversation with Booked hotel, advisory"
        opener = failed.get_by_role("button", name=name, exact=True).first
        check_accessible(page)
        reach(page, opener).press("Enter")
        transcript = page.get_by_role("dialog", name="Booked hotel")
        expect(transcript).to_contain_text("Nobody named the new date.")
    finally:
        context.close()
