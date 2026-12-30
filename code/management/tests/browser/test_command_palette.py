"""The "Jump to" dialog of the v2 console in a real browser against an owned test host."""

import json
import re
from collections.abc import Callable

import pytest
from playwright.sync_api import Browser, Locator, Page, WebSocketRoute, expect

from management_app.page_registry import V2
from management_app.state.command_palette import READ_SECONDS
from tests.browser.test_frame import DISPLAY, signed_in
from tests.browser.test_settings_page import client
from tests.browser.test_theme import contrast, expect_theme, stack, wait_until
from tests.conftest import EXPECT_TIMEOUT_MS, configuration_graph_document

pytestmark = pytest.mark.browser

USERS = ("palette-one", "palette-two")
NAME = "Search or jump to"
TYPED = "zq7-private"
# After how many milliseconds the dialog first showed Retry or "No results"; null before that.
RECORD_END = """() => {
    const start = performance.now();
    window.__loadingEnded = null;
    new MutationObserver(() => {
        const text = document.querySelector(".caller-palette-empty")?.textContent ?? "";
        if (document.querySelector(".caller-palette-retry") || text.startsWith("No results")) {
            window.__loadingEnded ??= performance.now() - start;
        }
    }).observe(document.body, {childList: true, characterData: true, subtree: true});
}"""
# Runs in the page like every other script that the server sends, in the order of the messages.
MARKER = "42/_event," + json.dumps(
    [
        "event",
        {
            "events": [
                {
                    "name": "_call_script",
                    "router_data": {},
                    "payload": {
                        "javascript_code": "window.__markerReached = true",
                        "callback": None,
                    },
                }
            ]
        },
    ]
)
SAY_MAC = """
    Object.defineProperty(Navigator.prototype, "platform", {get: () => "MacIntel"});
    window.addEventListener("keydown", event => { window.__keyTaken = event.defaultPrevented; });
"""
DIALOG_KEYS = ["Ctrl K", "↑", "↓", "Enter", "Esc"]


@pytest.fixture(scope="module")
def palette_host(editor_host_factory):
    graph = configuration_graph_document()
    graph["agents"][3]["name"] = "Billing Desk"
    with editor_host_factory(
        graph=graph,
        identities=USERS,
        mode="local",
        shell_v2=DISPLAY,
        privacy_marker=TYPED,
    ) as host:
        yield host


def page_names(*, editor: bool) -> list[str]:
    """The pages that a tester, or an editor who also tests, may open, as the registry has them."""
    allowed = V2.allowed_pages(editor=editor, tester=True)
    return [page.label for page in V2.pages if page.id in allowed]


def navigation_names(page: Page) -> Locator:
    return page.get_by_role("navigation", name="Main").locator(".caller-nav-label")


def search_button(page: Page) -> Locator:
    return page.get_by_role("button", name=NAME, exact=True)


def jump_dialog(page: Page) -> Locator:
    return page.get_by_role("dialog", name="Jump to", exact=True)


def help_button(page: Page) -> Locator:
    return page.get_by_role("banner").get_by_role("button", name="Help", exact=True)


def help_panel(page: Page) -> Locator:
    return page.get_by_role("dialog", name="Keyboard shortcuts", exact=True)


def open_dialog(page: Page) -> tuple[Locator, Locator]:
    page.keyboard.press("Control+k")
    field = jump_dialog(page).get_by_role("combobox")
    expect(field).to_be_focused()
    return jump_dialog(page), field


def expect_active(field: Locator, option: Locator, timeout: float = 5000) -> None:
    expect(option).to_have_attribute("aria-selected", "true", timeout=timeout)
    expect(field).to_have_attribute("aria-activedescendant", option.get_attribute("id") or "")


def expect_readable(page: Page, element: Locator, background: str, under: tuple[str, ...]) -> None:
    colour = element.evaluate("el => getComputedStyle(el).color")
    channels = list(map(float, re.findall(r"[\d.]+", colour)))
    assert contrast(channels, stack(page, background, under)) >= 4.5


def relay(
    page: Page,
    *,
    to_server: Callable[[str], bool] = lambda _message: True,
    to_page: Callable[[str], bool] = lambda _message: True,
) -> tuple[list[WebSocketRoute], list[WebSocketRoute]]:
    """Reload with a connection that passes on only the messages the two checks let through.

    Returns the sides that send to the server and to the page.
    """
    servers: list[WebSocketRoute] = []
    pages: list[WebSocketRoute] = []

    def connect(socket: WebSocketRoute) -> None:
        server = socket.connect_to_server()
        servers.append(server)
        pages.append(socket)
        socket.on_message(lambda message: to_server(str(message)) and server.send(message))
        server.on_message(lambda message: to_page(str(message)) and socket.send(message))

    page.route_web_socket(re.compile("/_event"), connect)
    page.reload(wait_until="networkidle")
    return servers, pages


def expect_earlier_messages_handled(page: Page, socket: WebSocketRoute) -> None:
    """The page handles the messages of a connection one after the other, so the marker is last."""
    socket.send(MARKER)
    page.wait_for_function("window.__markerReached === true", timeout=EXPECT_TIMEOUT_MS)


def test_a_tester_sees_only_permitted_pages(browser: Browser, palette_host):
    context, page = signed_in(browser, palette_host, user=USERS[0], roles="tester")
    names = page_names(editor=False)
    assert not {"Agent Studio", "Channels", "Test Lab", "Releases"} & set(names)
    try:
        expect(navigation_names(page)).to_have_text(names)
        search_button(page).click()
        dialog = jump_dialog(page)
        expect(dialog.locator(".caller-palette-name")).to_have_text(names)
        expect(dialog.locator(".caller-palette-kind")).to_have_text(["Page"] * len(names))
        dialog.get_by_role("option", name="Overview").click()
        expect(page.get_by_test_id("nav-overview")).to_have_attribute("aria-current", "page")
        expect(page.get_by_role("main")).to_be_focused()
        expect(dialog).to_have_count(0)

        # Without the page's role its keys do nothing, so Help leaves them out.
        page.goto(palette_host["ui"] + "/studio", wait_until="networkidle")
        expect(page.get_by_role("heading", name="Role required")).to_be_visible()
        help_button(page).click()
        expect(help_panel(page).locator("kbd")).to_have_text(DIALOG_KEYS)
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_pages_by_keyboard(browser: Browser, palette_host, theme):
    context, page = signed_in(browser, palette_host, user=USERS[0])
    names = page_names(editor=True)
    try:
        if theme == "dark":
            page.get_by_test_id("theme-toggle").click()
        expect_theme(page, theme)
        expect(navigation_names(page)).to_have_text(names)
        origin = page.get_by_test_id("nav-overview")
        origin.focus()
        dialog, field = open_dialog(page)
        options = dialog.get_by_role("option")
        # The pages, then five agents, five sections and thirteen settings, in one list.
        count = len(names) + 23
        expect(options).to_have_count(count)
        expect(dialog.get_by_role("status")).to_have_text(f"{count} results")
        pages = options.filter(has=page.get_by_text("Page", exact=True))
        expect(pages.locator(".caller-palette-name")).to_have_text(names)
        expect_active(field, options.first)
        expect_readable(
            page, dialog.locator(".caller-palette-kind").first, "active-bg", ("surface",)
        )
        expect_readable(page, dialog.locator(".caller-palette-kind").nth(1), "surface", ())
        expect_readable(page, dialog.locator(".caller-palette-keys"), "surface", ())

        page.keyboard.press("ArrowUp")
        expect_active(field, options.last)
        page.keyboard.press("ArrowDown")
        page.keyboard.press("ArrowDown")
        expect_active(field, options.nth(1))
        for index in range(2, len(names)):
            page.keyboard.press("ArrowDown")
            expect_active(field, options.nth(index))
            expect(options.nth(index)).to_contain_text(names[index])
        page.keyboard.press("Tab")
        expect(field).to_be_focused()

        page.keyboard.type("LAB")
        expect(options).to_have_count(1)
        expect(dialog.get_by_role("status")).to_have_text("1 result")
        expect_active(field, dialog.get_by_role("option", name="Test Lab"))
        page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        expect(origin).to_be_focused()

        dialog, field = open_dialog(page)
        expect(field).to_have_value("")
        page.keyboard.type("release")
        page.keyboard.press("Enter")
        expect(page.get_by_role("heading", name="Releases", exact=True)).to_be_visible()
        expect(page.get_by_role("main")).to_be_focused()

        # A page that is already open keeps its address and takes the focus the same way.
        open_dialog(page)
        page.keyboard.type("release")
        page.keyboard.press("Enter")
        expect(dialog).to_have_count(0)
        expect(page.get_by_role("main")).to_be_focused()
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_an_agent_and_a_setting_by_keyboard(browser: Browser, palette_host, theme):
    context, page = signed_in(browser, palette_host, user=USERS[0])
    try:
        if theme == "dark":
            page.get_by_test_id("theme-toggle").click()
        expect_theme(page, theme)
        agent = page.locator('.react-flow__node[data-id="a-agent-alpha"]')
        # The second time, Agent Studio is already open and the address has lost the agent.
        for _visit in range(2):
            dialog, field = open_dialog(page)
            page.keyboard.type("bill")
            option = dialog.get_by_role("option", name="Billing Desk")
            expect_active(field, option)
            expect(option.locator(".caller-palette-kind")).to_have_text("Agent")
            page.keyboard.press("Enter")
            expect(agent).to_have_attribute("aria-label", re.compile("selected$"))
            expect(page.get_by_role("main")).to_be_focused()
            page.wait_for_url(re.compile(r"/studio/?$"))
            page.locator('.react-flow__node[data-id="a-agent-beta"]').click()
            expect(agent).not_to_have_attribute("aria-label", re.compile("selected$"))

        dialog, field = open_dialog(page)
        page.keyboard.type("reply length")
        expect_active(field, dialog.get_by_role("option", name="Reply length limit"))
        page.keyboard.press("Enter")
        sections = page.get_by_role("navigation", name="Channel sections")
        expect(sections.get_by_role("button", name="Text")).to_have_attribute(
            "aria-current", "true"
        )
    finally:
        context.close()


def test_a_failed_read_keeps_the_pages_and_offers_retry(browser: Browser, palette_host):
    context, page = signed_in(browser, palette_host, user=USERS[0])
    path = {"path": "/v2/configuration"}
    problem = "Agents and settings didn’t load."
    try:
        with client(palette_host, USERS[0]) as api:
            api.get("/_test/fault", params={**path, "fail": True}).raise_for_status()
            try:
                dialog, field = open_dialog(page)
                expect(dialog.get_by_role("status")).to_have_text(
                    f"{len(page_names(editor=True))} results. {problem}"
                )
                retry = dialog.get_by_role("button", name="Retry", exact=True)
                expect_readable(page, dialog.locator(".caller-palette-problem"), "surface", ())
                page.keyboard.type("releases")
                page.keyboard.press("Enter")
                expect(page.get_by_role("heading", name="Releases", exact=True)).to_be_visible()

                # The earlier failure stays hidden while the next load runs.
                delay = 3
                slow = {**path, "fail": True, "delay": delay}
                api.get("/_test/fault", params=slow).raise_for_status()
                expect(dialog).to_have_count(0)
                page.evaluate(RECORD_END)
                open_dialog(page)
                page.keyboard.type("bill")
                expect(dialog.get_by_text("Loading results").first).to_be_visible()
                expect(dialog.get_by_text("No results for “bill”")).to_be_visible()
                expect(retry).to_be_visible()
                assert page.evaluate("window.__loadingEnded") >= delay * 1000
            finally:
                api.get("/_test/fault", params=path).raise_for_status()
        page.keyboard.press("Tab")
        expect(retry).to_be_focused()
        page.keyboard.press("Enter")
        expect(field).to_be_focused()
        expect(field).to_have_value("bill")
        expect_active(field, dialog.get_by_role("option", name="Billing Desk"))
        expect(retry).to_have_count(0)
        expect(dialog.get_by_role("status")).to_have_text("1 result")
    finally:
        context.close()


def test_an_answer_to_an_earlier_opening_stays_hidden(browser: Browser, palette_host):
    context, page = signed_in(browser, palette_host, user=USERS[0])
    path = {"path": "/v2/configuration"}
    holding = False
    held: list[str] = []
    failures: list[str] = []

    def ask(message: str) -> bool:
        if holding and "command_palette_state.load" in message:
            held.append(message)
            return False
        return True

    def answer(message: str) -> bool:
        if "Agents and settings" in message:
            failures.append(message)
        return True

    try:
        servers, pages = relay(page, to_server=ask, to_page=answer)
        with client(palette_host, USERS[0]) as api:
            slow = {**path, "fail": True, "delay": 2}
            api.get("/_test/fault", params=slow).raise_for_status()
            try:
                dialog, _field = open_dialog(page)
                page.keyboard.press("Escape")
                expect(dialog).to_have_count(0)
                holding = True
                page.evaluate(RECORD_END)
                open_dialog(page)
                page.keyboard.type("bill")
                wait_until(page, lambda: bool(held and failures))
            finally:
                api.get("/_test/fault", params=path).raise_for_status()
        # The first load has failed, and the server doesn't know about the second one yet.
        expect_earlier_messages_handled(page, pages[-1])
        expect(dialog.get_by_text("Loading results").first).to_be_visible()

        holding = False
        for message in held:
            servers[-1].send(message)
        expect(dialog.get_by_role("option", name="Billing Desk")).to_be_visible()
        assert page.evaluate("window.__loadingEnded") is None
    finally:
        context.close()


@pytest.mark.parametrize(
    ("first", "second", "address"),
    [
        ("agent-beta", "Billing Desk", re.compile(r"/studio/?\?agent=agent-alpha$")),
        ("Text", "Service", re.compile(r"/channels/?\?section=service$")),
    ],
    ids=["agent", "section"],
)
def test_the_clean_up_of_one_jump_keeps_the_next(
    browser: Browser, palette_host, first, second, address
):
    context, page = signed_in(browser, palette_host, user=USERS[0])
    held: list[str] = []

    def clean_up(message: str) -> bool:
        if "history.replaceState" in message:
            held.append(message)
            return False
        return True

    try:
        _servers, pages = relay(page, to_page=clean_up)
        # The first clean-up is still on its way to the browser when the user jumps again.
        for count, name in enumerate((first, second), start=1):
            dialog, _field = open_dialog(page)
            page.keyboard.type(name)
            dialog.get_by_role("option", name=name, exact=False).first.click()
            wait_until(page, lambda count=count: len(held) == count)
        expect(page).to_have_url(address)
        pages[-1].send(held[0])
        expect_earlier_messages_handled(page, pages[-1])
        expect(page).to_have_url(address)
        pages[-1].send(held[1])
        expect(page).to_have_url(re.compile(r"/(studio|channels)/?$"))
        if second == "Service":
            sections = page.get_by_role("navigation", name="Channel sections")
            chosen = sections.get_by_role("button", name=second)
            expect(chosen).to_have_attribute("aria-current", "true")
        else:
            card = page.locator('.react-flow__node[data-id="a-agent-alpha"]')
            expect(card).to_have_attribute("aria-label", re.compile("selected$"))
    finally:
        context.close()


def test_a_lost_connection_keeps_the_pages_and_offers_retry(browser: Browser, palette_host):
    context, page = signed_in(browser, palette_host, user=USERS[0])
    problem = "Agents and settings didn’t load."
    lost = False
    sockets: list[WebSocketRoute] = []

    def connect(socket: WebSocketRoute) -> None:
        if lost:
            socket.close()
        else:
            sockets.append(socket)
            socket.connect_to_server()

    try:
        page.route_web_socket(re.compile("/_event"), connect)
        page.reload(wait_until="networkidle")
        dialog, _field = open_dialog(page)
        expect(dialog.get_by_role("option", name="Billing Desk")).to_be_visible()
        page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)

        assert sockets
        lost = True
        for socket in sockets:
            socket.close()
        open_dialog(page)
        page.keyboard.type("releases")
        page.keyboard.press("Enter")
        expect(page.get_by_role("heading", name="Releases", exact=True)).to_be_visible()

        dialog, field = open_dialog(page)
        page.keyboard.type("bill")
        expect(dialog.get_by_text("Loading results").first).to_be_visible()
        retry = dialog.get_by_role("button", name="Retry", exact=True)
        expect(retry).to_be_visible(timeout=(READ_SECONDS + 5) * 1000)
        expect(dialog.get_by_role("status")).to_have_text(f"No results. {problem}")
        page.keyboard.press("Tab")
        expect(retry).to_be_focused()

        # The message goes away by itself, and the focus with it to the search field.
        lost = False
        expect_active(field, dialog.get_by_role("option", name="Billing Desk"), timeout=20_000)
        expect(retry).to_have_count(0)
        expect(field).to_be_focused()
        expect(dialog.get_by_role("status")).to_have_text("1 result")
    finally:
        context.close()


def test_the_shortcut_keeps_typed_text_and_yields_to_another_dialog(browser: Browser, palette_host):
    context, page = signed_in(browser, palette_host, user=USERS[0], target="/channels")
    try:
        field = (
            page.get_by_role("main")
            .get_by_role("textbox")
            .or_(page.get_by_role("main").get_by_role("spinbutton"))
        )
        field.first.focus()
        before = field.first.input_value()
        dialog, _search = open_dialog(page)
        page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        expect(field.first).to_be_focused()
        expect(field.first).to_have_value(before)

        page.get_by_role("button", name="Account menu").click()
        page.get_by_role("menuitem", name="Profile").click()
        expect(page.get_by_role("dialog", name="Profile")).to_be_visible()
        page.keyboard.press("Control+k")
        expect(page.get_by_role("dialog")).to_have_count(1)
        expect(jump_dialog(page)).to_have_count(0)
    finally:
        context.close()

    context, page = signed_in(browser, palette_host, user=USERS[1], session_seconds=290)
    try:
        expect(page.get_by_test_id("session-warning")).to_be_visible()
        page.keyboard.press("Control+k")
        # An open dialog would keep the focus.
        page.keyboard.press("Tab")
        expect(page.get_by_role("link", name="Skip to content")).to_be_focused()
        expect(jump_dialog(page)).to_have_count(0)
    finally:
        context.close()


def test_the_search_text_stays_in_the_browser(browser: Browser, palette_host):
    context, page = signed_in(browser, palette_host, user=USERS[0])
    sent: list[str] = []
    page.on("request", lambda request: sent.append(request.url + (request.post_data or "")))
    page.on("console", lambda message: sent.append(message.text))
    page.on("websocket", lambda socket: socket.on("framesent", lambda data: sent.append(str(data))))
    try:
        page.reload(wait_until="networkidle")
        dialog, field = open_dialog(page)
        field.press_sequentially(TYPED)
        expect(dialog.get_by_text(f"No results for “{TYPED}”")).to_be_visible()
        expect(dialog.get_by_role("option")).to_have_count(0)
        expect(dialog.get_by_role("status")).to_have_text("No results")
        page.keyboard.press("Enter")
        expect(dialog).to_be_visible()
        page.keyboard.press("Escape")
        # A page opened afterwards doesn't carry the text either.
        page.get_by_test_id("nav-releases").click()
        expect(page.get_by_role("heading", name="Releases", exact=True)).to_be_visible()
        assert any("/auth/session" in entry for entry in sent)
        assert any("reflex___state" in entry for entry in sent)
        assert not [entry for entry in sent if "zq7" in entry]
        stored = page.evaluate("JSON.stringify([{...localStorage}, {...sessionStorage}])")
        assert "zq7" not in stored
        palette_host["check_privacy"]()
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_every_shortcut_in_help_works(browser: Browser, palette_host, theme):
    context, page = signed_in(browser, palette_host, user=USERS[0])
    try:
        if theme == "dark":
            page.get_by_test_id("theme-toggle").click()
        expect_theme(page, theme)
        button, panel = help_button(page), help_panel(page)
        button.focus()
        page.keyboard.press("Enter")
        expect(panel.locator("kbd")).to_have_text(DIALOG_KEYS)
        expect_readable(page, panel.locator("kbd").first, "surface-2", ("surface",))
        expect_readable(page, panel.locator("dd").first, "surface", ())
        expect_readable(page, panel.locator("h3").first, "surface", ())

        # The search shortcut replaces Help, and Esc returns to the button that opened it.
        dialog, field = open_dialog(page)
        # The open dialog hides everything behind it from role queries, so this uses the class.
        expect(page.locator(".caller-help-panel")).to_have_count(0)
        page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        expect(button).to_be_focused()
        dialog, field = open_dialog(page)
        # One step past Agent Studio and back, wherever the page is in the list.
        for _step in range(page_names(editor=True).index("Agent Studio") + 1):
            page.keyboard.press("ArrowDown")
        page.keyboard.press("ArrowUp")
        expect_active(field, dialog.get_by_role("option", name="Agent Studio"))
        page.keyboard.press("Enter")
        card = page.locator('.react-flow__node[data-id="a-agent-alpha"]')
        expect(card).to_be_visible()

        button.focus()
        page.keyboard.press("Space")
        expect(panel.locator("kbd")).to_have_text([*DIALOG_KEYS, "Enter", "Space", "Esc"])
        page.keyboard.press("Escape")
        expect(panel).to_have_count(0)
        expect(button).to_be_focused()

        page.set_viewport_size({"width": 800, "height": 900})
        settings = page.get_by_role("complementary", name="Inspector")
        for key in ("Enter", "Space"):
            card.focus()
            page.keyboard.press(key)
            expect(settings).to_be_focused()
            # Esc closes Help first and leaves the settings behind it open.
            button.focus()
            page.keyboard.press("Enter")
            expect(panel).to_be_visible()
            page.keyboard.press("Escape")
            expect(panel).to_have_count(0)
            expect(settings).to_be_visible()
            page.keyboard.press("Escape")
            expect(settings).to_be_hidden()
            # New nodes hide the cards until they are measured, and a hidden card can't be focused.
            expect(card).not_to_have_attribute("aria-label", re.compile("selected$"))
            expect(card).to_be_visible()
    finally:
        context.close()


def test_a_mac_uses_the_command_key(browser: Browser, palette_host):
    context, page = signed_in(browser, palette_host, user=USERS[0])
    try:
        page.add_init_script(SAY_MAC)
        page.reload(wait_until="networkidle")
        help_button(page).click()
        expect(help_panel(page).locator("kbd")).to_have_text(["⌘ K", *DIALOG_KEYS[1:]])
        page.keyboard.press("Escape")
        expect(help_panel(page)).to_have_count(0)

        # On a Mac, Ctrl K deletes the rest of a line of text, so the app leaves it alone.
        expect(help_button(page)).to_be_focused()
        page.keyboard.press("Control+k")
        assert page.evaluate("window.__keyTaken") is False
        page.keyboard.press("Enter")
        expect(help_panel(page)).to_be_visible()
        expect(jump_dialog(page)).to_have_count(0)
        page.keyboard.press("Escape")
        expect(help_panel(page)).to_have_count(0)

        page.keyboard.press("Meta+k")
        field = jump_dialog(page).get_by_role("combobox")
        expect(field).to_be_focused()
        expect(field).to_have_value("")
        assert page.evaluate("window.__keyTaken") is True
    finally:
        context.close()


def test_a_narrow_window_shows_a_named_icon(browser: Browser, palette_host):
    context, page = signed_in(browser, palette_host, user=USERS[0])
    try:
        button = search_button(page)
        expect(button.locator("kbd")).to_have_text("Ctrl K")
        page.set_viewport_size({"width": 767, "height": 760})
        expect(button.get_by_text(NAME)).to_be_hidden()
        expect(button.locator("kbd")).to_be_hidden()
        expect(button.locator("svg")).to_be_visible()
        page.set_viewport_size({"width": 360, "height": 640})
        expect(button).to_be_in_viewport(ratio=1)
        expect(help_button(page)).to_be_in_viewport(ratio=1)
        help_button(page).click()
        expect(help_panel(page)).to_be_in_viewport(ratio=1)
        page.keyboard.press("Escape")
        expect(help_panel(page)).to_have_count(0)
        button.click()
        box = jump_dialog(page).bounding_box()
        assert box is not None and box["x"] >= 0 and box["x"] + box["width"] <= 360
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.keyboard.press("Escape")
        expect(button).to_be_focused()

        # Jumping to the current page also closes the open sidebar drawer.
        page.get_by_role("button", name="Menu", exact=True).click()
        expect(page.get_by_role("navigation", name="Main")).to_be_visible()
        open_dialog(page)
        page.keyboard.type("overview")
        page.keyboard.press("Enter")
        expect(page.get_by_role("navigation", name="Main")).to_be_hidden()
        expect(page.get_by_role("main")).to_be_focused()
    finally:
        context.close()
