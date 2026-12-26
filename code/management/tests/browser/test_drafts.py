"""Keyboard review against the disposable, two-editor Console v2 host."""

import re

import pytest
from playwright.sync_api import Browser, expect

from tests.browser.test_frame import DISPLAY, USERS, signed_in
from tests.browser.test_theme import expect_ring, expect_theme, tab_to
from tests.conftest import configuration_graph_document

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def review_host(editor_host_factory):
    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=USERS,
        mode="local",
        shell_v2=DISPLAY,
        synthetic_drafts=True,
    ) as host:
        yield host


def save(page, timeout):
    page.get_by_role("slider", name="Idle timeout").fill(str(timeout))
    page.get_by_role("button", name="Save draft").click()
    expect(page.get_by_test_id("settings-status")).to_have_text("Draft saved")


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_keyboard_review_update_and_publish(browser: Browser, review_host, theme):
    context, page = signed_in(browser, review_host, target="/channels")
    other, peer = signed_in(browser, review_host, user=USERS[1], target="/channels")
    try:
        if theme == "dark":
            page.get_by_test_id("theme-toggle").click()
        expect_theme(page, theme)
        action = page.get_by_role("button", name="Review and publish", exact=True)
        expect(action).to_have_count(0)
        session = context.request.get(review_host["ui"] + "/auth/session").json()
        assert "releases" in session["pages"]
        release = page.get_by_test_id("nav-releases")
        expect(release).to_have_accessible_name("Releases")
        value = 47 if theme == "light" else 49
        # An editor without a draft sees the live settings.
        live = peer.get_by_role("slider", name="Idle timeout")
        expect(live).to_be_enabled()
        before = live.input_value()
        assert before != str(value)
        save(page, value)
        peer.reload(wait_until="networkidle")
        expect(live).to_be_enabled()
        expect(live).to_have_value(before)
        label = page.locator("#draft-pill").get_attribute("aria-label")
        number = int(re.fullmatch(r"Draft R(\d+) · 1 change", label)[1])
        pill = page.get_by_role("button", name=f"Draft R{number} · 1 change", exact=True)
        expect(pill).to_be_visible()
        expect(release).to_have_accessible_name(f"Releases, Draft R{number}")
        expect(peer.locator("#draft-pill")).to_have_count(0)
        save(peer, value + 10)
        page.goto(review_host["ui"] + "/studio")
        page.get_by_role("button", name="Show outline", exact=True).click()
        page.get_by_test_id("graph-outline").get_by_role(
            "button", name="agent-alpha (Custom, Entry)"
        ).click()
        page.locator("#agent-alpha-prompt").fill(f"Synthetic {theme} edit")
        page.get_by_role("button", name="Save draft").click()
        pill = page.get_by_role("button", name=f"Draft R{number} · 2 changes")
        expect(pill).to_have_text(f"Draft R{number} · 2 changes")
        expect(page.get_by_test_id("saved-changes")).to_contain_text("2 saved changes")
        # On a narrow screen an open inspector takes the focus.
        close = page.get_by_role("button", name="Close inspector", exact=True)
        close.click()
        expect(close).to_have_count(0)
        page.reload(wait_until="networkidle")
        tab_to(page, pill)
        expect_ring(page)
        page.keyboard.press("Enter")
        dialog = page.get_by_role("dialog", name="Review and publish")
        expect(dialog).to_contain_text("Also being edited")
        expect(dialog).to_contain_text("Agent: agent-alpha")
        page.keyboard.press("Escape")
        expect(pill).to_be_focused()
        peer.get_by_role("button", name="Review and publish").click()
        peer.get_by_role("button", name="Publish draft", exact=True).click()
        expect(peer.get_by_test_id("draft-result")).to_contain_text(f"Published R{number}")
        # There is no polling: the other owner's publication is observed on review.
        expect(pill).to_be_visible()
        page.set_viewport_size({"width": 320, "height": 700})
        expect(pill).to_have_text(f"Draft R{number}", use_inner_text=True)
        expect(action).to_be_in_viewport()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.keyboard.press("Tab")
        expect(action).to_be_focused()
        expect_ring(page)
        page.keyboard.press("Enter")
        expect(dialog).to_contain_text("Update required")
        expect(dialog.get_by_role("button", name="Publish draft")).to_have_count(0)
        update = dialog.get_by_role("button", name="Update draft")
        expect(update).to_be_disabled()
        mine = dialog.get_by_role("button", name="Use mine")
        tab_to(page, mine)
        page.keyboard.press("Space")
        expect(update).to_be_enabled()
        page.keyboard.press("Escape")
        expect(action).to_be_focused()
        page.keyboard.press("Enter")
        expect(update).to_be_disabled()
        tab_to(page, mine)
        page.keyboard.press("Space")
        tab_to(page, update)
        page.keyboard.press("Enter")
        expect(dialog).to_have_count(0)
        expect(action).to_be_focused()
        page.keyboard.press("Enter")
        publish = dialog.get_by_role("button", name="Publish draft")
        tab_to(page, publish)
        page.keyboard.press("Enter")
        expect(page.get_by_test_id("draft-result")).to_contain_text(f"Published R{number + 1}")
        expect(page.get_by_test_id("draft-result")).to_be_focused()
        expect(action).to_have_count(0)
        page.goto(review_host["ui"] + "/channels")
        expect(page.get_by_role("slider", name="Idle timeout")).to_have_value(str(value))
        peer.reload(wait_until="networkidle")
        expect(peer.locator("#draft-pill")).to_have_count(0)
        expect(live).to_have_value(str(value))
        page.goto(review_host["ui"] + "/releases")
        release = page.get_by_role("list", name="Revisions", exact=True).get_by_role("button").first
        expect(release).to_contain_text(f"R{number + 1}")
        expect(release).to_contain_text("Live now")
    finally:
        context.close()
        other.close()


def test_review_blocks_unsaved_edits_and_requires_new_confirmation(browser: Browser, review_host):
    context, page = signed_in(browser, review_host, user=USERS[2], target="/channels")
    try:
        rules = page.get_by_role("textbox", name="Voice platform rules")
        rules.fill("Synthetic voice rules")
        page.get_by_role("button", name="Save draft").click()
        expect(page.get_by_test_id("settings-status")).to_have_text("Draft saved")
        rules.fill("Not saved")
        action = page.get_by_role("button", name="Review and publish")
        action.click()
        dialog = page.get_by_role("dialog", name="Review and publish")
        expect(dialog.get_by_role("alert")).to_contain_text("unsaved edits")
        publish = dialog.get_by_role("button", name="Publish draft")
        expect(publish).to_be_disabled()
        page.keyboard.press("Escape")
        expect(action).to_be_focused()
        expect(rules).to_have_value("Not saved")
        overview = context.new_page()
        overview.goto(review_host["ui"] + "/")
        action = overview.get_by_role("button", name="Review and publish")
        action.click()
        dialog = overview.get_by_role("dialog", name="Review and publish")
        publish = dialog.get_by_role("button", name="Publish draft")
        check = dialog.get_by_role("checkbox", name="Confirm changes")
        expect(publish).to_be_disabled()
        check.click()
        expect(publish).to_be_enabled()
        dialog.get_by_role("button", name="Cancel").click()
        expect(action).to_be_focused()
        action.click()
        expect(check).not_to_be_checked()
        expect(publish).to_be_disabled()
        check.click()
        publish.click()
        expect(overview.get_by_test_id("draft-result")).to_contain_text("Published R")
        expect(action).to_have_count(0)
        expect(rules).to_have_value("Not saved")
    finally:
        context.close()


def test_channels_reloads_a_stale_draft_and_discards_it(browser: Browser, review_host):
    context, page = signed_in(browser, review_host, user=USERS[2], target="/channels")
    try:
        stale = context.new_page()
        stale.goto(review_host["ui"] + "/channels", wait_until="networkidle")
        slider = stale.get_by_role("slider", name="Idle timeout")
        before = slider.input_value()
        slider.fill("65")
        save(page, 50)
        stale.get_by_role("button", name="Save draft").click()
        expect(stale.get_by_test_id("settings-conflict")).to_contain_text("Draft changed")
        expect(slider).to_have_value("65")
        stale.get_by_role("button", name="Reload", exact=True).click()
        expect(slider).to_have_value("50")
        expect(stale.get_by_test_id("saved-changes")).to_contain_text("Channel: Idle timeout")
        sections = stale.get_by_role("navigation", name="Channel sections")
        sections.get_by_role("button", name="Text").click()
        expect(slider).to_have_count(0)
        stale.get_by_test_id("nav-overview").click()
        expect(stale.get_by_role("heading", name="Overview", exact=True)).to_be_visible()
        stale.get_by_test_id("nav-channels").click()
        expect(slider).to_have_value("50")
        expect(stale.get_by_test_id("saved-changes")).to_contain_text("Channel: Idle timeout")
        stale.get_by_role("button", name="Discard whole draft").click()
        stale.get_by_role("button", name="Confirm discard").click()
        expect(stale.get_by_test_id("saved-changes")).to_have_count(0)
        expect(slider).to_have_value(before)
    finally:
        context.close()
