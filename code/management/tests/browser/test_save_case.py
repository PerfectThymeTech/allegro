"""Saving test cases from Test Lab in a real browser, over the store double."""

import re

import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.test_conversations import panel, rows
from tests.browser.test_datasets import check_fit, details
from tests.browser.test_frame import DISPLAY, signed_in
from tests.browser.test_releases import check_axe
from tests.browser.test_status_page import fixture_call
from tests.browser.test_test_lab import clip_markup, say, voice_clock, voice_timing
from tests.browser.test_theme import expect_theme, new_context, tab_to
from tests.conftest import configuration_graph_document
from tests.evaluation_double import DATASET

pytestmark = pytest.mark.browser

__all__ = ["clip_markup", "voice_clock"]
PRIVATE = "made-up-card-158"
OUTCOME = "The card is locked"


@pytest.fixture(scope="module")
def lab_host(editor_host_factory):
    graph = configuration_graph_document()
    for agent in graph["agents"]:
        agent["name"] = agent["name"].replace("agent-", "Desk ")
    with editor_host_factory(
        graph=graph,
        identities=("save-one", "lab-clock", "status-one"),
        mode="local",
        shell_v2=DISPLAY,
        privacy_marker=PRIVATE,
    ) as host:
        yield host
    host["check_privacy"]()


@pytest.fixture
def host(lab_host):
    fixture_call(lab_host, "/_test/datasets")
    return lab_host


def press(page: Page, control) -> None:
    tab_to(page, control, limit=80)
    page.keyboard.press("Enter")


def fill_in(page: Page, dialog, **values: str) -> None:
    for label, text in values.items():
        tab_to(page, dialog.get_by_label(label.replace("_", " "), exact=True))
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.type(text)


def save_confirmed(page: Page, dialog, opener, name: str) -> None:
    """The first try misses the confirmation; the second one saves and returns the focus."""
    save = dialog.get_by_role("button", name="Save", exact=True)
    confirmation = dialog.get_by_role("checkbox", name="This case contains no real personal data.")
    press(page, save)
    expect(confirmation).to_be_focused()
    expect(dialog).to_contain_text("Confirm this before you save.")
    check_fit(page, dialog)
    check_axe(page, "[role=dialog]")
    page.keyboard.press("Space")
    expect(confirmation).to_be_checked()
    press(page, save)
    expect(dialog).to_have_count(0)
    expect(opener).to_be_focused()
    saved = page.get_by_role("status").filter(has_text=f"Saved “{name}” in Test Lab saves.")
    expect(saved).to_be_visible()


def open_saved(page: Page, name: str):
    """Follow the link to the dataset and open the case."""
    press(page, page.get_by_role("link", name="Open dataset", exact=True))
    expect(details(page).get_by_role("heading", name="Test Lab saves")).to_be_visible()
    case = details(page).locator("details").filter(has_text=name)
    press(page, case.locator("summary"))
    return case


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_an_editor_saves_cases_by_keyboard(browser: Browser, host, theme):
    with new_context(browser, host, stored=theme) as context:
        context.request.get(host["management"] + "/_test/login/save-one")
        page = context.new_page()
        page.set_viewport_size({"width": 320, "height": 800})
        connected, late, hold = [], [], []

        def relay(socket):
            connected.append(socket)
            server = socket.connect_to_server()
            socket.on_message(server.send)
            server.on_message(lambda event: (late.append if hold else socket.send)(event))

        page.route_web_socket(re.compile("/v1/console/sessions"), relay)
        page.goto(host["ui"] + "/test", wait_until="networkidle")
        expect_theme(page, theme)
        opener = page.get_by_role("button", name="Save to dataset", exact=True)
        expect(opener).to_be_disabled()
        expect(opener).to_have_accessible_description("No caller turn to save yet.")
        say(page, "I lost my card")
        say(page, PRIVATE)
        expect(opener).to_be_enabled()
        check_fit(page)

        # The answer to the last message arrives while the dialog is open.
        hold.append(True)
        message = page.get_by_label("Message", exact=True)
        message.fill("Lock it")
        message.press("Enter")
        messages = page.locator("#test-messages article")
        expect(messages.filter(has_text="Lock it")).to_have_count(1)
        press(page, opener)
        dialog = page.get_by_role("dialog", name="Save to dataset", exact=True)
        turns = dialog.get_by_label("Caller turns", exact=True)
        expect(turns).to_have_value("I lost my card\n" + PRIVATE + "\nLock it")
        expect(dialog.get_by_label("Dataset", exact=True)).to_contain_text(DATASET["name"])
        answered = page.locator("#test-messages article[data-turn=assistant] strong").last
        expect(dialog).to_contain_text("Answered last: " + answered.inner_text())
        expect(dialog.get_by_label("Expected agent", exact=True)).to_have_value("")
        fill_in(page, dialog, Caller_turns=PRIVATE + "\nLock it")
        count = messages.count()
        hold.clear()
        for event in late:
            connected[-1].send(event)
        expect(messages).to_have_count(count + 1)
        expect(turns).to_have_value(PRIVATE + "\nLock it")

        fill_in(page, dialog, Name="Blue card", Scenario="cards", Expected_outcome=OUTCOME)
        save_confirmed(page, dialog, opener, "Blue card")
        check_fit(page)
        check_axe(page)
        case = open_saved(page, "Blue card")
        expect(case.get_by_text(PRIVATE, exact=True).last).to_be_visible()
        expect(case.get_by_text("Lock it", exact=True)).to_be_visible()
        expect(case).to_contain_text(OUTCOME)
        expect(case).to_contain_text("2 turns")

        page.goto(host["ui"] + "/conversations")
        tab_to(page, rows(page).first)
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        opener = panel(page).get_by_role("button", name="Turn into test case", exact=True)
        check_fit(page)
        press(page, opener)
        dialog = page.get_by_role("dialog", name="Turn into test case", exact=True)
        # The refused handover to the next agent isn't part of what happened.
        expect(dialog.get_by_role("definition")).to_have_text(
            ["Desk welcome → Desk routing", "Unknown tool", "Tool timeout"]
        )
        expect(dialog).to_contain_text("weren't stored in its record")
        expect(dialog).to_contain_text("Last agent: Desk routing")
        expect(dialog.get_by_label("Caller turns", exact=True)).to_have_value("")
        fill_in(page, dialog, Caller_turns="Hello\nWhere is it\nMy parcel")
        fill_in(page, dialog, Caller_turns="Hello\nWhere is my parcel")
        fill_in(page, dialog, Name="Late parcel", Scenario="parcels", Expected_outcome=OUTCOME)
        save_confirmed(page, dialog, opener, "Late parcel")
        case = open_saved(page, "Late parcel")
        expect(case.get_by_text("Where is my parcel", exact=True)).to_be_visible()
        expect(case).to_contain_text("2 turns")
        expect(case).not_to_contain_text("Tool timeout")
        expect(details(page).locator("details").filter(has_text="Blue card")).to_be_visible()


def test_spoken_turns_are_taken_as_understood(voice_clock):
    page = voice_clock
    page.evaluate("""() => {
        const action = document.createElement('div');
        action.innerHTML = '<button id="test-save-case"></button>' +
            '<span id="test-save-case-reason">Off</span>';
        document.body.append(action);
        words('assistant', 'Hello', 0, 100);
        updateSaveCase(lab);
    }""")
    button, reason = page.locator("#test-save-case"), page.locator("#test-save-case-reason")
    expect(button).to_be_disabled()
    expect(reason).to_be_visible()
    page.evaluate("words('user', 'I lost', 100, 300); words('user', ' my card', 300, 500)")
    page.clock.run_for(2000)
    # Nobody answered in between, so this is still the same turn of the conversation.
    page.evaluate("words('user', 'Lock it', 2500, 2900)")
    name_last = """name => {
        const said = document.querySelectorAll('#test-messages article[data-turn="assistant"]');
        said[said.length - 1].label = name;
    }"""
    # The greeting comes late, after the caller's words, and still answers nothing.
    page.evaluate("words('assistant', 'Welcome', 3000, 3300)")
    page.evaluate(name_last, "Greeter")
    assert page.evaluate("labCase(lab).agent") == ""
    page.clock.run_for(2000)
    page.evaluate(
        """timing => {
        receive('turn.timing', {timing});
        words('assistant', 'Done', 5500, 5800);
    }""",
        voice_timing(),
    )
    page.evaluate(name_last, "Cards")
    expect(button).to_be_enabled()
    expect(reason).to_be_hidden()
    assert page.evaluate("labCase(lab)") == {"turns": ["I lost my card Lock it"], "agent": "Cards"}
    page.evaluate("lab.purge()")
    expect(button).to_be_disabled()
    expect(reason).to_be_visible()


def test_the_buttons_need_the_editor_role_and_the_evaluation_setting(browser: Browser, host):
    context, page = signed_in(browser, host, user="save-one", target="/test")
    lab = page.get_by_role("button", name="Save to dataset", exact=True)
    detail = panel(page).get_by_role("button", name="Turn into test case", exact=True)

    def offered(count: int) -> None:
        page.goto(host["ui"] + "/test")
        expect(page.get_by_role("button", name="New session")).to_be_enabled()
        expect(lab).to_have_count(count)
        page.goto(host["ui"] + "/conversations")
        rows(page).first.click()
        expect(panel(page).get_by_role("button", name="Copy id")).to_be_visible()
        expect(detail).to_have_count(count)

    try:
        offered(1)
        fixture_call(host, "/_test/judges/missing")
        offered(0)
        fixture_call(host, "/_test/datasets")
        assert context.request.get(host["ui"] + "/_test/tester-only/true").ok
        login = host["management"] + "/_test/login/save-one"
        context.request.get(login, params={"roles": "tester", "target": "/test"})
        offered(0)
    finally:
        context.request.get(host["ui"] + "/_test/tester-only/false")
        context.close()
