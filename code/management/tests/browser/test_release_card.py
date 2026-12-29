"""One keyboard journey through check, note and publish on Releases, in both themes."""

import re

import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.test_draft_review import check_page, press, publish
from tests.browser.test_drafts import review_host, save  # noqa: F401
from tests.browser.test_frame import DISPLAY, USERS, signed_in
from tests.browser.test_releases import check_axe, rows, tab_to
from tests.browser.test_theme import expect_theme
from tests.conftest import configuration_graph_document

pytestmark = pytest.mark.browser


def describe(page: Page, text: str) -> None:
    """Replace the routing description of the community `alpha` in Agent Studio and save."""
    press(page, page.get_by_role("button", name="Show outline", exact=True))
    outline = page.get_by_test_id("graph-outline")
    # A community without a description also has a warning in its name.
    press(page, outline.get_by_role("button", name=re.compile(r"^alpha \(Custom")))
    description = page.locator("#community-alpha-description")
    expect(description).to_be_visible()
    tab_to(page, description)
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type(text) if text else page.keyboard.press("Delete")
    expect(description).to_have_value(text)
    save_draft = page.get_by_role("button", name="Save draft")
    expect(save_draft).to_be_enabled()
    press(page, save_draft)
    expect(page.get_by_test_id("editor-status")).to_have_text("Draft saved")


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_keyboard_journey_from_check_to_history(browser: Browser, review_host, theme):  # noqa: F811
    ui = review_host["ui"]
    context, page = signed_in(browser, review_host, target="/channels")
    other, peer = signed_in(browser, review_host, user=USERS[1], target="/channels")
    try:
        page.set_viewport_size({"width": 1600, "height": 1000})
        if theme == "dark":
            page.get_by_test_id("theme-toggle").click()
        expect_theme(page, theme)
        page.get_by_role("textbox", name="Voice platform rules").fill(f"Synthetic {theme} card")
        page.get_by_role("button", name="Save draft").click()
        expect(page.get_by_test_id("settings-status")).to_have_text("Draft saved")
        page.goto(ui + "/studio", wait_until="networkidle")
        describe(page, "")

        # The problem names the community and the fix, and the button says why it can't be used.
        review = page.get_by_role("button", name="Review and publish", exact=True)
        card = page.get_by_role("region", name="Ready to publish?", exact=True)
        action = card.get_by_role("button", name=re.compile("^Publish R"))
        press(page, review)
        expect(card.get_by_role("list", name="Problems")).to_contain_text(
            'Community "alpha" has no routing description.'
        )
        expect(card).not_to_contain_text("community_description_required")
        expect(action).to_be_disabled()
        expect(action).to_have_accessible_description(re.compile("problem"))
        shown = page.get_by_role("region", name="Draft details", exact=True)
        # Focus is on the draft's card, never on a line without text.
        expect(shown).to_be_focused()
        beside, left = card.bounding_box(), shown.bounding_box()
        assert beside and left and beside["x"] > left["x"] + left["width"] - 1
        check_page(page)
        page.set_viewport_size({"width": 1100, "height": 900})
        below, above = card.bounding_box(), shown.bounding_box()
        assert below and above and below["y"] >= above["y"] + above["height"]
        page.set_viewport_size({"width": 1600, "height": 1000})

        # Fix it. A colleague publishes in the meantime.
        page.goto(ui + "/studio", wait_until="networkidle")
        describe(page, f"Synthetic {theme} route")
        save(peer, 71 if theme == "light" else 73)
        live = publish(peer)
        press(page, review)
        expect(card).to_contain_text("Live moved on")
        expect(action).to_have_accessible_description("Update your draft first.")
        press(page, card.get_by_role("button", name="Update draft", exact=True))
        result = page.locator("#release-result")
        expect(result).to_contain_text("Passed")
        expect(result).to_be_focused()
        expect(
            card.get_by_role("list", name="Passed checks").get_by_role("listitem")
        ).to_have_count(3)

        # Confirm, write a note and publish.
        expect(action).to_be_disabled()
        check_page(page)
        confirm = card.get_by_role("checkbox", name="I confirm the changes")
        tab_to(page, confirm)
        page.keyboard.press("Space")
        expect(confirm).to_be_checked()
        title, reason = f"Synthetic {theme} title", f"Synthetic {theme} reason."
        note = card.get_by_role("textbox", name="Release note (optional)")
        tab_to(page, note)
        page.keyboard.type(title)
        page.keyboard.press("Enter")
        page.keyboard.type(reason)
        expect(card).to_contain_text(f"{len(title) + 1 + len(reason)} of 1,000 characters")
        expect(action).to_have_text(f"Publish R{live + 1}")
        expect(action).to_be_enabled()
        check_axe(page)
        press(page, action)
        status = page.locator("#draft-review-status")
        expect(status).to_have_text(
            f"Published R{live + 1}. New conversations use it. Running ones keep the previous one."
        )
        expect(status).to_be_focused()

        # The history shows the first line, and the details show the whole note.
        expect(card).to_have_count(0)
        newest = rows(page).first
        expect(newest).to_have_attribute("aria-pressed", "true")
        expect(newest).to_contain_text(f"R{live + 1}")
        expect(newest).to_contain_text(title)
        expect(newest).not_to_contain_text(reason)
        details = page.get_by_role("region", name="Revision details", exact=True)
        expect(details).to_contain_text(reason)
        check_page(page)
    finally:
        context.close()
        other.close()


@pytest.fixture(scope="module")
def quality_host(editor_host_factory):
    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=USERS,
        mode="local",
        shell_v2=DISPLAY,
        synthetic_drafts=True,
        quality=True,
    ) as host:
        yield host


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_keyboard_journey_from_a_failed_result_to_publish(browser: Browser, quality_host, theme):
    context, page = signed_in(browser, quality_host, target="/channels")

    def step(name: str) -> None:
        assert context.request.get(f"{quality_host['management']}/_test/quality/{name}").ok

    def run(*steps: str) -> None:
        """Run all on the draft; the made-up run ends when the test says so."""
        result = page.get_by_role("region", name="Result", exact=True)
        press(page, result.get_by_role("button", name=re.compile("^Run all on Draft")))
        press(page, page.get_by_role("alertdialog").get_by_role("button", name="Start run"))
        expect(result).to_contain_text("0 of 3 done")
        for name in steps:
            step(name)

    review = page.get_by_role("button", name="Review and publish", exact=True)
    try:
        step("new")
        page.set_viewport_size({"width": 1440, "height": 1000})
        if theme == "dark":
            page.get_by_test_id("theme-toggle").click()
        expect_theme(page, theme)
        save(page, 75 if theme == "light" else 77)
        press(page, review)
        card = page.get_by_role("region", name="Ready to publish?", exact=True)
        quality = card.get_by_role("group", name="Quality", exact=True)
        announced = card.get_by_role("status").and_(card.locator('[aria-live="polite"]'))
        action = card.get_by_role("button", name=re.compile("^Publish R"))
        expect(quality).to_contain_text("Not run")
        steps = page.get_by_role("list", name="Steps", exact=True)
        expect(steps).to_contain_text(re.compile("Quality.*See Ready to publish. on this page"))
        expect(announced).to_have_text("Quality: Not run")
        press(page, quality.get_by_role("link", name="Open Quality"))
        run("end")
        result = page.get_by_role("region", name="Result", exact=True)
        expect(result).to_contain_text("fails the gate", timeout=15_000)

        press(page, review)
        expect(quality).to_contain_text("Failed")
        expect(quality).to_contain_text("1 of 3 conversations")
        expect(announced).to_have_text("Quality: Failed, 1 of 3 conversations")
        expect(announced.get_by_role("link")).to_have_count(0)
        expect(action).to_be_disabled()
        expect(action).to_have_accessible_description("The draft fails the gate.")
        check_page(page)
        page.set_viewport_size({"width": 320, "height": 900})
        check_page(page)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_viewport_size({"width": 1440, "height": 1000})

        press(page, quality.get_by_role("link", name="Open Quality"))
        run("pass", "end")
        expect(result).to_contain_text("passes the gate", timeout=15_000)
        press(page, review)
        expect(quality).to_contain_text("Passed")
        expect(quality).to_contain_text("3 of 3 conversations")
        expect(announced).to_have_text("Quality: Passed, 3 of 3 conversations")
        press(page, action)
        expect(page.locator("#draft-review-status")).to_contain_text("Published R")
    finally:
        context.close()
