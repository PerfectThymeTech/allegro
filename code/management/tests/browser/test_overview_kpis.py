"""The Overview's time range and its cards in a real browser, by keyboard in both themes."""

import re
import time

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from tests.browser.test_frame import DISPLAY, signed_in
from tests.browser.test_status_page import fixture_call
from tests.browser.test_theme import expect_theme, tab_to

pytestmark = pytest.mark.browser

HIDDEN = """hidden => {
    Object.defineProperty(document, "hidden", {configurable: true, get: () => hidden});
    document.dispatchEvent(new Event("visibilitychange"));
}"""


@pytest.fixture(scope="module")
def host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=("frame-one", "status-one"),
        mode="local",
        shell_v2=DISPLAY,
    ) as host:
        yield host


def card(page: Page, name: str) -> Locator:
    return page.get_by_role("group", name=name, exact=True)


def choice(page: Page, name: str) -> Locator:
    return page.get_by_role("group", name="Time range").get_by_role("button", name=name, exact=True)


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_keyboard_journey_over_ranges_refresh_failure_and_retry(browser: Browser, host, theme):
    def reads() -> int:
        response = context.request.get(host["management"] + "/_test/overview-kpis")
        return response.json()["reads"]

    def expect_reads(count: int) -> None:
        """Wait for the count itself where the page shows nothing new."""
        deadline = time.monotonic() + 10
        while reads() < count and time.monotonic() < deadline:
            pass
        assert reads() == count

    def expect_cards(chart: str, *shares: str) -> None:
        expect(traffic.get_by_role("img", name=chart)).to_be_visible()
        expect(routing.get_by_role("listitem")).to_have_text(shares)

    def expect_no_overflow() -> None:
        assert page.evaluate(
            "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
        )

    # A new host clock outdates what the other theme's run left behind.
    fixture_call(host, "/_test/overview-kpis", passed=60, running=0)
    fixture_call(host, "/_test/fault", path="overview-kpis")
    fixture_call(host, "/_test/fault", path="overview-names")
    context, page = signed_in(browser, host)
    try:
        page.clock.install()
        page.reload(wait_until="networkidle")
        if page.locator("html.dark").count() != (theme == "dark"):
            page.get_by_test_id("theme-toggle").click()
        expect_theme(page, theme)
        today, resolved = card(page, "Conversations today"), card(page, "Resolved by agents")
        announced = page.locator("[role=status].allegro-sr-only").filter(has_text="Resolved by")
        expect(choice(page, "24 h")).to_have_attribute("aria-pressed", "true")
        expect(today).to_contain_text("34")
        expect(today).to_contain_text(re.compile(r"up 10%\s*vs\. yesterday"))
        expect(today.get_by_role("img")).to_have_attribute(
            "aria-label", "Per hour: first 2, last 14, lowest 0, highest 14"
        )
        expect(resolved).to_contain_text("77%")
        expect(resolved).to_contain_text(re.compile(r"down 6 pts, worse\s*vs\. yesterday"))
        expect(announced).to_contain_text("Conversations today: 34, up 10% vs. yesterday.")
        traffic, routing = card(page, "Voice and text"), card(page, "Where calls go")
        routed = page.locator("[role=status].allegro-sr-only").filter(has_text="Voice and text")
        expect(
            page.get_by_text("Conversations per hour, today (UTC) · times in UTC")
        ).to_be_visible()
        expect_cards(
            "34 conversations: 25 voice, 9 text. Peak 14 at 12:00.",
            "alpha 50%",
            "beta 23%",
            "Other communities 6%",
            "Ended at routing 21%",
        )
        expect(traffic.get_by_text("peak 14 at 12:00", exact=True)).to_be_visible()
        labels = [traffic.get_by_text(count, exact=True).bounding_box() for count in ("16", "8")]
        assert labels[0]["height"] == labels[1]["height"], "a longer label must not wrap"
        expect(routed).to_have_text(
            "Voice and text: peak 14 at 12:00. Where calls go: most to alpha, 50%."
        )

        waits = card(page, "Audible latency, p95")
        expect(waits.get_by_text("1.9 s", exact=True)).to_be_visible()
        expect(waits).to_contain_text(re.compile(r"down 0\.3 s, better\s*vs\. yesterday"))
        expect(waits.get_by_role("listitem")).to_have_text(
            ["p50 1.2 s", "p95 1.9 s", "p99 2.6 s · above target"]
        )
        expect(announced).to_contain_text(
            "Audible latency, p95: 1.9 s, down 0.3 s, better vs. yesterday."
        )

        # A new range hides the old figures at once and is announced with its result.
        fixture_call(host, "/_test/fault", path="overview-kpis", delay=1)
        tab_to(page, choice(page, "1 h"))
        page.keyboard.press("Enter")
        hour = card(page, "Conversations, last hour")
        expect(hour).to_be_visible()
        expect(hour).not_to_contain_text("vs.")
        expect(resolved).not_to_contain_text("%")
        expect(waits.get_by_role("listitem")).to_have_count(0)
        expect(traffic.get_by_role("img")).to_have_count(0)
        expect(routing.get_by_role("listitem")).to_have_count(0)
        expect(hour.get_by_text("6", exact=True)).to_be_visible()
        expect(hour).to_contain_text(re.compile(r"No change\s*vs\. previous hour"))
        expect(resolved.get_by_text("75%", exact=True)).to_be_visible()
        expect(resolved).to_contain_text(re.compile(r"up 25 pts, better\s*vs\. previous hour"))
        expect(choice(page, "1 h")).to_be_focused()
        expect(choice(page, "1 h")).to_have_attribute("aria-pressed", "true")
        expect(announced).to_contain_text("Conversations, last hour: 6, No change")
        expect(waits).to_contain_text(re.compile(r"up 0\.3 s, worse\s*vs\. previous hour"))
        expect(waits.get_by_role("listitem")).to_have_text(
            [
                "p50 1.3 s",
                "p95 2.2 s · above target",
                "p99 — · needs at least 100 voice turns",
            ]
        )
        expect(
            page.get_by_text("Conversations per 5 minutes, last hour · times in UTC")
        ).to_be_visible()
        expect_cards(
            "6 conversations: 5 voice, 1 text. Peak 3 at 11:50.",
            "alpha 50%",
            "beta 17%",
            "Other communities 17%",
            "Ended at routing 16%",
        )
        fixture_call(host, "/_test/fault", path="overview-kpis")

        # The choice survives another page.
        page.get_by_role("link", name="Releases", exact=True).press("Enter")
        expect(page.get_by_role("heading", name="Releases", exact=True, level=1)).to_be_visible()
        page.get_by_role("link", name=re.compile("^Overview")).press("Enter")
        expect(hour).to_contain_text("vs. previous hour")

        # A visible page refreshes silently, shows a new conversation and drops the old text. A
        # hidden one waits.
        expect(hour.get_by_text("6", exact=True)).to_be_visible()
        table = traffic.get_by_role("table", name="Voice and text")
        tab_to(page, traffic.locator("summary", has_text="Show data"))
        page.keyboard.press("Enter")
        expect(table.get_by_role("row", name="11:55 0 0 0", exact=True)).to_be_visible()
        before = reads()
        fixture_call(host, "/_test/overview-kpis", passed=60, running=1)
        page.clock.fast_forward(61_000)
        expect(hour.get_by_text("7", exact=True)).to_be_visible()
        expect(table.get_by_role("row", name="11:55 1 0 1", exact=True)).to_be_visible()
        assert reads() == before + 2
        expect(hour).to_contain_text(re.compile(r"up 17%\s*vs\. previous hour"))
        expect(announced).to_have_count(0)
        expect(routed).to_have_count(0)

        # Ranges are read in turn, so a refresh of the hidden page would be counted by then.
        page.evaluate(HIDDEN, True)
        fixture_call(host, "/_test/overview-kpis", passed=60)
        page.clock.fast_forward(61_000)
        tab_to(page, choice(page, "24 h"))
        page.keyboard.press("Enter")
        expect(today.get_by_text("34", exact=True)).to_be_visible()
        assert reads() == before + 4
        fixture_call(host, "/_test/overview-kpis", passed=60)
        page.clock.fast_forward(61_000)
        page.evaluate(HIDDEN, False)
        expect_reads(before + 6)

        # Without the names only the shares are missing. Retry uses the totals that were read.
        fixture_call(host, "/_test/fault", path="overview-names", fail=True)
        page.clock.fast_forward(61_000)
        expect(routing.get_by_role("alert")).to_contain_text("Routing data unavailable")
        expect(routing).not_to_contain_text("%")
        expect(traffic.get_by_role("img")).to_be_visible()
        tab_to(page, routing.get_by_role("button", name="Retry", exact=True))
        fixture_call(host, "/_test/fault", path="overview-names")
        page.keyboard.press("Enter")
        expect(routing.get_by_role("listitem")).to_have_count(4)
        expect(routing).to_be_focused()
        assert reads() == before + 6

        # A failure leaves no figures and says so once per card. The focus stays on Retry while a
        # refresh fails, and in the card when a refresh or Retry succeeds.
        fixture_call(host, "/_test/fault", path="overview-kpis", fail=True)
        tab_to(page, choice(page, "7 days"))
        page.keyboard.press("Enter")
        week = card(page, "Conversations, last 7 days")
        for shown in (week, resolved):
            expect(shown.get_by_role("alert")).to_contain_text("Metrics unavailable")
            expect(shown).not_to_contain_text(re.compile(r"[0-9]+%|vs\.|—"))
        expect(waits.get_by_role("alert")).to_contain_text("Latency data unavailable")
        expect(waits).not_to_contain_text(re.compile(r"[0-9] s|vs\."))
        expect(traffic.get_by_role("alert")).to_contain_text("Traffic data unavailable")
        expect(traffic.get_by_role("img")).to_have_count(0)
        expect(routing.get_by_role("alert")).to_contain_text("Routing data unavailable")
        expect(routing.get_by_role("listitem")).to_have_count(0)
        expect(card(page, "Service health").get_by_role("listitem")).to_have_count(3)
        retry = resolved.get_by_role("button", name="Retry", exact=True)
        tab_to(page, retry)
        failed = reads()
        page.clock.fast_forward(61_000)
        expect_reads(failed + 2)
        expect(retry).to_be_focused()
        fixture_call(host, "/_test/fault", path="overview-kpis")
        page.clock.fast_forward(61_000)
        expect(week.get_by_text("45", exact=True)).to_be_visible()
        expect(week).to_contain_text(re.compile(r"down 10%\s*vs\. previous 7 days"))
        expect(resolved.get_by_text("85%", exact=True)).to_be_visible()
        expect(resolved).to_contain_text(re.compile(r"up 5 pts, better\s*vs\. previous 7 days"))
        expect(resolved).to_be_focused()
        expect(waits.get_by_text("2.3 s", exact=True)).to_be_visible()
        expect(waits).to_contain_text("No earlier data")
        expect(waits.get_by_role("listitem")).to_have_text(
            ["p50 1.4 s", "p95 2.3 s · above target", "p99 3.1 s · above target"]
        )

        # Without the waits only their card fails. Retry reads again once the result is outdated.
        fixture_call(host, "/_test/fault", path="overview-kpis", no_waits=True)
        fixture_call(host, "/_test/overview-kpis", passed=60)
        page.clock.fast_forward(61_000)
        expect(waits.get_by_role("alert")).to_contain_text("Latency data unavailable")
        expect(week.get_by_text("45", exact=True)).to_be_visible()
        tab_to(page, waits.get_by_role("button", name="Retry", exact=True))
        fixture_call(host, "/_test/fault", path="overview-kpis")
        fixture_call(host, "/_test/overview-kpis", passed=60)
        page.keyboard.press("Enter")
        expect(waits.get_by_role("listitem")).to_have_count(3)
        expect(waits).to_be_focused()
        expect(page.get_by_text("Conversations per day, last 7 days (UTC)")).to_be_visible()
        page.set_viewport_size({"width": 320, "height": 900})
        expect_cards(
            "45 conversations: 32 voice, 13 text. Peak 10 on 25",
            "alpha 49%",
            "beta 25%",
            "Other communities 13%",
            "Ended at routing 13%",
        )
        expect_no_overflow()

        fixture_call(host, "/_test/fault", path="overview-kpis", fail=True)
        fixture_call(host, "/_test/overview-kpis", passed=60)
        page.clock.fast_forward(61_000)
        tab_to(page, week.get_by_role("button", name="Retry", exact=True))
        fixture_call(host, "/_test/fault", path="overview-kpis", nothing=True)
        page.keyboard.press("Enter")
        expect(week).to_contain_text("No conversations in this period")
        expect(week).to_be_focused()
        expect(resolved).to_contain_text("—")
        expect(week.get_by_role("img")).to_have_count(0)
        expect(waits).to_contain_text("No voice calls in this period")
        expect(traffic).to_contain_text("No conversations in this period")
        expect(routing).to_contain_text("No routed conversations in this period")
        expect_no_overflow()
    finally:
        context.close()
