"""The Studio inspector: header, tabs and the settings they hold, against an owned test host."""

import re

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from management_app.services.default_prompts import WELCOME_PROMPT, compose
from tests.browser.test_configuration_editor import (
    api_client,
    check_model_choice,
    keyboard_reach,
    node,
    publish,
    publish_graph,
    set_status,
)
from tests.browser.test_display import _check_visual_contrast
from tests.browser.test_frame import DISPLAY, signed_in
from tests.browser.test_releases import check_axe
from tests.browser.test_studio import inspector, studio_graph
from tests.browser.test_theme import expect_theme, wait_until
from tests.conftest import EXPECT_TIMEOUT_MS

pytestmark = pytest.mark.browser

EDITOR = "inspector-one"
ADDITION = "Added by keyboard."
MINUTE = r"\d{1,2} \w{3,4}, \d\d:\d\d"
MULTILINE_PROMPT = "First line\r\nSecond line\r\n\r\nLast line"

ADD_TARGET = "Add a handover target"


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
    rows = handovers.get_by_role("list", name="Handovers", exact=True).get_by_role("listitem")
    expect(rows.locator("strong")).to_have_text(["Peer", "gamma", "Routing", "Goodbye"])
    expect(rows.first).to_contain_text("Not offered to callers: this agent is disabled")
    expect(rows.last).to_contain_text("can't be removed")
    expect(rows.get_by_text("Locked", exact=True)).to_have_count(2)
    expect(handovers.get_by_role("button", name=ADD_TARGET, exact=True)).to_be_visible()
    tools = open_tab(studio, "Tools")
    tool_button(studio).click()
    expect(tools.get_by_role("checkbox", name="lookup", exact=True)).to_be_checked()
    expect(tools.get_by_role("button", name="Remove from agent", exact=True)).to_be_visible()
    expect(tools.get_by_role("button", name="Apply constraints", exact=True)).to_be_visible()

    node(studio, "a-agent-welcome").click()
    expect(panel.get_by_text("Pre-defined · Entry agent of Welcome", exact=True)).to_be_visible()
    expect(panel.get_by_role("switch", name="Enabled", exact=True)).to_be_disabled()
    expect(panel.get_by_role("button", name="Delete agent", exact=True)).to_have_count(0)
    restore = open_tab(studio, "Instructions").get_by_role("button", name="Restore default")
    prompt_layer, changed = layer(studio, "Agent prompt"), "Synthetic edited prompt"
    prompt_layer.click()
    prompt = panel.get_by_label("Agent prompt", exact=True)
    prompt.fill(changed)
    keyboard_reach(studio, restore)
    expect(prompt_layer).to_contain_text(f"{len(changed)} bytes")
    studio.keyboard.press("Enter")
    expect(prompt).to_have_value(WELCOME_PROMPT)
    expect(prompt_layer).to_contain_text(f"{len(WELCOME_PROMPT.encode()):,} bytes")
    open_tab(studio, "Handovers")
    expect(rows).to_have_count(1)
    expect(rows).to_contain_text("Happens automatically after the greeting")
    expect(rows.get_by_role("button")).to_have_count(0)
    node(studio, "a-agent-goodbye").click()
    expect(handovers).to_have_text("Goodbye hands over to no one.")


def test_the_model_choice_follows_name_and_community(studio: Page, inspector_host):
    set_status(inspector_host, "fast")
    try:
        studio.reload()
        expect(studio.get_by_test_id("studio-canvas")).to_be_visible()
        node(studio, "a-agent-alpha").click()
        instructions = open_tab(studio, "Instructions")
        expect(instructions.get_by_role("combobox", name="Model", exact=True)).to_be_visible()
        fields = instructions.locator("input, select, textarea")
        names = fields.evaluate_all("fields => fields.map(field => field.labels[0].textContent)")
        assert names == ["Name", "Community", "Model", "Handover description"]
        node(studio, "a-agent-routing").click()
        open_tab(studio, "Instructions")
        choice = check_model_choice(studio, "Fast")
        check_axe(studio)
        studio.set_viewport_size({"width": 320, "height": 800})
        expect(choice).to_be_visible()
        assert studio.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        keyboard_reach(studio, choice)
        studio.keyboard.press("t")
        expect(choice).to_have_value("thorough")
    finally:
        set_status(inspector_host, "up")


def test_only_routing_says_that_it_reaches_every_agent_of_its_communities(studio: Page):
    text = (
        "Routing can hand over to any enabled agent of these communities, even without a link. "
        "If no other agent fits better, the entry agent gets the request."
    )
    for agent in ("alpha", "welcome", "goodbye"):
        node(studio, f"a-agent-{agent}").click()
        expect(open_tab(studio, "Handovers").get_by_text(text)).to_have_count(0)
    node(studio, "a-agent-routing").click()
    handovers = open_tab(studio, "Handovers")
    sentence = handovers.get_by_text(text, exact=True)
    expect(sentence).to_be_visible()
    first = (
        handovers.get_by_role("list", name="Handovers", exact=True).get_by_role("listitem").first
    )
    above, below = sentence.bounding_box(), first.bounding_box()
    assert above and below and above["y"] + above["height"] <= below["y"]
    assert sentence.evaluate("e => e.tabIndex < 0 && !e.querySelector('a, button, [tabindex]')")
    studio.set_viewport_size({"width": 320, "height": 800})
    expect(sentence).to_be_visible()
    assert sentence.evaluate(
        """e => {
            const box = e.getBoundingClientRect();
            return e.scrollWidth <= e.clientWidth && box.left >= 0 && box.right <= innerWidth;
        }"""
    )


def test_the_way_back_to_the_entry_agent_is_a_locked_row(studio: Page):
    node(studio, "a-agent-peer").click()
    handovers = open_tab(studio, "Handovers")
    rows = handovers.get_by_role("list", name="Handovers", exact=True).get_by_role("listitem")
    expect(rows.locator("strong")).to_have_text(["Alpha entry", "gamma", "Routing", "Goodbye"])
    way_back = rows.first
    expect(way_back).to_contain_text("Entry agent of this community · can't be removed")
    expect(way_back.get_by_text("Locked", exact=True)).to_be_visible()
    # A locked row has nothing that takes the focus; the row of a connection has its button.
    focusable = "a[href], button, input, select, textarea, [tabindex]:not([tabindex='-1'])"
    expect(way_back.locator(focusable)).to_have_count(0)
    expect(rows.nth(1).locator(focusable)).to_have_count(1)
    studio.set_viewport_size({"width": 320, "height": 800})
    expect(way_back).to_be_visible()
    way_back.scroll_into_view_if_needed()
    assert way_back.evaluate(
        """e => {
            const box = e.getBoundingClientRect();
            return e.scrollWidth <= e.clientWidth && box.left >= 0 && box.right <= innerWidth;
        }"""
    )
    check_axe(studio)


@pytest.mark.parametrize(
    ("agent", "more"),
    [
        (
            "a-agent-alpha",
            " Routing and other communities also read the community's routing description.",
        ),
        ("a-agent-peer", ""),
    ],
)
def test_the_handover_description_says_who_reads_it(studio: Page, agent: str, more: str):
    node(studio, agent).click()
    instructions = open_tab(studio, "Instructions")
    expect(instructions.locator("#prompt-stack-description-readers")).to_have_text(
        "Read by colleagues and by agents of other communities to decide on a handover. "
        "Other communities read only the beginning." + more
    )


def test_handovers_are_added_and_removed_and_the_focus_follows(studio: Page):
    node(studio, "a-agent-alpha").click()
    handovers = open_tab(studio, "Handovers")
    rows = handovers.get_by_role("list", name="Handovers", exact=True).get_by_role("listitem")
    handovers.get_by_role("button", name=ADD_TARGET, exact=True).click()
    targets = studio.get_by_role("dialog", name=ADD_TARGET, exact=True)
    colleagues = targets.get_by_role("group", name="Same community", exact=True)
    third = colleagues.get_by_role("button", name=re.compile("^Third"))
    expect(third).to_contain_text("Disabled, not offered to callers")
    targets.get_by_role("searchbox", name="Filter handover targets", exact=True).fill("nobody")
    expect(targets).to_contain_text("No target matches this filter.")
    targets.get_by_role("searchbox").fill("thi")
    third.click()
    expect(targets).to_have_count(0)
    expect(rows.nth(1)).to_be_focused()
    expect(rows.nth(1)).to_contain_text("Third")
    expect(inspector(studio).get_by_text("3 handovers", exact=True)).to_be_visible()

    rows.first.get_by_role("button", name="Remove handover to Peer", exact=True).click()
    expect(rows).to_have_count(4)
    expect(rows.first).to_contain_text("Third")
    expect(rows.first).to_be_focused()

    handovers.get_by_role("button", name=ADD_TARGET, exact=True).click()
    others = targets.get_by_role("group", name="Other communities", exact=True)
    expect(others).to_contain_text("applies to every agent")
    others.get_by_role("button", name="beta", exact=True).click()
    expect(rows.nth(1)).to_contain_text("beta")
    expect(rows.nth(1)).to_be_focused()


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
        inspector(studio).get_by_role("button", name="Manage tools and connections", exact=True)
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
    constraints = inspector(studio).get_by_label("Input constraints", exact=True)
    prompt.click()
    studio.keyboard.press("ControlOrMeta+A")
    sent.clear()
    studio.keyboard.type("Typed just before the change")
    open_tab(studio, "Handovers")
    expect(prompt).to_be_hidden()
    open_tab(studio, "Tools")
    tool_button(studio).click()
    applied = constraints.input_value()
    constraints.fill('{"unapplied": true}')
    open_tab(studio, "Instructions")
    expect(prompt).to_have_value("Typed just before the change")
    edits = [frame for frame in sent if "edit_agent" in frame]
    assert 1 <= len(edits) < len("Typed just before the change")
    open_tab(studio, "Tools")
    expect(constraints).to_have_value('{"unapplied": true}')
    open_tab(studio, "Handovers")

    node(studio, "a-agent-peer").click()
    expect(inspector(studio).get_by_role("heading", name="Peer", exact=True)).to_be_visible()
    expect(tab(studio, "Handovers")).to_have_attribute("aria-selected", "true")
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
    tool_button(studio).click()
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
        inspector(studio).get_by_role("button", name="Manage tools and connections", exact=True)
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


def tool_rows(page: Page) -> Locator:
    return inspector(page).get_by_role("list", name="Tools of this agent").get_by_role("listitem")


def tool_button(page: Page) -> Locator:
    return tool_rows(page).get_by_role("button", name="Public lookup")


def tool_agent(name: str, **assignment) -> dict:
    """An agent of its own for a test that changes or blocks its tool."""
    graph = inspector_graph()
    alpha = next(agent for agent in graph["agents"] if agent["agentId"] == "agent-alpha")
    identifier = f"agent-{name.lower()}"
    given = [
        {**item, "agentId": identifier} | assignment for item in alpha["capabilityAssignments"]
    ]
    agent = {**graph["agents"][-1], "agentId": identifier, "name": name}
    graph["agents"].append(agent | {"capabilityAssignments": given})
    return graph


def block_action(host: dict, agent_id: str) -> None:
    """A security decision against the action of the fixture tool, for one agent."""
    with api_client(host, EDITOR) as client:
        etag = client.get("/_test/permission-etag").raise_for_status().json()
        action = {"agentId": agent_id, "toolId": "tool-public", "actionName": "lookup"}
        client.put(
            "/v1/security/revocations",
            json={
                "disabledToolIds": [],
                "disabledConnectionIds": [],
                "revokedAssignments": [action],
            },
            headers={
                "If-Match": etag,
                "X-CSRF-Token": client.get("/auth/session").json()["csrf"],
                "Origin": host["ui"],
            },
        ).raise_for_status()


def limit_tool(page: Page, constraints: str) -> None:
    inspector(page).get_by_label("Input constraints", exact=True).fill(constraints)
    inspector(page).get_by_role("button", name="Apply constraints", exact=True).click()


def test_the_tools_tab_says_which_tools_an_agent_has_and_whether_they_work(
    studio: Page, inspector_host
):
    set_history_fault(inspector_host, "agent-alpha", "blocked-tools", delay=4)
    try:
        node(studio, "a-agent-alpha").click()
        tools = open_tab(studio, "Tools")
        reading = tools.get_by_role("status")
        expect(reading).to_have_text("Reading the states of the tools…")
        expect(tool_rows(studio)).to_have_count(1)
        expect(tool_rows(studio)).to_contain_text(re.compile("Checking$"))
        expect(tool_rows(studio)).to_contain_text(
            re.compile("Public lookup.*read only · Reviewed connection.*Reviewed$"), timeout=10_000
        )
        expect(reading).to_have_text("")
    finally:
        set_history_fault(inspector_host, "agent-alpha", "blocked-tools")
    node(studio, "a-agent-peer").click()
    expect(tools.get_by_text("This agent has no tools yet.", exact=True)).to_be_visible()
    node(studio, "a-agent-welcome").click()
    expect(tools).to_have_text("Pre-defined agents can't use tools.")


def test_unreadable_states_say_so_and_leave_editing_alone(studio: Page, inspector_host):
    set_history_fault(inspector_host, "agent-alpha", "blocked-tools", fail=True)
    try:
        node(studio, "a-agent-alpha").click()
        tools = open_tab(studio, "Tools")
        expect(tools.get_by_role("alert")).to_contain_text("couldn't be read")
        expect(tool_rows(studio)).to_contain_text("State unknown")
        tool_button(studio).click()
        limit_tool(studio, '{"type": "object"}')
        expect(inspector(studio).get_by_text("Changed in draft", exact=True)).to_be_visible()
        tool_button(studio).click()
    finally:
        set_history_fault(inspector_host, "agent-alpha", "blocked-tools")
    tools.get_by_role("button", name="Retry", exact=True).click()
    expect(tool_rows(studio)).to_contain_text(re.compile("Reviewed$"))
    expect(tools.get_by_role("alert")).to_have_count(0)


def test_only_a_security_block_shows_as_blocked_and_no_publication_adds_one(
    browser: Browser, inspector_host
):
    publish_graph(inspector_host, tool_agent("Spent"), EDITOR)
    context, page = signed_in(browser, inspector_host, user=EDITOR, target="/studio")
    try:
        page.set_viewport_size({"width": 1440, "height": 900})
        node(page, "a-agent-spent").click()
        tools = open_tab(page, "Tools")
        expect(tool_button(page)).to_contain_text(re.compile("Reviewed$"))
        tool_button(page).click()
        expect(tools.get_by_role("note", name="Warning")).to_have_count(0)
        limit_tool(page, '{"type": "object", "maxProperties": 1}')
        publish(page)
        expect(inspector(page).get_by_text("Changed in draft", exact=True)).to_have_count(0)
        expect(tool_button(page)).to_contain_text(re.compile("Reviewed$"))
        block_action(inspector_host, "agent-spent")
        page.reload()
        node(page, "a-agent-spent").click()
        open_tab(page, "Tools")
        expect(tool_button(page)).to_contain_text(re.compile("Blocked$"))
        tool_button(page).click()
        expect(tools.get_by_text("blocked action: lookup")).to_be_visible()
    finally:
        context.close()


def test_an_open_tool_refuses_the_last_action_and_invalid_constraints(studio: Page):
    node(studio, "a-agent-alpha").click()
    tools = open_tab(studio, "Tools")
    tool_button(studio).click()
    action = tools.get_by_role("checkbox", name="lookup", exact=True)
    action.click()
    expect(tools.get_by_role("status").filter(has_text="Remove the tool instead")).to_be_visible()
    expect(action).to_be_checked()
    expect(tools.get_by_text("Each call checks its input")).to_be_visible()
    limits = tools.get_by_label("Input constraints", exact=True)
    limit_tool(studio, '{"type": "no-such-type"}')
    expect(tools.get_by_role("alert").filter(has_text="valid JSON Schema")).to_be_visible()
    expect(limits).to_have_value('{"type": "no-such-type"}')
    expect(inspector(studio).get_by_text("Changed in draft", exact=True)).to_have_count(0)
    limit_tool(studio, '{"type":"object"}')
    expect(limits).to_have_value('{"type": "object"}')
    expect(inspector(studio).get_by_text("Changed in draft", exact=True)).to_be_visible()

    # Another selection closes the row.
    node(studio, "a-agent-third").click()
    expect(tools.get_by_text("This agent has no tools yet.", exact=True)).to_be_visible()
    node(studio, "a-agent-alpha").click()
    expect(tool_button(studio)).to_have_attribute("aria-expanded", "false")
    tool_button(studio).click()
    tools.get_by_role("button", name="Remove from agent", exact=True).click()
    expect(tool_rows(studio)).to_have_count(0)


def test_adding_a_reviewed_tool_opens_its_row(studio: Page):
    node(studio, "a-agent-alpha").click()
    tools = open_tab(studio, "Tools")
    add = tools.get_by_role("button", name="Add a reviewed tool", exact=True)
    offered = tools.get_by_role("list", name="Reviewed tools").get_by_role("listitem")
    tool_button(studio).click()
    tools.get_by_role("button", name="Remove from agent", exact=True).click()
    expect(tool_rows(studio)).to_have_count(0)
    expect(add).to_be_focused()

    add.click()
    find = tools.get_by_label("Filter tools", exact=True)
    expect(find).to_be_focused()
    expect(offered).to_have_count(3)
    find.fill("remote")
    expect(offered).to_have_count(1)
    remote = offered.get_by_role("button", name="Remote")
    expect(remote).to_have_attribute("aria-disabled", "true")
    expect(remote).to_contain_text("Add the connection Second connection first.")
    remote.dispatch_event("click")
    find.fill("lookup")
    # A single action needs no question.
    offered.get_by_role("button", name=re.compile("^Public lookup")).click()
    expect(tool_button(studio)).to_be_focused()
    expect(tool_button(studio)).to_have_attribute("aria-expanded", "true")
    expect(tools.get_by_role("checkbox", name="lookup", exact=True)).to_be_checked()
    expect(tool_rows(studio)).to_have_count(1)

    # Several actions: the editor chooses, and another selection drops the question.
    question = tools.get_by_role("group", name="Records", exact=True)
    for agent in ("alpha", "third"):
        node(studio, f"a-agent-{agent}").click()
        expect(question).to_have_count(0)
        add.click()
        offered.get_by_role("button", name="Records").click()
        expect(question).to_be_focused()
    question.get_by_role("checkbox", name="record-1", exact=True).click()
    expect(tool_rows(studio)).to_have_count(1)
    expect(tools.get_by_role("checkbox", name="record-1", exact=True)).to_be_checked()
    other = tools.get_by_role("checkbox", name="record-2", exact=True)
    expect(other).not_to_be_checked()
    expect(other).to_be_enabled()

    # A tool that is off gets no other action.
    tools.get_by_role("button", name="Manage tools and connections", exact=True).click()
    dialog = studio.get_by_role("dialog", name="Manage tools and connections", exact=True)
    records = dialog.get_by_role("group", name="Tool Records", exact=True)
    records.get_by_label("Enabled", exact=True).click()
    studio.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    expect(other).to_be_disabled()
    expect(tools.get_by_role("checkbox", name="record-1", exact=True)).to_be_enabled()
    expect(
        tools.get_by_role("group", name="Permitted actions", exact=True)
    ).to_have_accessible_description(re.compile("^The tool and its connection must be on"))


def test_the_dialog_manages_the_tools_and_connections_of_all_agents(studio: Page):
    manage = inspector(studio).get_by_role(
        "button", name="Manage tools and connections", exact=True
    )
    dialog = studio.get_by_role("dialog", name="Manage tools and connections", exact=True)
    expect(inspector(studio).get_by_text("Select an agent or a community")).to_be_visible()
    expect(studio.get_by_test_id("tools-section")).to_have_count(0)
    manage.click()
    expect(dialog.get_by_role("note", name="Warning")).to_have_count(0)
    dialog.get_by_role("button", name="Close", exact=True).click()
    expect(manage).to_be_focused()

    node(studio, "a-agent-alpha").click()
    tools = open_tab(studio, "Tools")
    expect(tool_button(studio)).to_contain_text(re.compile("Reviewed$"))
    manage.click()
    tool = dialog.get_by_role("group", name="Tool Public lookup", exact=True)
    expect(tool.get_by_role("button", name="Remove tool", exact=True)).to_be_visible()
    for name in ("Reviewed MCP connection", "Reviewed tool"):
        expect(dialog.get_by_label(name, exact=True)).to_be_visible()
    for name in ("Add MCP connection", "Add tool"):
        expect(dialog.get_by_role("button", name=name, exact=True)).to_be_visible()
    connection = dialog.get_by_role("group", name="MCP connection Reviewed connection")
    connection.get_by_label("Enabled", exact=True).click()
    expect(connection.get_by_label("Enabled", exact=True)).not_to_be_checked()
    studio.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    expect(manage).to_be_focused()
    expect(tools).to_be_visible()
    expect(tool_button(studio)).to_contain_text(re.compile("Off$"))


def test_a_full_agent_says_why_it_gets_no_other_tool(browser: Browser, inspector_host):
    graph = tool_agent(
        "Full",
        toolId="tool-records",
        permittedActionNames=[f"record-{number}" for number in range(128)],
    )
    records = {**graph["tools"][0], "toolId": "tool-records", "name": "Records"}
    graph["tools"].append(records | {"mcpConnectionId": None})
    publish_graph(inspector_host, graph, EDITOR)
    context, page = signed_in(browser, inspector_host, user=EDITOR, target="/studio")
    try:
        page.set_viewport_size({"width": 1440, "height": 900})
        node(page, "a-agent-full").click()
        tools = open_tab(page, "Tools")
        expect(tools.get_by_role("button", name="Add a reviewed tool")).to_be_disabled()
        expect(tools.get_by_role("group", name="Add", exact=True)).to_have_accessible_description(
            "This agent reached the limit of 128 tools and actions."
        )
    finally:
        context.close()


def set_history_fault(host: dict, agent_id: str, read: str = "revisions", **fault) -> None:
    with api_client(host, EDITOR) as client:
        path = f"/v2/agents/{agent_id}/{read}"
        assert client.get("/_test/fault", params={"path": path, **fault}).is_success


def sent_history_faults(host: dict, agent_id: str) -> int:
    """How many delayed answers for the agent the server has sent."""
    with api_client(host, EDITOR) as client:
        path = f"/v2/agents/{agent_id}/revisions"
        return client.get("/_test/sent-faults", params={"path": path}).json()["count"]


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
        expect(rows.first).to_contain_text(re.compile(f"{MINUTE} · Fixture inspector-one"))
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
        expect(open_tab(studio, "Handovers").get_by_role("listitem")).to_have_count(4)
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
    sent = sent_history_faults(inspector_host, "agent-peer")
    try:
        node(studio, "a-agent-peer").click()
        history = open_tab(studio, "History")
        expect(history.get_by_role("status")).to_have_text("Loading")
        open_tab(studio, "Instructions")
        node(studio, "a-agent-third").click()
        rows = open_tab(studio, "History").get_by_role("listitem")
        expect(rows.first).to_be_visible(timeout=3000)
        shown = rows.all_inner_texts()
        wait_until(
            studio,
            lambda: sent_history_faults(inspector_host, "agent-peer") > sent,
            attempts=EXPECT_TIMEOUT_MS // 100,
        )
        # This proves that the slow answer was sent, and that the server handled two later
        # events of this session. It doesn't prove that the load behind the slow answer has
        # ended, because a load that is no longer wanted sends the page nothing.
        open_tab(studio, "Instructions")
        open_tab(studio, "History")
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


def test_shared_layers_and_the_voice_part_open_their_section_of_channels(studio: Page):
    def follow(link: Locator, section: str) -> None:
        # Channels also opens Voice for an unknown section, so the target counts as well.
        expect(link).to_have_attribute("href", f"/channels?section={section.lower()}")
        link.click()
        sections = studio.get_by_role("navigation", name="Channel sections", exact=True)
        opened = sections.get_by_role("button", name=re.compile(f"^{section}"))
        expect(opened).to_have_attribute("aria-current", "true")
        studio.go_back()

    for mode in ("Voice", "Text"):
        node(studio, "a-agent-peer").click()
        instructions = open_tab(studio, "Instructions")
        instructions.get_by_role("button", name=mode, exact=True).click()
        follow(instructions.get_by_role("link", name="Global prompt"), mode)
    standard = studio.get_by_role("region", name="Standard system", exact=True)
    follow(standard.get_by_role("link", name=re.compile("^Voice")), "Voice")


def test_copy_keeps_the_exact_line_endings_of_the_full_prompt(browser: Browser, inspector_host):
    graph = inspector_graph()
    alpha = next(agent for agent in graph["agents"] if agent["agentId"] == "agent-alpha")
    alpha["prompt"] = MULTILINE_PROMPT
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


@pytest.mark.parametrize("line_endings", ["\r\n", "\r"], ids=["crlf", "cr"])
def test_undoing_an_unsent_multiline_prompt_edit_does_not_warn(page: Page, line_endings: str):
    from management_app.components.configuration_graph import GUARD_CODE, LEAVE_CODE
    from management_app.components.controls import UNANSWERED_CODE

    page.set_content('<textarea aria-label="Agent prompt"></textarea>')
    page.add_script_tag(content=LEAVE_CODE + UNANSWERED_CODE + GUARD_CODE)
    page.evaluate(
        """text => {
            const prompt = document.querySelector("textarea");
            prompt.value = prompt.dataset.serverText = text;
            window.useEffect = effect => effect();
            CallerConfigurationLeaveGuard({dirty: false});
        }""",
        MULTILINE_PROMPT.replace("\r\n", line_endings),
    )
    prompt = page.get_by_role("textbox", name="Agent prompt")
    original = prompt.input_value()
    can_leave = '() => window.dispatchEvent(new Event("beforeunload", {cancelable: true}))'

    prompt.fill(original + "!")
    assert not page.evaluate(can_leave)
    prompt.fill(original)
    assert page.evaluate(can_leave)


def _keyboard_handovers(page: Page, handovers: Locator) -> None:
    """Add and remove handovers of Peer with the keyboard; the draft ends as it began."""
    keys, rows = page.keyboard, handovers.get_by_role("listitem")
    opener = handovers.get_by_role("button", name=ADD_TARGET, exact=True)
    targets = page.get_by_role("dialog", name=ADD_TARGET, exact=True)
    dialog = page.get_by_role("alertdialog")

    def add_target(text: str, name: str) -> None:
        keyboard_reach(page, opener)
        keys.press("Enter")
        expect(targets.get_by_role("searchbox")).to_be_focused()
        keys.type(text)
        choices = targets.get_by_role("group").get_by_role("button")
        expect(choices).to_have_count(1)
        _check_visual_contrast(targets)
        check_axe(page)
        keyboard_reach(page, choices)
        keys.press("Enter")
        expect(targets).to_have_count(0)
        expect(rows.filter(has_text=name).first).to_be_focused()

    # The way back to the entry agent is a locked row, until an arrow leads there.
    expect(rows).to_have_count(4)
    expect(rows.first).to_contain_text("Locked")
    add_target("alpha", "Alpha entry")
    expect(rows).to_have_count(4)
    keyboard_reach(page, handovers.get_by_role("button", name="Remove handover to Alpha entry"))
    keys.press("Enter")
    expect(rows).to_have_count(4)
    expect(rows.first).to_contain_text("Locked")
    expect(rows.first).to_be_focused()

    keyboard_reach(page, opener)
    keys.press("Enter")
    expect(targets.get_by_role("searchbox")).to_be_focused()
    keys.press("Escape")
    expect(targets).to_have_count(0)
    expect(opener).to_be_focused()

    remove = handovers.get_by_role("button", name="Remove handover to gamma", exact=True)
    keyboard_reach(page, remove)
    keys.press("Enter")
    expect(dialog).to_contain_text("Every agent of alpha loses this handover")
    keys.press("Escape")
    expect(dialog).to_have_count(0)
    expect(remove).to_be_focused()
    keys.press("Enter")
    check_axe(page)
    keyboard_reach(page, dialog.get_by_role("button", name="Remove handover", exact=True))
    keys.press("Enter")
    expect(rows).to_have_count(3)
    expect(rows.nth(1)).to_be_focused()
    add_target("gamma", "gamma")


def _keyboard_routing(page: Page) -> None:
    """Cancel and then confirm that Routing no longer leads to alpha. Its card counts only
    enabled communities, so without gamma."""
    keys, card = page.keyboard, node(page, "c-default-routing")
    rows = inspector(page).get_by_role("tabpanel", name="Handovers").get_by_role("listitem")
    dialog = page.get_by_role("alertdialog")
    remove = rows.get_by_role("button", name="Remove handover to alpha", exact=True)
    keyboard_reach(page, node(page, "a-agent-routing"))
    keys.press("Enter")
    keyboard_reach(page, tab(page, "Instructions"))
    keys.press("ArrowRight")
    expect(tab(page, "Handovers")).to_be_focused()
    expect(rows.locator("strong")).to_have_text(["alpha", "gamma", "Goodbye"])
    keyboard_reach(page, remove)
    keys.press("Enter")
    expect(dialog).to_contain_text("Routing no longer leads callers of any agent to alpha.")
    keyboard_reach(page, dialog.get_by_role("button", name="Cancel", exact=True))
    keys.press("Enter")
    expect(dialog).to_have_count(0)
    expect(remove).to_be_focused()
    expect(rows).to_have_count(3)
    expect(card).to_have_attribute("aria-label", re.compile("routes to 1 community"))
    keys.press("Enter")
    keyboard_reach(page, dialog.get_by_role("button", name="Remove handover", exact=True))
    keys.press("Enter")
    expect(rows.locator("strong")).to_have_text(["gamma", "Goodbye"])
    expect(rows.first).to_be_focused()
    expect(card).to_have_attribute("aria-label", re.compile("routes to 0 communities"))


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
        # The legend opens or stays closed for the width at which the canvas appears.
        card = node(page, "a-agent-peer")
        expect(card).to_be_visible()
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
        # The description comes right before the buttons.
        keyboard_reach(page, preview)
        keys.press("Shift+Tab")
        expect(panel.get_by_label("Handover description", exact=True)).to_be_focused()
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
        handovers = next_tab("Handovers")
        check()
        _keyboard_handovers(page, handovers)
        check()
        keyboard_reach(page, tab(page, "Handovers"))
        tools = next_tab("Tools")
        check()
        add = tools.get_by_role("button", name="Add a reviewed tool", exact=True)
        keyboard_reach(page, add)
        keys.press("Enter")
        expect(tools.get_by_label("Filter tools", exact=True)).to_be_focused()
        keys.type("lookup")
        offered = tools.get_by_role("list", name="Reviewed tools").get_by_role("button")
        expect(offered).to_have_count(3)
        check()
        keyboard_reach(page, offered.first)
        keys.press("Enter")
        expect(tool_button(page)).to_be_focused()
        limits = tools.get_by_label("Input constraints", exact=True)
        keyboard_reach(page, limits)
        keys.press("ControlOrMeta+a")
        keys.type('{"type": "none"}')
        keyboard_reach(page, tools.get_by_role("button", name="Apply constraints", exact=True))
        keys.press("Enter")
        expect(limits).to_have_attribute("aria-invalid", "true")
        check()
        keyboard_reach(page, limits)
        keys.press("ControlOrMeta+a")
        keys.type('{"type":"object"}')
        keyboard_reach(page, tools.get_by_role("button", name="Apply constraints", exact=True))
        keys.press("Enter")
        # The draft's own spelling shows that the constraints were applied.
        expect(limits).to_have_value('{"type": "object"}')
        expect(limits).not_to_have_attribute("aria-invalid", "true")
        manage = tools.get_by_role("button", name="Manage tools and connections", exact=True)
        keyboard_reach(page, manage)
        keys.press("Enter")
        dialog = page.get_by_role("dialog", name="Manage tools and connections", exact=True)
        expect(dialog.get_by_role("heading", name="MCP connections", exact=True)).to_be_visible()
        _check_visual_contrast(dialog)
        check_axe(page)
        connection = dialog.get_by_role("group", name="MCP connection Reviewed connection")
        enabled = connection.get_by_label("Enabled", exact=True)
        keyboard_reach(page, enabled)
        keys.press("Space")
        expect(enabled).not_to_be_checked()
        keys.press("Escape")
        expect(manage).to_be_focused()
        expect(dialog).to_have_count(0)
        expect(tool_button(page)).to_contain_text(re.compile("Off$"))
        keyboard_reach(page, tools.get_by_role("button", name="Remove from agent", exact=True))
        keys.press("Enter")
        expect(tool_rows(page)).to_have_count(0)
        expect(add).to_be_focused()
        keyboard_reach(page, tab(page, "Tools"))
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
            # On the small canvas the open legend covers the cards at the top.
            legend = page.locator(".studio-legend")
            keyboard_reach(page, legend.locator("summary"))
            keys.press("Enter")
            expect(legend).not_to_have_attribute("open", "")
        _keyboard_routing(page)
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
        tab(page, "Instructions").click()
        layer(page, "Agent prompt").click()
        expect(prompt).to_have_value(re.compile("Typed by keyboard. "))
        expect(layer(page, "Text addition")).to_be_visible()
    finally:
        context.close()


def test_compact_tightens_the_forms_shared_with_the_legacy_pages(studio: Page):
    node(studio, "a-agent-alpha").click()
    fields = open_tab(studio, "Instructions").locator("input, select, textarea")
    measure = """fields => {
        const [first, second] = fields.map(field => field.getBoundingClientRect());
        return [first.width, first.height, second.top - first.bottom];
    }"""
    width, height, space = fields.evaluate_all(measure)
    studio.evaluate("document.documentElement.dataset.density = 'compact'")
    dense = fields.evaluate_all(measure)
    assert dense[0] == width
    assert 24 <= dense[1] < height
    assert dense[2] < space
