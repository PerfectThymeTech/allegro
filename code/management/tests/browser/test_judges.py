"""The Judges page in a real browser: a tester reads, an editor changes, nothing typed is lost."""

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Browser, Page, expect

from tests.browser.test_display import _check_visual_contrast
from tests.browser.test_releases import DISPLAY, client

pytestmark = pytest.mark.browser

USER = "releases-one"
TASK_SUCCESS = f"judge-{1:032x}"


@pytest.fixture(scope="module")
def judges_host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(), identities=(USER,), mode="local", shell_v2=DISPLAY
    ) as host:
        yield host


def judges(host: dict, mode: str) -> None:
    with client(host) as api:
        api.get("/_test/judges/" + mode).raise_for_status()


def open_judges(browser: Browser, host: dict, *, roles: str = "editor", link: str = "", **options):
    context = browser.new_context(ignore_https_errors=True, locale="en-US", **options)
    login = host["management"] + "/_test/login/" + USER
    assert context.request.get(login, params={"roles": roles, "target": "/judges"}).ok
    page = context.new_page()
    page.goto(host["ui"] + "/judges" + (f"?judge={link}" if link else ""))
    return context, page


def rows(page: Page):
    return page.get_by_role("list", name="Judges", exact=True).get_by_role("button")


def editor(page: Page):
    return page.get_by_role("region", name="Judge", exact=True)


def check_accessible(page: Page) -> None:
    result = Axe().run(
        page,
        context="#caller-content",
        options={"runOnly": ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]},
    )
    assert result.violations_count == 0, result.generate_report()
    _check_visual_contrast(page.locator("#caller-content"))


def test_a_tester_opens_a_link_and_only_reads(browser: Browser, judges_host):
    context, page = open_judges(browser, judges_host, roles="tester")
    try:
        expect(page.get_by_text("Judges aren't set up here", exact=True)).to_be_visible()
        link = page.get_by_test_id("nav-judges")
        expect(link.locator(".allegro-badge")).to_have_count(0)

        judges(judges_host, "some")
        page.goto(judges_host["ui"] + "/judges?judge=" + TASK_SUCCESS)
        expect(rows(page)).to_have_count(3)
        expect(editor(page).get_by_role("heading", level=2)).to_have_text("Task success")
        expect(editor(page)).to_contain_text("Was the goal of the caller met?")
        expect(editor(page).get_by_role("textbox")).to_have_count(0)
        expect(editor(page).get_by_role("button")).to_have_count(0)
        expect(link.locator(".allegro-badge")).to_have_text("3")

        rows(page).filter(has_text="Correct handover").click()
        expect(editor(page)).to_contain_text("Passes with at most 1 handover.")
        expect(page).to_have_url(judges_host["ui"] + f"/judges?judge=judge-{2:032x}")
        check_accessible(page)

        judges(judges_host, "fail")
        page.reload()
        retry = page.get_by_role("button", name="Retry", exact=True)
        expect(retry).to_be_visible()
        judges(judges_host, "work")
        retry.click()
        expect(editor(page)).to_contain_text("Correct handover")
    finally:
        context.close()
