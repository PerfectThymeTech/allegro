"""The Console v2 Conversations page in a real browser, over synthetic records."""

import json
import re

import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.test_command_palette import relay
from tests.browser.test_frame import DISPLAY, signed_in
from tests.browser.test_releases import check_axe
from tests.browser.test_status_page import fixture_call
from tests.browser.test_theme import expect_theme, tab_to
from tests.conversation_records import SUMMARY

pytestmark = pytest.mark.browser

PATH = "/conversations"
# Everything the page says from now on.
LISTEN = """() => {
    const live = '[aria-live], [role=status], [role=alert]';
    window.said = [];
    new MutationObserver(changes => {
        for (const {target, addedNodes} of changes) {
            const added = [...addedNodes].flatMap(
                node => node.querySelectorAll ? [node, ...node.querySelectorAll(live)] : []);
            const changed = target.closest ? target : target.parentElement;
            for (const node of [changed?.closest(live), ...added])
                if (node?.matches(live) && node.textContent) window.said.push(node.textContent);
        }
    }).observe(document.body, {subtree: true, childList: true, characterData: true});
}"""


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
    for kind in ("", "-number", "-detail", "-insights"):
        path = "conversations" + kind
        fixture_call(conversations_host, "/_test/fault", path=path)


def rows(page: Page):
    return page.get_by_role("grid", name="Conversations").locator("tbody tr")


def panel(page: Page):
    return page.get_by_role("region", name="Selected conversation", exact=True)


def audible(page: Page, index: int):
    headings = page.get_by_role("grid", name="Conversations").get_by_role("columnheader")
    column = headings.all_text_contents().index("Audible p95")
    return rows(page).nth(index).locator("td").nth(column)


def test_a_tester_looks_back_and_recovers_from_failed_reads(browser: Browser, host):
    context, page = signed_in(browser, host, roles="tester", target=PATH)
    try:
        expect(page.get_by_text("60 conversations", exact=True)).to_be_visible()
        expect(rows(page)).to_have_count(50)
        expect(page.get_by_role("button", name="Export events")).to_have_count(0)
        privacy = page.get_by_text(
            "Production transcripts are not stored. "
            "Only their owner can see test transcripts, and they are deleted automatically."
        )
        expect(privacy).to_be_visible()
        above = privacy.bounding_box()
        table = page.get_by_role("grid", name="Conversations").bounding_box()
        assert above["y"] + above["height"] <= table["y"]
        expect(rows(page).nth(0)).to_contain_text(re.compile("Text.*—.*Running"))
        expect(rows(page).nth(1)).to_contain_text("Tool timeout")
        expect(rows(page).nth(2)).to_contain_text(re.compile("Voice.*3:12.*Resolved"))
        path = rows(page).nth(2).locator("span:has(> .allegro-sr-only)")
        everyone = "agent-welcome › agent-routing › agent-alpha"
        expect(path.locator("[aria-hidden]")).to_have_text("agent-routing › agent-alpha")
        expect(path.locator(".allegro-sr-only")).to_have_text(everyone)
        path.hover()
        expect(page.locator(".allegro-tooltip").first).to_contain_text(everyone)

        fixture_call(host, "/_test/fault", path="conversations", fail=True)
        more = page.get_by_role("button", name="Show 50 more", exact=True)
        tab_to(page, more, limit=80)
        page.keyboard.press("Enter")
        expect(page.get_by_role("alert")).to_contain_text("More conversations unavailable")
        expect(rows(page)).to_have_count(50)
        fixture_call(host, "/_test/fault", path="conversations")
        more.press("Enter")
        expect(rows(page)).to_have_count(60)
        expect(page.get_by_role("group", name="More conversations")).to_be_focused()

        fixture_call(host, "/_test/fault", path="conversations", fail=True)
        page.reload()
        expect(page.get_by_role("alert")).to_contain_text("Conversations unavailable")
        fixture_call(host, "/_test/fault", path="conversations")
        fixture_call(host, "/_test/fault", path="conversations-number", fail=True)
        retry = page.get_by_role("button", name="Retry", exact=True)
        tab_to(page, retry)
        page.keyboard.press("Enter")
        expect(rows(page)).to_have_count(50)
        expect(page.get_by_role("region", name="Conversations", exact=True)).to_be_focused()
        expect(page.get_by_text("Number unavailable")).to_be_visible()
        fixture_call(host, "/_test/fault", path="conversations-number")
        retry.press("Enter")
        expect(page.get_by_text("60 conversations", exact=True)).to_be_visible()
    finally:
        context.close()


def test_records_off_leave_one_calm_state(browser: Browser, host):
    title = "Conversations aren't set up here"
    context, page = signed_in(browser, host, target=PATH)
    empty = page.get_by_role("group", name=title, exact=True)
    try:
        expect(page.get_by_text("60 conversations", exact=True)).to_be_visible()
        fixture_call(host, "/_test/fault", path="conversations", fail=True)
        page.reload()
        retry = page.get_by_role("alert").get_by_role("button", name="Retry", exact=True)
        expect(retry).to_be_visible()
        expect(empty).to_have_count(0)
        page.evaluate(LISTEN)
        fixture_call(host, "/_test/fault", path="conversations", off=True)
        retry.press("Enter")
        expect(empty).to_contain_text(
            "This environment doesn't record conversations. Ask the people who run it."
        )
        expect(page.get_by_role("main")).to_be_focused()
        assert page.evaluate("window.said").count(title) == 1
        for role in ("button", "textbox", "combobox", "region", "grid", "alert"):
            expect(page.get_by_role("main").get_by_role(role)).to_have_count(0)

        page.reload()
        expect(empty).to_have_count(1)
        fixture_call(host, "/_test/fault", path="conversations")
        page.reload()
        expect(rows(page)).to_have_count(50)
        expect(empty).to_have_count(0)
    finally:
        context.close()


def test_the_insights_wait_with_their_error_until_the_list_answers(browser: Browser, host):
    context, page = signed_in(browser, host, target=PATH)
    card = page.get_by_role("region", name="Insights", exact=True)
    try:
        expect(page.get_by_text("60 conversations", exact=True)).to_be_visible()
        fixture_call(host, "/_test/fault", path="conversations-insights", fail=True)
        fixture_call(host, "/_test/fault", path="conversations", off=True, delay=2)
        page.add_init_script(f"addEventListener('DOMContentLoaded', {LISTEN})")
        page.reload()
        expect(card.get_by_role("status")).to_have_text("Looking for patterns…")
        expect(page.get_by_role("group", name="Conversations aren't set up here")).to_be_visible()
        assert "Insights unavailable" not in "".join(page.evaluate("window.said"))

        fixture_call(host, "/_test/fault", path="conversations", fail=True)
        page.reload()
        expect(card.get_by_role("alert")).to_contain_text("Insights unavailable")
        expect(page.get_by_role("alert")).to_have_count(2)
    finally:
        context.close()


def test_the_keyboard_reaches_the_last_column_on_a_narrow_screen(browser: Browser, host):
    context, page = signed_in(browser, host, target=PATH)
    try:
        page.set_viewport_size({"width": 320, "height": 800})
        last = rows(page).first.locator("td").last
        expect(last).not_to_be_in_viewport()
        tab_to(page, page.get_by_role("region", name="Conversations data", exact=True))
        for _ in range(20):
            page.keyboard.press("ArrowRight")
        # Scrolling stops at whole pixels, so part of a pixel of the cell's padding can stay out.
        expect(last.locator("> div")).to_be_in_viewport(ratio=1)
        expect(last).to_be_in_viewport(ratio=0.99)
    finally:
        context.close()


def test_a_click_shows_the_order_of_events_beside_the_table(browser: Browser, host):
    context, page = signed_in(browser, host, roles="tester", target=PATH)
    try:
        page.set_viewport_size({"width": 1440, "height": 700})
        expect(panel(page)).to_contain_text("Select a conversation to see its timeline.")
        rows(page).nth(1).click()
        expect(rows(page).nth(1)).to_have_attribute("aria-selected", "true")
        expect(
            panel(page).get_by_role("list", name="Timeline").get_by_role("listitem")
        ).to_have_text(
            [
                re.compile(r"^\d\d:\d\dStartedVoice · R1 · Nuri$"),
                "+0:04Handover to agent-routingFrom agent-welcome to agent-routing",
                "+0:06Interrupted",
                "+0:09Handover to agent-alpha refusedFrom agent-routing to agent-alpha",
                "+0:11Unknown toolTimed out · 8.0 s",
                "+3:12EndedTool timeout",
            ]
        )
        expect(panel(page).get_by_role("heading")).to_have_text("Conversation")
        expect(panel(page)).to_contain_text(re.compile(r"Times in .+ · \d\d:\d\d · 3 min 12 s"))
        table = page.get_by_role("region", name="Conversations data", exact=True).bounding_box()
        assert panel(page).bounding_box()["x"] >= table["x"] + table["width"]
        rows(page).nth(40).click()
        expect(rows(page).nth(40)).to_have_attribute("aria-selected", "true")
        expect(panel(page).get_by_role("heading")).to_be_in_viewport()
        values = panel(page).get_by_role("group", name="Timings and counts").locator("> div")
        expect(values).to_have_text(["p50840 ms", "p951,520 ms", "Interrupts3", "Tools2"])
        rows(page).filter(has_text="Text").click()
        expect(values).to_have_text(["p50—", "p95—", "Interrupts0", "Tools0"])
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_an_editor_reads_the_summary_above_the_timeline(browser: Browser, host, theme):
    context, page = signed_in(browser, host, target=PATH)
    try:
        page.emulate_media(color_scheme=theme)
        expect_theme(page, theme)
        expect(page.get_by_text("if summaries are on, a short summary")).to_be_visible()
        rows(page).nth(1).click()
        expect(panel(page).get_by_role("heading")).to_have_text(["Summary", "Conversation"])
        labels = ["Reason", "Result", "Next step", "Open question", "Mood at the end"]
        expect(panel(page).get_by_role("term")).to_have_text(labels)
        # Markup in an answer stays text.
        result = "The <b>second</b> charge is refunded."
        values = [SUMMARY["reason"], result, SUMMARY["nextStep"], SUMMARY["openQuestion"], "Bad"]
        expect(panel(page).get_by_role("definition")).to_have_text(values)
        expect(panel(page).locator("b")).to_have_count(0)
        text = panel(page).inner_text()
        note = "Written by a model. It can be wrong."
        order = [text.index(part) for part in ("Summary", *labels, note, "Started")]
        assert order == sorted(order)
        check_axe(page)

        page.set_viewport_size({"width": 320, "height": 800})
        expect(panel(page).get_by_text(note)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth") <= 320
        page.set_viewport_size({"width": 1400, "height": 700})
        rows(page).nth(2).click()
        expect(panel(page).get_by_text("No summary", exact=True)).to_be_visible()
        expect(panel(page).get_by_text(note)).to_have_count(0)
        expect(panel(page).get_by_role("definition")).to_have_count(0)
    finally:
        context.close()


def test_an_editor_reads_down_the_reasons(browser: Browser, host):
    context, page = signed_in(browser, host, target=PATH)
    headings = page.get_by_role("grid", name="Conversations").get_by_role("columnheader")
    try:
        expect(headings.nth(0)).to_contain_text("Started")
        expect(headings.nth(1)).to_have_text("Reason")
        expect(headings.nth(2)).to_have_text("Channel")
        reasons = rows(page).locator("td:nth-child(2)")
        expect(reasons.nth(1)).to_have_text(SUMMARY["reason"])
        expect(reasons.nth(2)).to_have_text("No summary")
        page.set_viewport_size({"width": 320, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth") <= 320
        # The words of a reason stay whole; the table scrolls instead.
        assert reasons.nth(1).bounding_box()["width"] >= 120
    finally:
        context.close()


def test_a_long_panel_stays_within_reach_beside_the_table(browser: Browser, host):
    context, page = signed_in(browser, host, target=PATH)
    try:
        page.set_viewport_size({"width": 1400, "height": 600})
        rows(page).nth(1).click()
        expect(panel(page).get_by_role("heading", name="Summary")).to_be_visible()
        copy = panel(page).get_by_role("button", name="Copy id")
        copy.focus()
        expect(copy).to_be_in_viewport()
    finally:
        context.close()


def test_a_tester_sees_neither_a_summary_nor_that_there_could_be_one(browser: Browser, host):
    context, page = signed_in(browser, host, roles="tester", target=PATH)
    try:
        rows(page).nth(1).click()
        expect(panel(page).get_by_role("heading")).to_have_text(["Conversation"])
        expect(page.get_by_text("Events, timings and outcomes only.")).to_be_visible()
        expect(page.get_by_role("columnheader", name="Reason")).to_have_count(0)
        expect(page.get_by_role("main")).not_to_contain_text("ummar")
        expect(page.get_by_role("main")).not_to_contain_text(SUMMARY["reason"])
    finally:
        context.close()


def test_a_selection_is_announced_once_after_the_focus_has_moved_on(browser: Browser, host):
    context, page = signed_in(browser, host, target=PATH)
    late: list[str] = []
    holding = False

    def arrives(message: str) -> bool:
        if holding:
            late.append(message)
        return not holding

    try:
        _servers, pages = relay(page, to_page=arrives)
        tab_to(page, rows(page).first)
        page.keyboard.press("ArrowDown")
        page.evaluate(LISTEN)
        holding = True
        page.keyboard.press("Enter")
        page.keyboard.press("Tab")
        more = page.get_by_role("button", name="Show 50 more", exact=True)
        expect(more).to_be_focused()
        expect(rows(page).nth(1)).to_have_attribute("aria-selected", "false")
        for message in late:
            pages[-1].send(message)
        holding = False
        expect(panel(page).get_by_role("list", name="Timeline")).to_be_visible()
        expect(more).to_be_focused()
        assert page.evaluate("window.said") == ["Row 2 selected"]
    finally:
        context.close()


def test_without_a_role_the_page_shows_and_reads_nothing(browser: Browser, host):
    context, page = signed_in(browser, host, roles="none", target=PATH)
    try:
        expect(page.get_by_role("heading", name="No access")).to_be_visible()
        expect(page.get_by_role("region", name="Conversations", exact=True)).to_have_count(0)
        expect(page.get_by_text("agent-alpha")).to_have_count(0)
    finally:
        context.close()


def choose(page: Page, name: str, label: str) -> None:
    trigger = page.get_by_role("combobox", name=f"{name}: ")
    tab_to(page, trigger)
    page.keyboard.press("Enter")
    focused = page.locator("[role=option]:focus")
    while (current := focused.inner_text()) != label:
        page.keyboard.press("ArrowDown")
        # The menu moves the focus a moment after the key, and drops a key pressed before that.
        expect(focused).not_to_have_text(current)
    page.keyboard.press("Enter")
    expect(page.get_by_role("option")).to_have_count(0)
    expect(trigger).to_have_accessible_name(f"{name}: {label}")


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_an_editor_finds_conversations_with_the_keyboard(browser: Browser, host, theme):
    context, page = signed_in(browser, host, target=PATH)
    try:
        page.emulate_media(color_scheme=theme)
        expect_theme(page, theme)
        expect(page.get_by_text("60 conversations", exact=True)).to_be_visible()
        check_axe(page)
        search = page.get_by_role("textbox", name="Search agent, tool or id")
        tab_to(page, search)
        page.keyboard.type("AGENT-R")
        match = page.get_by_role("group", name="Matching agents and tools").get_by_role("button")
        expect(match).to_have_count(1)
        check_axe(page)
        tab_to(page, match, limit=1)
        page.keyboard.press("Enter")
        expect(search).to_be_focused()
        expect(search).to_have_value("agent-routing")
        expect(page.get_by_text("1 conversation", exact=True)).to_be_visible()
        choose(page, "Community", "beta")
        choose(page, "Time", "Last 7 days")
        expect(rows(page)).to_have_count(1)
        expect(rows(page)).to_contain_text("Tool timeout")
        expect(audible(page, 0)).to_have_text("2.6 s above target")
        check_axe(page)

        page.get_by_role("link", name="Releases", exact=True).press("Enter")
        expect(page.get_by_role("heading", name="Releases", exact=True)).to_be_visible()
        page.get_by_role("link", name="Conversations", exact=True).press("Enter")
        expect(rows(page)).to_have_count(1)
        expect(search).to_have_value("agent-routing")
        expect(page.get_by_role("combobox", name="Time: Last 7 days")).to_be_visible()

        choose(page, "Channel", "Text")
        expect(page.get_by_text("No conversations match these filters")).to_be_visible()
        expect(page.get_by_text("0 conversations", exact=True)).to_be_visible()
        check_axe(page)
        fixture_call(host, "/_test/fault", path="conversations", incomplete=True)
        choose(page, "Outcome", "Resolved")
        expect(page.get_by_text("No matching conversations found")).to_be_visible()
        expect(page.get_by_text("This result may be incomplete.")).to_be_visible()
        expect(page.get_by_text("No conversations match these filters")).to_have_count(0)
        page.set_viewport_size({"width": 320, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth") <= 320
        tab_to(page, page.get_by_role("button", name="Clear filters", exact=True))
        fixture_call(host, "/_test/fault", path="conversations")
        page.keyboard.press("Enter")
        expect(rows(page)).to_have_count(50)
        expect(search).to_have_value("")
        expect(page.get_by_role("combobox", name="Time: Last 30 days")).to_be_visible()
        for index, shown in enumerate(("—", "2.6 s above target", "1.9 s")):
            expect(audible(page, index)).to_have_text(shown)
        assert page.evaluate("document.documentElement.scrollWidth") <= 320

        tab_to(page, search, limit=100)
        page.keyboard.type("0" * 32)
        expect(page.get_by_text("The other filters are not applied.")).to_be_visible()
        expect(rows(page)).to_have_count(1)
        expect(rows(page)).to_contain_text("Running")
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_an_editor_reads_a_timeline_and_copies_the_id_with_the_keyboard(
    browser: Browser, host, theme
):
    context, page = signed_in(browser, host, target=PATH)
    try:
        context.grant_permissions(["clipboard-read", "clipboard-write"], origin=host["ui"])
        page.emulate_media(color_scheme=theme)
        expect_theme(page, theme)
        expect(page.get_by_text("60 conversations", exact=True)).to_be_visible()
        tab_to(page, rows(page).first)
        page.evaluate(LISTEN)
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        events = panel(page).locator("ol[aria-label=Timeline]").get_by_role("listitem")
        expect(events).to_have_count(6)
        expect(rows(page).nth(1)).to_be_focused()
        assert page.evaluate("window.said") == ["Row 2 selected"]
        check_axe(page)

        fixture_call(host, "/_test/fault", path="conversations-detail", fail=True)
        page.keyboard.press("Enter")
        expect(panel(page).get_by_role("alert")).to_contain_text("Timeline unavailable")
        expect(rows(page).nth(1)).to_be_focused()
        check_axe(page)
        fixture_call(host, "/_test/fault", path="conversations-detail")
        tab_to(page, panel(page).get_by_role("button", name="Retry", exact=True))
        page.keyboard.press("Enter")
        expect(events).to_have_count(6)
        expect(panel(page)).to_be_focused()

        copy = panel(page).get_by_role("button", name="Copy id", exact=True)
        tab_to(page, copy)
        page.keyboard.press("Enter")
        answer = panel(page).get_by_role("status").filter(has_text="Id copied")
        expect(answer).to_be_visible()
        copied = page.evaluate("navigator.clipboard.readText()")
        page.evaluate("""() => {
            navigator.clipboard.writeText = () => Promise.reject(Error('refused'));
        }""")
        page.keyboard.press("Enter")
        refused = panel(page).get_by_role("status").filter(has_text="Couldn't copy")
        expect(refused).to_be_visible()
        expect(panel(page).get_by_text(copied, exact=True)).to_be_visible()

        page.set_viewport_size({"width": 320, "height": 800})
        check_axe(page)
        assert page.evaluate("document.documentElement.scrollWidth") <= 320
        table = page.get_by_role("grid", name="Conversations").bounding_box()
        assert panel(page).bounding_box()["y"] >= table["y"] + table["height"]

        fixture_call(host, "/_test/fault", path="conversations-detail", nothing=True)
        rows(page).nth(1).press("Enter")
        expect(panel(page).get_by_role("alert")).to_have_text(
            "This conversation is no longer available."
        )
        expect(copy).to_be_visible()
        expect(panel(page).get_by_text(copied, exact=True)).to_have_count(0)
        page.get_by_role("textbox", name="Search agent, tool or id").fill(copied)
        expect(rows(page)).to_have_count(1)
        expect(rows(page)).to_contain_text("Tool timeout")
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_the_keyboard_leads_from_a_call_to_its_text_and_back(browser: Browser, host, theme):
    context, page = signed_in(browser, host, target=PATH)
    try:
        page.emulate_media(color_scheme=theme)
        expect_theme(page, theme)
        events = panel(page).get_by_role("list", name="Timeline").get_by_role("listitem")
        other = panel(page).get_by_role("button", name="Open the other part", exact=True)

        def open_other(key: str) -> None:
            tab_to(page, other)
            page.keyboard.press(key)
            expect(panel(page)).to_be_focused()

        rows(page).nth(1).click()
        expect(events.last).to_contain_text("Ended")
        expect(other).to_have_count(0)

        rows(page).nth(5).click()
        expect(events.last).to_have_text("Went on by textOpen the other part")
        check_axe(page)
        open_other("Enter")
        expect(events.first).to_have_text("Began as a callOpen the other part")
        expect(events.last).to_contain_text("Still running")
        expect(rows(page).first).to_have_attribute("aria-selected", "true")
        check_axe(page)
        open_other("Space")
        expect(events.last).to_have_text("Went on by textOpen the other part")
        expect(rows(page).nth(5)).to_have_attribute("aria-selected", "true")

        # The text isn't in the filtered list.
        choose(page, "Channel", "Voice")
        expect(rows(page).filter(has_text="Text")).to_have_count(0)
        expect(events.last).to_contain_text("Went on by text")
        open_other("Enter")
        expect(events.first).to_contain_text("Began as a call")
        expect(page.locator("tr[aria-selected=true]")).to_have_count(0)
        page.set_viewport_size({"width": 320, "height": 800})
        check_axe(page)
        assert page.evaluate("document.documentElement.scrollWidth") <= 320

        fixture_call(host, "/_test/fault", path="conversations-detail", nothing=True)
        open_other("Enter")
        expect(panel(page).get_by_role("alert")).to_have_text(
            "This conversation is no longer available."
        )
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_an_editor_exports_whole_files_with_the_keyboard(browser: Browser, host, theme):
    context, page = signed_in(browser, host, target=PATH)
    saved = []
    page.on("download", lambda download: saved.append(download))
    export = page.get_by_role("button", name="Export events", exact=True)
    alert = page.get_by_role("alert")
    try:
        page.emulate_media(color_scheme=theme)
        expect_theme(page, theme)
        page.set_viewport_size({"width": 320, "height": 800})
        tab_to(page, export)
        with page.expect_download() as download:
            page.keyboard.press("Enter")
        expect(page.get_by_text("Export ready: 60 conversations", exact=True)).to_be_visible()
        expect(export).to_be_focused()
        assert re.fullmatch(
            r"allegro-conversations-\d{8}T\d{6}Z\.jsonl", download.value.suggested_filename
        )
        head, *lines = download.value.path().read_text(encoding="utf-8").splitlines()
        assert json.loads(head)["count"] == len(lines) == 60

        choose(page, "Time", "Last 30 days")
        expect(page.get_by_text("1,001 conversations", exact=True)).to_be_visible()
        export.press("Enter")
        expect(alert).to_contain_text("Too much for one export. Narrow the filters.")
        check_axe(page)
        choose(page, "Channel", "Text")
        expect(page.get_by_text("1 conversation", exact=True)).to_be_visible()
        expect(alert).to_have_count(0)

        fixture_call(host, "/_test/fault", path="conversations", fail=True)
        export.press("Enter")
        expect(alert).to_contain_text("Export failed")
        check_axe(page)
        assert page.evaluate("document.documentElement.scrollWidth") <= 320
        fixture_call(host, "/_test/fault", path="conversations")
        tab_to(page, alert.get_by_role("button", name="Retry", exact=True), limit=1)
        with page.expect_download():
            page.keyboard.press("Enter")
        expect(export).to_be_focused()
        expect(alert).to_have_count(0)
        expect(page.get_by_text("Export ready: 1 conversation", exact=True)).to_be_visible()
        assert len(saved) == 2

        choose(page, "Outcome", "Resolved")
        expect(page.get_by_text("0 conversations", exact=True)).to_be_visible()
        expect(export).to_be_disabled()
        search = page.get_by_role("textbox", name="Search agent, tool or id")
        search.fill("0" * 32)
        expect(rows(page)).to_have_count(1)
        expect(export).to_be_disabled()
    finally:
        context.close()


def test_leaving_the_page_ends_an_export_without_a_file(browser: Browser, host):
    context, page = signed_in(browser, host, target=PATH)
    saved = []
    page.on("download", lambda download: saved.append(download))
    export = page.get_by_role("button", name="Export events", exact=True)
    try:
        expect(export).to_be_enabled()
        fixture_call(host, "/_test/fault", path="conversations", delay=3)
        export.press("Enter")
        expect(export).to_have_attribute("aria-busy", "true")
        page.get_by_role("link", name="Releases", exact=True).press("Enter")
        expect(page.get_by_role("heading", name="Releases", exact=True)).to_be_visible()
        fixture_call(host, "/_test/fault", path="conversations")
        page.get_by_role("link", name="Conversations", exact=True).press("Enter")
        expect(export).to_be_enabled()
        # A server runs one export at a time, so this one starts after the first has ended.
        with page.expect_download():
            export.press("Enter")
        expect(page.get_by_text("Export ready: 60 conversations", exact=True)).to_be_visible()
        assert len(saved) == 1
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_the_insights_lead_to_their_conversations_and_to_routing(browser: Browser, host, theme):
    context, page = signed_in(browser, host, target=PATH)
    card = page.get_by_role("region", name="Insights", exact=True)
    findings = card.get_by_role("listitem")
    failed = "/_test/fault", "conversations-insights"
    try:
        page.emulate_media(color_scheme=theme)
        expect_theme(page, theme)
        page.set_viewport_size({"width": 320, "height": 800})
        rises, moved = (
            "Interruptions on agent-beta up 12% since R1",
            "9 conversations moved from alpha to beta",
        )
        expect(findings).to_contain_text([rises, moved])
        check_axe(page)
        assert page.evaluate("document.documentElement.scrollWidth") <= 320
        tab_to(page, card.get_by_role("button", name=f"Show conversations: {rises}", exact=True))
        page.keyboard.press("Enter")
        expect(page.get_by_role("combobox", name="Community: beta")).to_be_visible()
        expect(page.get_by_role("combobox", name="Revision: R1")).to_be_visible()
        expect(page.get_by_role("combobox", name="Time: Last 7 days")).to_be_visible()
        number = page.get_by_text("1 conversation", exact=True)
        expect(number).to_be_focused()
        expect(rows(page)).to_have_count(1)

        fixture_call(host, failed[0], path=failed[1], fail=True)
        page.reload()
        expect(card.get_by_role("alert")).to_contain_text("Insights unavailable")
        expect(rows(page)).to_have_count(1)
        check_axe(page)
        fixture_call(host, failed[0], path=failed[1], nothing=True)
        tab_to(page, card.get_by_role("button", name="Retry", exact=True))
        page.keyboard.press("Enter")
        nothing = "Nothing unusual in this week's conversations."
        expect(card.get_by_role("status")).to_have_text(nothing)
        expect(card).to_be_focused()

        fixture_call(host, failed[0], path=failed[1])
        page.reload()
        link = card.get_by_role("link", name=f"Open Routing: {moved}", exact=True)
        tab_to(page, link)
        page.keyboard.press("Enter")
        page.wait_for_url(re.compile(r"/studio/?"))
        expect(page.get_by_role("textbox", name="Name", exact=True)).to_have_value("agent-routing")
    finally:
        context.close()


def test_the_insights_keep_ids_back_and_a_tester_has_no_link_to_studio(browser: Browser, host):
    context, page = signed_in(browser, host, roles="tester", target=PATH)
    received: list[str] = []
    try:
        page.on(
            "websocket",
            lambda socket: socket.on("framereceived", lambda text: received.append(str(text))),
        )
        page.reload()
        card = page.get_by_role("region", name="Insights", exact=True)
        expect(card.get_by_role("listitem")).to_have_count(2)
        expect(card.get_by_role("button")).to_have_count(1)
        expect(card.get_by_role("link")).to_have_count(0)
        sent = "".join(received)
        sent = sent[sent.index('"insights_rx_state_"') :]
        findings = sent[: sent.index("]")]
        assert "moved from alpha" in findings
        assert "community-" not in findings and "agent-routing" not in findings
    finally:
        context.close()
