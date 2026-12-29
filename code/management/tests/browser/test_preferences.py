"""Theme, time zone and density in the v2 account menu, and what they change on the pages."""

import re
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from tests.browser.test_configuration_editor import api_client, publish_graph
from tests.browser.test_frame import DISPLAY
from tests.browser.test_releases import check_axe
from tests.browser.test_studio import node
from tests.browser.test_theme import SWITCH, expect_theme, tab_to

pytestmark = pytest.mark.browser

DENIED = """Object.defineProperty(window, "localStorage", {
    configurable: true, get() { throw new DOMException("denied", "SecurityError"); }
});"""
FULL = """Storage.prototype.setItem = () => {
    throw new DOMException("full", "QuotaExceededError");
};"""
# The choices on `<html>` after parsing, before the page's own scripts run.
FIRST_PAINT = """document.addEventListener("readystatechange", () => {
    if (document.readyState === "interactive")
        window.__first = {...document.documentElement.dataset,
                          theme: document.documentElement.className};
});"""


@pytest.fixture(scope="module")
def host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=("frame-one",),
        mode="local",
        shell_v2=DISPLAY,
    ) as host:
        yield host


@contextmanager
def console(
    browser: Browser,
    host: dict,
    route: str = "/conversations",
    *,
    stored: dict[str, str] | None = None,
    script: str = "",
    session_seconds: int = 900,
    **options,
) -> Iterator[Page]:
    entries = [{"name": name, "value": value} for name, value in (stored or {}).items()]
    with browser.new_context(
        **{"timezone_id": "Europe/Stockholm", "color_scheme": "light", **options},
        ignore_https_errors=True,
        storage_state={"cookies": [], "origins": [{"origin": host["ui"], "localStorage": entries}]},
    ) as context:
        if script:
            context.add_init_script(script)
        query = {
            "roles": "editor+tester",
            "target": route,
            "session_seconds": str(session_seconds),
        }
        login = host["management"] + "/_test/login/frame-one"
        assert context.request.get(login, params=query).ok
        page = context.new_page()
        page.goto(host["ui"] + route, wait_until="networkidle")
        yield page


def choice(page: Page, group: str, name: str) -> Locator:
    return page.get_by_role("group", name=group, exact=True).get_by_role("menuitemradio", name=name)


def open_menu(page: Page) -> None:
    page.get_by_role("button", name="Account menu").press("Enter")
    expect(page.get_by_role("menu")).to_be_visible()


def expect_choices(page: Page, theme: str, zone: str, density: str) -> None:
    open_menu(page)
    for group, name in (("Theme", theme), ("Time zone", zone), ("Density", density)):
        expect(choice(page, group, name)).to_be_checked()
        expect(
            page.get_by_role("group", name=group).get_by_role("menuitemradio", checked=True)
        ).to_have_count(1)
    page.keyboard.press("Escape")


def find_zone(page: Page, text: str) -> Locator:
    """Open the zone list from the open menu and search it."""
    choice(page, "Time zone", "Choose from list").press("Enter")
    dialog = page.get_by_role("dialog", name="Time zone")
    expect(dialog.get_by_role("combobox", name="Search")).to_be_focused()
    page.keyboard.type(text)
    return dialog


def test_choices_survive_a_reload_and_never_reach_the_server(browser: Browser, host):
    sent: list[str] = []
    with console(browser, host, script=FIRST_PAINT) as page:
        page.on("request", lambda item: sent.append(f"{item.url} {item.post_data} {item.headers}"))
        page.on(
            "websocket",
            lambda socket: socket.on("framesent", lambda payload: sent.append(str(payload))),
        )
        page.reload(wait_until="networkidle")
        expect_choices(page, "Match system", "Browser", "Comfortable")
        search = page.get_by_role("textbox", name="Search agent, tool or id")
        search.fill("not sent yet")
        open_menu(page)
        choice(page, "Theme", "Dark").click()
        expect_theme(page, "dark")
        choice(page, "Density", "Compact").click()
        expect(page.locator("html")).to_have_attribute("data-density", "compact")
        find_zone(page, "kolk")
        page.keyboard.press("Enter")
        expect(page.locator("html")).to_have_attribute("data-time-zone", "Asia/Kolkata")
        expect(search).to_have_value("not sent yet")

        page.reload(wait_until="networkidle")
        first = page.evaluate("window.__first")
        assert (first["timeZone"], first["density"]) == ("Asia/Kolkata", "compact")
        assert "dark" in first["theme"].split()
        expect_choices(page, "Dark", "Asia/Kolkata", "Compact")
        assert any("/_event" in item for item in sent)
        assert not [item for item in sent if "Kolkata" in item]


def test_a_damaged_entry_falls_back_alone(browser: Browser, host):
    stored = {
        "theme": "purple rain",
        "last_compiled_theme": "system",
        "caller-time-zone": "Mars/Base",
        "caller-density": "compact",
    }
    with console(browser, host, stored=stored, script=FIRST_PAINT, color_scheme="dark") as page:
        assert "timeZone" not in page.evaluate("window.__first")
        assert page.evaluate("window.__first.theme.split(' ').includes('dark')")
        expect_choices(page, "Match system", "Browser", "Compact")


@pytest.mark.parametrize("script", [DENIED, FULL], ids=["denied", "full"])
def test_without_usable_storage_a_choice_lasts_until_the_reload(browser: Browser, host, script):
    stored = {
        "theme": "dark",
        "last_compiled_theme": "system",
        "caller-time-zone": "UTC",
        "caller-density": "compact",
    }
    # A full storage can still be read; a denied one can't.
    before = (
        ("Dark", "UTC", "Compact") if script == FULL else ("Match system", "Browser", "Comfortable")
    )
    with console(browser, host, stored=stored, script=script) as page:
        expect_choices(page, *before)
        open_menu(page)
        for group, name in (("Theme", "Light"), ("Time zone", "Browser"), ("Density", "Comfort")):
            choice(page, group, name).click()
        page.keyboard.press("Escape")
        expect_theme(page, "light")
        expect_choices(page, "Light", "Browser", "Comfortable")
        page.reload(wait_until="networkidle")
        expect_choices(page, *before)


def test_the_menu_follows_the_system_and_the_top_bar_button(browser: Browser, host):
    with console(browser, host) as page:
        page.emulate_media(color_scheme="dark")
        expect_theme(page, "dark")
        page.get_by_role("button", name=SWITCH["dark"]).click()
        expect_theme(page, "light")
        expect_choices(page, "Light", "Browser", "Comfortable")
        open_menu(page)
        choice(page, "Theme", "Match system").click()
        expect_theme(page, "dark")


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_keyboard_journey_through_the_three_choices(browser: Browser, host, theme):
    with console(browser, host, "/", viewport={"width": 320, "height": 480}) as page:
        page.keyboard.press("Tab")
        menu = page.get_by_role("button", name="Menu", exact=True)
        tab_to(page, menu)
        page.keyboard.press("Enter")
        account = page.get_by_role("button", name="Account menu")
        tab_to(page, account, limit=60)
        page.keyboard.press("Enter")
        focused = page.locator("[role^=menuitem]:focus")

        def pick(group: str, name: str) -> None:
            target = choice(page, group, name)
            for _ in range(12):
                if target.evaluate("element => element === document.activeElement"):
                    break
                current = focused.inner_text()
                page.keyboard.press("ArrowDown")
                expect(focused).not_to_have_text(current)
            expect(target).to_be_in_viewport(ratio=1)
            page.keyboard.press("Enter")

        expect(focused).to_have_text("Light")
        pick("Theme", theme.capitalize())
        expect_theme(page, theme)
        expect(focused).to_be_checked()
        check_axe(page, "[role=menu]")
        pick("Density", "Compact")
        expect(focused).to_be_checked()
        page.keyboard.press("Home")
        expect(focused).to_have_text("Light")

        pick("Time zone", "Choose from list")
        dialog = page.get_by_role("dialog", name="Time zone")
        search = dialog.get_by_role("combobox", name="Search")
        expect(search).to_be_focused()
        page.keyboard.type("nowhere")
        expect(dialog.get_by_role("status")).to_have_text("No matching time zone")
        check_axe(page, "[role=dialog]")
        search.fill("")
        page.keyboard.type("new york")
        expect(dialog.get_by_role("status")).to_have_text("1 time zone")
        expect(dialog.get_by_role("option", selected=True)).to_have_text("America/New York")
        check_axe(page, "[role=dialog]")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.keyboard.press("Enter")
        expect(dialog).to_have_count(0)
        expect(account).to_be_focused()
        expect_choices(page, theme.capitalize(), "America/New York", "Compact")


def test_a_new_zone_changes_every_time_on_an_open_page(browser: Browser, host):
    with console(browser, host) as page:
        table = page.get_by_role("grid", name="Conversations")
        times = table.locator("tbody time")
        expect(table).to_contain_text("Started · Europe/Stockholm")
        utc = times.evaluate_all("items => items.map(item => item.dateTime.slice(11, 16))")
        assert utc

        def shifted(minutes: int) -> list[re.Pattern[str]]:
            clocks = [divmod((int(t[:2]) * 60 + int(t[3:]) + minutes) % 1440, 60) for t in utc]
            return [re.compile(f"{hour:02}:{minute:02}$") for hour, minute in clocks]

        expect(times).to_have_text(shifted(60))
        open_menu(page)
        find_zone(page, "kolk")
        page.keyboard.press("Enter")
        expect(table).to_contain_text("Started · Asia/Kolkata")
        expect(times).to_have_text(shifted(330))


def test_the_overview_chart_follows_the_zone_and_keeps_utc_days(browser: Browser, host):
    with console(browser, host, "/", stored={"caller-time-zone": "Asia/Kolkata"}) as page:
        traffic = page.get_by_role("group", name="Voice and text", exact=True)
        subtitle = page.get_by_text("Conversations per hour, today (UTC) · times in Asia/Kolkata")
        expect(subtitle).to_be_visible()
        chart = traffic.get_by_role("img", name="Peak 14 at 17:30.")
        expect(chart).to_be_visible()
        # The day starts at 00:00 UTC, which is half past five.
        expect(chart).to_contain_text("05:30")
        expect(traffic.get_by_text("peak 14 at 17:30", exact=True)).to_be_visible()
        traffic.get_by_text("Show data").click()
        expect(traffic.get_by_role("row", name=re.compile("^17:30 "))).to_be_visible()

        open_menu(page)
        choice(page, "Time zone", "UTC").click()
        page.keyboard.press("Escape")
        expect(traffic.get_by_role("img", name="Peak 14 at 12:00.")).to_be_visible()
        expect(traffic.get_by_role("row", name=re.compile("^12:00 "))).to_be_visible()
        page.get_by_role("button", name="7 days").click()
        # Whole UTC days name no zone.
        expect(
            page.get_by_text("Conversations per day, last 7 days (UTC)", exact=True)
        ).to_be_visible()


def test_compact_shows_more_rows_of_the_same_size(browser: Browser, host):
    with console(browser, host) as page:
        row = page.get_by_role("grid", name="Conversations").locator("tbody tr").first
        cell = row.locator("td").first

        def measure() -> tuple[dict, dict]:
            box = row.bounding_box()
            assert box
            return box, cell.evaluate(
                "cell => { const {fontSize, paddingLeft} = getComputedStyle(cell);"
                " return {fontSize, paddingLeft}; }"
            )

        roomy, text = measure()
        open_menu(page)
        choice(page, "Density", "Compact").click()
        page.keyboard.press("Escape")
        dense, dense_text = measure()
        assert dense["height"] < roomy["height"]
        assert dense["y"] < roomy["y"], "the space above the table shrinks too"
        assert (dense["width"], dense_text) == (roomy["width"], text)


# The controls that a page shows, without links inside a text.
CONTROLS = """
    const shown = item => item.checkVisibility({visibilityProperty: true, opacityProperty: true})
        && !item.closest(".allegro-sr-only, [aria-hidden=true]");
    const name = item => `${item.tagName} ${item.getAttribute("aria-label") || item.innerText}`;
    const isControl = item => item.matches("button, a[href], input, select, textarea")
        && getComputedStyle(item).display !== "inline" && item.offsetWidth > 1;
"""
# Controls that overlap or are smaller than 24 px, and boxes that cut off their content.
PROBLEMS = (
    """() => {"""
    + CONTROLS
    + """
    const all = [...document.querySelectorAll(".caller-topbar *, main *")]
        .filter(item => shown(item) && !item.closest(".react-flow"));
    const controls = all.filter(isControl);
    const found = [];
    controls.forEach((item, index) => {
        const a = item.getBoundingClientRect();
        if (Math.min(a.width, a.height) < 23.9 && !item.closest("label"))
            found.push(`small: ${name(item)} ${a.width}x${a.height}`);
        for (const other of controls.slice(index + 1)) {
            const b = other.getBoundingClientRect();
            if (!item.contains(other) && item.closest("main") === other.closest("main")
                && Math.min(a.right, b.right) - Math.max(a.left, b.left) > 0.5
                && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 0.5)
                found.push(`overlap: ${name(item)} / ${name(other)}`);
        }
    });
    for (const item of all)
        if (["hidden", "clip"].includes(getComputedStyle(item).overflowY)
            && item.clientHeight > 1 && item.scrollHeight > item.clientHeight + 1)
            found.push(`cut off: ${name(item)}`);
    if (document.documentElement.scrollWidth > innerWidth) found.push("wider than the window");
    return found;
}"""
)


# What a page shows once it is loaded, by its route in the sidebar.
CONTENT = {
    "/": "Times in Europe/Stockholm · checked",
    "/studio": "agent-alpha",
    "/channels": "Voice global prompt",
    "/test": "No messages yet",
    "/quality": "Quality isn't set up here",
    "/callers": "No simulated callers yet",
    "/datasets": "No datasets yet",
    "/judges": "No judges yet",
    "/conversations": "Started · Europe/Stockholm",
    "/releases": "Times in Europe/Stockholm",
}


def test_no_page_overlaps_or_hides_anything_in_compact_at_320_px(browser: Browser, host):
    size = {"width": 320, "height": 640}
    with console(browser, host, "/", stored={"caller-density": "compact"}, viewport=size) as page:
        links = page.locator(".caller-nav-link[href^='/']")
        routes = links.evaluate_all("items => items.map(item => item.getAttribute('href'))")
        assert len(routes) >= 6
        found = {}
        for route in routes:
            page.goto(host["ui"] + route, wait_until="networkidle")
            main = page.locator("main")
            expect(main.get_by_text(CONTENT[route]).first).to_be_visible()
            expect(main.get_by_test_id("page-loading")).to_have_count(0)
            if problems := page.evaluate(PROBLEMS):
                found[route] = problems
        assert not found


def card(page: Page, title: str) -> Locator:
    """The smallest box with this heading and a time."""
    heading = page.get_by_role("heading", name=title, exact=True)
    boxes = page.locator("main div").filter(has=heading)
    return boxes.filter(has=page.locator("time")).last


def open_history(page: Page) -> Locator:
    node(page, "a-agent-alpha").click()
    page.get_by_role("tab", name="History", exact=True).click()
    return page.get_by_role("tabpanel", name="History", exact=True)


def open_versions(page: Page) -> Locator:
    page.get_by_role("button", name="Versions", exact=True).click()
    return page.get_by_role("dialog", name="Versions", exact=True)


def open_timeline(page: Page) -> Locator:
    page.get_by_role("grid", name="Conversations").locator("tbody tr").first.click()
    return page.get_by_role("region", name="Selected conversation", exact=True)


def open_revisions(page: Page) -> Locator:
    page.get_by_role("group", name="Revision choice").get_by_role("combobox").press("Enter")
    return page.get_by_role("listbox")


def open_notifications(page: Page) -> Locator:
    page.get_by_role("button", name=re.compile("^Notifications")).click()
    return page.get_by_role("dialog", name="Notifications")


# Every place in v2 with times: its route, how it names the zone and how to get there. Judges show
# no time, and a caller's conversation only after a try. In v2, Status is a card of the Overview.
ZONED = {
    "overview": ("/", "times in {}", lambda page: card(page, "Voice and text")),
    "status": ("/", "Times in {} · checked", lambda page: card(page, "Service health")),
    "studio-history": ("/studio", "Times in {}", open_history),
    "test-lab": ("/test", "Times in {}", open_revisions),
    "datasets": ("/datasets", "Saved · {}", open_versions),
    "conversations": (
        "/conversations",
        "Started · {}",
        lambda page: page.get_by_role("grid", name="Conversations"),
    ),
    "timeline": ("/conversations", "Times in {}", open_timeline),
    "releases": ("/releases", "Times in {}", lambda page: page.locator("main")),
    "notifications": ("/", "Times in {}", open_notifications),
}


@pytest.fixture(scope="module")
def filled_host(host):
    """The host with two datasets, and with a second revision and its notification."""
    from tests.conftest import configuration_graph_document

    graph = configuration_graph_document()
    graph["agents"][3]["prompt"] = "Another approved prompt"
    publish_graph(host, graph, "frame-one")
    with api_client(host, "frame-one") as client:
        client.get("/_test/datasets").raise_for_status()
    return host


@pytest.mark.parametrize("place", ZONED)
def test_every_page_shows_its_times_in_the_chosen_zone(browser: Browser, filled_host, place):
    route, naming, reach = ZONED[place]
    stockholm, utc = "Europe/Stockholm", "UTC"
    with console(browser, filled_host, route) as page:
        area = reach(page)
        expect(area).to_contain_text(naming.format(stockholm))
        clocks = page.locator("time").filter(has_text=re.compile(r"\d\d:\d\d"))
        time = area.locator(clocks).first
        instant = time.get_attribute("datetime")
        assert instant
        at = datetime.fromisoformat(instant)

        def clock(zone: str) -> re.Pattern[str]:
            return re.compile(f"{at.astimezone(ZoneInfo(zone)):%H:%M}")

        expect(time).to_have_text(clock(stockholm))
        # A list or dialog closes for the menu.
        page.keyboard.press("Escape")
        open_menu(page)
        choice(page, "Time zone", utc).click()
        page.keyboard.press("Escape")
        area = reach(page)
        expect(area).to_contain_text(naming.format(utc))
        expect(area).not_to_contain_text(stockholm)
        expect(
            area.locator(clocks).and_(page.locator(f"time[datetime='{instant}']")).first
        ).to_have_text(clock(utc))
