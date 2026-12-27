"""The Studio inspector: header, tabs and the settings they hold, against an owned test host."""

import re

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from management_app.services.default_prompts import compose
from tests.browser.test_configuration_editor import (
    api_client,
    keyboard_reach,
    node,
    publish,
    publish_graph,
)
from tests.browser.test_display import _check_visual_contrast
from tests.browser.test_frame import DISPLAY, signed_in
from tests.browser.test_releases import check_axe
from tests.browser.test_studio import inspector, studio_graph
from tests.browser.test_theme import expect_theme

pytestmark = pytest.mark.browser

EDITOR = "inspector-one"
ADDITION = "Added by keyboard."
MINUTE = r"\d{4}-\d\d-\d\d \d\d:\d\d"


def inspector_graph() -> dict:
    """The Studio graph with one more agent that alpha and Peer can hand over to."""
    graph = studio_graph()
    peer = next(agent for agent in graph["agents"] if agent["agentId"] == "agent-peer")
    graph["agents"].append({**peer, "agentId": "agent-third", "name": "Third"})
    return graph


@pytest.fixture(scope="module")
def inspector_host(editor_host_factory):
    with editor_host_factory(
        graph=inspector_graph(), identities=(EDITOR,), mode="local", shell_v2=DISPLAY
    ) as host:
        yield host


@pytest.fixture
def studio(browser: Browser, inspector_host):
    publish_graph(inspector_host, inspector_graph(), EDITOR)
    context, page = signed_in(browser, inspector_host, user=EDITOR, target="/studio")
    page.set_viewport_size({"width": 1440, "height": 900})
    expect(page.get_by_test_id("studio-canvas")).to_be_visible()
    yield page
    context.close()


def tab(page: Page, name: str) -> Locator:
    return inspector(page).get_by_role("tab", name=name, exact=True)


def open_tab(page: Page, name: str) -> Locator:
    tab(page, name).click()
    panel = inspector(page).get_by_role("tabpanel", name=name, exact=True)
    expect(panel).to_be_visible()
    return panel


def layer(page: Page, name: str) -> Locator:
    """The button that opens a layer of the prompt stack."""
    return inspector(page).get_by_role("button", name=re.compile(f"^{name}"))


def test_header_and_tabs_offer_every_control_of_todays_agent_form(studio: Page):
    node(studio, "a-agent-alpha").click()
    panel = inspector(studio)
    expect(panel.get_by_role("heading", name="Alpha entry", exact=True)).to_be_visible()
    expect(panel.get_by_text("Specialist · Entry agent of alpha", exact=True)).to_be_visible()
    expect(panel.get_by_role("switch", name="Enabled", exact=True)).to_be_checked()
    expect(panel.get_by_role("button", name="Delete agent", exact=True)).to_be_visible()

    instructions = open_tab(studio, "Instructions")
    fields = instructions.locator("input, select, textarea")
    assert fields.evaluate_all("fields => fields.map(field => field.labels[0].textContent)") == [
        "Name",
        "Community",
        "Handover description",
    ]
    handovers = open_tab(studio, "Handovers")
    expect(handovers.get_by_role("button", name="Remove relationship")).to_have_count(1)
    expect(handovers.get_by_label("Handover target", exact=True)).to_be_visible()
    expect(handovers.get_by_role("button", name="Add handover", exact=True)).to_be_visible()
    tools = open_tab(studio, "Tools")
    expect(tools.get_by_role("checkbox").first).to_be_visible()
    expect(tools.get_by_role("button", name="Apply constraints", exact=True)).to_be_visible()

    node(studio, "a-agent-welcome").click()
    expect(panel.get_by_text("Pre-defined · Entry agent of Welcome", exact=True)).to_be_visible()
    expect(panel.get_by_role("switch", name="Enabled", exact=True)).to_be_disabled()
    expect(panel.get_by_role("button", name="Delete agent", exact=True)).to_have_count(0)
    restore = open_tab(studio, "Instructions").get_by_role("button", name="Restore default")
    expect(restore).to_be_visible()


def test_delete_asks_first_and_then_closes_the_inspector(studio: Page):
    node(studio, "a-agent-peer").click()
    delete = inspector(studio).get_by_role("button", name="Delete agent", exact=True)
    delete.click()
    dialog = studio.get_by_role("alertdialog", name="Delete agent?", exact=True)
    expect(dialog).to_contain_text("Alpha entry to Peer")
    dialog.get_by_role("button", name="Cancel", exact=True).click()
    expect(node(studio, "a-agent-peer")).to_be_visible()
    delete.click()
    dialog.get_by_role("button", name="Delete agent", exact=True).click()
    expect(node(studio, "a-agent-peer")).to_have_count(0)
    expect(
        inspector(studio).get_by_role("heading", name="MCP connections", exact=True)
    ).to_be_visible()

    node(studio, "a-agent-alpha").click()
    delete.click()
    dialog.get_by_role("button", name="Delete agent", exact=True).click()
    expect(studio.get_by_test_id("editor-error")).to_be_visible()
    expect(inspector(studio).get_by_test_id("agent-settings")).to_be_visible()


def test_unapplied_input_survives_a_tab_change_but_not_another_agent(studio: Page):
    sent: list[str] = []
    studio.on(
        "websocket", lambda socket: socket.on("framesent", lambda frame: sent.append(str(frame)))
    )
    studio.reload()
    node(studio, "a-agent-alpha").click()
    layer(studio, "Agent prompt").click()
    prompt = inspector(studio).get_by_label("Agent prompt", exact=True)
    target = inspector(studio).get_by_label("Handover target", exact=True)
    constraints = inspector(studio).get_by_label("Input constraints", exact=True)
    prompt.click()
    studio.keyboard.press("ControlOrMeta+A")
    sent.clear()
    studio.keyboard.type("Typed just before the change")
    open_tab(studio, "Handovers")
    expect(prompt).to_be_hidden()
    target.select_option(label="Third")
    open_tab(studio, "Tools")
    applied = constraints.input_value()
    constraints.fill('{"unapplied": true}')
    open_tab(studio, "Instructions")
    expect(prompt).to_have_value("Typed just before the change")
    edits = [frame for frame in sent if "edit_agent" in frame]
    assert 1 <= len(edits) < len("Typed just before the change")
    open_tab(studio, "Tools")
    expect(constraints).to_have_value('{"unapplied": true}')
    open_tab(studio, "Handovers")
    expect(target.locator("option:checked")).to_have_text("Third")

    node(studio, "a-agent-peer").click()
    expect(inspector(studio).get_by_role("heading", name="Peer", exact=True)).to_be_visible()
    expect(tab(studio, "Handovers")).to_have_attribute("aria-selected", "true")
    expect(target.locator("option", has_text="Third")).to_have_count(1)
    expect(target).to_have_value("")
    open_tab(studio, "Instructions")
    expect(prompt).to_have_count(0)
    layer(studio, "Agent prompt").click()
    expect(prompt).not_to_have_value("Typed just before the change")
    node(studio, "a-agent-alpha").click()
    expect(prompt).to_have_count(0)
    layer(studio, "Agent prompt").click()
    expect(prompt).to_have_value("Typed just before the change")
    edits = [frame for frame in sent if "edit_agent" in frame]
    assert 1 <= len(edits) < len("Typed just before the change")
    open_tab(studio, "Tools")
    expect(constraints).to_have_value(applied)


def test_the_switch_follows_todays_rules_and_the_header_says_so(studio: Page):
    panel = inspector(studio)
    toggle = panel.get_by_role("switch", name="Enabled", exact=True)
    node(studio, "a-agent-peer").click()
    expect(toggle).not_to_be_checked()
    expect(panel.get_by_text("Disabled", exact=True)).to_be_visible()
    expect(panel.get_by_text("1 handover", exact=True)).to_be_visible()
    expect(panel.get_by_text("Changed in draft", exact=True)).to_have_count(0)
    toggle.click()
    expect(toggle).to_be_checked()
    expect(panel.get_by_text("Disabled", exact=True)).to_have_count(0)
    expect(panel.get_by_text("Changed in draft", exact=True)).to_be_visible()

    node(studio, "a-agent-alpha").click()
    expect(panel.get_by_text("1 tool", exact=True)).to_be_visible()
    expect(panel.get_by_text("Changed in draft", exact=True)).to_have_count(0)
    toggle.click()
    expect(studio.get_by_test_id("editor-error")).to_contain_text(
        "Alpha entry is the entry agent of alpha"
    )
    expect(toggle).to_be_checked()
    expect(panel.get_by_text("Changed in draft", exact=True)).to_have_count(0)

    node(studio, "a-agent-welcome").click()
    expect(toggle).to_be_disabled()
    reason = re.compile("is a pre-defined agent; it cannot be deleted, moved, disabled")
    expect(toggle).to_have_accessible_description(reason)
    expect(panel.get_by_text(reason)).to_be_visible()


def test_a_community_has_the_same_layout_with_todays_controls(studio: Page):
    panel = inspector(studio)
    toggle = panel.get_by_role("switch", name="Enabled", exact=True)
    node(studio, "c-community-alpha").locator("strong").click()
    expect(panel.get_by_role("heading", name="alpha", exact=True)).to_be_visible()
    expect(panel.get_by_text("Custom community · 3 agents", exact=True)).to_be_visible()
    expect(panel.get_by_text("Routable", exact=True)).to_be_visible()
    settings = open_tab(studio, "Settings")
    fields = settings.locator("input, select, textarea")
    names = "fields => fields.map(field => field.labels[0]?.textContent ?? field.ariaLabel)"
    assert fields.evaluate_all(names) == [
        "Name",
        "Entry agent",
        "Description (required)",
        "Routable from Routing",
    ]
    connections = open_tab(studio, "Connections")
    expect(
        connections.get_by_role("button", name="Delete connection alpha to gamma")
    ).to_be_visible()
    target = connections.get_by_label("Destination community", exact=True)
    target.select_option(label="beta")
    open_tab(studio, "Settings")
    open_tab(studio, "Connections")
    expect(target.locator("option:checked")).to_have_text("beta")

    expect(toggle).to_be_checked()
    toggle.click()
    expect(toggle).not_to_be_checked()
    expect(panel.get_by_text("Disabled", exact=True)).to_be_visible()
    expect(panel.get_by_text("Changed in draft", exact=True)).to_be_visible()

    # The open tab stays open, but the choice doesn't carry over.
    node(studio, "c-community-beta").locator("strong").click()
    expect(panel.get_by_text("Unreachable", exact=True)).to_be_visible()
    expect(panel.get_by_text("Routable", exact=True)).to_have_count(0)
    expect(panel.get_by_text("Changed in draft", exact=True)).to_have_count(0)
    expect(tab(studio, "Connections")).to_have_attribute("aria-selected", "true")
    expect(target).to_have_value("")


def test_deleting_a_community_asks_first_and_closes_the_inspector(studio: Page):
    node(studio, "c-community-alpha").locator("strong").click()
    delete = inspector(studio).get_by_role("button", name="Delete community", exact=True)
    delete.click()
    dialog = studio.get_by_role("alertdialog", name="Delete community?", exact=True)
    expect(dialog).to_contain_text("alpha to gamma")
    dialog.get_by_role("button", name="Cancel", exact=True).click()
    expect(node(studio, "c-community-alpha")).to_be_visible()
    delete.click()
    dialog.get_by_role("button", name="Delete community", exact=True).click()
    expect(node(studio, "c-community-alpha")).to_have_count(0)
    expect(
        inspector(studio).get_by_role("heading", name="MCP connections", exact=True)
    ).to_be_visible()


def test_a_default_community_says_it_is_fixed_and_has_no_switch(studio: Page):
    node(studio, "c-default-goodbye").locator("strong").click()
    panel = inspector(studio)
    expect(panel.get_by_role("heading", name="Goodbye", exact=True)).to_be_visible()
    expect(panel.get_by_text("Default community · 1 agent", exact=True)).to_be_visible()
    expect(panel.get_by_text("Fixed", exact=True)).to_be_visible()
    expect(panel.get_by_text(re.compile("Default communities are fixed"))).to_be_visible()
    expect(panel.locator("input, select, textarea, [role=switch], [role=tab]")).to_have_count(0)
    expect(panel.get_by_role("button", name="Delete community", exact=True)).to_have_count(0)


def set_history_fault(host: dict, agent_id: str, **fault) -> None:
    with api_client(host, EDITOR) as client:
        path = f"/v2/agents/{agent_id}/revisions"
        assert client.get("/_test/fault", params={"path": path, **fault}).is_success


def last_published(page: Page) -> Locator:
    return inspector(page).get_by_test_id("agent-last-published")


def test_history_lists_the_revisions_that_changed_an_agent(browser: Browser, inspector_host):
    graph = inspector_graph()
    alpha = next(agent for agent in graph["agents"] if agent["agentId"] == "agent-alpha")
    agent = {**graph["agents"][-1], "agentId": "agent-history", "name": "Chronicle"}
    graph["agents"].append(agent)
    changed = []
    for number in range(12):
        agent["prompt"] = f"Prompt {number}"
        changed.insert(0, f"R{publish_graph(inspector_host, graph, EDITOR)['revisionNumber']}")
        alpha["prompt"] = f"Another agent {number}"
        publish_graph(inspector_host, graph, EDITOR)
    context, page = signed_in(browser, inspector_host, user=EDITOR, target="/studio")
    try:
        node(page, "a-agent-history").click()
        expect(last_published(page)).to_have_text(
            re.compile(rf"Last published {MINUTE} UTC · Fixture inspector-one · {changed[0]}$")
        )
        panel = open_tab(page, "History")
        rows = panel.get_by_role("listitem")
        expect(rows.locator("strong")).to_have_text(changed[:10])
        expect(rows.first).to_contain_text(re.compile(f"{MINUTE} UTC · Fixture inspector-one"))
        expect(panel.get_by_text("Created agent", exact=True)).to_have_count(0)
        older = panel.get_by_role("button", name="Show older", exact=True)
        older.click()
        expect(rows.locator("strong")).to_have_text(changed)
        expect(rows.nth(10)).to_be_focused()
        expect(older).to_have_count(0)
        expect(rows.last).to_contain_text("Created agent")
        # The label must not cut off the editor's name.
        detail = rows.last.locator("strong + span")
        assert detail.evaluate("element => element.scrollWidth <= element.clientWidth")

        # The open tab stays open; the next agent's history replaces this one.
        node(page, "a-agent-alpha").click()
        expect(rows).to_have_count(10)
        expect(rows.locator("strong").first).not_to_have_text(changed[0])
    finally:
        context.close()


def test_a_new_agent_says_so_until_its_publication_reloads_the_history(studio: Page):
    node(studio, "c-community-alpha").locator("strong").click()
    studio.get_by_role("button", name="Add", exact=True).click()
    studio.get_by_role("menuitem", name="Agent", exact=True).click()
    dialog = studio.get_by_role("dialog", name="Add agent", exact=True)
    expect(dialog).to_contain_text("The agent joins alpha.")
    dialog.get_by_label("Agent name", exact=True).fill("Newcomer")
    dialog.get_by_label("Prompt", exact=True).fill("Synthetic prompt")
    dialog.get_by_role("button", name="Add", exact=True).click()
    panel = inspector(studio)
    expect(panel.get_by_role("heading", name="Newcomer", exact=True)).to_be_visible()
    expect(panel.get_by_text("Specialist · Agent in alpha", exact=True)).to_be_visible()
    expect(last_published(studio)).to_have_text("Not published yet")
    history = open_tab(studio, "History")
    expect(history.get_by_role("group", name="Not published yet", exact=True)).to_be_visible()

    publish(studio)
    expect(history.get_by_role("listitem")).to_have_count(1)
    expect(history.get_by_role("listitem")).to_contain_text("Created agent")
    revision = history.locator("strong").inner_text()
    expect(last_published(studio)).to_contain_text(revision)


def test_a_failed_history_stays_in_its_tab_and_can_be_retried(studio: Page, inspector_host):
    set_history_fault(inspector_host, "agent-peer", fail=True)
    try:
        node(studio, "a-agent-peer").click()
        expect(last_published(studio)).to_have_text("Last published: unavailable")
        expect(open_tab(studio, "Handovers").get_by_label("Handover target")).to_be_visible()
        history = open_tab(studio, "History")
        expect(history.get_by_role("alert")).to_contain_text("History unavailable")
    finally:
        set_history_fault(inspector_host, "agent-peer")
    history.get_by_role("button", name="Retry", exact=True).click()
    expect(history.get_by_role("listitem").first).to_be_visible()
    expect(history.get_by_role("alert")).to_have_count(0)


def test_a_slow_history_holds_nothing_up_and_never_replaces_a_later_one(
    studio: Page, inspector_host
):
    set_history_fault(inspector_host, "agent-peer", delay=4)
    try:
        node(studio, "a-agent-peer").click()
        history = open_tab(studio, "History")
        expect(history.get_by_role("status")).to_have_text("Loading")
        open_tab(studio, "Instructions")
        node(studio, "a-agent-third").click()
        rows = open_tab(studio, "History").get_by_role("listitem")
        expect(rows.first).to_be_visible(timeout=3000)
        shown = rows.all_inner_texts()
        studio.wait_for_timeout(5000)
        assert rows.all_inner_texts() == shown
        expect(last_published(studio)).to_contain_text(shown[0].split()[0])
    finally:
        set_history_fault(inspector_host, "agent-peer")


def test_try_in_test_lab_opens_it_or_names_the_missing_role(
    browser: Browser, studio: Page, inspector_host
):
    node(studio, "a-agent-peer").click()
    open_tab(studio, "Instructions").get_by_role("link", name="Try in Test Lab", exact=True).click()
    expect(studio.get_by_role("heading", name="Test Lab", exact=True)).to_be_visible()

    context, page = signed_in(
        browser, inspector_host, user=EDITOR, roles="editor", target="/studio"
    )
    try:
        node(page, "a-agent-peer").click()
        instructions = open_tab(page, "Instructions")
        action = instructions.get_by_role("button", name="Try in Test Lab", exact=True)
        keyboard_reach(page, action)
        expect(action).to_have_attribute("aria-disabled", "true")
        expect(action).to_have_accessible_description("Needs the tester role.")
        expect(instructions.get_by_role("link", name="Try in Test Lab")).to_have_count(0)
    finally:
        context.close()


def test_copy_keeps_the_exact_line_endings_of_the_full_prompt(browser: Browser, inspector_host):
    graph = inspector_graph()
    alpha = next(agent for agent in graph["agents"] if agent["agentId"] == "agent-alpha")
    alpha["prompt"] = "First line\r\nSecond line\r\n\r\nLast line"
    publish_graph(inspector_host, graph, EDITOR)
    context, page = signed_in(browser, inspector_host, user=EDITOR, target="/studio")
    try:
        context.grant_permissions(
            ["clipboard-read", "clipboard-write"], origin=inspector_host["ui"]
        )
        node(page, "a-agent-alpha").click()
        inspector(page).get_by_role("button", name="Preview full prompt", exact=True).click()
        dialog = page.get_by_role("dialog", name="Full prompt for voice", exact=True)
        dialog.get_by_role("button", name="Copy", exact=True).click()
        expect(dialog.get_by_role("status")).to_have_text("Copied.")
        full_prompt = compose(graph.get("conversationSettings"), alpha, "speech")
        assert alpha["prompt"] in full_prompt
        assert page.evaluate("navigator.clipboard.readText()") == full_prompt
    finally:
        context.close()


@pytest.mark.parametrize("width", [1440, 360])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_keyboard_journey_through_header_tabs_and_history(
    browser: Browser, inspector_host, theme: str, width: int
):
    graph = inspector_graph()
    peer = next(agent for agent in graph["agents"] if agent["agentId"] == "agent-peer")
    for number in range(11):
        peer["prompt"] = f"Prompt {number} {theme} {width}"
        publish_graph(inspector_host, graph, EDITOR)
    context, page = signed_in(browser, inspector_host, user=EDITOR, target="/studio")
    try:
        if theme == "dark":
            page.get_by_test_id("theme-toggle").click()
        expect_theme(page, theme)
        page.set_viewport_size({"width": width, "height": 900})
        panel, keys = inspector(page), page.keyboard

        def check() -> None:
            _check_visual_contrast(panel)
            check_axe(page)

        def next_tab(name: str) -> Locator:
            keys.press("ArrowRight")
            expect(tab(page, name)).to_be_focused()
            opened = panel.get_by_role("tabpanel", name=name, exact=True)
            expect(opened).to_be_visible()
            return opened

        card = node(page, "a-agent-peer")
        keyboard_reach(page, card)
        keys.press("Enter")
        toggle = panel.get_by_role("switch", name="Enabled", exact=True)
        keyboard_reach(page, toggle)
        keys.press("Space")
        expect(toggle).to_be_checked()
        expect(panel.get_by_text("Changed in draft", exact=True)).to_be_visible()

        keyboard_reach(page, tab(page, "Instructions"))
        prompt = panel.get_by_label("Agent prompt", exact=True)
        keyboard_reach(page, layer(page, "Agent prompt"))
        keys.press("Enter")
        keyboard_reach(page, prompt)
        keys.type("Typed by keyboard. ")
        check()
        text_mode = panel.get_by_role("button", name="Text", exact=True)
        keyboard_reach(page, text_mode)
        keys.press("Space")
        expect(text_mode).to_have_attribute("aria-pressed", "true")
        add = panel.get_by_role("button", name="Add Text addition", exact=True)
        keyboard_reach(page, add)
        keys.press("Enter")
        addition = panel.get_by_label("Text addition", exact=True)
        expect(addition).to_be_focused()
        keys.type(ADDITION)
        remove = panel.get_by_role("button", name="Remove Text addition", exact=True)
        keyboard_reach(page, remove)
        expect(panel.get_by_text("New", exact=True)).to_be_visible()
        keys.press("Enter")
        expect(add).to_be_focused()
        keys.press("Enter")
        expect(addition).to_be_focused()
        keys.type(ADDITION)
        preview = panel.get_by_role("button", name="Preview full prompt", exact=True)
        keyboard_reach(page, panel.get_by_label("Handover description", exact=True))
        keys.press("Tab")
        expect(preview).to_be_focused()
        keys.press("Enter")
        dialog = page.get_by_role("dialog", name="Full prompt for text", exact=True)
        full_text = re.compile(f"Typed by keyboard. .*{ADDITION}$", re.DOTALL)
        expect(dialog.get_by_role("textbox")).to_have_value(full_text)
        _check_visual_contrast(dialog)
        check_axe(page)
        keys.press("Escape")
        expect(dialog).to_be_hidden()
        expect(preview).to_be_focused()
        keyboard_reach(page, tab(page, "Instructions"))
        next_tab("Handovers")
        check()
        next_tab("Tools")
        check()
        history = next_tab("History")
        rows = history.get_by_role("listitem")
        expect(rows).to_have_count(10)
        check()
        keyboard_reach(page, history.get_by_role("button", name="Show older", exact=True))
        keys.press("Enter")
        expect(rows.nth(10)).to_be_focused()
        keyboard_reach(page, tab(page, "History"))
        keys.press("Home")
        expect(addition).to_have_value(ADDITION)

        if width < 960:
            keys.press("Escape")
            expect(panel).to_be_hidden()
            expect(card).to_be_focused()
        keyboard_reach(page, node(page, "c-community-alpha"))
        keys.press("Enter")
        expect(panel.get_by_role("heading", name="alpha", exact=True)).to_be_visible()
        keyboard_reach(page, tab(page, "Settings"))
        check()
        next_tab("Connections")
        check()
        keyboard_reach(page, panel.get_by_role("button", name="Delete connection alpha to gamma"))

        if width < 960:
            keys.press("Escape")
            expect(panel).to_be_hidden()
        standard = page.get_by_role("region", name="Standard system", exact=True)
        shared_texts = standard.get_by_role("link", name=re.compile("^Text"))
        keyboard_reach(page, shared_texts)
        _check_visual_contrast(standard)
        check_axe(page)
        keys.press("Enter")
        sections = page.get_by_role("navigation", name="Channel sections", exact=True)
        opened = sections.get_by_role("button", name=re.compile("^Text"))
        expect(opened).to_have_attribute("aria-current", "true")
        page.go_back()
        node(page, "a-agent-peer").click()
        layer(page, "Agent prompt").click()
        expect(prompt).to_have_value(re.compile("Typed by keyboard. "))
        expect(layer(page, "Text addition")).to_be_visible()
    finally:
        context.close()
