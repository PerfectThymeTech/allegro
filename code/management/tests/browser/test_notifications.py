"""The bell in a real browser: a journey with the keyboard only, and a panel without rows."""

import ssl

import httpx
import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.test_display import _check_visual_contrast
from tests.browser.test_releases import DISPLAY, check_axe, publish, tab_to
from tests.browser.test_theme import expect_theme

pytestmark = pytest.mark.browser


def client(host: dict) -> httpx.Client:
    cookie = host["sessions"]["kim"][0]
    return httpx.Client(
        base_url=host["management"],
        verify=ssl.create_default_context(cafile=host["certificate"]),
        trust_env=False,
        cookies={cookie["name"]: cookie["value"]},
    )


@pytest.fixture(scope="module")
def notified_host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=("kim", "lee", "ada"),
        mode="local",
        shell_v2=DISPLAY,
    ) as host:
        with client(host) as api:
            for number in (2, 3, 4):
                publish(api, host, f"Greet the caller.\nAnswer from release {number}.")
        yield host


def sign_in(browser: Browser, host: dict, name: str, **options):
    context = browser.new_context(ignore_https_errors=True, locale="en-US", **options)
    login = host["management"] + "/_test/login/" + name
    assert context.request.get(login, params={"roles": "editor", "target": "/"}).ok
    page = context.new_page()
    page.goto(host["ui"] + "/", wait_until="networkidle")
    return context, page


def bell(page: Page, name: str):
    return page.get_by_role("button", name=name, exact=True)


def storage(host: dict, **mode: bool) -> None:
    with client(host) as api:
        api.get("/_test/notifications", params=mode).raise_for_status()


def open_revision(page: Page, host: dict, panel, number: int) -> None:
    """Open a row of the open panel with the keyboard and check where the person is then."""
    tab_to(page, panel.get_by_role("link").filter(has_text=f"R{number} published"))
    page.keyboard.press("Enter")
    expect(page.get_by_role("heading", name=f"R{number} · agent-alpha")).to_be_visible()
    expect(page).to_have_url(host["ui"] + "/releases")
    expect(panel).to_have_count(0)
    expect(page.locator("#caller-content")).to_be_focused()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_a_person_opens_one_and_marks_the_rest_with_the_keyboard_only(
    browser: Browser, notified_host, theme
):
    # Each theme has its own reader, because the reading state stays on the host. Ada reads nothing.
    reader = "kim" if theme == "light" else "lee"
    context, page = sign_in(
        browser, notified_host, reader, color_scheme=theme, viewport={"width": 1280, "height": 800}
    )
    panel = page.get_by_role("dialog", name="Notifications", exact=True)
    rows = panel.get_by_role("list", name="Notifications").get_by_role("link")
    try:
        bell(page, "Notifications, 3 new").focus()
        page.keyboard.press("Enter")
        expect(rows).to_have_count(3)
        expect(rows.filter(has_text="Unread R4 published")).to_have_count(1)
        expect_theme(page, theme)
        check_axe(page, ".caller-bell")
        check_axe(page, ".caller-bell-panel")
        _check_visual_contrast(panel)
        page.keyboard.press("Escape")
        expect(panel).to_have_count(0)
        expect(bell(page, "Notifications, 3 new")).to_be_focused()

        page.keyboard.press("Enter")
        open_revision(page, notified_host, panel, 3)

        page.set_viewport_size({"width": 320, "height": 640})
        bell(page, "Notifications, 2 new").focus()
        page.keyboard.press("Enter")
        expect(rows.filter(has_text="Unread")).to_have_count(2)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        open_revision(page, notified_host, panel, 2)

        bell(page, "Notifications, 1 new").focus()
        page.keyboard.press("Enter")
        expect(rows.filter(has_text="Unread")).to_have_count(1)
        tab_to(page, panel.get_by_role("button", name="Mark all read"))
        page.keyboard.press("Enter")
        expect(bell(page, "Notifications")).to_have_count(1)
        expect(rows.filter(has_text="Unread")).to_have_count(0)
    finally:
        context.close()

    context, page = sign_in(browser, notified_host, "ada")
    try:
        expect(bell(page, "Notifications, 3 new")).to_be_visible()
    finally:
        context.close()


def test_a_failed_first_read_can_be_tried_again_and_then_finds_nothing(
    browser: Browser, notified_host
):
    storage(notified_host, failing=True, empty=True)
    context, page = sign_in(browser, notified_host, "ada")
    panel = page.get_by_role("dialog", name="Notifications", exact=True)
    failed = panel.get_by_role("alert").filter(has_text="Notifications couldn't be loaded")
    retry = panel.get_by_role("button", name="Retry", exact=True)
    try:
        bell(page, "Notifications").click()
        expect(failed).to_be_visible()

        storage(notified_host, hanging=True, empty=True)
        retry.click()
        expect(panel.get_by_role("status")).to_have_text("Loading")
        expect(failed).to_be_visible()

        storage(notified_host, empty=True)
        retry.click()
        expect(panel.get_by_role("group", name="No notifications", exact=True)).to_be_visible()
        expect(failed).to_have_count(0)
    finally:
        context.close()
        storage(notified_host)


def test_opening_the_bell_shows_a_publish_from_the_last_minute(browser: Browser, notified_host):
    context, page = sign_in(browser, notified_host, "lee")
    panel = page.get_by_role("dialog", name="Notifications", exact=True)
    opener = page.locator(".caller-bell")
    try:
        opener.click()
        expect(panel.get_by_role("link").filter(has_text="R4 published")).to_be_visible()
        page.keyboard.press("Escape")
        expect(panel).to_have_count(0)
        with client(notified_host) as api:
            publish(api, notified_host, "Greet the caller.\nAnswer from release 5.")
        opener.click()
        expect(panel.get_by_role("link").filter(has_text="R5 published")).to_be_visible()
    finally:
        context.close()
