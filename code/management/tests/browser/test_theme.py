"""The light and dark theme in a real browser: resolution, the theme button and persistence.

Feature 117 (contracts/theme-tokens.md). Reflex's colour mode keeps the choice in
`localStorage["theme"]`; its head script sets the `light` or `dark` class on `<html>` before the
first paint. Tests that seed `theme` also seed `last_compiled_theme` (research.md R1).
"""

import re
import zlib
from collections.abc import Callable
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, BrowserContext, Page, Request, Route, expect

from management_app.security import PAGE_ROUTES
from management_app.theme import TEXT_PAIRS, THEME_TOKENS, ContrastPair
from tests.conftest import EXPECT_TIMEOUT_MS

pytestmark = pytest.mark.browser

USERS = ("theme-one", "theme-two")
SWITCH = {"light": "Switch to dark theme", "dark": "Switch to light theme"}
ICON = {"light": "lucide-moon", "dark": "lucide-sun"}
OTHER = {"light": "dark", "dark": "light"}


def wait_until(
    page: Page, reached: Callable[[], bool], *, attempts: int = 100, pause: float = 100
) -> None:
    """Wait for something that only the test's own Python code can see."""
    for _attempt in range(attempts):
        if reached():
            return
        # Fixed time: Playwright can't wait for a value in Python, so each turn is a short pause.
        page.wait_for_timeout(pause)
    raise AssertionError("condition_not_reached")


# The computed colour of a token, in the browser's `rgb()` or `rgba()` form.
TOKEN = """name => {
    const probe = document.createElement("div");
    probe.style.color = `var(--${name})`;
    document.body.appendChild(probe);
    const value = getComputedStyle(probe).color;
    probe.remove();
    return value;
}"""
GRAPH = """() => {
    const style = (selector, property) => {
        const element = document.querySelector(selector);
        return element ? getComputedStyle(element)[property] : null;
    };
    return {
        mode: document.querySelector(".react-flow").classList.contains("dark") ? "dark" : "light",
        canvas: style('[data-testid="graph"]', "backgroundColor"),
        pattern: style(".react-flow__background-pattern", "fill"),
        custom: style('.caller-node[data-variant="custom"]', "backgroundColor"),
        border: style('.caller-node[data-variant="custom"]', "borderTopColor"),
        fixed: style('.caller-node[data-variant="default"]', "backgroundColor"),
        text: style(".caller-node", "color"),
        edges: [...document.querySelectorAll(".react-flow__edge")].map(edge => {
            const line = edge.querySelector(".react-flow__edge-path");
            const path = getComputedStyle(line);
            const dashed = path.strokeDasharray.includes(",");
            // The arrowhead is the SVG marker that `marker-end` points to.
            const end = line.getAttribute("marker-end") || "";
            const url = end.match(/^url\\(['"]?#(.+?)['"]?\\)$/);
            const marker = url && document.getElementById(url[1]);
            const head = marker && marker.querySelector("polyline, path");
            const ink = head && getComputedStyle(head);
            return {
                id: edge.dataset.id, stroke: path.stroke, dashed,
                marker: marker ? marker.tagName.toLowerCase() : null,
                head: ink ? {stroke: ink.stroke, fill: ink.fill} : null,
            };
        }),
    };
}"""
RING = """() => {
    const element = document.activeElement;
    const style = getComputedStyle(element);
    return {
        visible: element.matches(":focus-visible"), style: style.outlineStyle,
        width: style.outlineWidth, color: style.outlineColor, offset: style.outlineOffset,
        radius: [
            style.borderTopLeftRadius, style.borderTopRightRadius,
            style.borderBottomRightRadius, style.borderBottomLeftRadius,
        ],
    };
}"""
RADIUS = "element => getComputedStyle(element).borderTopLeftRadius"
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

    graph = configuration_graph_document()
    # A disabled agent inside a community and a disabled community on the canvas. Beta's entry
    # agent is disabled too, so enabling beta in a draft makes it Unreachable and Invalid.
    graph["agents"].append(
        {**graph["agents"][3], "agentId": "agent-alpha-off", "name": "alpha-off", "enabled": False}
    )
    beta = next(agent for agent in graph["agents"] if agent["agentId"] == "agent-beta")
    beta["enabled"] = False
    graph["communities"][1]["enabled"] = False
    # A handover, drawn beside the solid community links and the dashed fixed link.
    graph["relationships"] = [
        {
            "relationshipId": "alpha-handover",
            "sourceAgentId": "agent-alpha",
            "targetAgentId": "agent-alpha-off",
            "allowedContextFields": [],
        }
    ]
    with editor_host_factory(graph=graph, identities=USERS, mode="local") as host:
        yield host


def new_context(
    browser: Browser,
    host: dict,
    scheme: str = "light",
    stored: str | None = None,
    forced: bool = False,
    reduced: bool = False,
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
        forced_colors="active" if forced else "none",
        reduced_motion="reduce" if reduced else "no-preference",
        storage_state={"cookies": [], "origins": [{"origin": host["ui"], "localStorage": storage}]},
    )
    context.add_init_script(CLASS_LOG)
    return context


def sign_in(
    context: BrowserContext, host: dict, roles: str = "editor+tester", session_seconds: int = 900
) -> None:
    query = {"roles": roles, "target": "/", "session_seconds": session_seconds}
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
@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("stored", [True, False], ids=["stored", "os"])
def test_the_first_paint_is_already_in_the_stored_theme(
    browser: Browser, theme_host, roles, route, heading, stored, theme
):
    """The stored choice wins over the opposite system theme; without one the system decides."""
    other = OTHER[theme]
    context = new_context(
        browser, theme_host, other if stored else theme, theme if stored else None
    )
    context.add_init_script(PAINT_LOG)
    if roles is not None:
        sign_in(context, theme_host, roles)
    page = open_page(context, theme_host, route)
    expect_view(page, heading)
    expect_theme(page, theme)
    assert page.evaluate("window.__themeBeforeHydration").split() == [theme]
    seen = page.evaluate("[...window.__themeClasses, document.documentElement.className]")
    assert all(other not in value.split() for value in seen), seen
    background = rgb(THEME_TOKENS[theme]["bg"])
    paints = page.evaluate("window.__themePaints")
    assert paints == [["interactive", background], ["first-frame", background]]
    assert painted(page) == theme
    context.close()


# The body's computed background at "interactive" (before hydration) and on the first frame after.
PAINT_LOG = """
window.__themePaints = [];
const paint = when => window.__themePaints.push(
    [when, getComputedStyle(document.body).backgroundColor]
);
document.addEventListener("readystatechange", () => {
    if (document.readyState !== "interactive") return;
    paint("interactive");
    requestAnimationFrame(() => paint("first-frame"));
});
"""


def painted(page: Page) -> str:
    """The theme whose `bg` is nearest the pixel painted at the viewport's bottom-right corner.

    The page background carries the decorative glow, so the pixel is near `bg`, not equal to it.
    """
    size = page.viewport_size or {"width": 1280, "height": 720}
    clip = {"x": size["width"] - 4, "y": size["height"] - 4, "width": 1, "height": 1}
    png = page.screenshot(clip=clip, animations="disabled")
    chunks, offset = b"", 8
    while offset < len(png):
        length = int.from_bytes(png[offset : offset + 4], "big")
        if png[offset + 4 : offset + 8] == b"IDAT":
            chunks += png[offset + 8 : offset + 8 + length]
        offset += length + 12
    # One pixel: every PNG filter leaves its bytes unchanged, so skip the filter byte.
    pixel = zlib.decompress(chunks)[1:4]

    def distance(theme: str) -> int:
        bg = THEME_TOKENS[theme]["bg"]  # type: ignore[index]
        return sum((int(bg[1 + 2 * i : 3 + 2 * i], 16) - pixel[i]) ** 2 for i in range(3))

    return min(OTHER, key=distance)


def rgb(hex_colour: str) -> str:
    return "rgb({}, {}, {})".format(*(int(hex_colour[i : i + 2], 16) for i in (1, 3, 5)))


@pytest.mark.parametrize("route", list(PAGE_ROUTES.values()))
@pytest.mark.parametrize(
    ("scheme", "stored", "theme"),
    [
        ("light", "dark", "dark"),
        ("dark", "light", "light"),
        ("light", None, "light"),
        ("dark", None, "dark"),
    ],
    ids=["stored-dark-os-light", "stored-light-os-dark", "os-light", "os-dark"],
)
def test_the_loading_view_paints_the_resolved_background(
    browser: Browser, theme_host, route, scheme, stored, theme
):
    expected = rgb(THEME_TOKENS[theme]["bg"])
    context = new_context(browser, theme_host, scheme, stored)
    context.add_init_script(PAINT_LOG)
    sign_in(context, theme_host)
    held: list[Route] = []
    context.route(re.compile(r"/auth/session(\?|$)"), lambda held_route: held.append(held_route))
    page = context.new_page()
    page.goto(theme_host["ui"] + route, wait_until="commit")
    wait_until(page, lambda: bool(held), attempts=200, pause=25)
    page.wait_for_load_state("load")
    # The session answer is held, so the frame is still loading.
    assert held and page.get_by_role("button", name="Sign out").count() == 0
    paints = page.evaluate("window.__themePaints")
    assert [when for when, _ in paints] == ["interactive", "first-frame"], paints
    assert all(colour == expected for _, colour in paints), (paints, expected)
    assert painted(page) == theme
    expect_theme(page, theme)
    for held_route in held:
        held_route.continue_()
    expect(page.get_by_role("button", name="Sign out")).to_be_visible()
    expect_theme(page, theme)
    assert painted(page) == theme
    context.close()


HOME = "Welcome to Allegro"


# A path that no page asks for.
LATER = "/_later"


def let_time_pass(page: Page) -> None:
    """500 ms on the page's clock, then the answer to a request that follows whatever they started.

    The test installs the clock before the page loads.
    """
    page.clock.run_for(500)
    page.wait_for_function(
        "path => fetch(path, {cache: 'no-store'}).then(answer => answer.text()).then(() => true)",
        arg=LATER,
        timeout=EXPECT_TIMEOUT_MS,
    )


def stored_theme(page: Page) -> str | None:
    """`localStorage.theme`, read once a write that follows the first load would have landed."""
    let_time_pass(page)
    return page.evaluate("localStorage.getItem('theme')")


def open_linked(context: BrowserContext, host: dict, linked: str, signed: bool) -> Page:
    """Open `/?theme=<linked>`; the view loads and the query is still in the address."""
    page = open_page(context, host, "/?theme=" + linked)
    expect_view(page, HOME if signed else None)
    assert urlsplit(page.url).query == "theme=" + linked, page.url
    return page


def revisit(page: Page, host: dict, signed: bool) -> None:
    """The next visit: `/` without the query."""
    page.goto(host["ui"] + "/", wait_until="networkidle")
    expect_view(page, HOME if signed else None)
    assert not urlsplit(page.url).query, page.url


def expect_the_link_ignored(page: Page, theme: str, stored: str | None) -> None:
    """`localStorage.theme` is still `stored` and the page renders `theme`."""
    assert stored_theme(page) == stored, "the stored choice changed"
    expect_theme(page, theme)


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("signed", [True, False], ids=["console", "login"])
def test_the_url_cannot_choose_the_theme(browser: Browser, theme_host, signed, theme):
    """`?theme=` changes neither the rendered theme nor the stored choice, then or on the next
    visit (FR-013)."""
    linked = OTHER[theme]
    # What a query-free load of `/` leaves in a fresh context.
    context = new_context(browser, theme_host, theme)
    context.clock.install()
    if signed:
        sign_in(context, theme_host)
    page = open_page(context, theme_host)
    expect_view(page, HOME if signed else None)
    expect_theme(page, theme)
    left = stored_theme(page)
    context.close()
    assert left != linked, left
    # A fresh context: the link leaves the same, and the OS still decides on the next visit.
    context = new_context(browser, theme_host, theme)
    context.clock.install()
    if signed:
        sign_in(context, theme_host)
    page = open_linked(context, theme_host, linked, signed)
    expect_the_link_ignored(page, theme, left)
    revisit(page, theme_host, signed)
    expect_the_link_ignored(page, theme, left)
    context.close()
    # A conflicting stored choice survives the link and still wins over it and the OS.
    context = new_context(browser, theme_host, linked, theme)
    context.clock.install()
    if signed:
        sign_in(context, theme_host)
    page = open_linked(context, theme_host, linked, signed)
    expect_the_link_ignored(page, theme, theme)
    revisit(page, theme_host, signed)
    expect_the_link_ignored(page, theme, theme)
    context.close()


# A regression: save the link's theme once the first load has resolved.
SAVE_THE_LINK = "localStorage.setItem('theme', new URLSearchParams(location.search).get('theme'))"


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("seeded", [False, True], ids=["fresh", "stored"])
def test_the_link_check_rejects_a_saved_url_value(browser: Browser, theme_host, seeded, theme):
    """Self-check: saving the `?theme=` value fails the check, then and on the next visit."""
    linked = OTHER[theme]
    context = new_context(
        browser, theme_host, linked if seeded else theme, theme if seeded else None
    )
    context.clock.install()
    page = open_linked(context, theme_host, linked, signed=False)
    left = stored_theme(page)
    assert (left == theme) if seeded else (left != linked), left
    page.evaluate(SAVE_THE_LINK)
    with pytest.raises(AssertionError, match="the stored choice changed"):
        expect_the_link_ignored(page, theme, left)
    # The first render is still right, so only the stored value shows the regression.
    expect_theme(page, theme)
    revisit(page, theme_host, signed=False)
    with pytest.raises(AssertionError, match="the stored choice changed"):
        expect_the_link_ignored(page, theme, left)
    expect_theme(page, linked)
    context.close()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_an_unknown_stored_value_follows_the_os(browser: Browser, theme_host, scheme):
    context = new_context(browser, theme_host, scheme, "foo")
    sign_in(context, theme_host)
    page = open_page(context, theme_host)
    expect(page.get_by_role("heading", name="Welcome to Allegro")).to_be_visible()
    expect_theme(page, scheme)
    context.close()


def requests_while_switching(page: Page, start: str) -> list[Request]:
    """Every HTTP request the page sends while its theme button switches away, back and away."""
    requests: list[Request] = []
    page.on("request", lambda request: requests.append(request))
    button = page.get_by_test_id("theme-toggle")
    for expected in (OTHER[start], start, OTHER[start]):
        button.click()
        expect_theme(page, expected)
    let_time_pass(page)
    return [request for request in requests if urlsplit(request.url).path != LATER]


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_switching_never_sends_the_theme_to_the_server(browser: Browser, theme_host, scheme):
    chosen = OTHER[scheme]
    context = new_context(browser, theme_host, scheme)
    context.clock.install()
    sign_in(context, theme_host)
    sent: list[str] = []
    page = context.new_page()
    page.on("websocket", lambda socket: socket.on("framesent", lambda data: sent.append(data)))
    page.goto(theme_host["ui"] + "/", wait_until="networkidle")
    expect_button(page, scheme)
    sent.clear()
    switches = requests_while_switching(page, scheme)
    # Substrings, not words, in what the switch sends: `isDark` would carry the choice too.
    for value in [str(frame) for frame in sent] + [
        urlsplit(request.url).query + " " + (request.post_data or "") for request in switches
    ]:
        found = {word for word in THEME_WORDS if word in value.lower()}
        assert not found, "a socket frame, query or body sent while switching carries the theme"
    for request in switches:
        expect_no_theme_in(request)
    # The choice lives only in localStorage: no cookie is named after it or carries it.
    assert page.evaluate("localStorage.getItem('theme')") == chosen
    expect_no_theme_cookie(context.cookies())
    # A reload and a new tab apply the stored choice locally and send it nowhere.
    sent.clear()
    loads: list[Request] = []
    context.on("request", lambda request: loads.append(request))
    page.reload(wait_until="networkidle")
    expect_theme(page, chosen)
    tab = context.new_page()
    tab.on("websocket", lambda socket: socket.on("framesent", lambda data: sent.append(data)))
    tab.goto(theme_host["ui"] + "/communities", wait_until="networkidle")
    expect_theme(tab, chosen)
    let_time_pass(tab)
    assert len({urlsplit(request.frame.url).path for request in loads}) >= 2, "two loads"
    for request in loads:
        expect_no_theme_in(request)
    for frame in sent:
        found = THEME_WORDS & words(str(frame))
        assert not found, "a socket frame carries the theme"
    expect_no_theme_cookie(context.cookies())
    context.close()


# On every activation of the theme button, send the resolved theme in a path and in a header.
# It listens in the capture phase: the switch replaces the clicked icon before the click bubbles.
LEAKY_SWITCH = """() => {
    document.addEventListener("click", event => {
        if (!event.target.closest('[data-testid="theme-toggle"]')) return;
        setTimeout(() => {
            const theme = document.documentElement.classList.contains("dark") ? "dark" : "light";
            fetch(`/_probe/${theme}`);
            fetch("/_probe/header", {headers: {"X-Probe": `${theme} unprinted`}});
        }, 100);
    }, true);
}"""


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_switching_check_rejects_a_request_that_sends_the_theme(
    browser: Browser, theme_host, scheme
):
    """Self-check: requests sent only on a switch, with the theme in the path or a header."""
    context = new_context(browser, theme_host, scheme)
    context.clock.install()
    sign_in(context, theme_host)
    context.route("**/_probe/**", lambda route: route.fulfill(status=204))
    page = open_page(context, theme_host)
    expect_button(page, scheme)
    page.evaluate(LEAKY_SWITCH)
    probes = [
        request
        for request in requests_while_switching(page, scheme)
        if urlsplit(request.url).path.startswith("/_probe/")
    ]
    paths = [urlsplit(request.url).path for request in probes]
    assert len(paths) == 6 and paths.count("/_probe/header") == 3, paths
    assert set(paths) <= {"/_probe/dark", "/_probe/light", "/_probe/header"}, paths
    for request in probes:
        path = urlsplit(request.url).path
        with pytest.raises(AssertionError) as rejected:
            expect_no_theme_in(request)
        reason = str(rejected.value)
        assert reason.splitlines()[0] == (path + " x-probe" if path == "/_probe/header" else path)
        assert "unprinted" not in reason, "the rejection prints a header value"
    context.close()


THEME_WORDS = {"theme", "dark", "light"}
# Build-time files are the same in every theme, so their names cannot carry the choice.
STATIC = re.compile(r"\.(js|mjs|css|map|svg|png|ico|woff2?|ttf)$")


def words(value: str) -> set[str]:
    return set(re.findall(r"[a-z]+", value.lower()))


def expect_no_theme_cookie(cookies: list) -> None:
    """Check cookie names and values without printing either."""
    names = [cookie["name"] for cookie in cookies if "theme" in cookie["name"].lower()]
    assert not names, f"{len(names)} theme cookie(s)"
    carriers = [cookie for cookie in cookies if cookie["value"].lower() in THEME_WORDS]
    assert not carriers, f"{len(carriers)} cookie value(s) hold a theme"


def expect_no_theme_in(request: Request) -> None:
    """No path, query, body or header of `request` carries the theme (values never printed).

    Each check keeps only the theme words it found, so a failure shows those, never the value.
    """
    url = urlsplit(request.url)
    if not STATIC.search(url.path):
        found = THEME_WORDS & words(url.path)
        assert not found, url.path
    found = THEME_WORDS & words(url.query)
    assert not found, url.path + " query"
    found = THEME_WORDS & words(request.post_data or "")
    assert not found, url.path + " body"
    for name, value in request.all_headers().items():
        assert "theme" not in name and "color-scheme" not in name, url.path + " " + name
        if name == "cookie":
            pairs = [part.strip().partition("=") for part in value.split(";")]
            assert all("theme" not in key.lower() for key, _, _ in pairs), url.path + " cookie"
            assert all(item.lower() not in THEME_WORDS for _, _, item in pairs), url.path
        else:
            found = THEME_WORDS & words(value)
            assert not found, url.path + " " + name


BRAND = """root => {
    const fill = selector => [...root.querySelectorAll(selector)].map(
        element => getComputedStyle(element).fill
    );
    const tile = root.querySelector("svg path").ownerSVGElement.parentElement;
    const box = root.getBoundingClientRect();
    return {
        width: box.width, height: box.height,
        tile: getComputedStyle(tile).backgroundImage,
        tileTestId: tile.getAttribute("data-testid"),
        glyph: fill("path"), bars: fill("rect"), words: fill("tspan"),
    };
}"""


def expect_brand(page: Page, root, size: tuple[float, float], words: list[str]) -> None:
    brand = root.evaluate(BRAND)
    assert (round(brand["width"], 1), round(brand["height"], 1)) == size, brand
    assert brand["tile"].startswith("linear-gradient("), brand
    assert brand["tileTestId"] is None, brand
    assert brand["glyph"] == [token(page, "glyph")] * 2, brand
    assert brand["bars"] == [token(page, "glyph-2")] * 4, brand
    assert brand["words"] == [token(page, name) for name in words], brand


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_the_brand_mark_and_wordmark_are_drawn_in_tokens(browser: Browser, theme_host, theme):
    other = "dark" if theme == "light" else "light"
    context = new_context(browser, theme_host, theme)
    page = open_page(context, theme_host)
    logo = page.get_by_test_id("login-logo")
    expect(logo).to_be_visible()
    expect(logo).to_have_role("img")
    expect(logo).to_have_accessible_name("Allegro")
    expect_brand(page, logo, (240.0, 58.8), ["fg", "text-ink"])
    before = logo.evaluate(BRAND)["words"]
    # The wordmark redraws on a live OS switch, without a reload.
    page.emulate_media(color_scheme=other)
    expect_theme(page, other)
    expect_brand(page, logo, (240.0, 58.8), ["fg", "text-ink"])
    assert logo.evaluate(BRAND)["words"] != before
    context.close()

    context = new_context(browser, theme_host, theme)
    sign_in(context, theme_host)
    page = open_page(context, theme_host)
    banner = page.get_by_role("banner")
    link = banner.get_by_role("link", name="Allegro", exact=True)
    # The link's child that holds the artwork. After an outer `:scope`, Playwright's `:has(> ...)`
    # matches nothing, so the artwork is matched as a descendant.
    mark = link.locator(":scope > :has(svg path)")
    expect(mark).to_have_count(1)
    expect(mark).to_have_attribute("aria-hidden", "true")
    expect(banner.get_by_role("img")).to_have_count(0)
    expect_brand(page, mark, (32.0, 32.0), [])
    page.get_by_test_id("theme-toggle").click()
    expect_theme(page, other)
    expect_brand(page, mark, (32.0, 32.0), [])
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


@pytest.mark.parametrize(
    "roles,route,heading",
    [
        (None, "/", None),
        ("none", "/", "No access"),
        ("tester", "/communities", "Role required"),
    ],
    ids=["login", "no-access", "role-required"],
)
@pytest.mark.parametrize("stored", [None, "light"], ids=["os", "stored"])
def test_login_no_access_and_role_required_have_no_theme_button(
    browser: Browser, theme_host, roles, route, heading, stored
):
    context = new_context(browser, theme_host, "dark", stored)
    if roles is not None:
        sign_in(context, theme_host, roles)
    page = open_page(context, theme_host, route)
    expect_view(page, heading)
    expect_theme(page, stored or "dark")
    expect(page.get_by_test_id("theme-toggle")).to_have_count(0)
    context.close()


def token(page: Page, name: str) -> str:
    return page.evaluate(TOKEN, name)


def tab_to(page: Page, target, limit: int = 40) -> None:
    """Move focus to `target` with the Tab key only, so `:focus-visible` applies."""
    for _ in range(limit):
        page.keyboard.press("Tab")
        if target.evaluate("element => element === document.activeElement"):
            return
    raise AssertionError(f"{target} is not reachable with Tab")


def expect_ring(page: Page) -> None:
    assert page.evaluate(RING) == {
        "visible": True,
        "style": "solid",
        "width": "2px",
        "color": token(page, "focus"),
        "offset": "2px",
        "radius": ["6px"] * 4,
    }


def expect_graph(page: Page, theme: str) -> dict:
    # xyflow takes the colour mode on the React render after `<html>` changes class.
    flow = expect(page.locator(".react-flow").first)
    dark = re.compile(r"(^|\s)dark(\s|$)")
    if theme == "dark":
        flow.to_have_class(dark)
    else:
        flow.not_to_have_class(dark)
    graph = page.evaluate(GRAPH)
    assert graph["mode"] == theme
    assert graph["canvas"] == token(page, "canvas-bg")
    assert graph["pattern"] == token(page, "grid-dot")
    assert graph["custom"] == token(page, "node-bg")
    assert graph["border"] == token(page, "node-line")
    assert graph["fixed"] == token(page, "grp-def")
    assert graph["text"] == token(page, "fg")
    assert graph["edges"], "the fixture graph draws edges"
    kinds = set()
    for edge in graph["edges"]:
        if edge["id"].startswith("h-"):
            kind, expected = "handover", "agent"
        else:
            kind, expected = ("fixed", "edge-soft") if edge["dashed"] else ("link", "edge")
        kinds.add(kind)
        colour = token(page, expected)
        assert edge["stroke"] == colour, edge
        # The arrowhead is painted in its line's token.
        assert edge["marker"] == "marker", edge
        assert edge["head"] == {"stroke": colour, "fill": colour}, edge
    assert kinds == {"link", "fixed", "handover"}, graph["edges"]
    return graph


NODE_BOUNDARY = """() => {
    const parse = value => {
        const [r, g, b, a = 1] = value.match(/[\\d.]+/g).map(Number);
        return [r, g, b, a];
    };
    const over = (top, bottom) =>
        [0, 1, 2].map(i => top[i] * top[3] + bottom[i] * (1 - top[3])).concat(1);
    const faded = element => {
        let opacity = 1;
        for (let e = element; e && !e.classList.contains("react-flow"); e = e.parentElement)
            opacity *= Number(getComputedStyle(e).opacity);
        return opacity;
    };
    const paint = (element, property) => {
        const colour = parse(getComputedStyle(element)[property]);
        colour[3] *= faded(element);
        return colour;
    };
    const canvas = parse(
        getComputedStyle(document.querySelector('[data-testid="graph"]')).backgroundColor
    );
    const nodes = [...document.querySelectorAll(".caller-node")];
    const inside = (inner, outer) => {
        const a = inner.getBoundingClientRect(), b = outer.getBoundingClientRect();
        return inner !== outer && a.left >= b.left && a.right <= b.right
            && a.top >= b.top && a.bottom <= b.bottom;
    };
    return nodes.map(node => {
        const holder = nodes.find(
            other => other.dataset.kind === "community" && inside(node, other)
        );
        const backdrop = holder ? over(paint(holder, "backgroundColor"), canvas) : canvas;
        return {
            label: node.querySelector("strong").textContent, kind: node.dataset.kind,
            enabled: node.dataset.enabled, opacity: faded(node), text: node.innerText,
            border: over(paint(node, "borderTopColor"), backdrop), backdrop,
            contained: !!holder,
        };
    });
}"""


def contrast(first: list[float], second: list[float]) -> float:
    def luminance(colour: list[float]) -> float:
        channels = [value / 255 for value in colour[:3]]
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    light, dark = sorted((luminance(first), luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_disabled_graph_nodes_keep_an_opaque_outline(browser: Browser, theme_host, theme):
    context = new_context(browser, theme_host, stored=theme)
    sign_in(context, theme_host)
    page = open_page(context, theme_host, "/communities")
    expect_theme(page, theme)
    expect(page.locator('.caller-node[data-enabled="false"]').first).to_be_visible()
    nodes = page.evaluate(NODE_BOUNDARY)
    disabled = [node for node in nodes if node["enabled"] == "false"]
    assert {(node["kind"], node["contained"]) for node in disabled} == {
        ("agent", True),
        ("community", False),
    }, disabled
    for node in nodes:
        # No fade on the node or its wrappers; disabled shows as text instead.
        assert node["opacity"] == 1, node
        assert ("Disabled" in node["text"]) == (node["enabled"] == "false"), node
        # The outline, composited over the canvas or its community, stays at 3:1.
        assert contrast(node["border"], node["backdrop"]) >= 3, node
    context.close()


# Each piece of text on a graph node: its colour and its background, composited as painted. The
# node's fill sits over the canvas, or over the community whose box holds the node (xyflow draws
# every node as a sibling); the text's own ancestors inside the node go on top.
NODE_TEXT = """() => {
    const parse = value => {
        const [r, g, b, a = 1] = value.match(/[\\d.]+/g).map(Number);
        return [r, g, b, a];
    };
    const over = (top, bottom) =>
        [0, 1, 2].map(i => top[i] * top[3] + bottom[i] * (1 - top[3])).concat(1);
    const faded = element => {
        let opacity = 1;
        for (let e = element; e && !e.classList.contains("react-flow"); e = e.parentElement)
            opacity *= Number(getComputedStyle(e).opacity);
        return opacity;
    };
    const paint = (element, property) => {
        const colour = parse(getComputedStyle(element)[property]);
        colour[3] *= faded(element);
        return colour;
    };
    // The backgrounds from `top` (excluded) down to `element`, composited over `base`.
    const fill = (element, top, base) => {
        const layers = [];
        for (let e = element; e !== top; e = e.parentElement) layers.unshift(e);
        return layers.reduce((under, e) => over(paint(e, "backgroundColor"), under), base);
    };
    const graph = document.querySelector('[data-testid="graph"]');
    const nodes = [...document.querySelectorAll(".caller-node")];
    const layer = nodes[0].closest(".react-flow__node").parentElement;
    const canvas = fill(layer, graph, parse(getComputedStyle(graph).backgroundColor));
    const inside = (inner, outer) => {
        const a = inner.getBoundingClientRect(), b = outer.getBoundingClientRect();
        return inner !== outer && a.left >= b.left && a.right <= b.right
            && a.top >= b.top && a.bottom <= b.bottom;
    };
    const texts = [];
    for (const node of nodes) {
        const holder = nodes.find(
            other => other.dataset.kind === "community" && inside(node, other)
        );
        const backdrop = holder ? fill(holder, layer, canvas) : canvas;
        const filled = fill(node, layer, backdrop);
        const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
        const seen = new Set();
        for (let text = walker.nextNode(); text; text = walker.nextNode()) {
            const element = text.parentElement;
            if (!text.data.trim() || seen.has(element)) continue;
            seen.add(element);
            const badge = element.closest(".caller-node-badge");
            const back = fill(element, node, filled);
            texts.push({
                node: node.querySelector("strong").textContent, kind: node.dataset.kind,
                variant: node.dataset.variant, contained: !!holder,
                alpha: paint(node, "backgroundColor")[3], fill: filled,
                part: element.tagName === "STRONG" ? "title"
                    : element.tagName === "BUTTON" ? "toggle"
                    : badge ? "badge" : element.closest("[aria-hidden]") ? "glyph" : "note",
                badge: badge ? badge.dataset.badge : null,
                text: element === badge ? badge.dataset.badge : text.data.trim(),
                raw: getComputedStyle(element).color,
                colour: over(paint(element, "color"), back), back,
            });
        }
    }
    return texts;
}"""
# The token each badge is drawn in (theme.NODE_STYLES), and the fill each node is drawn on, with
# what shows through it (theme.NODE_FILLS).
BADGE_INK = {
    "Default": "fg",
    "Custom": "fg",
    "Entry": "agent-ink",
    "Unreachable": "warn-ink",
    "Invalid": "danger-ink",
}
NODE_FILL = {
    ("community", "custom"): ("node-bg", ()),
    ("agent", "custom"): ("node-bg", ()),
    ("community", "default"): ("grp-def", ("canvas-bg",)),
    ("agent", "default"): ("grp-def", ("grp-def", "canvas-bg")),
}


def stack(page: Page, background: str, under: tuple[str, ...]) -> list[float]:
    """The colour of `background` over `under` (nearest first), from the page's tokens."""
    layers = []
    for name in (background, *under):
        red, green, blue, *alpha = map(float, re.findall(r"[\d.]+", token(page, name)))
        layers.append([red, green, blue, alpha[0] if alpha else 1.0])
    result = layers[-1]
    assert result[3] == 1, "the deepest layer is opaque"
    for top in reversed(layers[:-1]):
        result = [top[i] * top[3] + result[i] * (1 - top[3]) for i in range(3)] + [1.0]
    return result


def expect_shell_contrast(page: Page) -> None:
    for selector, background in (
        (".caller-roles", "nav-bg"),
        (".caller-nav-group", "nav-bg"),
        (".caller-nav-link:not([aria-current])", "nav-bg"),
        (".caller-nav-link[aria-current]", "active-bg"),
        (".caller-environment-tag", "warn-soft"),
    ):
        colour = page.locator(selector).first.evaluate("el => getComputedStyle(el).color")
        channels = list(map(float, re.findall(r"[\d.]+", colour)))
        assert contrast(channels, stack(page, background, ("nav-bg",))) >= 4.5, selector


def same_colour(first: list[float], second: list[float]) -> bool:
    return all(abs(a - b) <= 1 for a, b in zip(first, second, strict=True))


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_graph_node_text_and_badges_read_at_4_5_to_1_on_their_fill(
    browser: Browser, theme_host, theme
):
    context = new_context(browser, theme_host, stored=theme)
    sign_in(context, theme_host)
    page = open_page(context, theme_host, "/communities")
    expect_theme(page, theme)
    # Enabling beta in this session's draft, with its entry agent disabled, shows both errors.
    page.get_by_test_id("graph-outline").get_by_role(
        "button", name="beta (Custom)", exact=True
    ).click()
    enabled = page.get_by_role("group", name="Community beta", exact=True).get_by_label(
        "Enabled", exact=True
    )
    enabled.click()
    expect(enabled).to_be_checked()
    for label in ("Unreachable", "Invalid"):
        expect(page.locator(f'.caller-node [data-badge="{label}"]')).to_have_count(1)
    texts = page.evaluate(NODE_TEXT)

    # Every node kind and its text are on the canvas, with the translucent default agent drawn
    # over its translucent default community.
    assert {(text["kind"], text["variant"]) for text in texts} == set(NODE_FILL), texts
    nested = [text for text in texts if (text["kind"], text["variant"]) == ("agent", "default")]
    assert all(text["contained"] and text["alpha"] < 1 for text in nested), nested
    assert {text["badge"] for text in texts if text["part"] == "badge"} == set(BADGE_INK)
    notes = {text["text"] for text in texts if text["part"] == "note"}
    assert {"Disabled", "Reachable from every community"} <= notes, notes
    assert {text["part"] for text in texts} >= {"title", "toggle", "badge", "note"}

    for text in texts:
        place = NODE_FILL[text["kind"], text["variant"]]
        # The painted fill is the declared one, so the pair below is the one measured in both
        # themes by tests/unit/test_theme.py.
        assert same_colour(text["fill"], stack(page, *place)), text
        ink = BADGE_INK[text["badge"]] if text["badge"] else "fg"
        if text["part"] == "toggle":
            place = ("surface", ())
        assert same_colour(text["back"], stack(page, *place)), text
        assert text["raw"] == token(page, ink), text
        assert ContrastPair(ink, *place) in TEXT_PAIRS, text
        assert contrast(text["colour"], text["back"]) >= 4.5, text
    context.close()


@pytest.mark.parametrize("start", ["light", "dark"])
def test_the_graph_redraws_in_the_new_theme_without_a_reload(browser: Browser, theme_host, start):
    context = new_context(browser, theme_host, start)
    sign_in(context, theme_host)
    page = open_page(context, theme_host, "/communities")
    expect(page.get_by_test_id("graph")).to_be_visible()
    expect(page.locator(".caller-node").first).to_be_visible()
    page.evaluate("window.__notReloaded = true")
    before = expect_graph(page, start)
    page.get_by_test_id("theme-toggle").click()
    expect_theme(page, OTHER[start])
    after = expect_graph(page, OTHER[start])
    assert before["canvas"] != after["canvas"] and before["custom"] != after["custom"]
    assert page.evaluate("window.__notReloaded === true")
    context.close()


def test_an_open_dialog_follows_the_theme_and_an_os_change(browser: Browser, theme_host):
    context = new_context(browser, theme_host, "dark", stored="system")
    sign_in(context, theme_host)
    page = open_page(context, theme_host)
    expect_theme(page, "dark")
    page.get_by_role("button", name="User Profile").click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_test_id("profile-name")).to_be_visible()
    background = "element => getComputedStyle(element).backgroundColor"
    dark = dialog.evaluate(background)
    assert dark == token(page, "surface")
    page.emulate_media(color_scheme="light")
    expect_theme(page, "light")
    expect(dialog.get_by_test_id("profile-name")).to_be_visible()
    light = dialog.evaluate(background)
    assert light == token(page, "surface") and light != dark
    context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_keyboard_focus_shows_the_token_ring(browser: Browser, theme_host, theme):
    context = new_context(browser, theme_host, theme)
    page = open_page(context, theme_host)
    tab_to(page, page.get_by_role("link", name="Sign in", exact=True))
    expect_ring(page)
    context.close()

    context = new_context(browser, theme_host, theme)
    sign_in(context, theme_host)
    page = context.new_page()
    page.set_viewport_size({"width": 767, "height": 900})
    page.goto(theme_host["ui"] + "/communities", wait_until="networkidle")
    expect_theme(page, theme)
    tab_to(page, page.get_by_role("button", name="Menu", exact=True))
    expect_ring(page)
    # A node is focusable, and its collapse button is the next Tab stop. The ring has 6 px
    # corners only while focused; the button keeps its own radius at rest.
    node = page.locator(".react-flow__node:has(.caller-node-toggle)").first
    toggle = node.locator(".caller-node-toggle")
    assert toggle.evaluate(RADIUS) == "4px"
    node.focus()
    page.keyboard.press("Tab")
    expect(toggle).to_be_focused()
    expect_ring(page)
    page.keyboard.press("Tab")
    expect(toggle).not_to_be_focused()
    assert toggle.evaluate(RADIUS) == "4px"
    page.get_by_role("button", name="User Profile").click()
    dialog = page.get_by_role("dialog")
    expect(dialog).to_be_visible()
    page.keyboard.press("Tab")
    assert dialog.evaluate("dialog => dialog.contains(document.activeElement)")
    expect_ring(page)
    context.close()


def test_forced_colours_keep_focus_borders_and_the_current_page_visible(
    browser: Browser, theme_host
):
    context = new_context(browser, theme_host, "dark", forced=True)
    sign_in(context, theme_host)
    page = open_page(context, theme_host)
    button = page.get_by_test_id("theme-toggle")
    tab_to(page, button)
    lines = """element => {
        const style = getComputedStyle(element);
        return {outline: style.outlineStyle, border: style.borderTopStyle,
            width: style.borderTopWidth};
    }"""
    focused = button.evaluate(lines)
    assert focused["outline"] != "none", focused
    assert focused["border"] == "solid" and focused["width"] == "1px", focused
    current = page.get_by_role("navigation", name="Main").locator('[aria-current="page"]')
    assert current.evaluate(lines)["outline"] == "solid"
    context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_the_menu_opens_the_sidebar_in_both_themes(browser: Browser, theme_host, theme):
    context = new_context(browser, theme_host, stored=theme)
    sign_in(context, theme_host)
    page = context.new_page()
    page.set_viewport_size({"width": 767, "height": 900})
    page.goto(theme_host["ui"] + "/", wait_until="networkidle")
    expect_theme(page, theme)
    menu = page.get_by_role("button", name="Menu", exact=True)
    sidebar = page.locator("#caller-sidebar")
    expect(menu).to_be_visible()
    expect(sidebar).to_be_hidden()
    menu.click()
    expect(sidebar).to_be_visible()
    expect(menu).to_have_attribute("aria-expanded", "true")
    context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_recording_disclosure_wraps_with_visible_focus_and_contrast(browser, theme_host, theme):
    context = new_context(browser, theme_host, stored=theme)
    try:
        sign_in(context, theme_host)
        context.route(
            "**/v1/console/recording-availability",
            lambda route: route.fulfill(json={"available": True}),
        )
        page = open_page(context, theme_host, "/test")
        page.set_viewport_size({"width": 320, "height": 1000})
        expect_theme(page, theme)
        mode = page.get_by_label("Mode", exact=True)
        mode.select_option("speech")
        switch = page.get_by_role("switch", name="Record this session")
        expect(switch).to_be_visible()
        mode.press("Tab")
        expect(switch).to_be_focused()
        assert switch.evaluate("el => getComputedStyle(el).outlineStyle !== 'none'")
        note = page.locator("#test-record-note")
        expect(note).to_have_css("font-size", "12px")
        assert note.evaluate("""el => {
            const box = el.getBoundingClientRect();
            const choice = document.getElementById('test-record').getBoundingClientRect();
            const start = document.getElementById('test-start').getBoundingClientRect();
            return box.bottom <= choice.top && choice.bottom <= start.top &&
                box.left >= 0 && choice.right <= innerWidth && box.right <= innerWidth &&
                el.scrollWidth <= el.clientWidth &&
                document.documentElement.scrollWidth <= innerWidth;
        }""")
        colors = note.evaluate(r"""el => {
            const rgb = color => color.match(/[\d.]+/g).map(Number);
            let base = el;
            while (base && getComputedStyle(base).backgroundColor === 'rgba(0, 0, 0, 0)')
                base = base.parentElement;
            return [rgb(getComputedStyle(el).color), rgb(getComputedStyle(base).backgroundColor)];
        }""")
        assert contrast(*colors) >= 4.5
        page.set_viewport_size({"width": 1440, "height": 1000})
        assert note.evaluate("""el => {
            const box = el.getBoundingClientRect();
            const choice = document.getElementById('test-record').getBoundingClientRect();
            return box.right <= choice.left && box.bottom > choice.top && box.top < choice.bottom;
        }""")
        thumb = switch.locator("span > span")
        before = thumb.evaluate("el => el.getBoundingClientRect().left")
        switch.press("Space")
        expect(switch).to_have_attribute("aria-checked", "true")
        assert thumb.evaluate("el => el.getBoundingClientRect().left") > before
    finally:
        context.close()


def test_switching_during_a_text_test_keeps_the_session(browser: Browser, theme_host):
    context = new_context(browser, theme_host, "light")
    sign_in(context, theme_host)
    page = open_page(context, theme_host, "/test")
    expect(page.get_by_role("heading", name="Test", exact=True)).to_be_visible()
    page.evaluate("""() => {
        window.callerThemeSockets = [];
        const NativeSocket = window.WebSocket;
        window.WebSocket = class extends NativeSocket {
            constructor(...arguments_) {
                super(...arguments_);
                if (String(arguments_[0]).endsWith("/v1/console/sessions"))
                    window.callerThemeSockets.push(this);
            }
        };
        navigator.mediaDevices.getUserMedia = () => Promise.reject(
            new DOMException("Synthetic denied permission", "NotAllowedError"));
    }""")
    page.get_by_role("button", name="Start published test", exact=True).click()
    status = page.locator("#test-status")
    expect(status).to_have_text("ready")
    page.get_by_label("Message", exact=True).fill("Synthetic theme question")
    page.get_by_role("button", name="Send text", exact=True).click()
    conversation = page.get_by_role("log", name="Conversation")
    expect(conversation).to_contain_text("Synthetic shared reply")
    transcript = conversation.inner_text()
    revision = page.locator("#test-revision").inner_text()
    page.get_by_test_id("theme-toggle").click()
    expect_theme(page, "dark")
    expect(status).to_have_text("ready")
    expect(page.locator("#test-revision")).to_have_text(revision)
    assert conversation.inner_text() == transcript
    assert page.evaluate(
        "window.callerThemeSockets.length === 1 && "
        "window.callerThemeSockets[0].readyState === WebSocket.OPEN"
    )
    page.get_by_role("button", name="Stop test", exact=True).click()
    expect(status).to_have_text("ended")
    context.close()


# The computed value of `property` (a camelCase style name) when it is set to `value`.
PROBE = """([property, value]) => {
    const probe = document.createElement("div");
    probe.style[property] = value;
    document.body.appendChild(probe);
    const result = getComputedStyle(probe)[property];
    probe.remove();
    return result;
}"""
LOOK = """element => {
    const style = getComputedStyle(element);
    return {
        image: style.backgroundImage, color: style.color, shadow: style.boxShadow,
        borders: [
            style.borderTopColor, style.borderRightColor,
            style.borderBottomColor, style.borderLeftColor,
        ],
    };
}"""


def computed(page: Page, property: str, value: str) -> str:
    return page.evaluate(PROBE, [property, value])


def expect_primary(page: Page, look: dict) -> None:
    assert look["image"].startswith("linear-gradient("), look
    assert look["image"] == computed(page, "backgroundImage", "var(--btn)")
    assert look["color"] == "rgb(255, 255, 255)"
    assert look["shadow"] == computed(page, "boxShadow", "var(--btn-shadow)")


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_primary_actions_use_the_button_gradient_with_white_text(
    browser: Browser, theme_host, theme
):
    context = new_context(browser, theme_host, theme)
    page = open_page(context, theme_host)
    expect_view(page, None)
    expect_theme(page, theme)
    expect_primary(page, page.get_by_role("link", name="Sign in", exact=True).evaluate(LOOK))
    sign_in(context, theme_host, session_seconds=290)
    page = open_page(context, theme_host)
    expect_button(page, theme)
    stay = page.get_by_test_id("session-warning").get_by_role("button", name="Stay signed in")
    expect_primary(page, stay.evaluate(LOOK))
    context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_inputs_selects_and_textareas_use_the_control_line_border(
    browser: Browser, theme_host, theme
):
    context = new_context(browser, theme_host, theme)
    sign_in(context, theme_host)
    editor = open_page(context, theme_host, "/communities")
    expect_theme(editor, theme)
    editor.get_by_test_id("graph-outline").get_by_role(
        "button", name="alpha (Custom)", exact=True
    ).click()
    community = editor.get_by_test_id("community-settings")
    settings = open_page(context, theme_host, "/settings")
    expect_theme(settings, theme)
    controls = [
        community.get_by_label("New agent name", exact=True),
        community.get_by_label("Destination community", exact=True),
        settings.locator("input.caller-input").first,
        settings.locator("select.caller-input").first,
        settings.locator("textarea.caller-input").first,
    ]
    for control in controls:
        expect(control).to_be_visible()
        line = token(control.page, "control-line")
        assert control.evaluate(LOOK)["borders"] == [line] * 4, control
    context.close()


# Running animations, and every element or pseudo-element whose transition still takes time.
MOTION = """() => {
    const moving = style => style.transitionDuration.split(",").some(time => parseFloat(time) > 0);
    const name = element => element.tagName.toLowerCase()
        + [...element.classList].map(item => "." + item).join("");
    const transitions = [];
    for (const element of document.querySelectorAll("*"))
        for (const pseudo of [null, "::before", "::after"])
            if (moving(getComputedStyle(element, pseudo)))
                transitions.push(name(element) + (pseudo || ""));
    return {
        animations: document.getAnimations().map(animation =>
            animation.animationName || animation.transitionProperty || "script"),
        transitions,
    };
}"""
TEST_IDS = """() => [...new Set(
    [...document.querySelectorAll("[data-testid]")].map(element => element.dataset.testid)
)].sort()"""
# Each view and what shows it is ready; the editor is measured while its spinner shows.
MOTION_VIEWS = {
    "dashboard": ("/", lambda page: page.get_by_test_id("dashboard-widgets")),
    "editor-loading": ("/communities", lambda page: page.get_by_test_id("page-loading")),
    "status": ("/status", lambda page: page.get_by_test_id("status-state").first),
    "test": (
        "/test",
        lambda page: page.get_by_role("button", name="Start published test", exact=True),
    ),
}


def set_fault(context: BrowserContext, host: dict, delay: float = 0, fail: bool = False) -> None:
    query = {"path": "/v2/configuration", "delay": delay, "fail": fail}
    assert context.request.get(host["management"] + "/_test/fault", params=query).ok


def open_view(context: BrowserContext, host: dict, view: str) -> Page:
    route, ready = MOTION_VIEWS[view]
    sign_in(context, host)
    page = context.new_page()
    if view == "editor-loading":
        set_fault(context, host, delay=6)
        page.goto(host["ui"] + route)
    else:
        page.goto(host["ui"] + route, wait_until="networkidle")
    expect(ready(page)).to_be_visible()
    return page


@pytest.mark.parametrize("view", list(MOTION_VIEWS))
def test_reduced_motion_stops_every_animation_and_keeps_the_content(
    browser: Browser, theme_host, view
):
    reduced = new_context(browser, theme_host, reduced=True)
    usual = new_context(browser, theme_host)
    try:
        page = open_view(reduced, theme_host, view)
        assert page.evaluate("matchMedia('(prefers-reduced-motion: reduce)').matches")
        motion = page.evaluate(MOTION)
        test_ids = page.evaluate(TEST_IDS)
        if view == "editor-loading":
            loading = page.get_by_test_id("page-loading")
            expect(loading).to_have_attribute("role", "status")
            expect(loading.locator(".rt-Spinner")).to_have_count(1)
        assert open_view(usual, theme_host, view).evaluate(TEST_IDS) == test_ids
        assert motion == {"animations": [], "transitions": []}
    finally:
        if view == "editor-loading":
            set_fault(reduced, theme_host)
        reduced.close()
        usual.close()


# Landmarks in document order, by role and label.
LANDMARKS = """() => {
    const implicit = {
        HEADER: "banner", NAV: "navigation", MAIN: "main", ASIDE: "complementary",
        FOOTER: "contentinfo", FORM: "form", SECTION: "region",
    };
    const landmark = /^(banner|navigation|main|complementary|contentinfo|form|region|search)$/;
    return [...document.querySelectorAll("header, nav, main, aside, footer, form, section, [role]")]
        .map(element => [
            element.getAttribute("role") || implicit[element.tagName],
            element.getAttribute("aria-label") || "",
        ])
        .filter(([role]) => landmark.test(role))
        .map(([role, label]) => role + ":" + label);
}"""
BODY = """() => {
    const style = getComputedStyle(document.body);
    return {
        image: style.backgroundImage, backgroundColor: style.backgroundColor,
        attachment: style.backgroundAttachment, font: style.fontFamily,
    };
}"""
# Elements that cover the whole viewport and paint a background of their own, which hides the
# body's glow.
COVERS = """() => [document.documentElement, ...document.body.querySelectorAll("*")]
    .filter(element => {
        const box = element.getBoundingClientRect();
        return box.left <= 0 && box.top <= 0
            && box.right >= innerWidth && box.bottom >= innerHeight;
    })
    .map(element => {
        const style = getComputedStyle(element);
        return [element.tagName, element.getAttribute("class") || "", style.backgroundColor,
            style.backgroundImage];
    })
    .filter(([, , colour, image]) => colour !== "rgba(0, 0, 0, 0)" || image !== "none")"""
REJECT_MEDIA = """() => {
    navigator.mediaDevices.getUserMedia = () => Promise.reject(
        new DOMException("Synthetic denied permission", "NotAllowedError"));
}"""
LOCAL = {"localhost", "127.0.0.1", "::1"}
FONT_FILE = re.compile(r"\.(woff2?|ttf|otf|eot)$", re.IGNORECASE)


def heading(name: str):
    return lambda page: page.get_by_role("heading", name=name, exact=True)


def by_test_id(name: str):
    return lambda page: page.get_by_test_id(name).first


# Each User Story 5 view: who signs in (None: nobody), the route, and what shows it is ready.
LOOK_VIEWS = {
    "login": (None, "/", lambda page: page.get_by_role("link", name="Sign in", exact=True)),
    "no-access": ("none", "/", heading("No access")),
    "role-required": ("tester", "/communities", heading("Role required")),
    "dashboard": ("editor+tester", "/", by_test_id("dashboard-widgets")),
    "community-agent": ("editor+tester", "/communities", by_test_id("graph")),
    "test": ("editor+tester", "/test", heading("Test")),
    "status": ("editor+tester", "/status", by_test_id("status-state")),
    "settings": ("editor+tester", "/settings", heading("Settings")),
    "session-warning": ("editor+tester", "/", by_test_id("session-warning")),
    "test-left": ("editor+tester", "/test", by_test_id("test-left-notice")),
    "loading": ("editor+tester", "/communities", by_test_id("page-loading")),
    "error": ("editor+tester", "/communities", by_test_id("page-error")),
}


def open_look(context: BrowserContext, host: dict, view: str) -> Page:
    roles, route, ready = LOOK_VIEWS[view]
    if roles is not None:
        sign_in(context, host, roles, session_seconds=290 if view == "session-warning" else 900)
    if view == "loading":
        set_fault(context, host, delay=6)
    elif view == "error":
        set_fault(context, host, fail=True)
    page = context.new_page()
    page.goto(host["ui"] + route, wait_until="commit" if view == "loading" else "networkidle")
    if view == "test-left":
        page.evaluate(REJECT_MEDIA)
        page.get_by_role("button", name="Start published test", exact=True).click()
        expect(page.locator("#test-status")).to_have_text("ready")
        page.get_by_role("navigation", name="Main").get_by_role(
            "link", name="Dashboard", exact=True
        ).click()
    expect(ready(page)).to_be_visible()
    return page


@pytest.mark.parametrize("view", list(LOOK_VIEWS))
def test_each_view_keeps_its_content_in_both_themes_with_the_v2_look(
    browser: Browser, theme_host, view
):
    seen = {}
    requests: list[tuple[str, str]] = []
    for theme in ("light", "dark"):
        context = new_context(browser, theme_host, theme)
        context.on("request", lambda request: requests.append((request.url, request.resource_type)))
        try:
            page = open_look(context, theme_host, view)
            expect_theme(page, theme)
            body = page.evaluate(BODY)
            # The glow's layers, then the colour layer, which has no image.
            glow = computed(page, "backgroundImage", "var(--glow)")
            assert body["image"] == glow + ", none", body
            assert body["backgroundColor"] == computed(page, "backgroundColor", "var(--bg)"), body
            assert set(body["attachment"].split(", ")) == {"fixed"}, body
            assert body["font"].startswith('"Segoe UI Variable Text"'), body
            assert page.evaluate(COVERS) == []
            seen[theme] = {
                "test ids": page.evaluate(TEST_IDS),
                "landmarks": page.evaluate(LANDMARKS),
                "text": page.evaluate("document.body.innerText"),
            }
        finally:
            if view in ("loading", "error"):
                set_fault(context, theme_host)
            context.close()
    assert seen["light"] == seen["dark"]
    remote = [url for url, _ in requests if urlsplit(url).hostname not in LOCAL]
    fonts = [
        url for url, kind in requests if kind == "font" or FONT_FILE.search(urlsplit(url).path)
    ]
    assert remote == [] and fonts == [], (remote, fonts)
