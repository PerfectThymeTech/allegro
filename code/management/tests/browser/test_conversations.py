"""The Console v2 Conversations page in a real browser, over synthetic records."""

import re

import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.test_frame import DISPLAY, signed_in
from tests.browser.test_status_page import fixture_call

pytestmark = pytest.mark.browser

PATH = "/conversations"


@pytest.fixture(scope="module")
def conversations_host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=("frame-one", "status-one"),
        mode="local",
        shell_v2=DISPLAY,
    ) as host:
        yield host


@pytest.fixture
def host(conversations_host):
    yield conversations_host
    for path in ("conversations", "conversations-number"):
        fixture_call(conversations_host, "/_test/fault", path=path)


def rows(page: Page):
    return page.get_by_role("table", name="Conversations").locator("tbody tr")


def test_a_tester_looks_back_and_recovers_from_failed_reads(browser: Browser, host):
    context, page = signed_in(browser, host, roles="tester", target=PATH)
    try:
        expect(page.get_by_text("60 conversations", exact=True)).to_be_visible()
        expect(rows(page)).to_have_count(50)
        expect(rows(page).nth(0)).to_contain_text(re.compile("Text.*—.*Running"))
        expect(rows(page).nth(1)).to_contain_text("Tool timeout")
        expect(rows(page).nth(2)).to_contain_text(re.compile("Voice.*3:12.*Resolved"))
        path = rows(page).nth(2).locator("[tabindex='0']")
        everyone = "agent-welcome › agent-routing › agent-alpha"
        expect(path.locator("[aria-hidden]")).to_have_text("agent-routing › agent-alpha")
        expect(path.locator(".allegro-sr-only")).to_have_text(everyone)
        path.focus()
        expect(page.locator(".allegro-tooltip").first).to_contain_text(everyone)

        fixture_call(host, "/_test/fault", path="conversations", fail=True)
        page.get_by_role("button", name="Show 50 more", exact=True).click()
        expect(page.get_by_role("alert")).to_contain_text("More conversations unavailable")
        expect(rows(page)).to_have_count(50)
        fixture_call(host, "/_test/fault", path="conversations")
        page.get_by_role("button", name="Show 50 more", exact=True).click()
        expect(rows(page)).to_have_count(60)
        expect(page.get_by_role("group", name="More conversations")).to_be_focused()

        fixture_call(host, "/_test/fault", path="conversations", fail=True)
        page.reload()
        expect(page.get_by_role("alert")).to_contain_text("Conversations unavailable")
        fixture_call(host, "/_test/fault", path="conversations")
        fixture_call(host, "/_test/fault", path="conversations-number", fail=True)
        page.get_by_role("button", name="Retry", exact=True).click()
        expect(rows(page)).to_have_count(50)
        expect(page.get_by_role("region", name="Conversations")).to_be_focused()
        expect(page.get_by_text("Number unavailable")).to_be_visible()
        fixture_call(host, "/_test/fault", path="conversations-number")
        page.get_by_role("button", name="Retry", exact=True).click()
        expect(page.get_by_text("60 conversations", exact=True)).to_be_visible()
    finally:
        context.close()


def test_without_a_role_the_page_shows_and_reads_nothing(browser: Browser, host):
    context, page = signed_in(browser, host, roles="none", target=PATH)
    try:
        expect(page.get_by_role("heading", name="No access")).to_be_visible()
        expect(page.get_by_role("region", name="Conversations")).to_have_count(0)
        expect(page.get_by_text("agent-alpha")).to_have_count(0)
    finally:
        context.close()
