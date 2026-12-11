"""The light and dark theme in a real browser: resolution, the theme button and persistence.

Feature 117 (contracts/theme-tokens.md). Reflex's colour mode keeps the choice in
`localStorage["theme"]`; its head script sets the `light` or `dark` class on `<html>` before the
first paint. Tests that seed `theme` also seed `last_compiled_theme` (research.md R1).
"""

import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, BrowserContext, Page, expect

pytestmark = pytest.mark.browser

USERS = ("theme-one", "theme-two")
SWITCH = {"light": "Switch to dark theme", "dark": "Switch to light theme"}
ICON = {"light": "lucide-moon", "dark": "lucide-sun"}
# Every earlier class of `<html>` (the init script runs before `<html>` exists, so it watches the
# document), and the class at "interactive": after parsing, before any deferred or module script
# runs, so before React hydrates.
CLASS_LOG = """
window.__themeClasses = [];
new MutationObserver((records) => {
    for (const record of records)
        if (record.target === document.documentElement)
            window.__themeClasses.push(record.oldValue || "");
}).observe(document, {
    subtree: true, attributes: true, attributeOldValue: true, attributeFilter: ["class"],
});
document.addEventListener("readystatechange", () => {
    if (document.readyState === "interactive")
        window.__themeBeforeHydration = document.documentElement.className;
});
"""


@pytest.fixture(scope="module")
def theme_host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(), identities=USERS, mode="local"
    ) as host:
        yield host


def new_context(
    browser: Browser, host: dict, scheme: str = "light", stored: str | None = None
) -> BrowserContext:
    storage = []
    if stored is not None:
        storage = [
            {"name": "theme", "value": stored},
            {"name": "last_compiled_theme", "value": "system"},
        ]
    context = browser.new_context(
        ignore_https_errors=True,
        color_scheme=scheme,  # type: ignore[arg-type]
        storage_state={"cookies": [], "origins": [{"origin": host["ui"], "localStorage": storage}]},
    )
    context.add_init_script(CLASS_LOG)
    return context


def sign_in(context: BrowserContext, host: dict, roles: str = "editor+tester") -> None:
    query = {"roles": roles, "target": "/"}
    assert context.request.get(host["management"] + "/_test/login/theme-one", params=query).ok


def open_page(context: BrowserContext, host: dict, route: str = "/") -> Page:
    page = context.new_page()
    page.goto(host["ui"] + route, wait_until="networkidle")
    return page


def html_theme(page: Page) -> str:
    classes = page.evaluate("document.documentElement.classList.value").split()
    themes = [name for name in classes if name in ("light", "dark")]
    assert len(themes) == 1, classes
    return themes[0]


def expect_theme(page: Page, theme: str) -> None:
    expect(page.locator("html")).to_have_class(re.compile(rf"(^|\s){theme}(\s|$)"))
    assert html_theme(page) == theme
    scheme = page.evaluate("getComputedStyle(document.documentElement).colorScheme")
    assert scheme == theme


def expect_view(page: Page, heading: str | None) -> None:
    """The Login view (no heading, a Sign in link) or the view with `heading`."""
    if heading is None:
        expect(page.get_by_role("link", name="Sign in", exact=True)).to_be_visible()
    else:
        expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()


def expect_button(page: Page, theme: str) -> None:
    button = page.get_by_test_id("theme-toggle")
    expect(button).to_be_visible()
    expect(button).to_have_attribute("aria-label", SWITCH[theme])
    expect(button).to_have_attribute("title", SWITCH[theme])
    expect(button.locator("svg." + ICON[theme])).to_have_count(1)
    expect(button.locator("svg." + ICON["dark" if theme == "light" else "light"])).to_have_count(0)


@pytest.mark.parametrize("scheme", ["light", "dark", "no-preference"])
@pytest.mark.parametrize("signed", [True, False], ids=["console", "login"])
def test_without_a_stored_choice_the_os_preference_decides(
    browser: Browser, theme_host, scheme, signed
):
    context = new_context(browser, theme_host, scheme)
    if signed:
        sign_in(context, theme_host)
    page = open_page(context, theme_host)
    if signed:
        expect(page.get_by_role("heading", name="Welcome to Allegro")).to_be_visible()
    else:
        expect(page.get_by_role("link", name="Sign in", exact=True)).to_be_visible()
    expect_theme(page, "dark" if scheme == "dark" else "light")
    context.close()


def test_a_changed_os_preference_switches_the_open_page(browser: Browser, theme_host):
    context = new_context(browser, theme_host, "light")
    sign_in(context, theme_host)
    page = open_page(context, theme_host)
    expect_theme(page, "light")
    page.emulate_media(color_scheme="dark")
    expect_theme(page, "dark")
    page.emulate_media(color_scheme="light")
    expect_theme(page, "light")
    context.close()


@pytest.mark.parametrize("activate", ["click", "Enter", "Space"])
def test_the_button_switches_at_once_and_keeps_focus(browser: Browser, theme_host, activate):
    context = new_context(browser, theme_host, "dark")
    sign_in(context, theme_host)
    page = open_page(context, theme_host)
    expect_theme(page, "dark")
    expect_button(page, "dark")
    page.evaluate("window.__notReloaded = true")
    url = page.url
    button = page.get_by_test_id("theme-toggle")
    for expected in ("light", "dark"):
        if activate == "click":
            button.click()
        else:
            button.focus()
            page.keyboard.press(activate)
        expect_theme(page, expected)
        expect_button(page, expected)
        assert page.evaluate("document.activeElement.dataset.testid") == "theme-toggle"
    assert page.evaluate("window.__notReloaded === true") and page.url == url
    context.close()


def test_the_choice_persists_in_this_browser(browser: Browser, theme_host):
    context = new_context(browser, theme_host, "light")
    sign_in(context, theme_host)
    page = open_page(context, theme_host)
    expect_theme(page, "light")
    page.get_by_test_id("theme-toggle").click()
    expect_theme(page, "dark")
    assert page.evaluate("localStorage.getItem('theme')") == "dark"
    page.reload(wait_until="networkidle")
    expect_theme(page, "dark")
    page.goto(theme_host["ui"] + "/status", wait_until="networkidle")
    expect(page.get_by_role("heading", name="Status", exact=True)).to_be_visible()
    expect_theme(page, "dark")
    tab = open_page(context, theme_host, "/settings")
    expect_theme(tab, "dark")
    tab.close()
    page.get_by_role("button", name="Sign out", exact=True).click()
    page.wait_for_url(lambda url: urlsplit(url).path.rstrip("/") == "/login")
    expect(page.get_by_role("link", name="Sign in", exact=True)).to_be_visible()
    expect_theme(page, "dark")
    sign_in(context, theme_host)
    page.goto(theme_host["ui"] + "/", wait_until="networkidle")
    expect(page.get_by_role("heading", name="Welcome to Allegro")).to_be_visible()
    expect_theme(page, "dark")
    context.close()
    # A fresh browser context (a private window) has no stored choice and follows the OS.
    fresh = new_context(browser, theme_host, "light")
    expect_theme(open_page(fresh, theme_host), "light")
    fresh.close()


@pytest.mark.parametrize(
    "roles,route,heading",
    [
        (None, "/", None),
        ("none", "/", "No access"),
        ("tester", "/communities", "Role required"),
    ],
    ids=["login", "no-access", "role-required"],
)
@pytest.mark.parametrize("stored", ["light", "dark"])
def test_the_first_paint_is_already_in_the_stored_theme(
    browser: Browser, theme_host, roles, route, heading, stored
):
    context = new_context(browser, theme_host, "dark" if stored == "light" else "light", stored)
    if roles is not None:
        sign_in(context, theme_host, roles)
    page = open_page(context, theme_host, route)
    expect_view(page, heading)
    expect_theme(page, stored)
    assert page.evaluate("window.__themeBeforeHydration").split() == [stored]
    other = "dark" if stored == "light" else "light"
    seen = page.evaluate("[...window.__themeClasses, document.documentElement.className]")
    assert all(other not in value.split() for value in seen), seen
    context.close()


def test_the_url_cannot_choose_the_theme(browser: Browser, theme_host):
    context = new_context(browser, theme_host, "light")
    page = open_page(context, theme_host, "/?theme=dark")
    expect(page.get_by_role("link", name="Sign in", exact=True)).to_be_visible()
    expect_theme(page, "light")
    context.close()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_an_unknown_stored_value_follows_the_os(browser: Browser, theme_host, scheme):
    context = new_context(browser, theme_host, scheme, "foo")
    sign_in(context, theme_host)
    page = open_page(context, theme_host)
    expect(page.get_by_role("heading", name="Welcome to Allegro")).to_be_visible()
    expect_theme(page, scheme)
    context.close()


def test_switching_never_sends_the_theme_to_the_server(browser: Browser, theme_host):
    context = new_context(browser, theme_host, "light")
    sign_in(context, theme_host)
    sent: list[str] = []
    page = context.new_page()
    page.on("websocket", lambda socket: socket.on("framesent", lambda data: sent.append(data)))
    page.goto(theme_host["ui"] + "/", wait_until="networkidle")
    expect_button(page, "light")
    sent.clear()
    requests: list[str] = []
    page.on(
        "request",
        lambda request: requests.append(
            urlsplit(request.url).query + " " + (request.post_data or "")
        ),
    )
    button = page.get_by_test_id("theme-toggle")
    for expected in ("dark", "light", "dark"):
        button.click()
        expect_theme(page, expected)
    page.wait_for_timeout(500)
    for value in [str(frame) for frame in sent] + requests:
        lowered = value.lower()
        assert "theme" not in lowered and "dark" not in lowered and "light" not in lowered, value
    context.close()


@pytest.mark.parametrize("width", [1280, 767])
def test_the_button_is_in_the_top_bar_at_every_width(browser: Browser, theme_host, width):
    context = new_context(browser, theme_host, "light")
    sign_in(context, theme_host)
    page = context.new_page()
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(theme_host["ui"] + "/", wait_until="networkidle")
    banner = page.get_by_role("banner")
    expect(banner.get_by_test_id("theme-toggle")).to_be_visible()
    order = banner.evaluate(
        "bar => [...bar.querySelectorAll('[data-testid]')].map(e => e.dataset.testid)"
    )
    assert order.index("theme-toggle") + 1 == order.index("open-profile"), order
    context.close()


@pytest.mark.parametrize("roles,heading", [(None, None), ("none", "No access")])
def test_login_and_no_access_have_no_theme_button(browser: Browser, theme_host, roles, heading):
    context = new_context(browser, theme_host, "dark")
    if roles is not None:
        sign_in(context, theme_host, roles)
    page = open_page(context, theme_host)
    expect_view(page, heading)
    expect_theme(page, "dark")
    expect(page.get_by_test_id("theme-toggle")).to_have_count(0)
    context.close()
