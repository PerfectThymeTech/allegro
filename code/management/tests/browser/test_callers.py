"""The Simulated callers page in a real browser: a tester reads, an editor changes callers."""

import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.test_display import _check_visual_contrast
from tests.browser.test_judges import check_accessible
from tests.browser.test_releases import DISPLAY, client

pytestmark = pytest.mark.browser

USER = "releases-one"
LOST_CARD = f"caller-{1:032x}"


@pytest.fixture(scope="module")
def callers_host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(), identities=(USER,), mode="local", shell_v2=DISPLAY
    ) as host:
        yield host


def prepare(host: dict, mode: str) -> None:
    with client(host) as api:
        api.get("/_test/" + mode).raise_for_status()


def open_callers(browser: Browser, host: dict, *, roles: str = "editor", link="", **options):
    context = browser.new_context(ignore_https_errors=True, locale="en-US", **options)
    login = host["management"] + "/_test/login/" + USER
    assert context.request.get(login, params={"roles": roles, "target": "/callers"}).ok
    page = context.new_page()
    page.goto(host["ui"] + "/callers" + (f"?caller={link}" if link else ""))
    return context, page


def rows(page: Page):
    group = page.get_by_role("list", name="Simulated callers", exact=True)
    return group.get_by_role("button")


def editor(page: Page):
    return page.get_by_role("region", name="Simulated caller", exact=True)


def test_a_tester_opens_a_link_and_only_reads(browser: Browser, callers_host):
    prepare(callers_host, "judges/missing")
    context, page = open_callers(browser, callers_host, roles="tester")
    try:
        missing = page.get_by_text("Simulated callers aren't set up here", exact=True)
        expect(missing).to_be_visible()
        badge = page.get_by_test_id("nav-callers").locator(".allegro-badge")
        expect(badge).to_have_count(0)

        prepare(callers_host, "callers/empty")
        page.goto(callers_host["ui"] + "/callers?caller=" + LOST_CARD)
        expect(page.get_by_text("No simulated callers yet", exact=True)).to_be_visible()
        gone = page.get_by_text("This simulated caller doesn't exist or was archived.", exact=True)
        expect(gone).to_be_visible()

        prepare(callers_host, "callers/some")
        page.goto(callers_host["ui"] + "/callers?caller=" + LOST_CARD)
        expect(rows(page)).to_have_count(2)
        expect(editor(page).get_by_role("heading", level=2)).to_have_text("Made-up lost card")
        expect(editor(page)).to_contain_text("You lost your card. Ask for a new one.")
        expect(editor(page).get_by_role("textbox")).to_have_count(0)
        expect(editor(page).get_by_role("button")).to_have_count(0)
        strip = page.get_by_role("region", name="How simulated callers work", exact=True)
        expect(strip).to_contain_text("Live on revision R")
        expect(badge).to_have_text("2")

        rows(page).filter(has_text="Booked hotel").click()
        expect(editor(page)).to_contain_text("Blocks a release")
        expect(page).to_have_url(callers_host["ui"] + f"/callers?caller=caller-{2:032x}")
        check_accessible(page)
        _check_visual_contrast(page.locator("#caller-content"))

        prepare(callers_host, "judges/fail")
        page.reload()
        retry = page.get_by_role("button", name="Retry", exact=True)
        expect(retry).to_be_visible()
        prepare(callers_host, "judges/work")
        retry.click()
        expect(editor(page)).to_contain_text("Booked hotel")
    finally:
        context.close()
