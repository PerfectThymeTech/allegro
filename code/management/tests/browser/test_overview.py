"""The Console v2 Overview in a real browser: live revision, Service health and its recovery."""

import re

import pytest
from playwright.sync_api import Browser, BrowserContext, Locator, Page, expect

from tests.browser.test_frame import DISPLAY, signed_in
from tests.browser.test_status_page import fixture_call
from tests.browser.test_theme import expect_ring, expect_theme, tab_to

pytestmark = pytest.mark.browser

LIVE = re.compile(r"^Live on revision R\d+$")
HEALTHY = ["Healthy", "Healthy", "Healthy"]
UNREADABLE = "Live revision can't be read"


@pytest.fixture(scope="module")
def overview_host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=("frame-one", "status-one"),
        mode="local",
        shell_v2=DISPLAY,
    ) as host:
        yield host


@pytest.fixture
def host(overview_host):
    def reset():
        fixture_call(overview_host, "/_test/fault", path="/v1/status")
        fixture_call(overview_host, "/_test/fault", path="live-revision")
        fixture_call(overview_host, "/_test/status/up")

    reset()
    yield overview_host
    reset()


def health(page: Page) -> Locator:
    return page.get_by_role("group", name="Service health", exact=True)


def expect_states(page: Page, states: list[str]) -> None:
    expect(health(page).get_by_role("listitem").locator(".allegro-chip")).to_have_text(states)


def main_text(page: Page) -> Locator:
    return page.get_by_role("main")


def refresh(page: Page) -> Locator:
    return page.get_by_role("button", name="Refresh", exact=True)


@pytest.mark.parametrize("roles", ["editor", "tester"])
def test_both_roles_see_the_live_revision_and_three_services(browser: Browser, host, roles):
    context, page = signed_in(browser, host, roles=roles)
    try:
        expect(page.get_by_role("heading", name="Overview", exact=True)).to_be_visible()
        expect(page.get_by_text(LIVE)).to_be_visible()
        expect_states(page, HEALTHY)
        rows = health(page).get_by_role("listitem")
        expect(rows.nth(0)).to_contain_text("checked")
        expect(rows.nth(1)).to_contain_text("gpt-fixture-text")
        expect(rows.nth(1)).to_contain_text("last call")
        expect(rows.nth(2)).to_contain_text("no call yet")
        for width in (1440, 1000, 320):
            page.set_viewport_size({"width": width, "height": 900})
            expect(rows.nth(2)).to_be_visible()
            assert not rows.locator("strong, strong + span").evaluate_all(
                "texts => texts.filter(text => text.scrollWidth > text.clientWidth).length"
            )
            assert page.evaluate(
                "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
            )
    finally:
        context.close()


def test_neither_role_gets_no_access_and_starts_no_load(browser: Browser, host):
    def reads(context: BrowserContext) -> int:
        return context.request.get(host["management"] + "/_test/overview-reads").json()["count"]

    context, page = signed_in(browser, host)
    try:
        expect_states(page, HEALTHY)
        before = reads(context)
        assert before >= 2
    finally:
        context.close()
    context, page = signed_in(browser, host, roles="none")
    try:
        expect(page.get_by_role("heading", name="No access")).to_be_visible()
        expect(health(page)).to_have_count(0)
        expect(page.get_by_text(LIVE)).to_have_count(0)
        page.wait_for_timeout(1000)
        assert reads(context) == before
    finally:
        context.close()


def test_the_header_and_service_health_load_and_fail_independently(browser: Browser, host):
    fixture_call(host, "/_test/status/down")
    fixture_call(host, "/_test/fault", path="live-revision", fail=True)
    context, page = signed_in(browser, host)
    try:
        expect(main_text(page)).to_contain_text(UNREADABLE)
        expect_states(page, ["Unreachable", "Not checked", "Not checked"])
        fixture_call(host, "/_test/fault", path="live-revision", nothing=True)
        page.reload()
        expect(main_text(page)).to_contain_text("Nothing is live yet")
        fixture_call(host, "/_test/fault", path="live-revision", delay=8)
        page.reload()
        expect_states(page, ["Unreachable", "Not checked", "Not checked"])
        expect(main_text(page)).to_contain_text("Loading live revision")
        expect(page.get_by_text(LIVE)).to_be_visible(timeout=15000)
    finally:
        context.close()


def test_a_check_that_takes_ten_seconds_ends_in_retry(browser: Browser, host):
    context, page = signed_in(browser, host)
    try:
        expect_states(page, HEALTHY)
        fixture_call(host, "/_test/fault", path="/v1/status", delay=12)
        refresh(page).click()
        expect(refresh(page)).to_have_attribute("aria-busy", "true")
        expect(health(page).get_by_role("alert")).to_contain_text(
            "Status unavailable", timeout=15000
        )
        expect(refresh(page)).not_to_have_attribute("aria-busy", "true")
        expect(health(page).get_by_role("listitem")).to_have_count(0)
        fixture_call(host, "/_test/fault", path="/v1/status")
        health(page).get_by_role("button", name="Retry", exact=True).click()
        expect_states(page, HEALTHY)
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_refresh_failure_and_retry_by_keyboard(browser: Browser, host, theme):
    context, page = signed_in(browser, host)
    try:
        if page.locator("html.dark").count() != (theme == "dark"):
            page.get_by_test_id("theme-toggle").click()
        expect_theme(page, theme)
        expect_states(page, HEALTHY)
        announced = health(page).locator("[role=status].allegro-sr-only")
        expect(announced).to_contain_text("Voice model: Healthy.")

        fixture_call(host, "/_test/status/voice-down")
        fixture_call(host, "/_test/fault", path="/v1/status", delay=2)
        tab_to(page, refresh(page))
        expect_ring(page)
        page.keyboard.press("Enter")
        expect(refresh(page)).to_have_attribute("aria-busy", "true")
        expect(announced).to_be_empty()
        expect(announced).to_contain_text("Voice model: Unreachable.")
        expect(refresh(page)).to_be_focused()

        fixture_call(host, "/_test/fault", path="/v1/status", fail=True)
        page.keyboard.press("Enter")
        expect(health(page).get_by_role("alert")).to_contain_text("Status unavailable")
        expect(health(page).get_by_role("listitem")).to_have_count(0)
        expect(refresh(page)).to_be_focused()

        fixture_call(host, "/_test/fault", path="/v1/status")
        tab_to(page, health(page).get_by_role("button", name="Retry", exact=True))
        page.keyboard.press("Enter")
        expect_states(page, ["Healthy", "Healthy", "Unreachable"])
        expect(health(page)).to_be_focused()
    finally:
        context.close()
