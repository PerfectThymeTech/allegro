"""The "Jump to" dialog of the v2 console in a real browser against an owned test host."""

import re

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from tests.browser.test_frame import DISPLAY, signed_in
from tests.browser.test_theme import contrast, expect_theme, stack
from tests.conftest import configuration_graph_document

pytestmark = pytest.mark.browser

USERS = ("palette-one", "palette-two")
NAME = "Search or jump to"
TYPED = "zq7-private"


@pytest.fixture(scope="module")
def palette_host(editor_host_factory):
    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=USERS,
        mode="local",
        shell_v2=DISPLAY,
        privacy_marker=TYPED,
    ) as host:
        yield host


def search_button(page: Page) -> Locator:
    return page.get_by_role("button", name=NAME, exact=True)


def jump_dialog(page: Page) -> Locator:
    return page.get_by_role("dialog", name="Jump to", exact=True)


def open_dialog(page: Page) -> tuple[Locator, Locator]:
    page.keyboard.press("Control+k")
    field = jump_dialog(page).get_by_role("combobox")
    expect(field).to_be_focused()
    return jump_dialog(page), field


def expect_active(field: Locator, option: Locator) -> None:
    expect(option).to_have_attribute("aria-selected", "true")
    expect(field).to_have_attribute("aria-activedescendant", option.get_attribute("id") or "")


def expect_readable(page: Page, element: Locator, background: str, under: tuple[str, ...]) -> None:
    colour = element.evaluate("el => getComputedStyle(el).color")
    channels = list(map(float, re.findall(r"[\d.]+", colour)))
    assert contrast(channels, stack(page, background, under)) >= 4.5


def test_a_tester_sees_only_permitted_pages(browser: Browser, palette_host):
    context, page = signed_in(browser, palette_host, user=USERS[0], roles="tester")
    try:
        search_button(page).click()
        dialog = jump_dialog(page)
        expect(dialog.locator(".caller-palette-name")).to_have_text(["Overview", "Status"])
        expect(dialog.locator(".caller-palette-kind")).to_have_text(["Page", "Page"])
        dialog.get_by_role("option", name="Status").click()
        expect(page.get_by_test_id("nav-status")).to_have_attribute("aria-current", "page")
        expect(page.get_by_role("main")).to_be_focused()
        expect(dialog).to_have_count(0)
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_pages_by_keyboard(browser: Browser, palette_host, theme):
    context, page = signed_in(browser, palette_host, user=USERS[0])
    try:
        if theme == "dark":
            page.get_by_test_id("theme-toggle").click()
        expect_theme(page, theme)
        origin = page.get_by_test_id("nav-overview")
        origin.focus()
        dialog, field = open_dialog(page)
        options = dialog.get_by_role("option")
        expect(options).to_have_count(6)
        expect(dialog.get_by_role("status")).to_have_text("6 results")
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
        page.keyboard.press("Tab")
        expect(field).to_be_focused()

        page.keyboard.type("STA")
        expect(options).to_have_count(1)
        expect(dialog.get_by_role("status")).to_have_text("1 result")
        expect_active(field, dialog.get_by_role("option", name="Status"))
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
        page.wait_for_timeout(300)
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
        page.get_by_test_id("nav-status").click()
        expect(page.get_by_role("heading", name="Status", exact=True)).to_be_visible()
        assert any("/auth/session" in entry for entry in sent)
        assert any("reflex___state" in entry for entry in sent)
        assert not [entry for entry in sent if "zq7" in entry]
        stored = page.evaluate("JSON.stringify([{...localStorage}, {...sessionStorage}])")
        assert "zq7" not in stored
        palette_host["check_privacy"]()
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
