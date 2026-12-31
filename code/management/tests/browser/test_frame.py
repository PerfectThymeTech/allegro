"""The authenticated frame in a real browser: login gate, roles, navigation, session and profile."""

import re
import ssl
import time
from html import unescape
from urllib.parse import parse_qs, unquote, urlsplit

import httpx
import pytest
from playwright.sync_api import Browser, BrowserContext, Page, expect

pytestmark = pytest.mark.browser

# The product name (feature 008); the old one is built from parts so this file never contains it.
NAME = "Allegro"
OLD_NAME = "Caller" + " AI"
PAGES = {
    "/": "Welcome to Allegro",
    "/communities": "Community and Agent",
    "/test": "Test",
    "/status": "Status",
    "/settings": "Settings",
}
NAV = {
    "dashboard": "Dashboard",
    "communities": "Community and Agent",
    "test": "Test",
    "status": "Status",
    "settings": "Settings",
}
USERS = ("frame-one", "frame-two", "frame-three")
LONG_USER = "long-name-" * 6
DISPLAY = {
    "code": "INT",
    "name": "Synthetic test",
    "description": "Isolated browser fixture",
    "tenant": "Fixture <North> " + "Organisation" * 12,
}
ROUTE_PAGES = {
    "/": "dashboard",
    "/communities": "communities",
    "/test": "test",
    "/status": "status",
    "/settings": "settings",
}


@pytest.fixture(scope="module")
def frame_host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(), identities=USERS, mode="local"
    ) as host:
        yield host


@pytest.fixture(scope="module")
def candidate_host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=(*USERS, LONG_USER),
        mode="local",
        shell_v2=DISPLAY,
    ) as host:
        yield host


def answer_identity_provider(context: BrowserContext, host: dict, code: str) -> None:
    """Stand in for the identity provider: post the fixture code back to the callback.

    `/auth/login` runs for real; its redirect to the provider is replaced by a form that posts
    the provider's answer to `/auth/callback`. The provider itself is never contacted.
    """

    def respond(route):
        started = route.fetch(max_redirects=0)
        assert started.status == 303
        state = parse_qs(urlsplit(started.headers["location"]).query)["state"][0]
        route.fulfill(
            status=200,
            headers={
                "content-type": "text/html",
                "set-cookie": started.headers["set-cookie"],
                "cache-control": "no-store",
            },
            body=(
                f"<form method='post' action='{host['ui']}/auth/callback'>"
                f"<input name='code' value='{code}'><input name='state' value='{state}'>"
                "</form><script>document.forms[0].submit()</script>"
            ),
        )

    context.route("https://login.microsoftonline.com/**", lambda route: route.abort())
    context.route("**/auth/login*", respond)


def signed_in(
    browser: Browser,
    host: dict,
    *,
    user: str = "frame-one",
    roles: str = "editor+tester",
    target: str = "/",
    **expiry: int,
) -> tuple[BrowserContext, Page]:
    context = browser.new_context(ignore_https_errors=True)
    query = {"roles": roles, "target": target, **{key: str(value) for key, value in expiry.items()}}
    assert context.request.get(host["management"] + "/_test/login/" + user, params=query).ok
    page = context.new_page()
    page.goto(host["ui"] + target, wait_until="networkidle")
    return context, page


def wait_for_login(page: Page, query: str = "", timeout: float = 30000) -> None:
    """The login page, with or without the exported trailing slash."""
    page.wait_for_url(
        lambda url: urlsplit(url).path.rstrip("/") == "/login" and urlsplit(url).query == query,
        timeout=timeout,
    )


def visible_nav(page: Page) -> list[str]:
    navigation = page.get_by_role("navigation", name="Main")
    return [
        label
        for label in NAV.values()
        if navigation.get_by_role("link", name=label, exact=True).count()
    ]


@pytest.mark.parametrize("route", ["/", "/communities", "/test", "/status", "/settings", "/login"])
def test_without_session_every_route_shows_only_login(browser: Browser, frame_host, route):
    context = browser.new_context(ignore_https_errors=True)
    page = context.new_page()
    data: list[str] = []
    page.on(
        "request",
        lambda request: (
            data.append(request.url)
            if "/v2/configuration" in request.url or "/v1/status" in request.url
            else None
        ),
    )
    page.goto(frame_host["ui"] + route, wait_until="networkidle")
    expect(page.get_by_role("img", name=NAME)).to_be_visible()
    expect(page).to_have_title("Sign in | Allegro" if route == "/login" else re.compile(NAME))
    assert OLD_NAME not in page.content() and OLD_NAME not in page.title()
    expect(page.get_by_role("link", name="Sign in", exact=True)).to_be_visible()
    assert page.get_by_role("navigation").count() == 0
    assert page.get_by_role("heading", name=PAGES.get(route, "none"), exact=True).count() == 0
    assert data == []
    context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize(
    ("host", "routes"),
    [("frame_host", tuple(PAGES)), ("candidate_host", ("/", "/channels", "/studio"))],
    ids=["old", "new"],
)
def test_loading_is_only_announced(browser: Browser, request, host, routes, theme):
    origin = request.getfixturevalue(host)["ui"]
    context = browser.new_context(ignore_https_errors=True, color_scheme=theme)
    held = []
    # Without an answer about the session, every page stays in its loading state.
    context.route(re.compile(r"/auth/session(\?|$)"), lambda route: held.append(route))
    try:
        for route in routes:
            page = context.new_page()
            page.goto(origin + route, wait_until="domcontentloaded")
            status = page.get_by_role("status", name="Loading", exact=True)
            for width in (1440, 320):
                page.set_viewport_size({"width": width, "height": 900})
                expect(status).to_have_count(1)
                expect(page.locator("html")).to_have_class(re.compile(rf"(^|\s){theme}(\s|$)"))
                box = status.get_by_text("Loading", exact=True).bounding_box()
                assert box["width"] <= 1 and box["height"] <= 1, (route, width, box)
            page.close()
        assert held
    finally:
        context.close()


def test_deep_link_returns_to_the_requested_page_after_sign_in(browser: Browser, frame_host):
    context = browser.new_context(ignore_https_errors=True)
    answer_identity_provider(context, frame_host, "frame-two:editor+tester")
    page = context.new_page()
    page.goto(frame_host["ui"] + "/status", wait_until="networkidle")
    sign_in = page.get_by_role("link", name="Sign in", exact=True)
    expect(sign_in).to_have_attribute("href", "/auth/login?returnTo=%2Fstatus")
    sign_in.click()
    expect(page.get_by_role("heading", name="Status", exact=True)).to_be_visible(timeout=15000)
    assert urlsplit(page.url).path.rstrip("/") == "/status", page.url
    context.close()


def assert_no_display_values(text: str) -> None:
    # Random state and asset names can contain the three letters inside a longer token.
    assert not re.search(r"(?<![\w-])INT(?![\w-])", text)
    for key in ("name", "description", "tenant"):
        assert DISPLAY[key] not in text


def assert_no_display_labels(page: Page) -> None:
    assert_no_display_values(page.locator("html").text_content() or "")


def test_candidate_public_pages_and_login_returns(browser: Browser, candidate_host):
    origin = candidate_host["ui"]
    canonical = (
        "/",
        "/studio",
        "/channels",
        "/test",
        "/quality",
        "/callers",
        "/datasets",
        "/judges",
        "/conversations",
        "/releases",
    )
    with browser.new_context(ignore_https_errors=True) as context:
        for path in (*canonical, "/login"):
            response = context.request.get(origin + path)
            assert response.ok and "text/html" in response.headers["content-type"]
            assert_no_display_values(unescape(response.text()))
        for path in (*canonical, "/settings", "/studio/", "/test?old=1", "/status"):
            started = context.request.get(
                origin + "/auth/login", params={"returnTo": path}, max_redirects=0
            )
            assert started.status == 303
            location = started.headers["location"]
            assert_no_display_values(unquote(location))
            state = parse_qs(urlsplit(location).query)["state"][0]
            callback = context.request.post(
                origin + "/auth/callback",
                form={"state": state, "code": "frame-one:editor+tester"},
                max_redirects=0,
            )
            assert callback.status == 303
            assert callback.headers["location"] == (path if path in canonical else "/")


def test_candidate_bookmarks_sign_in_and_navigation(browser: Browser, candidate_host):
    host = candidate_host
    with browser.new_context(ignore_https_errors=True) as context:
        answer_identity_provider(context, host, "frame-two:editor+tester")
        page = context.new_page()
        context.add_init_script("localStorage.setItem('management_shell', 'legacy')")
        urls = []
        page.on("request", lambda request: urls.append(request.url))
        sign_in = page.get_by_role("link", name="Sign in", exact=True)
        for alias, target in (
            ("/communities", "studio"),
            ("/configuration", "studio"),
            ("/configuration/communities/alpha", "studio"),
            ("/configuration/test", "test"),
            ("/settings", "channels"),
        ):
            before = len(urls)
            page.goto(host["ui"] + alias + "?management_shell=legacy#discard")
            expect(sign_in).to_have_attribute("href", "/auth/login?returnTo=%2F" + target)
            expect(page).to_have_title("Allegro Console")
            assert page.url.rstrip("/") == host["ui"] + "/" + target
            probes = [url for url in urls[before:] if "/auth/session?" in url]
            assert probes == [host["ui"] + "/auth/session?page=" + target]
            assert_no_display_labels(page)
        sign_in.click()
        expect(page.get_by_role("heading", name="Channels", exact=True)).to_be_visible()
        expect(page).to_have_title("Channels · INT · Allegro Console")
        breadcrumb = page.get_by_role("navigation", name="Breadcrumb")
        expect(breadcrumb).to_contain_text(DISPLAY["tenant"])
        expect(page.locator(".caller-environment-card")).to_contain_text(DISPLAY["name"])
        expect(page.locator(".caller-environment-card")).to_contain_text(DISPLAY["description"])
        expect(page.locator(".caller-environment-pill")).to_have_text("INT")
        nav = page.get_by_role("navigation", name="Main")
        expect(nav.locator(".caller-nav-group")).to_have_text(["BUILD", "TEST", "OPERATE"])
        expect(nav.locator(".allegro-badge")).to_have_text(["2"])
        expect(nav.get_by_role("link", name="Overview, 2 warnings", exact=True)).to_be_visible()
        for key, label, heading in (
            ("overview", "Overview", "Overview"),
            ("studio", "Agent Studio", "Agent Studio"),
            ("channels", "Channels", "Channels"),
            ("test", "Test Lab", "Test Lab"),
            ("quality", "Quality", "Quality"),
            ("callers", "Simulated callers", "Simulated callers"),
            ("datasets", "Datasets", "Datasets"),
            ("judges", "Judges", "Judges"),
            ("conversations", "Conversations", "Conversations"),
            ("releases", "Releases", "Releases"),
        ):
            link = page.get_by_test_id("nav-" + key)
            link.click()
            expect(link).to_have_attribute("aria-current", "page")
            expect(nav.locator("[aria-current]")).to_have_count(1)
            expect(breadcrumb.locator("[aria-current=page]")).to_have_text(label)
            expect(page).to_have_title(label + " · INT · Allegro Console")
            expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
        for url in urls:
            assert_no_display_values(unquote(url))


@pytest.mark.parametrize(
    "roles,tester_only", [("editor", False), ("tester", False), ("tester", True)]
)
def test_candidate_test_lab_access(browser: Browser, candidate_host, roles, tester_only):
    with browser.new_context(ignore_https_errors=True) as context:
        switch = candidate_host["management"] + "/_test/tester-only/"
        assert context.request.get(switch + str(tester_only)).ok
        try:
            answer_identity_provider(context, candidate_host, "frame-one:" + roles)
            page = context.new_page()
            page.goto(candidate_host["ui"] + "/configuration/test")
            page.get_by_role("link", name="Sign in", exact=True).click()
            new = page.get_by_role("button", name="New session", exact=True)
            if tester_only:
                expect(new).to_be_enabled()
                expect(page.get_by_test_id("nav-test")).to_have_attribute("aria-current", "page")
            else:
                expect(page.get_by_role("heading", name="Role required")).to_be_visible()
                expect(new).to_have_count(0)
                expect(page.get_by_test_id("nav-test")).to_have_count(0)
            assert page.url.rstrip("/") == candidate_host["ui"] + "/test"
        finally:
            assert context.request.get(switch + "false").ok


def test_candidate_denied_destination_and_overview(browser: Browser, candidate_host):
    with browser.new_context(ignore_https_errors=True) as context:
        answer_identity_provider(context, candidate_host, "frame-one:tester")
        page = context.new_page()
        page.goto(candidate_host["ui"] + "/settings")
        page.get_by_role("link", name="Sign in", exact=True).click()
        expect(page.get_by_role("heading", name="Role required")).to_be_visible()
        assert urlsplit(page.url).path.rstrip("/") == "/channels"
        expect(page.get_by_role("heading", name="Channels")).to_have_count(0)
        assert context.request.get(candidate_host["ui"] + "/v2/configuration").status == 403
        nav = page.get_by_role("navigation", name="Main")
        expect(nav.locator(".caller-nav-label")).to_have_text(
            ["Overview", "Quality", "Simulated callers", "Datasets", "Judges", "Conversations"]
        )
        expect(nav.locator(".caller-nav-group")).to_have_text(["TEST", "OPERATE"])
        page.get_by_test_id("nav-overview").click()
        expect(page.get_by_role("heading", name="Overview", exact=True)).to_be_visible()
        expect(page.get_by_role("group", name="Service health", exact=True)).to_be_visible()


@pytest.mark.parametrize("roles", ["editor", "tester"])
def test_candidate_status_bookmark_opens_overview(browser: Browser, candidate_host, roles):
    """SC-002 and SC-003: before and after sign-in, with every state and no secret or full URL."""
    with browser.new_context(ignore_https_errors=True) as context:
        answer_identity_provider(context, candidate_host, "frame-one:" + roles)
        page = context.new_page()
        for signed_out in (True, False):
            page.goto(candidate_host["ui"] + "/status")
            if signed_out:
                page.get_by_role("link", name="Sign in", exact=True).click()
            expect(page.get_by_role("heading", name="Overview", exact=True)).to_be_visible()
            assert urlsplit(page.url).path == "/"
            health = page.get_by_role("group", name="Service health", exact=True)
            expect(health.locator(".allegro-chip")).to_have_text(["Healthy"] * 3)
            expect(page.get_by_test_id("nav-status")).to_have_count(0)
        shown = page.get_by_role("main").inner_text().lower()
        for secret in ("token", "secret", "password", "https://", "bearer"):
            assert secret not in shown


def test_candidate_expiry_clears_display_and_title(browser: Browser, candidate_host):
    context, page = signed_in(browser, candidate_host, target="/studio", session_seconds=5)
    try:
        expect(page).to_have_title("Agent Studio · INT · Allegro Console")
        wait_for_login(page, "expired=1", timeout=15000)
        expect(page).to_have_title("Sign in | Allegro")
        expect(page.get_by_role("link", name="Sign in", exact=True)).to_be_visible()
        assert_no_display_labels(page)
    finally:
        context.close()


def test_candidate_account_keyboard_and_logout(browser: Browser, candidate_host):
    context, page = signed_in(browser, candidate_host, user=LONG_USER)
    try:
        trigger = page.get_by_role("button", name="Account menu")
        expect(trigger).to_have_attribute("aria-expanded", "false")
        expect(page.locator(".caller-avatar")).to_have_text("FL")
        expect(page.locator(".caller-roles")).to_have_text("editor · tester")
        assert page.locator(".caller-name").evaluate(
            "el => el.scrollWidth > el.clientWidth && "
            "getComputedStyle(el).textOverflow === 'ellipsis'"
        )
        expect(page.get_by_role("button", name="User Settings")).to_have_count(0)
        trigger.press("Enter")
        expect(page.locator(".caller-account")).to_have_attribute("aria-expanded", "true")
        expect(page.get_by_role("menuitem")).to_have_text(["Profile", "Sign out"])
        profile = page.get_by_role("menuitem", name="Profile")
        light = page.get_by_role("menuitemradio", name="Light")
        expect(light).to_be_focused()
        page.keyboard.press("End")
        expect(page.get_by_role("menuitem", name="Sign out")).to_be_focused()
        page.keyboard.press("ArrowUp")
        expect(profile).to_be_focused()
        page.keyboard.press("Escape")
        expect(trigger).to_be_focused()
        page.keyboard.press("Space")
        expect(light).to_be_focused()
        profile.press("Enter")
        dialog = page.get_by_role("dialog", name="Profile")
        expect(dialog.get_by_test_id("profile-name")).to_have_text("Fixture " + LONG_USER)
        expect(dialog.get_by_test_id("profile-account")).to_have_text(
            LONG_USER + "@fixture.example"
        )
        expect(dialog.get_by_test_id("profile-roles")).to_have_text("editor · tester")
        expect(dialog.locator("input, select, textarea")).to_have_count(0)
        expect(dialog.get_by_role("button", name="Close")).to_be_focused()
        page.keyboard.press("Escape")
        expect(trigger).to_be_focused()
        page.keyboard.press("Enter")
        expect(light).to_be_focused()
        page.keyboard.press("End")
        expect(page.get_by_role("menuitem", name="Sign out")).to_be_focused()
        with page.expect_response("**/auth/logout") as logout:
            page.keyboard.press("Enter")
        assert logout.value.ok and logout.value.request.method == "POST"
        assert logout.value.request.headers.get("x-csrf-token")
        wait_for_login(page)
        expect(page.get_by_role("link", name="Sign in", exact=True)).to_be_visible()
        assert context.request.get(candidate_host["ui"] + "/auth/session").status == 401
        assert_no_display_labels(page)
        expect(page.locator("body")).not_to_contain_text(LONG_USER)
    finally:
        context.close()


def test_candidate_extension_and_test_left_notice(browser: Browser, candidate_host):
    from tests.browser.test_theme import REJECT_MEDIA

    context, page = signed_in(browser, candidate_host, target="/test", session_seconds=290)
    try:
        warning = page.get_by_test_id("session-warning")
        with page.expect_response("**/auth/session/extend") as extension:
            warning.get_by_role("button", name="Stay signed in").click()
        assert extension.value.ok
        expect(warning).to_be_hidden()
        expect(page.locator(".caller-name")).to_have_text("Fixture frame-one")
        expect(page).to_have_title("Test Lab · INT · Allegro Console")
        page.evaluate(REJECT_MEDIA)
        message = page.get_by_label("Message", exact=True)
        message.fill("Synthetic question")
        message.press("Enter")
        expect(page.locator("#test-messages")).to_contain_text("Synthetic shared reply")
        page.get_by_test_id("nav-overview").click()
        expect(page.get_by_test_id("test-left-notice")).to_be_visible()
    finally:
        context.close()


def test_candidate_reauthentication_preserves_same_user_draft(browser: Browser, candidate_host):
    context, page = signed_in(
        browser, candidate_host, target="/studio", session_seconds=290, token_seconds=290
    )
    answer_identity_provider(context, candidate_host, "frame-one:editor+tester")
    try:
        page.get_by_role("button", name="Show outline", exact=True).click()
        draft_outline(page, "alpha").click()
        page.get_by_role("tabpanel", name="Settings", exact=True).get_by_label(
            "Name", exact=True
        ).fill("Studio draft")
        expect(page.get_by_test_id("editor-status")).to_have_text("Unsaved")
        with page.expect_request("**/auth/callback"):
            page.get_by_role("button", name="Stay signed in").click()
        # The outline starts closed on every visit; the draft is what has to be kept.
        page.get_by_role("button", name="Show outline", exact=True).click()
        expect(draft_outline(page, "Studio draft")).to_be_visible()
        expect(page.get_by_test_id("session-warning")).to_have_count(0)
        assert urlsplit(page.url).path.rstrip("/") == "/studio"
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_candidate_responsive_keyboard_journey(browser: Browser, candidate_host, theme):
    from tests.browser.test_theme import (
        OTHER,
        expect_button,
        expect_ring,
        expect_shell_contrast,
        expect_theme,
        tab_to,
    )

    context, page = signed_in(browser, candidate_host)
    try:
        page.set_viewport_size({"width": 1440, "height": 800})
        if theme == "dark":
            page.get_by_test_id("theme-toggle").click()
            page.reload(wait_until="networkidle")
        expect_theme(page, theme)
        nav = page.get_by_role("navigation", name="Main")
        banner = page.get_by_role("banner")
        expect(banner.get_by_role("button", name="Review and publish")).to_have_count(0)
        expect(banner.locator("#draft-pill")).to_have_count(0)
        main = page.get_by_role("main")
        menu = page.get_by_role("button", name="Menu", exact=True)
        account = page.get_by_role("button", name="Account menu")
        overview = page.get_by_test_id("nav-overview")
        skip = page.get_by_role("link", name="Skip to content")
        expect(nav).to_have_css("width", "236px")
        expect(nav).to_have_css("position", "sticky")
        expect(banner).to_have_css("position", "sticky")
        expect(main).to_have_css("padding", "18px 24px 20px")
        page.keyboard.press("Tab")
        expect(skip).to_be_focused()
        expect(skip).to_be_in_viewport()
        expect_ring(page)
        page.keyboard.press("Enter")
        expect(main).to_be_focused()
        page.keyboard.press("Tab")
        expect(page.get_by_role("button", name="1 h", exact=True)).to_be_focused()
        page.reload(wait_until="networkidle")
        for target in (
            skip,
            nav.get_by_role("link", name="Allegro — Overview"),
            page.locator(".caller-environment-card"),
            overview,
        ):
            page.keyboard.press("Tab")
            expect(target).to_be_focused()
            expect_ring(page)
        expect_shell_contrast(page)
        page.set_viewport_size({"width": 1181, "height": 760})
        expect(nav).to_have_css("width", "236px")
        for width in (1180, 1100, 768):
            page.set_viewport_size({"width": width, "height": 760})
            expect(nav).to_have_css("width", "64px")
            expect(overview).to_be_focused()
            expect(overview).to_have_accessible_name("Overview, 2 warnings")
            expect(overview.locator(".allegro-badge")).to_be_hidden()
            expect(page.locator(".caller-name")).to_be_hidden()
            expect(page.locator(".caller-avatar")).to_be_visible()
            expect(nav.locator(".caller-nav-group").first).to_be_hidden()
            expect(menu).to_be_hidden()
        expect(page.get_by_role("tooltip")).to_have_text("Overview, 2 warnings")
        page.get_by_test_id("nav-studio").hover()
        expect(page.get_by_role("tooltip")).to_have_text("Agent Studio")
        page.mouse.move(400, 300)
        expect(banner.locator("[aria-current]")).to_be_in_viewport(ratio=1)
        expect(page.locator(".caller-environment-pill")).to_be_in_viewport(ratio=1)
        tab_to(page, account)
        expect_ring(page)
        page.keyboard.press("Enter")
        expect(page.get_by_role("menuitemradio", name="Light")).to_be_focused()
        page.keyboard.press("Escape")
        expect(account).to_be_focused()
        page.keyboard.press("Tab")
        pill = page.locator(".caller-environment-pill")
        expect(pill).to_be_focused()
        expect(page.get_by_role("tooltip")).to_contain_text(DISPLAY["description"])
        page.keyboard.press("Tab")
        expect(banner.get_by_role("button", name="Search or jump to")).to_be_focused()
        expect_ring(page)
        page.keyboard.press("Tab")
        expect(page.get_by_test_id("theme-toggle")).to_be_focused()
        page.keyboard.press("Enter")
        expect_button(page, OTHER[theme])
        expect_theme(page, OTHER[theme])
        pill.hover()
        expect(page.get_by_role("tooltip")).to_contain_text(DISPLAY["name"])
        page.mouse.move(400, 300)
        page.set_viewport_size({"width": 767, "height": 760})
        expect(nav).to_be_hidden()
        expect(menu).to_be_visible()
        page.set_viewport_size({"width": 360, "height": 500})
        page.reload(wait_until="networkidle")
        for target in (skip, menu, pill):
            page.keyboard.press("Tab")
            expect(target).to_be_focused()
            expect_ring(page)
        expect(page.locator(".caller-tenant")).to_be_hidden()
        expect(banner.locator(".caller-breadcrumb svg")).to_be_hidden()
        expect(banner.locator("[aria-current]")).to_have_text("Overview")
        expect(pill).to_have_text("INT")
        for target in (
            menu,
            pill,
            banner.locator("[aria-current]"),
            page.get_by_test_id("theme-toggle"),
        ):
            expect(target).to_be_in_viewport(ratio=1)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.keyboard.press("Shift+Tab")
        page.keyboard.press("Enter")
        expect(menu).to_have_attribute("aria-expanded", "true")
        expect(nav).to_be_visible()
        expect(page.locator(".caller-name")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        tab_to(page, account)
        page.keyboard.press("Space")
        expect(page.get_by_role("menuitemradio", name="Light")).to_be_focused()
        page.keyboard.press("Escape")
        expect(account).to_be_focused()
        page.keyboard.press("Escape")
        expect(nav).to_be_hidden()
        expect(menu).to_be_focused()
        page.set_viewport_size({"width": 768, "height": 300})
        expect(nav.get_by_role("link", name="Allegro — Overview")).to_be_focused()
        assert nav.evaluate("el => el.scrollHeight > el.clientHeight")
        page.set_viewport_size({"width": 360, "height": 640})
        expect(menu).to_be_focused()
        page.keyboard.press("Space")
        tab_to(page, page.get_by_test_id("nav-releases"))
        page.keyboard.press("Enter")
        expect(page.get_by_role("heading", name="Releases", exact=True)).to_be_visible()
        expect(nav).to_be_hidden()
        expect(main).to_be_focused()
        expect(banner.locator("[aria-current]")).to_have_text("Releases")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_viewport_size({"width": 360, "height": 300})
        page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
        expect(menu).to_be_in_viewport()
        menu.click()
        expect(nav.get_by_role("link", name="Allegro — Overview")).to_be_in_viewport()
        page.set_viewport_size({"width": 1100, "height": 760})
        account.click()
        page.get_by_role("menuitem", name="Profile").click()
        dialog = page.get_by_role("dialog", name="Profile")
        expect(dialog.get_by_role("button", name="Close")).to_be_focused()
        page.set_viewport_size({"width": 360, "height": 640})
        page.keyboard.press("Escape")
        expect(account).to_be_focused()
        expect(account).to_be_in_viewport()
        page.get_by_test_id("nav-studio").click()
        current = banner.locator("[aria-current]")
        expect(current).to_have_text("Agent Studio")
        expect(current).to_be_in_viewport(ratio=1)
        expect(pill).to_have_text("INT")
        expect(pill).to_be_in_viewport(ratio=1)
        expect(page.locator(".caller-tenant")).to_be_hidden()
    finally:
        context.close()


def test_rollback_restores_the_legacy_bookmark_and_permissions(
    browser: Browser, frame_host, candidate_host
):
    from tests.unit.test_session_profile import LEGACY_PROFILE_FIELDS

    with browser.new_context(ignore_https_errors=True) as context:
        page = context.new_page()
        for host, page_id, title in (
            (frame_host, "settings", "Settings | Allegro"),
            (candidate_host, "channels", "Channels · INT · Allegro Console"),
            (frame_host, "settings", "Settings | Allegro"),
        ):
            origin = host["ui"]
            assert context.request.get(origin + "/_test/login/frame-one").ok
            with page.expect_response(origin + "/auth/session?page=" + page_id) as probe:
                page.goto(origin + "/settings")
            heading = title.split()[0]
            expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
            expect(page).to_have_title(title)
            assert page.url.rstrip("/") == origin + "/" + page_id
            profile = probe.value.json()
            if host is candidate_host:
                assert profile["tenantDisplayName"] == DISPLAY["tenant"]
                assert "channels" in profile["pages"]
            else:
                assert_no_display_labels(page)
                assert profile["pages"] == list(NAV)
                assert visible_nav(page) == list(NAV.values())
                assert set(profile) == LEGACY_PROFILE_FIELDS

        assert context.request.get(frame_host["ui"] + "/_test/login/frame-two?roles=tester").ok
        page.reload()
        expect(page.get_by_role("heading", name="Role required")).to_be_visible()
        assert visible_nav(page) == ["Dashboard", "Status"]
        assert context.request.get(frame_host["ui"] + "/v2/configuration").status == 403


def test_sign_in_reaches_the_first_page_quickly(browser: Browser, frame_host):
    durations = []
    for _ in range(20):
        context = browser.new_context(ignore_https_errors=True)
        answer_identity_provider(context, frame_host, "frame-three:editor")
        page = context.new_page()
        page.goto(frame_host["ui"] + "/login", wait_until="networkidle")
        with page.expect_request("**/auth/callback"):
            page.get_by_role("link", name="Sign in", exact=True).click()
        started = time.monotonic()
        expect(page.get_by_role("heading", name=PAGES["/"], exact=True)).to_be_visible()
        durations.append(time.monotonic() - started)
        context.close()
    assert max(durations) < 5, durations


def test_failed_sign_in_returns_to_login_with_a_retry_message(browser: Browser, frame_host):
    context = browser.new_context(ignore_https_errors=True)
    answer_identity_provider(context, frame_host, "frame-one:fail")
    page = context.new_page()
    page.goto(frame_host["ui"] + "/", wait_until="networkidle")
    page.get_by_role("link", name="Sign in", exact=True).click()
    wait_for_login(page, "signin=failed")
    expect(page.get_by_role("alert")).to_have_text("Sign-in did not complete. Try again.")
    expect(page.get_by_role("link", name="Sign in", exact=True)).to_be_visible()
    assert not any(cookie["name"] == "__Host-caller-session" for cookie in context.cookies())
    context.close()


@pytest.mark.parametrize(
    "roles,entries",
    [
        ("editor+tester", ["Dashboard", "Community and Agent", "Test", "Status", "Settings"]),
        ("editor", ["Dashboard", "Community and Agent", "Status", "Settings"]),
        ("tester", ["Dashboard", "Status"]),
    ],
)
def test_sidebar_follows_the_roles(browser: Browser, frame_host, roles, entries):
    context, page = signed_in(browser, frame_host, roles=roles)
    expect(page.get_by_role("heading", name=PAGES["/"], exact=True)).to_be_visible()
    assert visible_nav(page) == entries
    for route, heading in PAGES.items():
        page_id = ROUTE_PAGES[route]
        page.goto(frame_host["ui"] + route, wait_until="networkidle")
        if NAV[page_id] in entries:
            expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
        else:
            expect(page.get_by_role("heading", name="Role required", exact=True)).to_be_visible()
            assert page.get_by_role("heading", name=heading, exact=True).count() == 0
    context.close()


@pytest.mark.parametrize("host", ["frame_host", "candidate_host"])
def test_a_session_without_either_role_sees_no_access_and_sign_out(browser: Browser, request, host):
    context, page = signed_in(browser, request.getfixturevalue(host), roles="none")
    expect(page.get_by_role("heading", name="No access", exact=True)).to_be_visible()
    assert page.get_by_role("navigation").count() == 0
    page.get_by_role("button", name="Sign out", exact=True).click()
    wait_for_login(page)
    expect(page.get_by_role("link", name="Sign in", exact=True)).to_be_visible()
    context.close()


def test_every_page_is_one_selection_away_and_marked_current(browser: Browser, frame_host):
    context, page = signed_in(browser, frame_host)
    navigation = page.get_by_role("navigation", name="Main")
    for page_id, label in NAV.items():
        navigation.get_by_role("link", name=label, exact=True).click()
        heading = PAGES["/"] if page_id == "dashboard" else label
        expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
        expect(page).to_have_title(label + " | " + NAME)
        assert OLD_NAME not in page.content()
        current = navigation.locator("[aria-current='page']")
        expect(current).to_have_count(1)
        expect(current).to_have_text(label)
    context.close()


def test_a_page_whose_connection_drops_connects_again(browser: Browser, candidate_host):
    sockets = []

    def relay(client):
        sockets.append((client, client.connect_to_server()))

    context = browser.new_context(ignore_https_errors=True)
    context.route_web_socket("**/_event/**", relay)
    host = candidate_host
    login = host["management"] + "/_test/login/frame-one"
    assert context.request.get(login, params={"roles": "editor+tester", "target": "/channels"}).ok
    page = context.new_page()
    page.goto(host["ui"] + "/channels")
    expect(page.get_by_role("heading", name="Channels", exact=True)).to_be_visible()
    client, server = sockets[-1]
    # The page notices the loss after the server, like when a proxy ends the connection.
    server.close()
    client.close(code=1012)
    page.get_by_test_id("nav-studio").click()
    expect(page.get_by_test_id("studio-canvas")).to_be_visible()
    assert len(sockets) > 1
    context.close()


def test_sign_out_returns_to_login_and_ends_the_session(browser: Browser, frame_host):
    context, page = signed_in(browser, frame_host)
    page.get_by_role("button", name="Sign out", exact=True).click()
    wait_for_login(page)
    expect(page.get_by_role("link", name="Sign in", exact=True)).to_be_visible()
    assert context.request.get(frame_host["management"] + "/auth/session").status == 401
    context.close()


@pytest.mark.parametrize("width", [360, 768, 1440])
def test_responsive_frame(browser: Browser, frame_host, width):
    context, page = signed_in(browser, frame_host)
    page.set_viewport_size({"width": width, "height": 900})
    expect(page.get_by_role("heading", name=PAGES["/"], exact=True)).to_be_visible()
    menu = page.get_by_role("button", name="Menu", exact=True)
    sidebar = page.locator("#caller-sidebar")
    if width < 768:
        expect(menu).to_be_visible()
        expect(sidebar).to_be_hidden()
        menu.click()
        expect(sidebar).to_be_visible()
        expect(menu).to_have_attribute("aria-expanded", "true")
    else:
        expect(menu).to_be_hidden()
        expect(sidebar).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.tagName !== 'BODY'")
    expect(page.get_by_role("link", name=NAME, exact=True)).to_have_attribute("href", "/")
    context.close()


def test_session_warning_extends_the_session(browser: Browser, frame_host):
    context, page = signed_in(browser, frame_host, session_seconds=290)
    warning = page.get_by_test_id("session-warning")
    expect(warning).to_be_visible()
    before = page.evaluate("fetch('/auth/session').then(r => r.json()).then(v => v.expiresAt)")
    warning.get_by_role("button", name="Stay signed in").click()
    expect(warning).to_be_hidden()
    after = page.evaluate("fetch('/auth/session').then(r => r.json()).then(v => v.expiresAt)")
    assert after > before
    context.close()


FOCUS_STATE = """() => {
    const element = document.activeElement;
    if (!element || element === document.body) return null;
    const style = getComputedStyle(element);
    const outlined = style.outlineStyle !== "none" && parseFloat(style.outlineWidth) > 0;
    const ringed = style.boxShadow && style.boxShadow !== "none";
    return {
        name: (element.getAttribute("aria-label") || element.textContent || element.tagName)
            .trim().slice(0, 40),
        tag: element.tagName,
        visible: outlined || ringed,
    };
}"""


def test_keyboard_only_walkthrough_reaches_every_page_with_visible_focus(
    browser: Browser, frame_host
):
    context, page = signed_in(browser, frame_host, user="frame-two")
    try:
        expect(page.get_by_role("heading", name=PAGES["/"], exact=True)).to_be_visible()
        for page_id, label in NAV.items():
            if page_id == "dashboard":
                continue
            # Tab from the top of the page to the sidebar entry and open it with Enter only.
            page.evaluate("document.activeElement && document.activeElement.blur()")
            for _ in range(32):
                page.keyboard.press("Tab")
                if page.evaluate("document.activeElement.textContent.trim()") == label and (
                    page.evaluate("document.activeElement.closest('nav') !== null")
                ):
                    break
            else:
                raise AssertionError(f"sidebar entry {label} is not reachable by keyboard")
            page.keyboard.press("Enter")
            expect(page.get_by_role("heading", name=label, exact=True)).to_be_visible()
            page.wait_for_load_state("networkidle")
            seen = []
            page.evaluate("document.activeElement && document.activeElement.blur()")
            for _ in range(25):
                page.keyboard.press("Tab")
                state = page.evaluate(FOCUS_STATE)
                if state is None:
                    continue
                seen.append(state)
                assert state["visible"], (label, state)
            assert len(seen) >= 3, (label, seen)
    finally:
        context.close()


def draft_outline(page: Page, name: str):
    return page.get_by_test_id("graph-outline").get_by_role(
        "button", name=f"{name} (Custom)", exact=True
    )


def test_signing_in_again_keeps_the_open_draft_for_the_same_user_only(browser: Browser, frame_host):
    context, page = signed_in(
        browser,
        frame_host,
        user="frame-three",
        target="/communities",
        session_seconds=290,
        token_seconds=290,
    )
    answer_identity_provider(context, frame_host, "frame-three:editor+tester")
    try:
        draft_outline(page, "alpha").click()
        page.get_by_role("group", name="Community alpha", exact=True).get_by_label(
            "Name", exact=True
        ).fill("Resign alpha")
        expect(page.get_by_test_id("editor-status")).to_have_text("Unsaved")
        warning = page.get_by_test_id("session-warning")
        expect(warning).to_be_visible()
        with page.expect_request("**/auth/callback"):
            warning.get_by_role("button", name="Stay signed in").click()
        expect(page.get_by_test_id("editor-status")).to_have_text("Unsaved", timeout=20000)
        assert urlsplit(page.url).path.rstrip("/") == "/communities", page.url
        expect(draft_outline(page, "Resign alpha")).to_be_visible()
        expect(page.get_by_test_id("session-warning")).to_have_count(0)
        # Sign-out discards the tab's drafts; the next user starts from the published graph.
        page.get_by_role("button", name="Sign out", exact=True).click()
        wait_for_login(page)
        answer_identity_provider(context, frame_host, "frame-two:editor+tester")
        page.goto(frame_host["ui"] + "/communities", wait_until="networkidle")
        page.get_by_role("link", name="Sign in", exact=True).click()
        expect(draft_outline(page, "alpha")).to_be_visible(timeout=20000)
        expect(draft_outline(page, "Resign alpha")).to_have_count(0)
        expect(page.get_by_test_id("editor-status")).not_to_have_text("Unsaved")
    finally:
        context.close()


def test_an_ended_session_returns_to_login_with_the_discarded_message(browser: Browser, frame_host):
    context, page = signed_in(browser, frame_host, session_seconds=3)
    wait_for_login(page, "expired=1", timeout=15000)
    expect(page.get_by_role("alert")).to_have_text(
        "Your session ended. Unpublished changes were discarded."
    )
    context.close()


def test_profile_and_user_settings_in_the_top_bar(browser: Browser, frame_host):
    context, page = signed_in(browser, frame_host, user="frame-two", roles="tester")
    page.get_by_role("button", name="User Profile").click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_test_id("profile-name")).to_have_text("Fixture frame-two")
    expect(dialog.get_by_test_id("profile-account")).to_have_text("frame-two@fixture.example")
    expect(dialog.get_by_test_id("profile-roles")).to_have_text("tester")
    assert dialog.locator("input, select, textarea").count() == 0
    dialog.get_by_role("button", name="Close").click()
    page.get_by_role("button", name="User Settings").click()
    dialog = page.get_by_role("dialog")
    expect(dialog).to_contain_text("Coming soon")
    assert dialog.locator("input, select, textarea").count() == 0
    context.close()


def test_session_endpoint_reports_profile_and_expiry(frame_host):
    cookie = frame_host["sessions"]["frame-one"][0]
    trust = ssl.create_default_context(cafile=frame_host["certificate"])
    with httpx.Client(
        base_url=frame_host["management"],
        verify=trust,
        trust_env=False,
        cookies={cookie["name"]: cookie["value"]},
    ) as client:
        body = client.get("/auth/session").json()
    assert body["roles"] == ["editor", "tester"]
    assert body["pages"] == ["dashboard", "communities", "test", "status", "settings"]
    assert body["displayName"] == "Fixture frame-one"
    assert body["expiresAt"] <= body["tokenExpiresAt"]
