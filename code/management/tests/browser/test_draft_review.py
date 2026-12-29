"""One keyboard journey through draft review on Releases, against the disposable host."""

import re

import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.test_display import _check_visual_contrast
from tests.browser.test_drafts import review_host, save  # noqa: F401
from tests.browser.test_frame import USERS, signed_in
from tests.browser.test_releases import check_axe, rows, tab_to
from tests.browser.test_theme import expect_theme

pytestmark = pytest.mark.browser


def press(page: Page, target) -> None:
    expect(target).to_be_visible()
    tab_to(page, target)
    page.keyboard.press("Enter")


def check_page(page: Page) -> None:
    # From the top: scrolled content is partly behind the fixed bar, which axe reports.
    page.evaluate("scrollTo(0, 0)")
    _check_visual_contrast(page.locator("#caller-content"))
    check_axe(page)


def publish(page: Page) -> int:
    """Publish the saved draft from the top bar and return the new revision's number."""
    press(page, page.get_by_role("button", name="Review and publish", exact=True))
    action = page.get_by_role("button", name=re.compile("^Publish R"))
    expect(action).to_be_enabled()
    press(page, action)
    result = page.locator("#draft-review-status")
    expect(result).to_contain_text("Published R")
    return int(re.search(r"R(\d+)", result.inner_text())[1])


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_keyboard_journey_through_draft_review(browser: Browser, review_host, theme):  # noqa: F811
    context, page = signed_in(browser, review_host, target="/channels")
    other, peer = signed_in(browser, review_host, user=USERS[1], target="/channels")
    try:
        if theme == "dark":
            page.get_by_test_id("theme-toggle").click()
        expect_theme(page, theme)
        first = 41 if theme == "light" else 43
        for value in (first, first + 1):
            save(page, value)
            live = publish(page)
            page.goto(review_host["ui"] + "/channels", wait_until="networkidle")
        peer.reload(wait_until="networkidle")
        save(peer, 55)
        page.get_by_role("textbox", name="Voice platform rules").fill(f"Synthetic {theme} rules")
        save(page, 50)

        page.goto(review_host["ui"] + "/releases", wait_until="networkidle")
        drafts = page.get_by_role("list", name="Drafts", exact=True).get_by_role("button")
        card = page.get_by_role("region", name="Draft details", exact=True)
        changes = card.get_by_role("list", name="Draft changes", exact=True).get_by_role("button")
        lines = card.get_by_role("list", name="Draft lines", exact=True)
        status = page.locator("#draft-review-status")
        expect(drafts).to_have_count(2)
        expect(rows(page).first).to_have_attribute("aria-pressed", "true")

        # Read each change, then discard one.
        press(page, drafts.first)
        expect(changes).to_have_count(2)
        quality = card.get_by_role("list", name="Steps", exact=True).get_by_role("listitem")
        quality = quality.filter(has_text="Quality")
        expect(quality).to_contain_text("Not available yet.")
        shared = "A colleague's draft also changes this"
        expect(changes.filter(has_text=shared)).to_have_count(1)
        expect(changes.filter(has_text="rules")).not_to_contain_text(shared)
        press(page, changes.filter(has_text="rules"))
        expect(lines).to_contain_text(f"Synthetic {theme} rules")
        check_page(page)
        press(page, card.get_by_role("button", name="Discard this change", exact=True))
        press(page, page.get_by_role("button", name="Confirm discard", exact=True))
        expect(status).to_have_text("Change discarded.")
        expect(changes).to_have_count(1)
        expect(lines).to_contain_text("50")

        # Go back to the earlier revision: cancel first, then replace the draft.
        press(page, rows(page).filter(has_text=f"R{live - 1}"))
        load = page.get_by_role("button", name="Load into my draft", exact=True)
        question = page.get_by_role("alertdialog", name="Replace your draft?")
        press(page, load)
        press(page, question.get_by_role("button", name="Cancel", exact=True))
        expect(question).to_have_count(0)
        expect(load).to_be_focused()
        page.keyboard.press("Enter")
        press(page, question.get_by_role("button", name="Replace draft", exact=True))
        expect(status).to_have_text(f"R{live - 1} loaded into your draft. Live is unchanged.")
        expect(status).to_be_focused()
        expect(lines).to_contain_text(str(first))
        expect(rows(page).first).to_contain_text(f"R{live}")

        # A colleague's draft names its author and offers nothing but reading.
        press(page, drafts.last)
        expect(card).to_contain_text("read-only")
        expect(card).to_contain_text("Only the author can publish this draft.")
        expect(quality).to_contain_text("Only the author can check this draft.")
        expect(lines).to_contain_text("55")
        expect(card.get_by_role("button", name="Discard")).to_have_count(0)
        release = page.get_by_role("region", name="Ready to publish?", exact=True)
        expect(release).to_have_count(0)
        check_page(page)
        page.set_viewport_size({"width": 1100, "height": 900})
        history, shown = rows(page).last.bounding_box(), card.bounding_box()
        assert history and shown and shown["y"] > history["y"]
        page.set_viewport_size({"width": 320, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_viewport_size({"width": 1280, "height": 900})

        # Publishing selects the new live revision.
        press(page, drafts.first)
        expect(release).to_be_visible()
        assert publish(page) == live + 1
        expect(status).to_be_focused()
        expect(card).to_have_count(0)
        expect(release).to_have_count(0)
        expect(rows(page).first).to_contain_text(f"R{live + 1}")
        expect(rows(page).first).to_have_attribute("aria-pressed", "true")

        # Discarding the whole draft goes straight to the live revision.
        peer.goto(review_host["ui"] + "/releases", wait_until="networkidle")
        press(peer, peer.get_by_role("list", name="Drafts", exact=True).get_by_role("button").first)
        press(peer, peer.get_by_role("button", name="Discard whole draft", exact=True))
        press(peer, peer.get_by_role("button", name="Confirm discard", exact=True))
        expect(rows(peer).first).to_have_attribute("aria-pressed", "true")
        expect(peer.locator("#draft-review-status")).to_have_text("Draft discarded.")
        expect(peer.locator("#draft-review-status")).to_be_focused()
        expect(peer.get_by_role("list", name="Drafts", exact=True)).to_have_count(0)
        expect(peer.get_by_role("button", name="Show live revision")).to_have_count(0)
    finally:
        context.close()
        other.close()
