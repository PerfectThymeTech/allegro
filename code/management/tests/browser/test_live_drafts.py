"""One keyboard journey with the draft builder, guard and partition of the live console.

The store is a stand-in, and the host makes the results of Quality up. The real composition with
Quality on the stored draft is in `tests/integration/test_live_drafts.py`, and a restart in
`tests/integration/test_draft_partition.py`.
"""

import re

import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.test_configuration_editor import api_client
from tests.browser.test_draft_review import press
from tests.browser.test_frame import DISPLAY, USERS, signed_in
from tests.browser.test_releases import check_axe, rows, tab_to
from tests.browser.test_theme import expect_theme
from tests.conftest import configuration_graph_document

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def live_host(editor_host_factory):
    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=USERS,
        mode="local",
        shell_v2=DISPLAY,
        live_drafts=True,
    ) as host:
        yield host


def live_version(host: dict) -> dict:
    with api_client(host, USERS[1]) as client:
        return client.get("/v2/configuration").raise_for_status().json()


def prepare(host: dict, mode: str) -> None:
    with api_client(host, USERS[1]) as client:
        client.get("/_test/" + mode).raise_for_status()


def prompt_of(version: dict) -> str:
    return next(agent["prompt"] for agent in version["agents"] if agent["agentId"] == "agent-alpha")


def check(page: Page) -> None:
    # From the top: scrolled content is partly behind the fixed bar, which axe reports.
    page.evaluate("scrollTo(0, 0)")
    check_axe(page)


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_a_draft_goes_from_save_to_live_with_the_keyboard(browser: Browser, live_host, theme):
    ui, prompt, title = live_host["ui"], f"Synthetic {theme} prompt", f"Synthetic {theme} note"
    before = live_version(live_host)

    # Change a prompt and save it as a draft.
    context, page = signed_in(browser, live_host, target="/studio")
    try:
        if theme == "dark":
            press(page, page.get_by_test_id("theme-toggle"))
        expect_theme(page, theme)
        press(page, page.get_by_role("button", name="Show outline", exact=True))
        outline = page.get_by_test_id("graph-outline")
        press(page, outline.get_by_role("button", name="agent-alpha (Custom, Entry)"))
        press(page, page.get_by_role("button", name=re.compile("^Agent prompt")))
        editor = page.get_by_label("Agent prompt", exact=True)
        tab_to(page, editor)
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.type(prompt)
        press(page, page.get_by_role("button", name="Save draft"))
        expect(page.get_by_test_id("editor-status")).to_have_text("Draft saved")
        label = page.locator("#draft-pill").get_attribute("aria-label")
        check(page)
    finally:
        context.close()
    assert live_version(live_host) == before

    # Sign in again and find the draft.
    context, page = signed_in(browser, live_host, target="/test")
    try:
        if theme == "dark":
            press(page, page.get_by_test_id("theme-toggle"))
        expect_theme(page, theme)
        expect(page.locator("#draft-pill")).to_have_attribute("aria-label", label)

        # Test it in Test Lab.
        choice = page.locator("#test-revision-choice")
        expect(choice).to_contain_text("Live")
        press(page, choice)
        page.keyboard.type("My")
        expect(page.get_by_role("option", name=re.compile(r"^My draft\b"))).to_be_focused()
        page.keyboard.press("Enter")
        expect(choice).to_have_accessible_name("Revision: My draft")
        tab_to(page, page.get_by_label("Message", exact=True))
        page.keyboard.type("On my draft")
        page.keyboard.press("Enter")
        expect(page.locator("#test-messages")).to_contain_text("Synthetic shared reply")
        check(page)
        assert live_version(live_host) == before

        # Run Quality on it.
        prepare(live_host, "quality/new")
        page.goto(ui + "/quality")
        result = page.get_by_role("region", name="Result", exact=True)
        press(page, result.get_by_role("button", name=re.compile("^Run all on Draft R")))
        dialog = page.get_by_role("alertdialog")
        press(page, dialog.get_by_role("button", name="Start run"))
        expect(result.get_by_role("button", name="Cancel run", exact=True)).to_be_visible()
        prepare(live_host, "quality/end")
        expect(result.get_by_role("status")).to_contain_text("fails the gate", timeout=15_000)
        check(page)
        assert live_version(live_host) == before

        # Publish it with a note.
        press(page, page.get_by_role("button", name="Review and publish", exact=True))
        card = page.get_by_role("region", name="Ready to publish?", exact=True)
        action = card.get_by_role("button", name=re.compile("^Publish R"))
        note = card.get_by_role("textbox", name="Release note (optional)")
        tab_to(page, note)
        page.keyboard.type(title)
        expect(action).to_be_enabled()
        check(page)
        assert live_version(live_host) == before
        press(page, action)
        number = before["revisionNumber"] + 1
        expect(page.locator("#draft-review-status")).to_contain_text(f"Published R{number}.")

        # The new version is live, the draft is gone, and the history shows the version.
        expect(page.locator("#draft-pill")).to_have_count(0)
        newest = rows(page).first
        expect(newest).to_contain_text(f"R{number}")
        expect(newest).to_contain_text("Live now")
        expect(newest).to_contain_text(title)
        check(page)
        after = live_version(live_host)
        assert (after["revisionNumber"], prompt_of(after)) == (number, prompt)
    finally:
        context.close()
