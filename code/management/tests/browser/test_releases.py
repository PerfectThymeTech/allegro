"""The Releases page in a real browser: history, access and failures."""

import re
import ssl

import httpx
import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Browser, Page, expect

from management_app.services.configuration_validation import GRAPH_FIELDS as PUBLISHED_FIELDS
from tests.browser.test_display import _check_visual_contrast
from tests.browser.test_theme import expect_theme

pytestmark = pytest.mark.browser

USER = "releases-one"
DISPLAY = {"code": "INT", "name": "Synthetic test", "description": "Fixture", "tenant": "Fixture"}
REVISIONS = 25


def client(host: dict) -> httpx.Client:
    cookie = host["sessions"][USER][0]
    return httpx.Client(
        base_url=host["management"],
        verify=ssl.create_default_context(cafile=host["certificate"]),
        trust_env=False,
        cookies={cookie["name"]: cookie["value"]},
    )


def publish(api: httpx.Client, host: dict, prompt: str) -> None:
    current = api.get("/v2/configuration")
    graph = current.json()
    agent = next(item for item in graph["agents"] if item["agentId"] == "agent-alpha")
    agent["prompt"] = prompt
    api.put(
        "/v2/configuration",
        json={key: graph[key] for key in graph if key in PUBLISHED_FIELDS},
        headers={
            "If-Match": current.headers["ETag"],
            "X-CSRF-Token": api.get("/auth/session").json()["csrf"],
            "Origin": host["ui"],
        },
    ).raise_for_status()


@pytest.fixture(scope="module")
def releases_host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(), identities=(USER,), mode="local", shell_v2=DISPLAY
    ) as host:
        with client(host) as api:
            for number in range(2, REVISIONS + 1):
                publish(api, host, f"Greet the caller.\nAnswer from release {number}.\nBe brief.")
        yield host


def fault(host: dict, path: str, **params) -> None:
    with client(host) as api:
        api.get("/_test/fault", params={"path": path, **params}).raise_for_status()


def open_releases(browser: Browser, host: dict, *, roles: str = "editor", **options):
    context = browser.new_context(ignore_https_errors=True, locale="en-US", **options)
    login = host["management"] + "/_test/login/" + USER
    assert context.request.get(login, params={"roles": roles, "target": "/releases"}).ok
    page = context.new_page()
    page.goto(host["ui"] + "/releases", wait_until="networkidle")
    return context, page


def rows(page: Page):
    return page.get_by_role("list", name="Revisions", exact=True).get_by_role("button")


def test_history_shows_the_live_revision_first_and_loads_the_rest(browser: Browser, releases_host):
    context, page = open_releases(browser, releases_host)
    try:
        expect(page.get_by_role("heading", name="Releases", exact=True)).to_be_visible()
        expect(rows(page)).to_have_count(20)
        expect(rows(page).first).to_contain_text("R25")
        expect(rows(page).first).to_contain_text("Live now")
        expect(rows(page).nth(1)).to_contain_text("agent-alpha")
        expect(page.get_by_text("Live now", exact=True)).to_have_count(1)
        more = page.get_by_role("button", name="Load more", exact=True)

        fault(releases_host, "/v2/revisions", fail=True)
        more.click()
        expect(page.get_by_role("alert")).to_contain_text("More revisions couldn't be loaded")
        expect(rows(page)).to_have_count(20)
        fault(releases_host, "/v2/revisions")
        page.get_by_role("button", name="Retry", exact=True).click()

        expect(rows(page)).to_have_count(REVISIONS)
        expect(rows(page).nth(20)).to_be_focused()
        numbers = [
            text.split()[0] for text in rows(page).evaluate_all("all => all.map(e => e.innerText)")
        ]
        assert numbers == [f"R{number}" for number in range(REVISIONS, 0, -1)]
        expect(rows(page).last).to_contain_text("First revision")
        expect(more).to_have_count(0)
    finally:
        fault(releases_host, "/v2/revisions")
        context.close()


def lines(page: Page) -> list[str]:
    shown = page.get_by_role("list", name="Lines", exact=True).get_by_role("listitem")
    return [" ".join(text.split()) for text in shown.all_text_contents()]


def test_selecting_a_revision_shows_what_it_changed(browser: Browser, releases_host):
    context, page = open_releases(browser, releases_host)
    try:
        detail = page.get_by_role("region", name="Revision details", exact=True)
        expect(detail.get_by_role("heading")).to_have_text("R25 · agent-alpha")

        rows(page).nth(1).click()
        expect(detail.get_by_role("heading")).to_have_text("R24 · agent-alpha")
        expect(detail).to_contain_text(re.compile(r"Published \d{1,2} [A-Z][a-z]+, \d{2}:\d{2} "))
        expect(detail).to_contain_text("Changes since R23")
        change = detail.get_by_role("list", name="Changes", exact=True).get_by_role("button")
        expect(change).to_have_attribute("aria-pressed", "true")
        expect(change).to_contain_text("agent-alpha · Prompt")
        expect(change).to_contain_text(", 1 added")
        expect(change).to_contain_text(", 1 removed")
        assert lines(page) == [
            "11Unchanged: Greet the caller.",
            "2\u2212Removed: Answer from release 23.",
            "2+Added: Answer from release 24.",
            "33Unchanged: Be brief.",
        ]

        with client(releases_host) as api:
            earlier = api.get("/v2/revisions").json()["revisions"][2]["id"]
        path = f"/v2/revisions/{earlier}/changes"
        fault(releases_host, path, fail=True)
        rows(page).nth(2).click()
        expect(detail.get_by_role("alert")).to_contain_text("Changes unavailable")
        expect(change).to_have_count(0)
        fault(releases_host, path)
        detail.get_by_role("button", name="Retry", exact=True).click()
        expect(detail).to_contain_text("Answer from release 23.")

        page.get_by_role("button", name="Load more", exact=True).click()
        expect(rows(page)).to_have_count(REVISIONS)
        rows(page).last.click()
        expect(detail.get_by_role("heading")).to_have_text("R1 · First revision")
        expect(detail).to_contain_text("There is no earlier one to compare with.")
    finally:
        context.close()


def tab_to(page: Page, target) -> None:
    for _ in range(90):
        if target.evaluate("element => element === document.activeElement"):
            return
        page.keyboard.press("Tab")
    raise AssertionError("not reachable with Tab")


def check_axe(page: Page, context: str = "#caller-content") -> None:
    wcag = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
    result = Axe().run(page, context=context, options={"runOnly": wcag})
    assert result.response["passes"] and not result.violations_count, result.generate_report()


def pick_last_option(page: Page) -> None:
    options = page.get_by_role("option")
    page.keyboard.press("Enter")
    expect(options).to_have_count(20)
    expect(page.locator("[role=option]:focus")).to_have_count(1)
    page.keyboard.press("End")
    expect(options.last).to_be_focused()
    page.keyboard.press("Enter")
    expect(options).to_have_count(0)


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_keyboard_journey_through_history_and_comparison(browser: Browser, releases_host, theme):
    stored = [
        {"name": "theme", "value": theme},
        {"name": "last_compiled_theme", "value": "system"},
    ]
    context, page = open_releases(
        browser,
        releases_host,
        viewport={"width": 1440, "height": 1000},
        storage_state={"origins": [{"origin": releases_host["ui"], "localStorage": stored}]},
    )
    try:
        expect_theme(page, theme)
        detail = page.get_by_role("region", name="Revision details", exact=True)
        expect(detail).to_contain_text("Changes since R24")
        tab_to(page, rows(page).nth(2))
        page.keyboard.press("Enter")
        expect(detail).to_contain_text("Changes since R22")
        change = detail.get_by_role("list", name="Changes", exact=True).get_by_role("button")
        tab_to(page, change)
        page.keyboard.press("Enter")
        expect(detail).to_contain_text("Answer from release 23.")
        _check_visual_contrast(page.locator("#caller-content"))
        check_axe(page)

        compare = page.get_by_role("button", name="Compare revisions", exact=True)
        tab_to(page, compare)
        page.keyboard.press("Enter")
        comparison = page.get_by_role("region", name="Comparison", exact=True)
        older = comparison.get_by_role("combobox", name="From", exact=True)
        newer = comparison.get_by_role("combobox", name="To", exact=True)
        expect(older).to_be_focused()
        expect(older).to_contain_text("R24")
        expect(newer).to_contain_text("R25")
        expect(comparison).to_contain_text("Answer from release 24.")

        pick_last_option(page)
        expect(older).to_contain_text("R6")
        expect(comparison).to_contain_text("Changes since R6")
        expect(comparison).to_contain_text("Answer from release 6.")
        expect(comparison).to_contain_text("Answer from release 25.")
        _check_visual_contrast(comparison)
        check_axe(page)

        tab_to(page, newer)
        pick_last_option(page)
        expect(comparison).to_contain_text("Pick two different revisions.")
        expect(comparison.get_by_role("list")).to_have_count(0)

        close = comparison.get_by_role("button", name="Close", exact=True)
        tab_to(page, close)
        page.keyboard.press("Enter")
        expect(compare).to_be_focused()
        expect(detail).to_contain_text("Changes since R22")

        page.set_viewport_size({"width": 1100, "height": 900})
        history, shown = rows(page).last.bounding_box(), detail.bounding_box()
        assert history and shown and shown["y"] > history["y"]
        page.set_viewport_size({"width": 320, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_a_moved_version_links_to_the_run_that_published_it(browser: Browser, releases_host, theme):
    fault(releases_host, "/v2/revisions", moved=True)
    stored = [
        {"name": "theme", "value": theme},
        {"name": "last_compiled_theme", "value": "system"},
    ]
    context, page = open_releases(
        browser,
        releases_host,
        storage_state={"origins": [{"origin": releases_host["ui"], "localStorage": stored}]},
    )
    try:
        expect_theme(page, theme)
        detail = page.get_by_role("region", name="Revision details", exact=True)
        link = page.get_by_role("link", name="Workflow run", exact=True)
        expect(detail).to_contain_text("From TST, R28 \u00b7 Workflow run")
        expect(link).to_have_count(1)
        expect(link).to_have_attribute(
            "href", "https://github.com/PerfectThymeTech/allegro/actions/runs/123"
        )
        tab_to(page, link)
        ring = link.evaluate("e => [getComputedStyle(e).outlineStyle, e.matches(':focus-visible')]")
        assert ring == ["solid", True]
        _check_visual_contrast(page.locator("#caller-content"))
        check_axe(page)

        rows(page).nth(1).click()
        expect(detail).to_contain_text("From TST, R27")
        expect(link).to_have_count(0)
        rows(page).nth(2).click()
        expect(detail.get_by_role("heading")).to_contain_text("R23")
        expect(link).to_have_count(0)
    finally:
        fault(releases_host, "/v2/revisions")
        context.close()


def test_history_failure_offers_retry(browser: Browser, releases_host):
    fault(releases_host, "/v2/revisions", fail=True)
    context, page = open_releases(browser, releases_host)
    try:
        error = page.get_by_test_id("page-error")
        expect(error).to_contain_text("Releases unavailable")
        expect(rows(page)).to_have_count(0)
        fault(releases_host, "/v2/revisions")
        error.get_by_role("button", name="Retry", exact=True).click()
        expect(rows(page)).to_have_count(20)
    finally:
        fault(releases_host, "/v2/revisions")
        context.close()


def test_testers_get_neither_the_page_nor_its_data(browser: Browser, releases_host):
    context, page = open_releases(browser, releases_host, roles="tester")
    try:
        expect(page.get_by_role("heading", name="Role required")).to_be_visible()
        expect(page.get_by_test_id("nav-releases")).to_have_count(0)
        assert context.request.get(releases_host["ui"] + "/v2/revisions").status == 403
    finally:
        context.close()
