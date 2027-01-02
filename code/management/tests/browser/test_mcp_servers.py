"""Add an MCP server in the console: the steps, their problems and keyboard use (#723)."""

import re

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from tests.browser.test_configuration_editor import api_client, keyboard_reach, publish_graph
from tests.browser.test_frame import DISPLAY, signed_in
from tests.browser.test_releases import check_axe
from tests.browser.test_studio import studio_graph
from tests.browser.test_studio_inspector import node, open_tab
from tests.conftest import with_console_server

pytestmark = pytest.mark.browser

EDITOR = "servers-one"
TITLE = "Manage tools and connections"
SERVER = "https://docs.example.invalid"


@pytest.fixture(scope="module")
def servers_host(editor_host_factory):
    with editor_host_factory(
        graph=studio_graph(), identities=(EDITOR,), mode="local", shell_v2=DISPLAY
    ) as host:
        yield host


def servers(host: dict, mode: str) -> None:
    with api_client(host, next(iter(host["sessions"]))) as client:
        client.get(f"/_test/mcp-servers/{mode}").raise_for_status()


@pytest.fixture
def page(browser: Browser, servers_host, request):
    publish_graph(servers_host, getattr(request, "param", studio_graph)(), EDITOR)
    servers(servers_host, "on")
    context, page = signed_in(browser, servers_host, user=EDITOR, target="/studio")
    page.set_viewport_size({"width": 1440, "height": 900})
    expect(page.get_by_test_id("studio-canvas")).to_be_visible()
    yield page
    context.close()


def open_dialog(page: Page) -> Locator:
    page.get_by_role("button", name=TITLE, exact=True).click()
    return page.get_by_role("dialog", name=TITLE, exact=True)


def connect(page: Page, path: str = "/mcp", name: str = "Docs") -> Locator:
    dialog = open_dialog(page)
    dialog.get_by_role("button", name="Add MCP server", exact=True).click()
    dialog.get_by_label("Server name", exact=True).fill(name)
    dialog.get_by_role("textbox", name="Address", exact=True).fill(SERVER + path)
    dialog.get_by_role("button", name="Connect", exact=True).click()
    return dialog


def row(dialog: Locator, name: str) -> Locator:
    tools = dialog.get_by_role("list", name="Tools of this server", exact=True)
    return tools.get_by_role("listitem").filter(
        has=dialog.page.get_by_role("checkbox", name=name, exact=True)
    )


def test_an_editor_adds_an_address_and_sees_the_tools_by_keyboard(page: Page):
    opener = page.get_by_role("button", name=TITLE, exact=True)
    keyboard_reach(page, opener)
    page.keyboard.press("Enter")
    dialog = page.get_by_role("dialog", name=TITLE, exact=True)
    keyboard_reach(page, dialog.get_by_role("button", name="Add MCP server", exact=True))
    page.keyboard.press("Enter")
    expect(dialog.get_by_role("heading", name="Address", exact=True)).to_be_focused()
    page.keyboard.press("Tab")
    page.keyboard.type("Docs")
    page.keyboard.press("Tab")
    page.keyboard.type(SERVER + "/mcp")
    page.keyboard.press("Enter")
    expect(dialog.get_by_role("heading", name="Tools of docs.example.invalid")).to_be_focused()

    search = row(dialog, "search_docs")
    expect(search).to_contain_text("Only reads")
    expect(row(dialog, "read_page")).to_contain_text("Not stated")
    for name, reason in {
        "delete_page": "The server says that this tool changes or deletes data.",
        "long_page": "Its description or inputs are too long.",
    }.items():
        refused = row(dialog, name).get_by_role("checkbox")
        expect(refused).to_be_disabled()
        expect(refused).to_have_accessible_description("Can't be chosen. " + reason)
    expect(row(dialog, "delete_page")).to_contain_text("Changes data")

    keyboard_reach(page, search.get_by_role("checkbox"))
    page.keyboard.press("Space")
    expect(search.get_by_role("checkbox")).to_be_checked()
    details = search.get_by_role("button", name="Details of search_docs", exact=True)
    expect(details).to_have_attribute("aria-expanded", "false")
    keyboard_reach(page, details)
    page.keyboard.press("Enter")
    expect(details).to_have_attribute("aria-expanded", "true")
    # Text of the server stays text.
    expect(search).to_contain_text("Searches the <b>public</b> documentation.")
    expect(search).to_contain_text(re.compile("query.*text, required.*What to look for"))
    expect(search).to_contain_text(re.compile("limit.*whole number"))
    expect(dialog).not_to_contain_text("MARKED-SERVER-INSTRUCTIONS")


@pytest.mark.parametrize(
    "path,sentence",
    [
        ("/down", "The server can't be reached. Check the address."),
        ("/sign-in", "The server needs a sign-in. Only servers without one can be added."),
        ("/page", "There is no MCP server at this address."),
        ("/many", "The server offers more than 128 tools, which is too many."),
        ("/none", "The server offers no tools."),
        ("/mcp?key=1", "This address can't be used. Enter a public https address without a key."),
    ],
)
def test_each_problem_is_one_sentence_next_to_the_address(page: Page, path: str, sentence: str):
    dialog = connect(page, path)
    expect(dialog.get_by_role("alert")).to_have_text(sentence)
    address = dialog.get_by_role("textbox", name="Address", exact=True)
    expect(address).to_have_accessible_description(re.compile(re.escape(sentence)))
    expect(address).to_have_value(SERVER + path)
    expect(dialog.get_by_role("list", name="Tools of this server", exact=True)).to_have_count(0)
    address.fill(SERVER + "/mcp")
    address.press("Enter")
    expect(row(dialog, "search_docs")).to_be_visible()
    expect(dialog.get_by_role("alert")).to_have_count(0)


def test_a_slow_server_is_announced_and_a_cancelled_answer_is_ignored(page: Page, servers_host):
    dialog = connect(page, "/slow")
    expect(dialog.get_by_role("status").filter(has_text="Connecting")).to_have_count(1)
    add = dialog.get_by_role("button", name="Add MCP server", exact=True)
    add.click()
    expect(dialog.get_by_role("textbox", name="Address", exact=True)).to_have_count(0)
    add.click()
    servers(servers_host, "release")
    dialog.get_by_label("Server name", exact=True).fill("Docs")
    dialog.get_by_role("textbox", name="Address", exact=True).fill(SERVER + "/down")
    dialog.get_by_role("button", name="Connect", exact=True).click()
    expect(dialog.get_by_role("alert")).to_contain_text("can't be reached")
    expect(dialog.get_by_role("list", name="Tools of this server", exact=True)).to_have_count(0)


def test_another_address_drops_the_tools_of_the_first(page: Page):
    dialog = connect(page)
    row(dialog, "search_docs").get_by_role("checkbox").click()
    expect(row(dialog, "search_docs").get_by_role("checkbox")).to_be_checked()
    address = dialog.get_by_role("textbox", name="Address", exact=True)
    expect(address).to_have_attribute("readonly", "")
    dialog.get_by_role("button", name="Use another address", exact=True).click()
    expect(row(dialog, "search_docs")).to_have_count(0)
    expect(address).to_be_editable()
    dialog.get_by_role("button", name="Connect", exact=True).click()
    expect(row(dialog, "search_docs").get_by_role("checkbox")).not_to_be_checked()


def test_the_button_is_missing_if_the_setting_is_off(browser: Browser, servers_host):
    servers(servers_host, "off")
    context, page = signed_in(browser, servers_host, user=EDITOR, target="/studio")
    dialog = open_dialog(page)
    expect(dialog.get_by_role("button", name="Add MCP connection", exact=True)).to_be_visible()
    expect(dialog.get_by_role("button", name="Add MCP server", exact=True)).to_have_count(0)
    context.close()


def test_the_steps_fit_320_pixels(page: Page):
    dialog = connect(page)
    details = row(dialog, "search_docs").get_by_role("button", name="Details of search_docs")
    details.click()
    page.set_viewport_size({"width": 320, "height": 800})
    expect(details).to_have_attribute("aria-expanded", "true")
    assert dialog.evaluate("element => element.scrollWidth <= element.clientWidth")
    check_axe(page, "[role=dialog]")


def test_an_editor_tries_a_tool_and_reads_the_result_by_keyboard(page: Page):
    dialog = connect(page)
    search = row(dialog, "search_docs")
    search.get_by_role("button", name="Details of search_docs", exact=True).click()
    query = search.get_by_role("textbox", name=re.compile("^query"))
    attempt = search.get_by_role("button", name="Try it", exact=True)
    attempt.click()
    expect(query).to_be_focused()  # The browser asks for the required input.
    page.keyboard.type("123")
    page.keyboard.press("Tab")
    page.keyboard.type("5")
    page.keyboard.press("Enter")
    result = search.get_by_role("region", name="Result", exact=True)
    expect(result).to_have_text('{"found": "<b>1</b>", "inputs": {"limit": 5, "query": "123"}}')
    expect(result).to_be_focused()  # So a screen reader reads it.
    expect(search.get_by_role("status")).to_have_text(re.compile(r"Took \d+\.\d seconds\."))
    check_axe(page, "[role=dialog]")

    query.fill("FAIL")
    attempt.click()
    expect(search.get_by_role("alert")).to_have_text(
        "The tool gave no result. Check what you entered, or try again in a moment."
    )
    expect(result).to_have_count(0)
    expect(query).to_have_value("FAIL")


def test_a_tool_without_a_mark_needs_a_confirmation_and_a_changing_one_has_no_form(page: Page):
    dialog = connect(page)
    for name in ("delete_page", "long_page"):
        refused = row(dialog, name)
        refused.get_by_role("button", name=f"Details of {name}", exact=True).click()
        expect(refused.get_by_role("button", name=re.compile("^Try"))).to_have_count(0)
    read = row(dialog, "read_page")
    read.get_by_role("button", name="Details of read_page", exact=True).click()
    confirmed = read.get_by_role("checkbox", name="I have checked that this tool only reads data.")
    read.get_by_role("button", name="Try it", exact=True).click()
    expect(confirmed).to_be_focused()
    expect(read.get_by_role("region", name="Result", exact=True)).to_have_count(0)
    page.keyboard.press("Space")
    read.get_by_role("button", name="Try it", exact=True).click()
    expect(read.get_by_role("region", name="Result", exact=True)).to_contain_text('"inputs": {}')


def test_only_one_try_runs_and_a_late_result_is_ignored(page: Page, servers_host):
    dialog = connect(page)
    search = row(dialog, "search_docs")
    details = search.get_by_role("button", name="Details of search_docs", exact=True)
    details.click()
    query = search.get_by_role("textbox", name=re.compile("^query"))
    query.fill("WAIT")
    query.press("Enter")
    expect(search.get_by_role("status")).to_contain_text("Trying…")
    query.fill("second")
    query.press("Enter")
    details.click()
    details.click()
    servers(servers_host, "release")
    query.fill("third")
    query.press("Enter")
    result = search.get_by_role("region", name="Result", exact=True)
    expect(result).to_contain_text("third")
    with api_client(servers_host, next(iter(servers_host["sessions"]))) as client:
        tried = client.get("/_test/mcp-servers/tried").json()["tried"]
    assert sorted(tried) == ["WAIT", "third"]


def choose(dialog: Locator, name: str) -> None:
    box = row(dialog, name).get_by_role("checkbox", name=name, exact=True)
    box.click()
    expect(box).to_be_checked()


def test_an_editor_saves_a_server_and_gives_its_tool_to_an_agent(page: Page):
    dialog = connect(page)
    expect(dialog.get_by_text("Choose at least one tool to save the server.")).to_be_visible()
    save = dialog.get_by_role("button", name="Save to draft", exact=True)
    expect(save).to_have_count(0)
    choose(dialog, "search_docs")
    expect(dialog.get_by_text("its inputs go to docs.example.invalid")).to_be_visible()
    check_axe(page, "[role=dialog]")
    save.click()
    # Nothing is saved without the confirmation.
    confirm = dialog.get_by_role("checkbox", name="I confirm that the chosen tools only read data.")
    expect(confirm).to_be_focused()
    page.keyboard.press("Space")
    page.keyboard.press("Enter")
    add = dialog.get_by_role("button", name="Add MCP server", exact=True)
    expect(add).to_be_focused()
    server = dialog.get_by_role("group", name="MCP connection Docs", exact=True)
    expect(server).to_be_visible()

    # The same address opens the server that is there.
    add.click()
    dialog.get_by_label("Server name", exact=True).fill("Again")
    dialog.get_by_role("textbox", name="Address", exact=True).fill(SERVER + "/mcp")
    dialog.get_by_role("button", name="Connect", exact=True).click()
    expect(dialog.get_by_text("already in your draft as Docs")).to_be_visible()
    expect(row(dialog, "search_docs").get_by_role("checkbox", name="search_docs")).to_be_checked()
    save.click()
    page.keyboard.press("Space")
    page.keyboard.press("Enter")
    expect(add).to_be_focused()
    expect(server).to_be_visible()
    expect(dialog.get_by_role("group", name="MCP connection Again")).to_have_count(0)
    page.keyboard.press("Escape")

    node(page, "a-agent-alpha").click()
    tools = open_tab(page, "Tools")
    tools.get_by_role("button", name="Add a reviewed tool", exact=True).click()
    offered = tools.get_by_role("list", name="Reviewed tools").get_by_role("listitem")
    offered.get_by_role("button", name="search_docs").click()
    expect(tools.get_by_role("checkbox", name="search_docs", exact=True)).to_be_checked()


def graph_with_servers() -> dict:
    """One server with the first tool of `/mcp` and three that show the other states."""
    from management_app.models.capabilities import console_tool

    graph = studio_graph()
    for path in ("/mcp", "/down", "/none", "/off"):
        graph = with_console_server(
            graph, SERVER + path, search_docs="Searches the <b>public</b> documentation."
        )
    graph["mcpConnections"][-1]["enabled"] = False
    for connection, name in zip(
        graph["mcpConnections"][-4:], ("Docs", "Down", "Empty", "Old"), strict=True
    ):
        connection["name"] = name
    schema = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "What to look for"},
            "limit": {"type": "integer"},
        },
        "required": ["query"],
    }
    docs = graph["mcpConnections"][-4]
    docs["reviewedCapabilityCatalog"][0]["inputSchema"] = schema
    graph["tools"][-4] = console_tool(docs, docs["reviewedCapabilityCatalog"][0])
    return graph


@pytest.mark.parametrize("page", [graph_with_servers], indirect=True)
def test_a_changed_tool_is_compared_allowed_again_and_published(page: Page, servers_host):
    dialog = open_dialog(page)
    listed = dialog.get_by_role("list", name="MCP servers", exact=True).get_by_role("listitem")
    expect(listed).to_have_count(4)
    states = ["OK", "Not reachable", "Not reachable", "Off"]
    for item, name, state in zip(
        listed.all(), ("Docs", "Down", "Empty", "Old"), states, strict=True
    ):
        for text in (name, "docs.example.invalid", "Allowed tools: 1", state):
            expect(item.get_by_text(text, exact=True)).to_be_visible()
    check_axe(page, "[role=dialog]")
    page.keyboard.press("Escape")

    servers(servers_host, "changed")
    node(page, "a-agent-alpha").click()
    tools = open_tab(page, "Tools")
    changed = tools.get_by_role("listitem").filter(has_text="search_docs").first
    expect(changed.get_by_text("Changed", exact=True)).to_be_visible()
    page.keyboard.press("Escape")

    dialog = open_dialog(page)
    expect(listed.first.get_by_text("Changed", exact=True)).to_be_visible()
    button = listed.first.get_by_role("button", name="Tools of Docs", exact=True)
    button.focus()
    page.keyboard.press("Enter")
    offer = row(dialog, "search_docs")
    expect(offer.get_by_text("Changed", exact=True)).to_be_visible()
    offer.get_by_role("button", name="Details of search_docs").click()
    before, after = (offer.get_by_role("region", name=name) for name in ("Allowed", "Offered now"))
    expect(before).to_contain_text("Searches the <b>public</b> documentation.")
    expect(after).to_contain_text("Searches everything.")
    expect(after).to_contain_text("What to look for")
    check_axe(page, "[role=dialog]")
    page.set_viewport_size({"width": 320, "height": 800})
    assert dialog.evaluate("element => element.scrollWidth <= element.clientWidth")
    page.set_viewport_size({"width": 1440, "height": 900})

    expect(offer.get_by_role("checkbox", name="search_docs", exact=True)).to_be_checked()
    expect(dialog.get_by_text("Changed since they were allowed: search_docs")).to_be_visible()
    dialog.get_by_role("button", name="Allow again", exact=True).click()
    page.keyboard.press("Space")
    page.keyboard.press("Enter")
    expect(listed.first.get_by_text("OK", exact=True)).to_be_visible()
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Publish", exact=True).click()
    page.get_by_role("alertdialog").get_by_role("button", name="Publish").click()
    expect(page.get_by_role("button", name="Publish", exact=True)).to_be_disabled()
    with api_client(servers_host, EDITOR) as client:
        found = client.get("/v2/configuration").json()
    saved = next(row for row in found["mcpConnections"] if row.get("address") == SERVER + "/mcp")
    [action] = saved["reviewedCapabilityCatalog"]
    assert action["allowed"]["description"] == "Searches everything."
    # The same agent keeps the tool.
    assert graph_with_servers()["tools"][-4]["toolId"] in {
        item["toolId"] for agent in found["agents"] for item in agent["capabilityAssignments"]
    }


def graph_with_a_missing_tool() -> dict:
    return with_console_server(studio_graph(), SERVER + "/mcp", old="Reads", search_docs="Old")


@pytest.mark.parametrize("page", [graph_with_a_missing_tool], indirect=True)
def test_a_tool_that_is_gone_is_named_and_a_server_stays_listed_if_the_setting_is_off(
    browser: Browser, page: Page, servers_host
):
    dialog = open_dialog(page)
    listed = dialog.get_by_role("list", name="MCP servers", exact=True)
    expect(listed.get_by_text("Changed", exact=True)).to_be_visible()
    listed.get_by_role("button", name="Tools of Synthetic docs").click()
    expect(dialog.get_by_text("No longer offered or allowed: old", exact=True)).to_be_visible()

    servers(servers_host, "off")
    context, other = signed_in(browser, servers_host, user=EDITOR, target="/studio")
    try:
        dialog = open_dialog(other)
        listed = dialog.get_by_role("list", name="MCP servers", exact=True)
        expect(listed.get_by_text("Off", exact=True)).to_be_visible()
        expect(listed.get_by_role("button", name="Tools of Synthetic docs")).to_be_disabled()
        expect(dialog.get_by_role("button", name="Add MCP server", exact=True)).to_have_count(0)
    finally:
        context.close()
