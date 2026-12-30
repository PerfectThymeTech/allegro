"""The Live now card and badge in a real browser: what they show, when they ask, how they fail."""

import json
import re
from datetime import UTC, datetime, timedelta

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from tests.browser.test_command_palette import wait_until
from tests.browser.test_frame import DISPLAY, signed_in
from tests.browser.test_theme import expect_theme, tab_to
from tests.conftest import EXPECT_TIMEOUT_MS, configuration_graph_document

pytestmark = pytest.mark.browser

ASK = "live_now_state.refresh"
UNAVAILABLE = "Live data unavailable"


@pytest.fixture(scope="module")
def live_host(editor_host_factory):
    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=("frame-one", "status-one"),
        mode="local",
        shell_v2=DISPLAY,
    ) as host:
        yield host


class Live:
    """One signed-in page, the messages it exchanges and a switch that holds back answers."""

    def __init__(self, browser: Browser, host: dict, target: str = "/"):
        self.host, self.sent, self.received, self.silent = host, [], [], False
        self.context, self.page = signed_in(browser, host, target=target)
        self.page.route_web_socket(re.compile("_event"), self._relay)
        # Only the steps of a test move the browser's clock, however slow the machine is.
        now = datetime.now(UTC)
        self.page.clock.install(time=now)
        self.page.clock.pause_at(now + timedelta(minutes=1))

    def _relay(self, socket):
        server = socket.connect_to_server()

        def send(message):
            self.sent.append(str(message))
            server.send(message)

        def receive(message):
            self.received.append(str(message))
            if not self.silent:
                socket.send(message)

        socket.on_message(send)
        server.on_message(receive)

    def runtime(self, **params) -> int:
        """Change what the runtime answers; return how often it was read."""
        # Past the server's five seconds, so that the next request starts a new read.
        answer = self.context.request.get(
            self.host["management"] + "/_test/live", params={"later": 5, **params}
        )
        assert answer.ok
        return answer.json()["reads"]

    def asked(self) -> int:
        return sum(ASK in message for message in self.sent)

    def expect_asked(self, count: int) -> None:
        """The latest request is from now, so an earlier one that wasn't due can't pass for it."""
        wait_until(self.page, lambda: self.asked() >= count, attempts=50)
        assert self.asked() == count
        latest = [message for message in self.sent if ASK in message][-1]
        asked = json.loads(latest[latest.index("[") :])[1]["payload"]["asked"]
        assert asked == self.page.evaluate("Date.now()")

    def hide(self, hidden: bool) -> None:
        self.page.evaluate(
            """hidden => {
                Object.defineProperty(document, "hidden", {configurable: true, get: () => hidden});
                document.dispatchEvent(new Event("visibilitychange"));
            }""",
            hidden,
        )


@pytest.fixture
def live(browser: Browser, live_host):
    # Far enough for the values of the last test to expire.
    opened = Live(browser, live_host)
    opened.runtime(running=0, later=30, fail="false")
    yield opened
    opened.context.close()


def card(page: Page) -> Locator:
    return page.get_by_role("group", name="Live now", exact=True)


def open_conversations(page: Page) -> Locator:
    return page.get_by_role("link", name="Open conversations", exact=True)


def overview_link(page: Page) -> Locator:
    return page.get_by_test_id("nav-overview")


def rows(page: Page) -> Locator:
    return card(page).get_by_role("list", name="Longest running").get_by_role("listitem")


def seconds(row: Locator) -> int:
    clock = re.search(r"(?:(\d+):)?(\d+):(\d\d)$", row.inner_text().strip())
    assert clock
    return int(clock[1] or 0) * 3600 + int(clock[2]) * 60 + int(clock[3])


def test_five_conversations_show_counts_and_the_three_longest(live):
    page = live.page
    live.runtime(running=5)
    page.reload()
    expect(card(page)).to_contain_text(re.compile(r"5\s*conversations in progress"))
    expect(card(page)).to_contain_text("3 voice · 2 text")
    expect(rows(page)).to_have_count(3)
    first, second, third = (rows(page).nth(index) for index in range(3))
    expect(first).to_contain_text(re.compile(r"1:01:4\d$"))
    expect(second).to_contain_text(re.compile(r"Text\s*Unknown agent\s*Default"))
    expect(first).to_contain_text("Voice")
    expect(first).not_to_contain_text("Unknown")
    expect(card(page).locator("[aria-live], [role=status], [role=alert]")).to_have_count(0)

    # The clock counts in the browser: no request in between.
    after, asked = seconds(third) + 3, live.asked()
    page.clock.run_for(3000)
    expect(third).to_contain_text(re.compile(rf"{after // 60}:{after % 60:02}$"))
    assert live.asked() == asked

    # A new time range changes the cards after this one and leaves its timer and rows alone.
    page.get_by_role("group", name="Time range").get_by_role("button", name="7 days").click()
    expect(page.get_by_role("main")).to_match_aria_snapshot("""
        - group "Live now":
          - list "Longest running"
        - group "Conversations, last 7 days": /45/
        - group "Resolved by agents": /85%/
        - group "Service health"
    """)
    assert live.asked() == asked
    page.clock.run_for(2100)
    live.expect_asked(asked + 1)

    received = "".join(live.received)
    assert "Unknown agent" in received
    community = configuration_graph_document()["communities"][0]["communityId"]
    for hidden in ("conversation-hidden", "agent-removed", f'"{community}"'):
        assert hidden not in received


def test_nothing_running_and_a_new_conversation(live):
    page = live.page
    page.reload()
    expect(card(page)).to_contain_text(re.compile(r"0\s*No conversations right now\."))
    expect(rows(page)).to_have_count(0)
    tab_to(page, open_conversations(page))
    page.keyboard.press("Enter")
    expect(page).to_have_url(re.compile(r"/conversations/?$"))
    expect(page.get_by_role("heading", name="Conversations", exact=True)).to_be_visible()
    overview_link(page).click()
    expect(card(page)).to_contain_text("No conversations right now.")
    live.runtime(running=1)
    page.clock.fast_forward(5100)
    expect(card(page)).to_contain_text(re.compile(r"1\s*conversation in progress"))


def test_a_hidden_tab_does_not_ask(live):
    page = live.page
    page.reload()
    expect(card(page)).to_contain_text("No conversations")
    asked = live.asked()
    page.clock.fast_forward(5100)
    live.expect_asked(asked + 1)
    live.hide(True)
    for _ in range(3):
        page.clock.fast_forward(10_000)
    # A request from the hidden time is older than the one that follows it.
    page.clock.fast_forward(1000)
    live.runtime(running=2)
    live.hide(False)
    live.expect_asked(asked + 2)
    expect(card(page)).to_contain_text(re.compile(r"2\s*conversations in progress"))
    assert live.asked() == asked + 2


def test_answers_that_never_arrive_expire_in_the_browser(live):
    page = live.page
    live.runtime(running=2)
    page.reload()
    expect(rows(page)).to_have_count(2)
    live.silent = True
    page.clock.fast_forward(20_000)
    expect(rows(page)).to_have_count(2)
    page.clock.fast_forward(11_000)
    expect(card(page)).to_contain_text(UNAVAILABLE)
    expect(rows(page)).to_have_count(0)
    # The badge agrees with the card here, although it lasts longer on other pages.
    expect(overview_link(page)).not_to_have_accessible_name(re.compile("live"), timeout=2000)


def test_values_that_expire_between_two_requests_are_unavailable(live):
    page = live.page
    live.runtime(running=2)
    page.reload()
    expect(rows(page)).to_have_count(2)
    asked = live.asked()
    live.runtime(fail="true", later=26)
    page.clock.fast_forward(5100)
    live.expect_asked(asked + 1)
    # 26 seconds old now, and the next request is 5.1 seconds away.
    page.clock.run_for(3000)
    expect(rows(page)).to_have_count(2)
    page.clock.run_for(2000)
    expect(card(page)).to_contain_text(UNAVAILABLE)
    assert live.asked() == asked + 1


def test_the_sidebar_shows_the_live_count_on_other_pages(browser: Browser, live_host):
    live = Live(browser, live_host, target="/releases")
    page, link = live.page, overview_link(live.page)
    try:
        live.runtime(running=3, later=30, fail="false")
        page.reload()
        expect(link).to_have_accessible_name("Overview, 3 live")
        expect(card(page)).to_have_count(0)

        asked = live.asked()
        live.runtime(running=1)
        page.clock.fast_forward(20_000)
        page.clock.fast_forward(10_200)
        live.expect_asked(asked + 1)
        expect(link).to_have_accessible_name("Overview, 1 live")

        live.runtime(running=0)
        page.clock.fast_forward(30_200)
        expect(link).not_to_have_accessible_name(re.compile("live"))

        live.runtime(running=3)
        page.clock.fast_forward(30_200)
        expect(link).to_have_accessible_name("Overview, 3 live")
        live.runtime(fail="true", later=30)
        page.clock.fast_forward(30_200)
        expect(link).not_to_have_accessible_name(re.compile("live"))
    finally:
        live.context.close()


def test_the_badge_expires_in_the_browser_after_40_seconds(browser: Browser, live_host):
    live = Live(browser, live_host, target="/releases")
    page, link = live.page, overview_link(live.page)
    try:
        live.runtime(running=3, later=30, fail="false")
        page.reload()
        expect(link).to_have_accessible_name("Overview, 3 live")
        live.silent = True
        page.clock.fast_forward(35_000)
        expect(link).to_have_accessible_name("Overview, 3 live")
        page.clock.fast_forward(6_000)
        expect(link).not_to_have_accessible_name(re.compile("live"))
    finally:
        live.context.close()


@pytest.mark.parametrize(("theme", "width"), [("dark", 1440), ("light", 320)])
def test_failure_expiry_and_retry_by_keyboard(live, theme, width):
    page = live.page
    page.set_viewport_size({"width": width, "height": 900})
    page.emulate_media(reduced_motion="reduce")
    live.runtime(running=5)
    page.reload()
    if page.locator("html.dark").count() != (theme == "dark"):
        page.get_by_test_id("theme-toggle").click()
    expect_theme(page, theme)
    expect(rows(page)).to_have_count(3)
    # On a tablet the rows follow the counts, although both would fit side by side.
    page.set_viewport_size({"width": 700, "height": 900})
    counts = card(page).get_by_text(re.compile(r"^\d+ voice · \d+ text$")).bounding_box()
    first = rows(page).first.bounding_box()
    assert counts and first and first["y"] >= counts["y"] + counts["height"]
    page.set_viewport_size({"width": width, "height": 900})
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )

    # The last values stay for less than 30 seconds, then only Retry is left.
    live.runtime(fail="true", later=15)
    asked = live.asked()
    page.clock.fast_forward(5100)
    live.expect_asked(asked + 1)
    expect(rows(page)).to_have_count(3)
    live.runtime(fail="true", later=15)
    page.clock.fast_forward(5100)
    expect(card(page)).to_contain_text(UNAVAILABLE)
    expect(rows(page)).to_have_count(0)
    expect(page.get_by_role("group", name="Service health", exact=True)).to_contain_text("Healthy")

    live.runtime(fail="false")
    tab_to(page, open_conversations(page))
    tab_to(page, card(page).get_by_role("button", name="Retry", exact=True))
    page.keyboard.press("Enter")
    expect(rows(page)).to_have_count(3)
    expect(card(page)).to_be_focused()


def test_the_legacy_shell_has_no_card_and_does_not_ask(browser: Browser, editor_host_factory):
    with editor_host_factory(
        graph=configuration_graph_document(), identities=("frame-one", "status-one"), mode="local"
    ) as host:
        live = Live(browser, host)
        try:
            live.page.reload()
            expect(live.page.get_by_role("main")).to_be_visible()
            wait_until(live.page, lambda: bool(live.received))
            live.page.clock.fast_forward(31_000)
            expect(card(live.page)).to_have_count(0)
            navigation = live.page.get_by_role("navigation", name="Main")
            expect(navigation).not_to_contain_text("live")
            # The page sends its messages in order, so a request would come before this one.
            navigation.get_by_role("link", name="Status", exact=True).click()
            wait_until(
                live.page,
                lambda: any('"/status"' in message for message in live.sent),
                attempts=EXPECT_TIMEOUT_MS // 100,
            )
            assert live.asked() == 0
            assert live.runtime() == 0
        finally:
            live.context.close()
