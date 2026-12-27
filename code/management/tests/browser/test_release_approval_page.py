"""One keyboard journey for owner and approver on Releases, in both themes."""

import re

import pytest
from playwright.sync_api import Browser, expect

from tests.browser.test_draft_review import check_page, press
from tests.browser.test_drafts import save
from tests.browser.test_frame import DISPLAY, USERS, signed_in
from tests.browser.test_releases import check_axe, tab_to
from tests.browser.test_theme import expect_theme
from tests.conftest import configuration_graph_document

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def approval_host(editor_host_factory):
    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=USERS,
        mode="local",
        shell_v2=DISPLAY,
        synthetic_drafts=True,
        approval=True,
    ) as host:
        yield host


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_keyboard_journey_from_request_to_publish(browser: Browser, approval_host, theme):
    ui = approval_host["ui"]
    context, owner = signed_in(browser, approval_host, target="/channels")
    others = []

    def prepare(page):
        page.set_viewport_size({"width": 1600, "height": 1000})
        if theme == "dark":
            page.get_by_test_id("theme-toggle").click()
        expect_theme(page, theme)

    try:
        prepare(owner)
        save(owner, 61 if theme == "light" else 63)

        # The owner can't publish yet, and asks for a review.
        press(owner, owner.get_by_role("button", name="Review and publish", exact=True))
        card = owner.get_by_role("region", name="Ready to publish?", exact=True)
        publish = card.get_by_role("button", name=re.compile("^Publish R"))
        request = card.get_by_role("button", name="Request review", exact=True)
        section = card.get_by_role("group", name="Approval", exact=True)
        expect(publish).to_have_accessible_description("An approval is needed first.")
        press(owner, request)
        expect(section).to_contain_text("Waiting for approval")
        expect(request).to_be_focused()
        expect(request).to_be_disabled()
        check_page(owner)

        # The approver follows the notification and rejects with a reason.
        other, approver = signed_in(
            browser, approval_host, user=USERS[1], roles="editor+approver", target="/releases"
        )
        others.append(other)
        prepare(approver)
        press(approver, approver.get_by_role("button", name=re.compile("^Notifications, ")))
        panel = approver.get_by_role("dialog", name="Notifications", exact=True)
        press(approver, panel.get_by_role("link").first)
        review = approver.get_by_role("region", name="Approval", exact=True)
        approve = review.get_by_role("button", name="Approve", exact=True)
        expect(approve).to_be_visible()
        expect(review).to_contain_text(USERS[0])
        expect(approver).not_to_have_url(re.compile("draft="))
        check_axe(approver)
        press(approver, review.get_by_role("button", name="Reject", exact=True))
        dialog = approver.get_by_role("alertdialog")
        reason = dialog.get_by_role("textbox", name="Reason (optional)")
        tab_to(approver, reason)
        approver.keyboard.type(f"Synthetic {theme} reason")
        expect(dialog).to_contain_text(f"{len(theme) + 17} of 500 characters")
        press(approver, dialog.get_by_role("button", name="Reject draft", exact=True))
        expect(dialog).to_have_count(0)
        expect(approver.locator("#approval-result")).to_be_focused()
        expect(review).to_contain_text("Rejected")
        expect(approve).to_have_count(0)

        # The owner sees the name and the reason, and asks again.
        owner.reload(wait_until="networkidle")
        press(owner, owner.get_by_role("button", name="Review and publish", exact=True))
        expect(section).to_contain_text(f"Synthetic {theme} reason")
        expect(section).to_contain_text(USERS[1])
        press(owner, request)
        expect(section).to_contain_text("Waiting for approval")

        # The approver approves, and the owner publishes.
        press(approver, approver.get_by_role("button", name="Refresh", exact=True))
        press(approver, approve)
        expect(review).to_contain_text("Approved")
        approver.set_viewport_size({"width": 390, "height": 844})
        check_page(approver)
        owner.reload(wait_until="networkidle")
        press(owner, owner.get_by_role("button", name="Review and publish", exact=True))
        expect(section).to_contain_text("Approved")
        confirm = card.get_by_role("checkbox", name="I confirm the changes")
        if confirm.count():
            tab_to(owner, confirm)
            owner.keyboard.press("Space")
        press(owner, publish)
        expect(owner.locator("#draft-review-status")).to_contain_text("Published R")
        assert ui in owner.url
    finally:
        for opened in (context, *others):
            opened.close()
