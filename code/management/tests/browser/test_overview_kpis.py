"""The Overview's time range and its cards in a real browser, by keyboard in both themes."""

import re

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
        for _ in range(50):
            if reads() >= count:
                break
            page.wait_for_timeout(100)
        assert reads() == count

    # A new host clock outdates what the other theme's run left behind.
    fixture_call(host, "/_test/overview-kpis", passed=60, running=0)
    fixture_call(host, "/_test/fault", path="overview-kpis")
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
        fixture_call(host, "/_test/fault", path="overview-kpis")

        # The choice survives another page.
        page.get_by_role("link", name="Releases", exact=True).press("Enter")
        expect(page.get_by_role("heading", name="Releases", exact=True, level=1)).to_be_visible()
        page.get_by_role("link", name=re.compile("^Overview")).press("Enter")
        expect(hour).to_contain_text("vs. previous hour")

        # A visible page refreshes silently, shows a new conversation and drops the old text. A
        # hidden one waits.
        expect(hour.get_by_text("6", exact=True)).to_be_visible()
        before = reads()
        fixture_call(host, "/_test/overview-kpis", passed=60, running=1)
        page.clock.fast_forward(61_000)
        expect_reads(before + 2)
        expect(hour.get_by_text("7", exact=True)).to_be_visible()
        expect(hour).to_contain_text(re.compile(r"up 17%\s*vs\. previous hour"))
        expect(announced).to_have_count(0)
        page.evaluate(HIDDEN, True)
        fixture_call(host, "/_test/overview-kpis", passed=60)
        page.clock.fast_forward(61_000)
        page.wait_for_timeout(500)
        assert reads() == before + 2
        page.evaluate(HIDDEN, False)
        expect_reads(before + 4)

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
        expect(waits).to_contain_text("No earlier data")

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

        page.set_viewport_size({"width": 320, "height": 900})
        expect(week).to_be_visible()
        assert page.evaluate(
            "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
        )
    finally:
        context.close()
