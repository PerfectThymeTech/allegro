"""The Console v2 Overview in a real browser: live revision, Service health and its recovery."""

import re

import pytest
from playwright.sync_api import Browser, BrowserContext, Locator, Page, WebSocket, expect

from tests.browser.test_conversations import LISTEN
from tests.browser.test_drafts import save
from tests.browser.test_frame import DISPLAY, signed_in
from tests.browser.test_overview_kpis import HIDDEN
from tests.browser.test_status_page import fixture_call
from tests.browser.test_theme import expect_ring, expect_theme, tab_to, wait_until
from tests.conftest import EXPECT_TIMEOUT_MS

pytestmark = pytest.mark.browser

LIVE = re.compile(r"^Live on revision R\d+$")
HEALTHY = ["Healthy", "Healthy", "Healthy"]
# The messages with which a page asks the server for its content.
LOAD = re.compile(r"_state\.(load|refresh)\"")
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


@pytest.fixture(scope="module")
def draft_host(editor_host_factory):
    """Drafts per user, which only editors can use here, and a community nobody can reach."""
    from tests.conftest import configuration_graph_document

    graph = configuration_graph_document()
    graph["communities"][0]["routable"] = False
    with editor_host_factory(
        graph=graph,
        identities=("frame-one", "status-one"),
        mode="local",
        shell_v2=DISPLAY,
        synthetic_drafts=True,
    ) as host:
        yield host


def reset(host: dict) -> None:
    fixture_call(host, "/_test/fault", path="/v1/status")
    fixture_call(host, "/_test/fault", path="live-revision")
    fixture_call(host, "/_test/fault", path="overview-kpis")
    fixture_call(host, "/_test/live", later=5)
    fixture_call(host, "/_test/status/up")


@pytest.fixture
def host(overview_host):
    reset(overview_host)
    yield overview_host
    reset(overview_host)


def health(page: Page) -> Locator:
    return page.get_by_role("group", name="Service health", exact=True)


def release(page: Page) -> Locator:
    return page.get_by_role("group", name="Release", exact=True)


def attention(page: Page) -> Locator:
    return page.get_by_role("group", name="Needs attention", exact=True).first


def expect_states(page: Page, states: list[str]) -> None:
    expect(health(page).get_by_role("listitem").locator(".allegro-chip")).to_have_text(states)


def expect_items(page: Page, *texts: str) -> None:
    expect(attention(page).get_by_role("listitem")).to_contain_text(texts)


def expect_no_overflow(page: Page) -> None:
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )


def reads(context: BrowserContext, host: dict) -> int:
    """How often the live revision and the status were read."""
    return context.request.get(host["management"] + "/_test/overview-reads").json()["count"]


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
        expect(release(page)).to_contain_text(re.compile(r"R\d+ live"))
        if roles == "tester":
            expect(attention(page)).to_contain_text("Nothing needs attention.")
            for shown in (release(page), attention(page)):
                expect(shown.locator("a, button")).to_have_count(0)
        for width in (1440, 1000, 320):
            page.set_viewport_size({"width": width, "height": 900})
            expect(rows.nth(2)).to_be_visible()
            assert not rows.locator("strong, strong + span").evaluate_all(
                "texts => texts.filter(text => text.scrollWidth > text.clientWidth).length"
            )
            expect_no_overflow(page)
    finally:
        context.close()


def test_without_drafts_the_release_card_opens_releases(browser: Browser, host):
    context, page = signed_in(browser, host, roles="editor")
    try:
        expect(release(page)).to_contain_text(re.compile(r"R\d+ live"))
        link = release(page).get_by_role("link", name="Open Releases", exact=True)
        expect(link).to_be_visible()
        expect(release(page)).not_to_contain_text(re.compile("draft", re.IGNORECASE))
        link.click()
        expect(page.get_by_role("heading", name="Releases", exact=True, level=1)).to_be_visible()
    finally:
        context.close()


def test_neither_role_gets_no_access_and_starts_no_load(browser: Browser, host):
    context, page = signed_in(browser, host)
    try:
        expect_states(page, HEALTHY)
        before = reads(context, host)
        assert before >= 2
    finally:
        context.close()
    context, page = signed_in(browser, host, roles="none")
    sent: list[str] = []
    received: list[str] = []

    def listen(socket: WebSocket) -> None:
        socket.on("framesent", lambda message: sent.append(str(message)))
        socket.on("framereceived", lambda message: received.append(str(message)))

    page.on("websocket", listen)
    try:
        page.reload(wait_until="networkidle")
        expect(page.get_by_role("heading", name="No access")).to_be_visible()
        expect(health(page)).to_have_count(0)
        expect(page.get_by_text(LIVE)).to_have_count(0)
        # Another page in the same tab: its message follows every load that this one has started.
        page.evaluate(
            """() => {
                history.pushState(null, "", "/releases");
                dispatchEvent(new PopStateEvent("popstate"));
            }"""
        )
        wait_until(
            page,
            lambda: any('"path":"/releases"' in message for message in received),
            attempts=EXPECT_TIMEOUT_MS // 100,
        )
        assert not [message for message in sent if LOAD.search(message)]
        assert reads(context, host) == before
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
def test_cards_refresh_failure_and_retry_by_keyboard(browser: Browser, draft_host, theme):
    host = draft_host
    reset(host)
    unreachable, no_call = "1 community can't be reached", "No voice call yet"
    unavailable = "Some checks are unavailable."

    def follow(button: Locator, title: str) -> None:
        """Press the button, check the page it opens and come back."""
        tab_to(page, button, limit=80)
        expect_ring(page)
        page.keyboard.press("Enter")
        expect(page.get_by_role("heading", name=title, exact=True, level=1)).to_be_visible()
        if title == "Releases":
            expect(page.get_by_role("region", name="Ready to publish?", exact=True)).to_be_visible()
        page.get_by_role("link", name=re.compile("^Overview")).press("Enter")
        expect_items(page, unreachable, no_call)

    context, page = signed_in(browser, host, target="/channels")
    try:
        save(page, 47 if theme == "dark" else 49)
        page.clock.install()
        page.goto(host["ui"] + "/", wait_until="networkidle")
        if page.locator("html.dark").count() != (theme == "dark"):
            page.get_by_test_id("theme-toggle").click()
        expect_theme(page, theme)
        expect_states(page, HEALTHY)
        announced = health(page).locator("[role=status].allegro-sr-only")
        expect(announced).to_contain_text("Voice model: Healthy.")

        # The announcement ends the load of the cards.
        expect(release(page).get_by_role("status")).to_contain_text("R1 live. Draft R")
        expect(release(page)).to_contain_text(re.compile(r"Draft R\d+\s*1 change\s*1 warning"))
        expect_items(page, "alpha · In your draft", no_call)

        # A visible page reads the live revision each minute, but never the status. A hidden one
        # waits until it is visible again.
        before = reads(context, host)
        fixture_call(host, "/_test/fault", path="live-revision", fail=True)
        page.clock.fast_forward(61_000)
        expect(release(page).get_by_role("alert")).to_contain_text(UNREADABLE)
        expect_items(page, unreachable, no_call)
        fixture_call(host, "/_test/fault", path="live-revision", nothing=True)
        page.evaluate(HIDDEN, True)
        page.clock.fast_forward(61_000)
        expect(release(page).get_by_role("alert")).to_contain_text(UNREADABLE)
        page.evaluate(HIDDEN, False)
        expect(release(page)).to_contain_text("Nothing live")
        assert reads(context, host) == before + 2

        # A slow status hides only its own item, and its late answer removes the note.
        fixture_call(host, "/_test/status/voice-down")
        fixture_call(host, "/_test/fault", path="/v1/status", delay=6)
        tab_to(page, refresh(page), limit=80)
        expect_ring(page)
        page.keyboard.press("Enter")
        expect(refresh(page)).to_have_attribute("aria-busy", "true")
        expect(announced).to_be_empty()
        expect(attention(page)).to_contain_text(unavailable)
        expect_items(page, unreachable)
        expect(announced).to_contain_text("Voice model: Unreachable.", timeout=15000)
        expect(refresh(page)).to_be_focused()
        expect(attention(page)).not_to_contain_text(unavailable)
        expect_items(page, unreachable)

        fixture_call(host, "/_test/fault", path="/v1/status", fail=True)
        page.keyboard.press("Enter")
        expect(health(page).get_by_role("alert")).to_contain_text("Status unavailable")
        expect(health(page).get_by_role("listitem")).to_have_count(0)
        expect(refresh(page)).to_be_focused()
        expect(attention(page)).to_contain_text(unavailable)

        # Retry in either card reads the status again and keeps the focus in that card.
        tab_to(page, health(page).get_by_role("button", name="Retry", exact=True))
        fixture_call(host, "/_test/fault", path="/v1/status")
        page.keyboard.press("Enter")
        expect_states(page, ["Healthy", "Healthy", "Unreachable"])
        expect(health(page)).to_be_focused()
        fixture_call(host, "/_test/fault", path="/v1/status", fail=True)
        refresh(page).press("Enter")
        tab_to(page, attention(page).get_by_role("button", name="Retry", exact=True))
        reset(host)
        page.keyboard.press("Enter")
        expect_items(page, unreachable, no_call)
        expect(attention(page)).not_to_contain_text(unavailable)
        expect(attention(page)).to_be_focused()

        # Each button opens its page.
        follow(release(page).get_by_role("button", name="Review release"), "Releases")
        follow(attention(page).get_by_role("link", name="Fix: open Agent Studio"), "Agent Studio")
        follow(attention(page).get_by_role("link", name="Test: open Test Lab"), "Test Lab")
        page.set_viewport_size({"width": 320, "height": 900})
        expect(release(page).get_by_role("button", name="Review release")).to_be_visible()
        expect_no_overflow(page)
    finally:
        context.close()


def test_records_off_are_said_once_and_the_cards_return(browser: Browser, host):
    title = "Conversation figures aren't set up here"

    def expect_after_refresh(records_off: bool) -> None:
        """Change the runtime and pass every five seconds and minute, here and on the server."""
        fixture_call(host, "/_test/live", later=5, off=records_off)
        fixture_call(host, "/_test/overview-kpis", passed=60)
        fixture_call(host, "/_test/fault", path="overview-kpis", off=records_off)
        page.clock.fast_forward(61_000)
        expect(empty).to_have_count(int(records_off))
        expect(page.get_by_role("group", name="Time range")).to_have_count(int(not records_off))
        for name in ("Live now", "Resolved by agents", "Voice and text", "Audible latency, p95"):
            expect(page.get_by_role("group", name=name, exact=True)).to_have_count(
                int(not records_off)
            )
        expect(page.get_by_role("button", name="Retry")).to_have_count(0)
        expect(page.get_by_role("alert")).to_have_count(0)
        expect_states(page, HEALTHY)
        expect(release(page)).to_be_visible()
        expect(attention(page)).to_be_visible()

    context, page = signed_in(browser, host)
    empty = page.get_by_role("group", name=title, exact=True)
    try:
        page.clock.install()
        page.reload(wait_until="networkidle")
        page.get_by_role("group", name="Time range").get_by_role("button", name="24 h").focus()
        page.evaluate(LISTEN)
        expect_after_refresh(records_off=True)
        expect(empty).to_contain_text(
            "This environment doesn't record conversations. Ask the people who run it."
        )
        expect(main_text(page)).to_be_focused()
        expect_after_refresh(records_off=True)
        assert page.evaluate("window.said").count(title) == 1
        page.set_viewport_size({"width": 320, "height": 900})
        expect_no_overflow(page)
        refresh(page).focus()
        expect_after_refresh(records_off=False)
        expect(refresh(page)).to_be_focused()
    finally:
        reset(host)
        context.close()
