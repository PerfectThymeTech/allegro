"""Agent Studio of the v2 console in a real browser against an owned test host."""

import re

import pytest
from playwright.sync_api import Browser, BrowserContext, Locator, Page, expect

from tests.browser.test_channels_page import PAINTED
from tests.browser.test_configuration_editor import (
    api_client,
    draw_link,
    keyboard_reach,
    node,
    outline,
    publish,
    publish_graph,
    refused,
    status,
)
from tests.browser.test_frame import DISPLAY, signed_in
from tests.browser.test_theme import contrast
from tests.conftest import capability_graph_document

pytestmark = pytest.mark.browser

EDITOR = "studio-one"
OTHER = "studio-two"
FIELDS = ["request_summary", "transfer_reason"]


def studio_graph() -> dict:
    """Every edge kind and, once gamma is enabled in the draft, every item state."""
    graph = capability_graph_document()
    graph["schemaVersion"] = "2.3.0"
    alpha, beta = graph["agents"][3:5]
    alpha |= {"name": "Alpha entry", "voiceAddition": "Speak slowly", "textAddition": ""}
    beta["name"] = "Beta entry"
    plain = {**beta, "enabled": False}
    graph["agents"] += [
        {**plain, "agentId": "agent-peer", "name": "Peer", "communityId": "community-alpha"},
        {**plain, "agentId": "agent-gamma", "name": "Gamma", "communityId": "community-gamma"},
    ]
    graph["communities"][1]["routable"] = False
    graph["communities"].append(
        {
            **graph["communities"][0],
            "communityId": "community-gamma",
            "name": "gamma",
            "entryAgentId": "agent-gamma",
            "enabled": False,
        }
    )
    graph["relationships"] = [
        {
            "relationshipId": "alpha-peer",
            "sourceAgentId": "agent-alpha",
            "targetAgentId": "agent-peer",
            "allowedContextFields": FIELDS,
        }
    ]
    graph["communityConnections"] = [
        {
            "connectionId": "alpha-gamma",
            "sourceCommunityId": "community-alpha",
            "targetCommunityId": "community-gamma",
            "allowedContextFields": FIELDS,
        }
    ]
    return graph


@pytest.fixture(scope="module")
def studio_host(editor_host_factory):
    with editor_host_factory(
        graph=studio_graph(), identities=(EDITOR, OTHER), mode="local", shell_v2=DISPLAY
    ) as host:
        yield host


def open_studio(browser: Browser, host: dict) -> tuple[BrowserContext, Page]:
    context, page = signed_in(browser, host, user=EDITOR, target="/studio")
    expect(page.get_by_test_id("studio-canvas")).to_be_visible()
    fitted = moved_from(page, UNPLACED)
    page.set_viewport_size({"width": 1440, "height": 900})
    moved_from(page, fitted)
    return context, page


@pytest.fixture
def studio(browser: Browser, studio_host):
    publish_graph(studio_host, studio_graph(), EDITOR)
    context, page = open_studio(browser, studio_host)
    yield page
    context.close()


def inspector(page: Page) -> Locator:
    return page.get_by_role("complementary", name="Inspector", exact=True)


def show_outline(page: Page) -> None:
    page.get_by_role("button", name="Show outline", exact=True).click()


def test_items_and_paths_are_told_apart_by_text_icon_or_line(studio: Page):
    show_outline(studio)
    outline(studio, "gamma (Custom)").click()
    expect(node(studio, "c-community-gamma")).to_contain_text("Disabled")
    expect(inspector(studio).get_by_test_id("community-settings")).to_be_visible()
    inspector(studio).get_by_label("Enabled", exact=True).click()
    for identifier, text in (
        ("c-default-routing", "Default"),
        ("c-community-beta", "Unreachable"),
        ("c-community-gamma", "Invalid"),
    ):
        expect(node(studio, identifier)).to_contain_text(text)
    routing = node(studio, "c-default-routing")
    expect(routing).to_have_attribute(
        "aria-label", "Routing, default community, 1 agent, routes to 1 community"
    )
    outline(studio, "Gamma (Custom, Entry, Disabled)").click()
    inspector(studio).get_by_test_id("agent-settings").get_by_label("Enabled", exact=True).click()
    expect(node(studio, "c-community-gamma")).not_to_contain_text("Invalid")
    for identifier, name in (
        ("c-default-routing", "Routing, default community, 1 agent, routes to 2 communities"),
        ("c-community-alpha", "alpha, community, 2 agents"),
        ("a-agent-alpha", "Alpha entry, agent, entry agent, voice addition, 1 tool"),
        ("a-agent-peer", "Peer, agent, disabled, 0 tools"),
    ):
        expect(node(studio, identifier)).to_have_attribute("aria-label", name)
    zero_tools = node(studio, "a-agent-peer").get_by_title("0 tools", exact=True)
    expect(zero_tools).to_be_visible()
    expect(zero_tools).to_have_text("0")
    lines = {}
    for kind in ("fixed", "routing", "connection", "handover", "goodbye"):
        path = studio.locator(f'.react-flow__edge[data-id^="{kind}-"] .react-flow__edge-path').first
        expect(path).to_be_attached()
        lines[kind] = path.evaluate(
            "element => [getComputedStyle(element).strokeDasharray,"
            " getComputedStyle(element).strokeWidth].join()"
        )
    assert len(set(lines.values())) == len(lines), lines


def test_selecting_editing_and_publishing_beside_the_canvas(studio: Page, studio_host):
    panel = inspector(studio)
    expect(
        panel.get_by_role("button", name="Manage tools and connections", exact=True)
    ).to_be_visible()
    node(studio, "a-agent-alpha").click()
    expect(node(studio, "a-agent-alpha")).to_have_attribute("aria-label", re.compile("selected$"))
    settings = panel.get_by_test_id("agent-settings")
    settings.get_by_role("button", name=re.compile("^Agent prompt")).click()
    settings.get_by_label("Agent prompt", exact=True).fill("Edited beside the canvas")
    node(studio, "c-community-alpha").locator("strong").click()
    expect(panel.get_by_test_id("community-settings")).to_be_visible()
    expect(status(studio)).to_have_text("Unsaved")
    show_outline(studio)
    outline(studio, "Routing (Default)").click()
    expect(panel.get_by_test_id("default-settings")).to_be_visible()
    publish(studio)
    with api_client(studio_host, EDITOR) as client:
        agents = client.get("/v2/configuration").json()["agents"]
    assert "Edited beside the canvas" in {agent["prompt"] for agent in agents}
    panel.get_by_role("button", name="Close inspector", exact=True).click()
    expect(
        panel.get_by_role("button", name="Manage tools and connections", exact=True)
    ).to_be_visible()


def test_links_follow_the_same_rules_as_the_legacy_canvas(studio: Page):
    draw_link(studio, "c-default-welcome", "c-default-goodbye")
    refused(studio, "default community Welcome")
    draw_link(studio, "c-default-routing", "c-community-beta")
    expect(status(studio)).to_have_text("Unsaved")
    expect(node(studio, "c-community-beta")).not_to_contain_text("Unreachable")


def test_an_agent_in_the_address_is_selected_and_then_leaves_it(studio: Page):
    entries = studio.evaluate("history.length")
    studio.goto(studio.url.split("?")[0] + "?agent=agent-peer&other=1")
    expect(node(studio, "a-agent-peer")).to_have_attribute("aria-label", re.compile("selected$"))
    expect(inspector(studio).get_by_test_id("agent-settings")).to_be_visible()
    studio.wait_for_url(re.compile(r"/studio/?\?other=1$"))
    assert studio.evaluate("history.length") == entries + 1


@pytest.mark.parametrize("size", [(1440, 900), (1024, 768)])
def test_the_page_fills_the_window_without_scrolling(studio: Page, size: tuple[int, int]):
    studio.set_viewport_size({"width": size[0], "height": size[1]})
    show_outline(studio)
    node(studio, "a-agent-alpha").click()
    expect(inspector(studio).get_by_test_id("agent-settings")).to_be_visible()
    extra = studio.evaluate("""() => {
        const root = document.scrollingElement;
        const main = document.querySelector("#caller-content");
        const inspector = document.querySelector(".studio-inspector");
        return [inspector.scrollHeight - inspector.clientHeight,
            root.scrollHeight - window.innerHeight, root.scrollWidth - window.innerWidth,
            main.scrollHeight - main.clientHeight, main.scrollWidth - main.clientWidth];
    }""")
    assert max(extra) <= 0, extra
    box = studio.get_by_test_id("studio-canvas").bounding_box()
    assert box and box["width"] >= 300 and box["height"] >= size[1] * 0.6


def tab_to(page: Page, target: Locator, key: str = "Tab") -> None:
    for _ in range(80):
        if target.evaluate("element => element === document.activeElement"):
            return
        page.keyboard.press(key)
    raise AssertionError("The keyboard does not reach the item")


def test_only_usable_link_handles_appear_on_hover_and_keyboard_focus(studio: Page):
    card = node(studio, "a-agent-alpha")
    handles = card.locator(".react-flow__handle:not(.studio-anchor)")
    anchors = card.locator(".studio-anchor")
    expect(handles).to_have_count(2)
    expect(anchors).to_have_count(4)

    def shown(opacity: str) -> None:
        for handle in handles.all():
            expect(handle).to_have_css("opacity", opacity)
        for anchor in anchors.all():
            expect(anchor).to_have_css("opacity", "0")

    shown("0")
    card.hover()
    shown("1")
    studio.mouse.move(0, 0)
    shown("0")
    tab_to(studio, card)
    shown("1")


@pytest.mark.parametrize("width", [1440, 800])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_editing_with_the_keyboard_only(studio: Page, width: int, theme: str):
    drawer = width < 960
    if theme == "dark":
        studio.get_by_test_id("theme-toggle").click()
    studio.set_viewport_size({"width": width, "height": 900})
    panel, card = inspector(studio), node(studio, "a-agent-alpha")
    close = panel.get_by_role("button", name="Close inspector", exact=True)
    layer = panel.get_by_role("button", name=re.compile("^Agent prompt"))
    prompt = panel.get_by_label("Agent prompt", exact=True)
    tab_to(studio, card)
    studio.keyboard.press("Enter")
    expect(layer).to_be_visible()
    if drawer:
        expect(panel).to_be_focused()
    tab_to(studio, layer)
    studio.keyboard.press("Enter")
    tab_to(studio, prompt)
    studio.keyboard.type("Edited by keyboard. ")
    if drawer:
        studio.keyboard.press("Escape")
        expect(panel).to_be_hidden()
    else:
        tab_to(studio, close, "Shift+Tab")
        studio.keyboard.press("Enter")
        expect(close).to_be_hidden()
    expect(card).to_be_focused()
    expect(status(studio)).to_have_text("Unsaved")
    studio.keyboard.press("Space")
    expect(prompt).to_have_value(re.compile("Edited by keyboard. "))


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_adding_refusing_fixing_and_counting_with_the_keyboard_only(studio: Page, theme: str):
    if theme == "dark":
        studio.get_by_test_id("theme-toggle").click()
    keys, count = studio.keyboard, studio.get_by_test_id("nav-studio")
    sent: list[str] = []
    before = 0
    studio.on(
        "websocket", lambda socket: socket.on("framesent", lambda data: sent.append(str(data)))
    )
    studio.reload(wait_until="networkidle")
    expect(studio.get_by_test_id("studio-canvas")).to_be_visible()
    tab_to(studio, studio.get_by_test_id("nav-releases"), "Shift+Tab")
    keys.press("Enter")
    studio.wait_for_url(re.compile("/releases/?$"))
    expect(count).to_have_accessible_name("Agent Studio, 1 community with warnings")
    tab_to(studio, count)
    keys.press("Enter")
    expect(studio.get_by_test_id("studio-canvas")).to_be_visible()

    add = studio.get_by_role("button", name="Add", exact=True)
    dialog = studio.get_by_role("dialog", name="Add community", exact=True)
    for attempt in ("closed", "saved"):
        tab_to(studio, add)
        keys.press("Enter")
        expect(studio.get_by_role("menuitem", name="Community", exact=True)).to_be_focused()
        keys.press("Enter")
        name = dialog.get_by_label("Community name", exact=True)
        expect(name).to_be_focused()
        if attempt == "saved":
            # The page sends its messages in order: nothing for the editor came before this dialog.
            first = next(data for data in sent[before:] if "configuration_editor_state" in data)
            assert "open_add" in first and '"kind":"community"' in first, first
        keys.type("Welcome")
        if attempt == "closed":
            keys.press("Escape")
            expect(dialog).to_be_hidden()
            expect(add).to_be_focused()
            expect(status(studio)).to_have_text("")
            keys.press("Enter")
            blocked = studio.get_by_role("menuitem", name="Agent Select a custom community first.")
            keys.press("ArrowDown")
            expect(blocked).to_be_focused()
            before = len(sent)
            for key in ("Enter", "Space"):
                keys.press(key)
                expect(blocked).to_be_focused()
                expect(blocked.get_by_text("Select a custom community first.")).to_be_visible()
                expect(studio.get_by_role("dialog")).to_have_count(0)
            keys.press("Escape")
            expect(add).to_be_focused()
    for text in ("Invoices", "Desk", "Help"):
        keys.press("Tab")
        keys.type(text)
    keys.press("Enter")
    expect(dialog.get_by_role("alert")).to_contain_text("Welcome is the name of a default")
    tab_to(studio, name, "Shift+Tab")
    keys.press("ControlOrMeta+a")
    keys.type("Billing")
    keys.press("Enter")
    expect(dialog).to_be_hidden()
    expect(status(studio)).to_have_text("Unsaved")
    expect(inspector(studio).get_by_label("Name", exact=True)).to_have_value("Billing")

    bar = studio.get_by_test_id("studio-warnings")
    announcer = studio.get_by_test_id("studio-warnings-announcer")
    expect(announcer).to_have_text("1 community can't be reached. No handover leads to beta.")
    tab_to(studio, bar.get_by_role("button", name="Add handover from Routing to beta", exact=True))
    keys.press("Enter")
    expect(bar).to_be_hidden()
    expect(studio.locator(".studio-canvas")).to_be_focused()
    # The bar is hidden while it is empty; the live region must stay to announce the next warning.
    expect(announcer).to_have_text("")
    assert "aria-live" in announcer.evaluate("element => element.outerHTML")
    assert announcer.evaluate("element => element.checkVisibility()")
    expect(count).to_have_accessible_name("Agent Studio")
    tab_to(studio, studio.get_by_test_id("nav-releases"), "Shift+Tab")
    keys.press("Enter")
    studio.wait_for_url(re.compile("/releases/?$"))
    expect(count).to_have_accessible_name("Agent Studio")


def test_the_closing_add_menu_leaves_the_focus_in_the_dialog(studio: Page):
    # The menu closes while the text is typed, as on a slow computer.
    studio.add_style_tag(
        content=".rt-DropdownMenuContent[data-state=closed],"
        " .rt-DropdownMenuContent[data-state=closed] *"
        " { animation-duration: 150ms !important; }"
    )
    add = studio.get_by_role("button", name="Add", exact=True)
    add.focus()
    studio.keyboard.press("Enter")
    expect(studio.get_by_role("menuitem", name="Community", exact=True)).to_be_focused()
    studio.keyboard.press("Enter")
    name = studio.get_by_role("dialog").get_by_label("Community name", exact=True)
    expect(name).to_be_focused()
    studio.keyboard.type("Billing and invoices", delay=20)
    expect(studio.get_by_role("menu", include_hidden=True)).to_have_count(0)
    expect(name).to_be_focused()
    expect(name).to_have_value("Billing and invoices")


@pytest.mark.parametrize(
    "source,entry,field,target,line",
    [
        (
            "a-agent-peer",
            "Handover",
            "Handover target",
            "Alpha entry",
            "Handover: Peer to Alpha entry",
        ),
        (
            "c-community-beta",
            "Community connection",
            "Destination community",
            "alpha",
            "Connection: beta to alpha",
        ),
        # Beta can't connect to itself, so only the list of the Routing link offers it.
        ("c-community-beta", "Routing link", "Community", "beta", "Routing: Routing to beta"),
    ],
)
def test_the_add_menu_links_the_chosen_ends(
    studio: Page, source: str, entry: str, field: str, target: str, line: str
):
    added = studio.locator(f'.react-flow__edge[aria-label="{line}"]')
    expect(node(studio, "a-agent-peer")).to_be_visible()
    expect(added).to_have_count(0)
    node(studio, source).locator("strong").click()
    expect(node(studio, source)).to_have_attribute("aria-label", re.compile("selected$"))
    studio.get_by_role("button", name="Add", exact=True).click()
    studio.get_by_role("menuitem", name=entry, exact=True).click()
    dialog = studio.get_by_role("dialog")
    dialog.get_by_role("combobox", name=field, exact=True).select_option(label=target)
    dialog.get_by_role("button", name="Add", exact=True).click()
    expect(dialog).to_be_hidden()
    # A straight line has no height or no width, so Playwright calls it hidden.
    expect(added).to_have_count(1)
    expect(status(studio)).to_have_text("Unsaved")


def test_the_count_follows_the_live_revision_after_publishing(studio: Page):
    count = studio.get_by_test_id("nav-studio")
    expect(count).to_have_accessible_name("Agent Studio, 1 community with warnings")
    show_outline(studio)
    outline(studio, "gamma (Custom)").click()
    settings = inspector(studio).get_by_test_id("community-settings")
    enabled = settings.get_by_label("Enabled", exact=True)
    enabled.click()
    expect(count).to_have_accessible_name("Agent Studio, 2 communities with warnings")
    enabled.click()
    studio.get_by_role("button", name="Add handover from Routing to beta", exact=True).click()
    expect(count).to_have_accessible_name("Agent Studio")
    publish(studio)
    expect(count).to_have_accessible_name("Agent Studio")


def test_warnings_disable_or_open_the_named_community_and_a_missing_agent_has_no_action(
    browser: Browser, studio_host
):
    publish_graph(studio_host, studio_graph(), EDITOR)
    path = {"path": "/v2/configuration"}
    with api_client(studio_host, EDITOR) as client:
        client.get("/_test/fault", params=path | {"unrouted": True}).raise_for_status()
    context, page = signed_in(browser, studio_host, user=EDITOR, target="/studio")
    try:
        page.set_viewport_size({"width": 1440, "height": 900})
        bar = page.get_by_test_id("studio-warnings")
        missing = bar.locator(
            ".studio-warning", has_text="The pre-defined Routing agent is missing"
        )
        expect(missing).to_contain_text("This blocks publishing.")
        expect(missing.get_by_role("button")).to_have_count(0)
        settings = inspector(page).get_by_test_id("community-settings")
        name = settings.get_by_label("Name", exact=True)
        show_outline(page)
        # Disable must reach the named community, not the selected one.
        outline(page, "alpha (Custom)").click()
        expect(name).to_have_value("alpha")
        expect(status(page)).to_have_text("")
        bar.get_by_role("button", name="Disable: beta", exact=True).click()
        expect(status(page)).to_have_text("Unsaved")
        expect(bar.get_by_text("can't be reached")).to_have_count(0)
        expect(page.get_by_role("alertdialog").or_(page.get_by_role("dialog"))).to_have_count(0)
        expect(outline(page, "alpha (Custom)")).to_be_visible()
        outline(page, "beta (Custom)").click()
        expect(
            inspector(page).get_by_role("switch", name="Enabled", exact=True)
        ).not_to_be_checked()
        settings.get_by_label("Description (required)", exact=True).fill("")
        outline(page, "gamma (Custom)").click()
        expect(name).to_have_value("gamma")
        settings.get_by_label("Enabled", exact=True).click()
        for community in ("beta", "gamma"):
            bar.get_by_role("button", name=f"Open {community}", exact=True).click()
            expect(name).to_have_value(community)
    finally:
        with api_client(studio_host, EDITOR) as client:
            client.get("/_test/fault", params=path).raise_for_status()
        context.close()


def test_the_narrow_tools_button_opens_the_dialog_without_a_selection(studio: Page):
    studio.set_viewport_size({"width": 800, "height": 900})
    expect(inspector(studio)).to_be_hidden()
    opener = studio.get_by_role("button", name="Tools", exact=True)
    opener.click()
    dialog = studio.get_by_role("dialog", name="Manage tools and connections", exact=True)
    expect(dialog.get_by_role("heading", name="MCP connections", exact=True)).to_be_visible()
    studio.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    expect(opener).to_be_focused()
    expect(inspector(studio)).to_be_hidden()


def test_phone_drawer_keeps_keyboard_focus_out_of_the_covered_canvas_and_outline(studio: Page):
    studio.set_viewport_size({"width": 360, "height": 800})
    show_outline(studio)
    opener = outline(studio, "Alpha entry (Custom, Entry)")
    keyboard_reach(studio, opener)
    studio.keyboard.press("Enter")
    panel = inspector(studio)
    expect(panel).to_be_focused()

    back = studio.get_by_role("button", name="Reload configuration", exact=True)
    studio.keyboard.press("Shift+Tab")
    expect(back).to_be_focused()
    keyboard_reach(studio, back)
    close = panel.get_by_role("button", name="Close inspector", exact=True)
    studio.keyboard.press("Tab")
    expect(close).to_be_focused()
    keyboard_reach(studio, close)

    studio.keyboard.press("Escape")
    expect(panel).to_be_hidden()
    expect(opener).to_be_focused()
    keyboard_reach(studio, opener)


def test_test_agent_warns_before_it_leaves_unsaved_changes(browser: Browser, studio_host):
    context, page = signed_in(
        browser, studio_host, user=EDITOR, roles="editor+tester", target="/studio"
    )
    try:
        draw_link(page, "c-default-routing", "c-community-beta")
        expect(status(page)).to_have_text("Unsaved")
        link = page.get_by_role("link", name="Test agent", exact=True)
        with page.expect_event("dialog") as warning:
            page.once("dialog", lambda dialog: dialog.dismiss())
            link.click(no_wait_after=True)
        assert warning.value.type == "beforeunload"
        expect(link).to_be_visible()
        page.once("dialog", lambda dialog: dialog.accept())
        link.click(no_wait_after=True)
        page.wait_for_url(re.compile("/test/?$"))
    finally:
        context.close()


HOLD_MEASUREMENTS = """
    window.ResizeObserver = class extends ResizeObserver {
        constructor(callback) {
            super((...entries) => { if (!window.holdMeasurements) callback(...entries); });
        }
    };
"""


@pytest.mark.parametrize("width", [1440, 800])
def test_the_card_keeps_the_focus_when_closing_brings_new_nodes(studio: Page, width: int):
    # A busy browser measures replaced nodes late, so hold every measurement while closing.
    studio.add_init_script(HOLD_MEASUREMENTS)
    studio.reload()
    studio.set_viewport_size({"width": width, "height": 900})
    panel, card = inspector(studio), node(studio, "a-agent-alpha")
    expect(card).to_be_visible()
    tab_to(studio, card)
    studio.keyboard.press("Enter")
    expect(card).to_have_attribute("aria-label", re.compile("selected$"))
    close = panel.get_by_role("button", name="Close inspector", exact=True)
    expect(close).to_be_visible()
    tab_to(studio, close)
    studio.evaluate("window.holdMeasurements = true")
    studio.keyboard.press("Enter")
    expect(close).to_be_hidden()
    expect(card).not_to_have_attribute("aria-label", re.compile("selected$"))
    expect(card).to_be_visible()
    expect(card).to_be_focused()


def view_graph() -> dict:
    """The Studio graph with every combination of additions, one of them on a disabled agent."""
    graph = studio_graph()
    additions = {"agent-beta": ("", "Keep it short"), "agent-peer": ("Speak slowly", "Use lists")}
    for agent in graph["agents"]:
        if agent["agentId"] in additions:
            agent["voiceAddition"], agent["textAddition"] = additions[agent["agentId"]]
    return graph


@pytest.fixture
def lenses(browser: Browser, studio_host):
    publish_graph(studio_host, view_graph(), EDITOR)
    context, page = open_studio(browser, studio_host)
    yield page
    context.close()


def sent_events(page: Page) -> list[str]:
    """Everything the page sends from the next reload on, except the heartbeat of the socket."""
    sent: list[str] = []

    def frame(data: str | bytes) -> None:
        if isinstance(data, str) and data.startswith("42"):
            sent.append(data)

    page.on("websocket", lambda socket: socket.on("framesent", frame))
    page.on("request", lambda request: sent.append(request.url))
    page.reload(wait_until="networkidle")
    expect(page.get_by_test_id("studio-canvas")).to_be_visible()
    moved_from(page, UNPLACED)
    assert sent
    return sent


def view(page: Page, name: str) -> Locator:
    return page.get_by_role("group", name="View", exact=True).get_by_role(
        "button", name=name, exact=True
    )


def faded(page: Page) -> set[str]:
    """The agents whose name lost its weight, as drawn and not as marked."""
    return set(
        page.locator(".react-flow__node").evaluate_all(
            """nodes => nodes.filter(node => node.querySelector(".studio-card") &&
                getComputedStyle(node.querySelector("strong")).fontWeight < 600)
                .map(node => node.dataset.id)"""
        )
    )


UNCHANGED = """() => [...document.querySelectorAll(".studio-group, .react-flow__edge-path")].map(
    item => { const style = getComputedStyle(item);
        return [style.backgroundColor, style.border, style.boxShadow, style.stroke,
            style.strokeWidth, style.strokeDasharray, style.opacity].join(); })"""


def test_a_view_fades_exactly_the_agents_without_that_addition(lenses: Page):
    fixed = {f"a-agent-{name}" for name in ("welcome", "routing", "goodbye", "gamma")}
    expect(view(lenses, "Structure")).to_have_attribute("aria-pressed", "true")
    assert faded(lenses) == set()
    before = lenses.evaluate(UNCHANGED)
    ring = "0px 0px 0px 2px"
    node(lenses, "a-agent-beta").click()
    beta = node(lenses, "a-agent-beta").locator(".studio-card")
    expect(beta).to_have_css("box-shadow", re.compile(ring))
    lenses.get_by_role("button", name="Close inspector", exact=True).click()
    expect(beta).not_to_have_css("box-shadow", re.compile(ring))

    sent = sent_events(lenses)
    assert faded(lenses) == set()
    sent.clear()
    view(lenses, "Voice").click()
    expect(view(lenses, "Voice")).to_have_attribute("aria-pressed", "true")
    assert faded(lenses) == fixed | {"a-agent-beta"}
    assert lenses.evaluate(UNCHANGED) == before
    view(lenses, "Text").click()
    expect(view(lenses, "Text")).to_have_attribute("aria-pressed", "true")
    assert faded(lenses) == fixed | {"a-agent-alpha"}
    assert sent == []
    expect(status(lenses)).to_have_text("")

    card = node(lenses, "a-agent-alpha").locator(".studio-card")
    card.click()
    expect(card).to_have_css("box-shadow", re.compile(ring))
    stack = inspector(lenses).get_by_role("region", name="Prompt stack", exact=True)
    stack.get_by_role("button", name="Text", exact=True).click()
    stack.get_by_role("button", name="Add Text addition", exact=True).click()
    addition = stack.get_by_label("Text addition", exact=True)
    addition.fill("Use short sentences")
    addition.press("Tab")
    expect(card).to_have_attribute("data-text", "true")
    assert faded(lenses) == fixed
    view(lenses, "Structure").click()
    expect(view(lenses, "Structure")).to_have_attribute("aria-pressed", "true")
    assert faded(lenses) == set()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_names_of_faded_agents_stay_readable(lenses: Page, theme: str):
    if theme == "dark":
        lenses.get_by_test_id("theme-toggle").click()
        expect(lenses.locator("html")).to_have_class(re.compile("dark"))
    view(lenses, "Voice").click()
    expect(view(lenses, "Voice")).to_have_attribute("aria-pressed", "true")
    names = faded(lenses)
    assert len(names) == 5
    for name in names:
        assert contrast(*node(lenses, name).locator("strong").evaluate(PAINTED, "color")) >= 4.5


def test_each_change_of_the_view_is_announced_once_with_all_agents(lenses: Page):
    announcer = lenses.get_by_test_id("studio-view-announcer")
    expect(announcer).to_have_text("")
    node(lenses, "c-community-alpha").get_by_role("button", name="Collapse alpha").click()
    expect(node(lenses, "a-agent-alpha")).to_have_count(0)
    announcer.evaluate("""element => {
        window.spoken = [];
        new MutationObserver(() => window.spoken.push(element.textContent)).observe(
            element, {childList: true, characterData: true, subtree: true});
    }""")
    for name in ("Voice", "Voice", "Text", "Structure"):
        view(lenses, name).click()
        expect(view(lenses, name)).to_have_attribute("aria-pressed", "true")
    assert lenses.evaluate("window.spoken") == [
        "Voice view: 2 of 7 agents have a voice addition.",
        "Text view: 2 of 7 agents have a text addition.",
        "Structure view",
    ]


def tool(page: Page, name: str) -> Locator:
    return page.get_by_role("group", name="Canvas", exact=True).get_by_role(
        "button", name=name, exact=True
    )


def level(page: Page) -> int:
    return int(page.get_by_test_id("studio-zoom-level").inner_text().removesuffix("%"))


def placed(page: Page) -> list[float]:
    """The position and the zoom that the browser draws."""
    return page.locator(".react-flow__viewport").evaluate(
        "item => { const m = new DOMMatrix(getComputedStyle(item).transform);"
        " return [m.e, m.f, m.a].map(value => Math.round(value * 1000) / 1000); }"
    )


def two_frames(page: Page) -> None:
    """Give a change that must not happen the time to show itself."""
    page.evaluate(
        "() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))"
    )


# Where the canvas starts before it fits everything or returns to the stored position.
UNPLACED = [0.0, 0.0, 1.0]


def moved_from(page: Page, before: list[float]) -> list[float]:
    """Wait until the canvas leaves this position and zoom, and return the new ones."""
    page.wait_for_function(
        """([x, y, zoom]) => {
            const m = new DOMMatrix(
                getComputedStyle(document.querySelector(".react-flow__viewport")).transform);
            return [m.e - x, m.f - y, m.a - zoom].some(change => Math.abs(change) >= 0.001); }""",
        arg=before,
    )
    two_frames(page)
    return placed(page)


def everything_fits(page: Page) -> bool:
    return page.get_by_test_id("studio-canvas").evaluate(
        """canvas => { const area = canvas.getBoundingClientRect();
            return [...canvas.querySelectorAll(".react-flow__node")].every(node => {
                const box = node.getBoundingClientRect();
                return box.left >= area.left && box.right <= area.right &&
                    box.top >= area.top && box.bottom <= area.bottom; }); }"""
    )


def test_zoom_moves_in_steps_and_stops_at_its_limits(studio: Page):
    expect(studio.locator(".react-flow__controls")).to_have_count(0)
    zoom_in, zoom_out = tool(studio, "Zoom in"), tool(studio, "Zoom out")
    start = level(studio)
    assert 20 <= start <= 100
    assert everything_fits(studio)
    zoom_in.click()
    expect(studio.get_by_test_id("studio-zoom-level")).to_have_text(f"{start + 10}%")
    for button, limit, other in ((zoom_in, 200, zoom_out), (zoom_out, 20, zoom_in)):
        button.focus()
        for _step in range(20):
            studio.keyboard.press("Enter")
        expect(studio.get_by_test_id("studio-zoom-level")).to_have_text(f"{limit}%")
        expect(button).to_be_disabled()
        expect(button).to_be_focused()
        expect(other).to_be_enabled()
        kept = placed(studio)
        studio.keyboard.press("Enter")
        two_frames(studio)
        assert placed(studio) == kept
        assert kept[2] == limit / 100
    tool(studio, "Fit to screen").click()
    expect(studio.get_by_test_id("studio-zoom-level")).to_have_text(f"{start}%")
    assert everything_fits(studio)


def test_keys_work_on_the_canvas_and_nowhere_else(studio: Page):
    shown = studio.get_by_test_id("studio-zoom-level")
    start = level(studio)
    canvas = studio.get_by_test_id("studio-canvas")
    box = canvas.bounding_box()
    assert box is not None
    studio.mouse.click(box["x"] + 6, box["y"] + box["height"] / 2)
    for key, expected in (("+", start + 10), ("-", start), ("0", 100), ("f", start)):
        studio.keyboard.press(key)
        expect(shown).to_have_text(f"{expected}%")
    card = node(studio, "a-agent-alpha")
    card.focus()
    studio.keyboard.press("0")
    expect(shown).to_have_text("100%")

    card.press("Enter")
    inspector(studio).get_by_role("button", name=re.compile("^Voice addition")).click()
    field = inspector(studio).get_by_label("Voice addition", exact=True)
    kept = placed(studio)
    field.fill("")
    field.press_sequentially("+-0f")
    expect(field).to_have_value("+-0f")
    inspector(studio).get_by_role("button", name="Close inspector", exact=True).focus()
    for key in "+-0f":
        studio.keyboard.press(key)
    two_frames(studio)
    assert placed(studio) == kept


STUDIO_KEYS = "Object.keys(localStorage).filter(key => key.startsWith('caller-studio-view:'))"


def remembered(page: Page) -> None:
    """Wait until the browser has stored the position and the zoom that it draws."""
    page.wait_for_function(
        f"""() => {{
            const view = JSON.parse(localStorage.getItem({STUDIO_KEYS}[0])) || {{}};
            const m = new DOMMatrix(
                getComputedStyle(document.querySelector(".react-flow__viewport")).transform);
            return [m.e - view.x, m.f - view.y, m.a - view.zoom].every(
                difference => Math.abs(difference) < 0.01); }}"""
    )


def return_to(page: Page, place: dict[str, float]) -> None:
    """Load the page again with this position and zoom, as if the editor had left it there."""
    # Only a new record shows that the save of this step is over and can't replace the change.
    page.evaluate(f"{STUDIO_KEYS}.forEach(key => localStorage.removeItem(key))")
    tool(page, "Zoom in").click()
    page.wait_for_function(f"{STUDIO_KEYS}.length > 0")
    page.evaluate(
        f"""place => {{ const key = {STUDIO_KEYS}[0];
            const view = JSON.parse(localStorage.getItem(key));
            localStorage.setItem(key, JSON.stringify({{...view, ...place}})); }}""",
        place,
    )
    page.reload(wait_until="networkidle")
    expect(page.get_by_test_id("studio-canvas")).to_be_visible()
    remembered(page)


def test_the_reset_reaches_100_percent_from_a_zoom_that_only_rounds_to_it(studio: Page):
    return_to(studio, {"zoom": 0.997})
    expect(studio.get_by_test_id("studio-zoom-level")).to_have_text("100%")
    before = placed(studio)
    assert before[2] == 0.997
    node(studio, "a-agent-alpha").focus()
    studio.keyboard.press("0")
    assert moved_from(studio, before)[2] == 1
    expect(studio.get_by_test_id("studio-zoom-level")).to_have_text("100%")


def in_front(card: Locator) -> bool:
    """Whether the middle of the card is drawn and not covered."""
    return card.evaluate(
        """item => { const box = item.getBoundingClientRect();
            return item.contains(document.elementFromPoint(
                box.left + box.width / 2, box.top + box.height / 2)); }"""
    )


@pytest.mark.parametrize("cover", [".studio-toolbar", ".studio-minimap .react-flow__minimap"])
def test_a_covered_card_becomes_visible_with_the_keyboard_focus(studio: Page, cover: str):
    card = node(studio, "a-agent-alpha")

    def leave_card_at(across: float) -> None:
        """At 20 percent, put the middle of the card at this part of the cover's width."""
        left, top, zoom = placed(studio)
        box, over = card.bounding_box(), studio.locator(cover).bounding_box()
        area = studio.get_by_test_id("studio-canvas").bounding_box()
        assert box and over and area
        x = (box["x"] + box["width"] / 2 - area["x"] - left) / zoom
        y = (box["y"] + box["height"] / 2 - area["y"] - top) / zoom
        place = {
            "x": over["x"] + over["width"] * across - area["x"] - x * 0.2,
            "y": over["y"] + over["height"] / 2 - area["y"] - y * 0.2,
            "zoom": 0.2,
        }
        return_to(studio, place)

    def reach_card() -> list[float]:
        before = placed(studio)
        # Not with Tab: the button of its community comes first and could move the canvas itself.
        card.focus()
        expect(card).to_be_focused()
        return before

    leave_card_at(0.5)
    assert not in_front(card)
    before = reach_card()
    assert moved_from(studio, before)[2] == before[2] == 0.2
    assert in_front(card)

    # A card that shows a part of itself stays where the editor left it.
    leave_card_at(1)
    before = reach_card()
    two_frames(studio)
    assert before[2] == 0.2
    assert placed(studio) == before
    box = card.bounding_box()
    assert box is not None
    studio.mouse.click(box["x"] + box["width"] - 3, box["y"] + box["height"] / 2)
    expect(card).to_have_attribute("aria-label", re.compile("selected$"))
    two_frames(studio)
    assert placed(studio) == before


COVERS = [".studio-toolbar", ".studio-legend", ".studio-minimap .react-flow__minimap"]


def shown_whole(item: Locator, covers: list[str]) -> bool:
    """Whether the whole item is on the canvas and none of these parts covers any of it."""
    return item.evaluate(
        """(item, covers) => {
            const canvas = item.closest(".studio-canvas"), area = canvas.getBoundingClientRect();
            const box = item.getBoundingClientRect();
            return box.left >= area.left && box.right <= area.right &&
                box.top >= area.top && box.bottom <= area.bottom &&
                covers.map(cover => canvas.querySelector(cover).getBoundingClientRect()).every(
                    cover => !cover.width || box.left >= cover.right || box.right <= cover.left ||
                        box.top >= cover.bottom || box.bottom <= cover.top); }""",
        covers,
    )


def test_the_focused_button_and_all_cards_stay_clear_of_the_toolbar_and_the_minimap(studio: Page):
    group = node(studio, "c-community-alpha")
    button = group.get_by_role("button", name="Collapse alpha")
    items = studio.locator(".react-flow__node")
    legend = studio.locator(COVERS[1])

    def behind(cover: str, zoom: float) -> dict[str, float]:
        """The position that puts the middle of the button behind the middle of the cover."""
        left, top, now = placed(studio)
        box, over = button.bounding_box(), studio.locator(cover).bounding_box()
        area = studio.get_by_test_id("studio-canvas").bounding_box()
        assert box and over and area
        x = (box["x"] + box["width"] / 2 - area["x"] - left) / now
        y = (box["y"] + box["height"] / 2 - area["y"] - top) / now
        return {
            "x": over["x"] + over["width"] / 2 - area["x"] - x * zoom,
            "y": over["y"] + over["height"] / 2 - area["y"] - y * zoom,
            "zoom": zoom,
        }

    def fit() -> None:
        before = placed(studio)
        tool(studio, "Fit to screen").press("Enter")
        moved_from(studio, before)
        for item in items.all():
            assert shown_whole(item, [COVERS[0], COVERS[2]]), item.get_attribute("data-id")

    def reach_button(legend_closes: bool = False) -> None:
        assert not shown_whole(button, COVERS)
        before = placed(studio)
        group.focus()
        two_frames(studio)
        if legend_closes:
            expect(legend).to_have_js_property("open", True)
            over, under = legend.bounding_box(), studio.locator(COVERS[0]).bounding_box()
            box = button.bounding_box()
            assert over and under and box
            assert under["y"] - over["y"] - over["height"] < box["height"]
        studio.keyboard.press("Tab")
        expect(button).to_be_focused()
        if legend_closes:
            expect(legend).to_have_js_property("open", False)
        assert moved_from(studio, before)[2] == before[2]
        assert shown_whole(button, COVERS)

    for zoom in (0.5, 1, 2):
        return_to(studio, behind(COVERS[2], zoom))
        expect(minimap(studio)).to_be_visible()
        reach_button()
    # So low that a fit above the toolbar alone puts the last card behind the minimap.
    studio.set_viewport_size({"width": 1280, "height": 720})
    expect(minimap(studio)).to_be_visible()
    fit()

    # A phone has no minimap, and its opened legend leaves no room for the button.
    studio.set_viewport_size({"width": 320, "height": 640})
    expect(minimap(studio)).to_be_hidden()
    fit()
    return_to(studio, behind(COVERS[0], 1))
    legend.locator("summary").click()
    reach_button(legend_closes=True)


def test_fit_to_screen_compares_both_places_again_without_the_space_for_the_legend(studio: Page):
    # Far to the right and down, so that the cards need about 2400 x 1200 px at 100 percent.
    fitted = placed(studio)
    tool(studio, "Zoom out").focus()
    for _step in range(8):
        studio.keyboard.press("Enter")
    expect(studio.get_by_test_id("studio-zoom-level")).to_have_text("20%")
    moved_from(studio, fitted)
    group = node(studio, "c-community-gamma")
    box = group.bounding_box()
    assert box is not None
    x, y = box["x"] + box["width"] / 2, box["y"] + 3
    studio.mouse.move(x, y)
    studio.mouse.down()
    # The drag starts with the first move, so that one is short.
    studio.mouse.move(x + 2, y + 2)
    studio.mouse.move(x + 254, y + 166, steps=5)
    studio.mouse.up()

    # With the space for the legend, the cards are larger left of the minimap, but below 20 percent.
    # Without it, only the place above the minimap shows all of them.
    studio.set_viewport_size({"width": 1280, "height": 720})
    expect(minimap(studio)).to_be_visible()
    before = placed(studio)
    tool(studio, "Fit to screen").click()
    moved_from(studio, before)
    for item in studio.locator(".react-flow__node").all():
        assert shown_whole(item, [COVERS[0], COVERS[2]]), item.get_attribute("data-id")


def test_escape_closes_the_outline_and_returns_the_focus(studio: Page):
    button = tool(studio, "Show outline")
    panel = studio.locator(".studio-outline")
    expect(button).to_have_attribute("aria-expanded", "false")
    expect(panel).to_have_count(0)
    button.press("Enter")
    expect(button).to_have_attribute("aria-expanded", "true")
    expect(panel).to_be_visible()
    canvas = studio.get_by_test_id("studio-canvas").bounding_box()
    shown = panel.bounding_box()
    assert canvas and shown and shown["x"] + shown["width"] <= canvas["x"] + 1
    button.press("Escape")
    expect(panel).to_be_visible()
    outline(studio, "Routing (Default)").press("Escape")
    expect(panel).to_have_count(0)
    expect(button).to_be_focused()
    expect(button).to_have_attribute("aria-expanded", "false")


@pytest.mark.parametrize("change", ["Zoom in", "wheel", "drag"])
def test_a_new_canvas_size_fits_only_until_the_editor_moves(studio: Page, change: str):
    canvas = studio.get_by_test_id("studio-canvas")
    fitted = placed(studio)
    tool(studio, "Show outline").click()
    expect(studio.locator(".studio-outline")).to_be_visible()
    fitted = moved_from(studio, fitted)
    assert everything_fits(studio)
    box = canvas.bounding_box()
    assert box is not None
    x, y = box["x"] + 6, box["y"] + box["height"] / 2
    if change == "wheel":
        studio.mouse.move(x, y)
        studio.mouse.wheel(0, -200)
    elif change == "drag":
        studio.mouse.move(x, y)
        studio.mouse.down()
        studio.mouse.move(x + 60, y + 40, steps=4)
        studio.mouse.up()
    else:
        tool(studio, change).click()
    moved = moved_from(studio, fitted)
    width = box["width"]
    tool(studio, "Show outline").click()
    expect(studio.locator(".studio-outline")).to_have_count(0)
    studio.wait_for_function(
        "width => document.querySelector('.studio-canvas').clientWidth > width", arg=width
    )
    two_frames(studio)
    assert placed(studio) == moved


def crowded_graph() -> dict:
    """The most that one configuration can hold: 50 communities and 200 agents."""
    graph = view_graph()
    community, agent = graph["communities"][0], graph["agents"][4]
    for number in range(50 - len(graph["communities"])):
        identifier = f"community-more-{number}"
        graph["communities"].append(
            {
                **community,
                "communityId": identifier,
                "name": f"More {number}",
                "entryAgentId": f"agent-more-{number}",
            }
        )
    for number in range(200 - len(graph["agents"])):
        graph["agents"].append(
            {
                **agent,
                "agentId": f"agent-more-{number}",
                "name": f"More {number}",
                "communityId": f"community-more-{number % 47}",
            }
        )
    return graph


@pytest.fixture
def crowded(browser: Browser, studio_host):
    publish_graph(studio_host, crowded_graph(), EDITOR)
    context, page = open_studio(browser, studio_host)
    yield page
    context.close()


def minimap(page: Page) -> Locator:
    return page.locator(".studio-minimap .react-flow__minimap")


def map_marks(page: Page) -> dict[str, int]:
    """How many communities the minimap draws in each line style and width."""
    marks = (
        minimap(page)
        .locator("rect.react-flow__minimap-node")
        .evaluate_all(
            """items => items.map(item => getComputedStyle(item)).filter(style =>
            style.display !== "none").map(style =>
            style.strokeDasharray + " " + style.strokeWidth)"""
        )
    )
    return {mark: marks.count(mark) for mark in set(marks)}


def test_the_minimap_marks_communities_by_line_and_is_only_an_extra(crowded: Page):
    expect(minimap(crowded)).to_be_visible()
    groups = 53
    expect(node(crowded, "c-community-beta")).to_contain_text("Unreachable")
    expect(node(crowded, "c-community-gamma")).to_contain_text("Invalid")
    assert map_marks(crowded) == {"none 1px": groups - 2, "7px, 4px 1px": 1, "2px, 3px 1px": 1}
    show_outline(crowded)
    outline(crowded, "gamma (Custom)").click()
    expect(node(crowded, "c-community-gamma")).to_have_attribute(
        "aria-label", re.compile("selected$")
    )
    assert map_marks(crowded) == {"none 1px": groups - 2, "7px, 4px 1px": 1, "2px, 3px 3px": 1}
    outline(crowded, "alpha (Custom)").click()
    expect(node(crowded, "c-community-alpha")).to_have_attribute(
        "aria-label", re.compile("selected$")
    )
    marks = {"none 1px": groups - 3, "none 3px": 1, "7px, 4px 1px": 1, "2px, 3px 1px": 1}
    assert map_marks(crowded) == marks
    # The minimap shows no agents, so it marks the community of a selected agent.
    outline(crowded, "Alpha entry (Custom, Entry)").click()
    expect(node(crowded, "a-agent-alpha")).to_have_attribute("aria-label", re.compile("selected$"))
    assert map_marks(crowded) == marks
    expect(crowded.get_by_role("img", name=re.compile("mini ?map", re.I))).to_have_count(0)
    hidden = crowded.locator(".studio-minimap")
    expect(hidden).to_have_attribute("aria-hidden", "true")
    assert hidden.evaluate(
        "item => [...item.querySelectorAll('*')].every(part => part.tabIndex < 0)"
    )


def test_a_click_and_a_drag_on_the_minimap_move_only_the_position(crowded: Page):
    box = minimap(crowded).locator("svg").bounding_box()
    assert box is not None

    def at(across: float, down: float) -> tuple[float, float]:
        return box["x"] + box["width"] * across, box["y"] + box["height"] * down

    viewport = crowded.locator(".react-flow__viewport")
    first, fitted = viewport.get_attribute("style"), placed(crowded)
    assert first
    tool(crowded, "Zoom in").click()
    zoomed = moved_from(crowded, fitted)
    zoom = zoomed[2]
    crowded.mouse.click(*at(0.25, 0.25))
    left, top, kept = moved_from(crowded, zoomed)
    crowded.mouse.click(*at(0.75, 0.75))
    right, bottom, still = moved_from(crowded, [left, top, kept])
    assert right < left and bottom < top
    assert kept == still == zoom
    crowded.mouse.move(*at(0.75, 0.75))
    crowded.mouse.down()
    crowded.mouse.move(*at(0.5, 0.5), steps=5)
    crowded.mouse.up()
    dragged = moved_from(crowded, [right, bottom, still])
    assert right < dragged[0] and bottom < dragged[1]
    assert dragged[2] == zoom
    assert minimap(crowded).evaluate("item => !item.contains(document.activeElement)")

    # Moving with the minimap alone counts as the editor's own position.
    remembered(crowded)
    crowded.evaluate(f"{STUDIO_KEYS}.forEach(key => localStorage.removeItem(key))")
    crowded.reload()
    expect(viewport).to_have_attribute("style", first)
    crowded.mouse.click(*at(0.25, 0.25))
    moved = moved_from(crowded, fitted)
    show_outline(crowded)
    expect(crowded.locator(".studio-outline")).to_be_visible()
    two_frames(crowded)
    assert placed(crowded) == moved


# The time from the click to the frame after the change, taken in the browser.
SHOWN_AFTER = """async ([target, across, down]) => {
    const item = document.querySelector(target), box = item.getBoundingClientRect();
    const state = () => document.querySelector(".studio-canvas").dataset.lens +
        document.querySelector(".react-flow__viewport").style.transform;
    const frame = () => new Promise(requestAnimationFrame);
    const before = state(), start = performance.now();
    item.dispatchEvent(new MouseEvent("click", {bubbles: true, view: window,
        clientX: box.left + box.width * across, clientY: box.top + box.height * down}));
    while (state() === before && performance.now() - start < 2000) await frame();
    await frame();
    return performance.now() - start;
}"""


def test_a_full_canvas_shows_each_change_within_200_ms(crowded: Page):
    expect(minimap(crowded)).to_be_visible()
    canvas = crowded.get_by_test_id("studio-canvas")
    viewport = crowded.locator(".react-flow__viewport")
    fitted = placed(crowded)
    tool(crowded, "Zoom in").click()
    away = moved_from(crowded, fitted)
    tool(crowded, "Fit to screen").click()
    moved_from(crowded, away)
    start = viewport.get_attribute("style")
    assert start
    group = '[role="group"][aria-label="View"] button:nth-of-type({})'
    actions = {
        "zoom step": ('.studio-toolbar button[aria-label="Zoom in"]', 0.5, 0.5),
        "Voice": (group.format(2), 0.5, 0.5),
        "Text": (group.format(3), 0.5, 0.5),
        **{f"jump to {place}": (".studio-minimap svg", place, place) for place in (0.2, 0.8, 0.3)},
    }
    for name, action in actions.items():
        taken: list[float] = []
        # A busy machine can delay one measurement, but not three in a row.
        while len(taken) < 3 and (not taken or taken[-1] > 200):
            view(crowded, "Structure").click()
            tool(crowded, "Fit to screen").click()
            expect(canvas).to_have_attribute("data-lens", "structure")
            expect(viewport).to_have_attribute("style", start)
            taken.append(crowded.evaluate(SHOWN_AFTER, list(action)))
        assert taken[-1] <= 200, (name, taken)


@pytest.mark.parametrize(
    ("size", "wide", "shown"),
    [
        ((1440, 900), False, True),
        ((1024, 768), False, True),
        ((1440, 480), False, False),
        ((760, 900), True, False),
        ((360, 640), False, False),
        ((360, 640), True, False),
    ],
)
def test_toolbar_legend_and_minimap_never_cover_each_other(
    studio: Page, size: tuple[int, int], wide: bool, shown: bool
):
    studio.set_viewport_size({"width": size[0], "height": size[1]})
    if wide:
        show_outline(studio)
    expect(minimap(studio)).to_be_visible(visible=shown)
    legend = studio.locator(".studio-legend")
    if legend.get_attribute("open") is None:
        legend.locator("summary").click()
    expect(legend).to_have_attribute("open", "")
    canvas = studio.get_by_test_id("studio-canvas").bounding_box()
    parts = [studio.locator(".studio-toolbar"), legend]
    if shown:
        parts.append(minimap(studio))
    boxes = [part.bounding_box() for part in parts]
    for index, one in enumerate(boxes):
        assert one and canvas
        assert one["x"] >= canvas["x"] and one["y"] >= canvas["y"]
        assert one["x"] + one["width"] <= canvas["x"] + canvas["width"]
        assert one["y"] + one["height"] <= canvas["y"] + canvas["height"]
        for other in boxes[index + 1 :]:
            assert other
            assert (
                one["x"] + one["width"] <= other["x"]
                or other["x"] + other["width"] <= one["x"]
                or one["y"] + one["height"] <= other["y"]
                or other["y"] + other["height"] <= one["y"]
            ), (one, other)
    # The standard system is a bar of its own under the canvas.
    bar = studio.get_by_role("region", name="Standard system").bounding_box()
    assert bar and canvas and bar["y"] >= canvas["y"] + canvas["height"]
    assert bar["y"] + bar["height"] <= size[1]


def test_the_editor_finds_the_view_again(browser: Browser, lenses: Page, studio_host):
    canvas = lenses.get_by_test_id("studio-canvas")
    # An automatic fit is not a choice of the editor.
    fitted = placed(lenses)
    show_outline(lenses)
    moved_from(lenses, fitted)
    assert lenses.evaluate(STUDIO_KEYS) == []
    show_outline(lenses)
    expect(lenses.locator(".studio-outline")).to_have_count(0)

    sent = sent_events(lenses)
    sent.clear()
    view(lenses, "Voice").click()
    expect(view(lenses, "Voice")).to_have_attribute("aria-pressed", "true")
    fitted = placed(lenses)
    tool(lenses, "Zoom in").click()
    zoomed = moved_from(lenses, fitted)
    area = canvas.bounding_box()
    assert area is not None
    x, y = area["x"] + 6, area["y"] + area["height"] / 2
    lenses.mouse.move(x, y)
    lenses.mouse.down()
    lenses.mouse.move(x + 90, y - 70, steps=5)
    lenses.mouse.up()
    left, shown = moved_from(lenses, zoomed), level(lenses)
    remembered(lenses)
    fading = faded(lenses)
    assert sent == []
    expect(status(lenses)).to_have_text("")
    # More card entries than the limit push out old cards, but not the view.
    lenses.evaluate("""() => {
        const key = Object.keys(localStorage).find(k => k.startsWith("caller-studio-view:"));
        const cards = {};
        for (let i = 0; i < 450; i++) cards["a-filler-" + i] = {x: i, y: 0, t: i};
        localStorage.setItem(key.replace("studio", "graph"), JSON.stringify(cards));
    }""")
    alpha = node(lenses, "c-community-alpha")
    alpha.get_by_role("button", name="Collapse alpha").press("Enter")
    alpha.get_by_role("button", name="Expand alpha").press("Enter")

    def returned(page: Page) -> None:
        expect(view(page, "Voice")).to_have_attribute("aria-pressed", "true")
        expect(page.get_by_test_id("studio-zoom-level")).to_have_text(f"{shown}%")
        assert all(abs(now - then) <= 1 for now, then in zip(placed(page), left, strict=True))
        expect(page.get_by_test_id("studio-view-announcer")).to_have_text("")

    lenses.reload(wait_until="networkidle")
    returned(lenses)
    assert faded(lenses) == fading
    show_outline(lenses)
    expect(lenses.locator(".studio-outline")).to_be_visible()
    two_frames(lenses)
    returned(lenses)

    # The same browser with another user is a first visit, and it changes nothing for the first.
    def signed_in_tab(user: str) -> Page:
        login = studio_host["management"] + "/_test/login/" + user
        query = {"roles": "editor+tester", "target": "/studio"}
        assert lenses.context.request.get(login, params=query).ok
        page = lenses.context.new_page()
        page.set_viewport_size({"width": 1440, "height": 900})
        page.goto(studio_host["ui"] + "/studio", wait_until="networkidle")
        expect(page.get_by_test_id("studio-canvas")).to_be_visible()
        return page

    other = signed_in_tab(OTHER)
    expect(view(other, "Structure")).to_have_attribute("aria-pressed", "true")
    moved_from(other, UNPLACED)
    assert everything_fits(other)
    returned(signed_in_tab(EDITOR))


def test_a_position_without_any_item_fits_instead(lenses: Page):
    view(lenses, "Text").click()
    expect(view(lenses, "Text")).to_have_attribute("aria-pressed", "true")
    tool(lenses, "Zoom in").click()
    remembered(lenses)
    lenses.evaluate("""() => {
        const key = Object.keys(localStorage).find(k => k.startsWith("caller-studio-view:"));
        const view = JSON.parse(localStorage.getItem(key));
        localStorage.setItem(key, JSON.stringify({...view, x: 90000}));
    }""")
    lenses.reload(wait_until="networkidle")
    expect(view(lenses, "Text")).to_have_attribute("aria-pressed", "true")
    moved_from(lenses, UNPLACED)
    assert everything_fits(lenses)


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_finding_the_way_with_the_keyboard_only(lenses: Page, theme: str):
    lenses.emulate_media(reduced_motion="reduce")
    if theme == "dark":
        lenses.get_by_test_id("theme-toggle").click()
    keys = lenses.keyboard
    everyone = faded(lenses)
    tab_to(lenses, view(lenses, "Voice"))
    keys.press("Space")
    expect(view(lenses, "Voice")).to_have_attribute("aria-pressed", "true")
    expect(lenses.get_by_test_id("studio-view-announcer")).to_have_text(re.compile("^Voice view: "))
    assert not everyone and faded(lenses)

    zoom_in = tool(lenses, "Zoom in")
    tab_to(lenses, zoom_in)
    for _step in range(18):
        keys.press("Enter")
    expect(lenses.get_by_test_id("studio-zoom-level")).to_have_text("200%")
    expect(zoom_in).to_be_disabled()
    expect(zoom_in).to_be_focused()
    fit = tool(lenses, "Fit to screen")
    tab_to(lenses, fit)
    lenses.locator(".react-flow__viewport").evaluate(
        """item => { window.moves = 0;
            new MutationObserver(() => { window.moves += 1; })
                .observe(item, {attributes: true, attributeFilter: ["style"]}); }"""
    )
    keys.press("Enter")
    expect(lenses.get_by_test_id("studio-zoom-level")).not_to_have_text("200%")
    two_frames(lenses)
    assert everything_fits(lenses)
    # With reduced motion the canvas goes there in one step.
    assert lenses.evaluate("window.moves") == 1

    button = tool(lenses, "Show outline")
    tab_to(lenses, button, "Shift+Tab")
    keys.press("Enter")
    entry = outline(lenses, "Routing (Default)")
    tab_to(lenses, entry, "Shift+Tab")
    keys.press("Escape")
    expect(lenses.locator(".studio-outline")).to_have_count(0)
    expect(button).to_be_focused()

    card = node(lenses, "a-agent-alpha")
    tab_to(lenses, card)
    keys.press("Enter")
    expect(inspector(lenses)).to_be_visible()
    expect(card).to_have_attribute("aria-label", re.compile("selected$"))


def spot(page: Page, identifier: str) -> tuple[float, float]:
    """Where the card is on the canvas, whatever the zoom."""
    two_frames(page)
    x, y = node(page, identifier).evaluate(
        "item => { const m = new DOMMatrix(getComputedStyle(item).transform); return [m.e, m.f]; }"
    )
    return x, y


def test_a_card_moves_without_dragging(studio: Page):
    panel = inspector(studio)
    said = panel.get_by_role("group", name="Move", exact=True).get_by_role("status")

    def press(identifier: str, way: str, by: tuple[int, int], text: str) -> None:
        before, last = spot(studio, identifier), said.text_content()
        button = panel.get_by_role("button", name=f"Move {way}", exact=True)
        button.click()
        expect(button).to_be_focused()
        expect(said).to_have_text(text)
        # The same words again are still a change, so a screen reader reads them again.
        assert said.text_content() != last
        assert spot(studio, identifier) == (before[0] + by[0], before[1] + by[1])

    for identifier in ("c-default-routing", "c-community-alpha", "a-agent-alpha"):
        node(studio, identifier).focus()
        studio.keyboard.press("Enter")
        for way, by in (
            ("right", (24, 0)),
            ("down", (0, 24)),
            ("left", (-24, 0)),
            ("up", (0, -24)),
        ):
            press(identifier, way, by, f"Moved {way}.")
    # An agent starts 12 px from the left edge and 24 px above the lowest place in its community.
    edge = "It is at the edge."
    press("a-agent-alpha", "left", (-12, 0), "Moved left.")
    press("a-agent-alpha", "left", (0, 0), edge)
    press("a-agent-alpha", "left", (0, 0), edge)

    group, card = node(studio, "c-community-alpha"), node(studio, "a-agent-alpha")
    before = spot(studio, "a-agent-alpha")
    group.get_by_role("button", name="Collapse alpha").click()
    expect(card).to_have_count(0)
    down = panel.get_by_role("button", name="Move down", exact=True)
    for text in ("Moved down.", edge):
        down.click()
        expect(said).to_have_text(text)
    group.get_by_role("button", name="Expand alpha").click()
    kept = (before[0], before[1] + 24)
    assert spot(studio, "a-agent-alpha") == kept
    node(studio, "c-community-gamma").focus()
    studio.keyboard.press("Enter")
    expect(panel.get_by_test_id("community-settings")).to_be_visible()
    assert spot(studio, "a-agent-alpha") == kept
    studio.reload(wait_until="networkidle")
    expect(card).to_be_visible()
    assert spot(studio, "a-agent-alpha") == kept


def test_a_dragged_card_keeps_its_place_after_a_selection(studio: Page):
    before = spot(studio, "c-community-beta")
    box = node(studio, "c-community-beta").locator("strong").bounding_box()
    assert box is not None
    studio.mouse.move(box["x"] + 5, box["y"] + 5)
    studio.mouse.down()
    studio.mouse.move(box["x"] + 65, box["y"] + 45, steps=8)
    studio.mouse.up()
    dragged = spot(studio, "c-community-beta")
    assert dragged != before
    node(studio, "c-community-alpha").focus()
    studio.keyboard.press("Enter")
    expect(inspector(studio).get_by_test_id("community-settings")).to_be_visible()
    assert spot(studio, "c-community-beta") == dragged


def test_the_outline_brings_an_item_into_view_without_dragging(studio: Page):
    studio.set_viewport_size({"width": 1920, "height": 1000})
    node(studio, "c-community-alpha").get_by_role("button", name="Collapse alpha").click()
    show_outline(studio)
    return_to(studio, {"zoom": 2})
    show_outline(studio)
    # The first choice opens the inspector, which makes the canvas narrower.
    for label, identifier in (
        ("Gamma (Custom, Entry, Disabled)", "a-agent-gamma"),
        ("beta (Custom, Unreachable)", "c-community-beta"),
        ("Alpha entry (Custom, Entry)", "c-community-alpha"),
        ("Alpha entry (Custom, Entry)", "c-community-alpha"),
    ):
        # The corner of the minimap is far from every item.
        minimap(studio).locator("svg").click(position={"x": 2, "y": 2})
        two_frames(studio)
        before = placed(studio)
        assert not shown_whole(node(studio, identifier), COVERS)
        outline(studio, label).click()
        expect(outline(studio, label)).to_have_attribute("aria-pressed", "true")
        expect(inspector(studio)).to_be_visible()
        assert moved_from(studio, before)[2] == 2
        assert shown_whole(node(studio, identifier), COVERS), label
