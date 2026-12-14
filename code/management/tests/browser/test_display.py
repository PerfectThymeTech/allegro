"""Shared display components in the owned fixture gallery."""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, Request, expect

from tests.conftest import configuration_graph_document

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def gallery_host(editor_host_factory):
    with editor_host_factory(
        graph=configuration_graph_document(), identities=("gallery-user",), mode="local"
    ) as host:
        yield host


def test_gallery_switches_theme_without_fetching_data(browser: Browser, gallery_host):
    requests = []

    def record_request(request: Request) -> None:
        path = urlsplit(request.url).path
        if request.resource_type in {"fetch", "xhr"} and path.rstrip("/") != "/_event":
            requests.append(path)

    with browser.new_context(ignore_https_errors=True, color_scheme="light") as context:
        context.add_cookies(gallery_host["sessions"]["gallery-user"])
        page = context.new_page()
        page.on("request", record_request)
        page.goto(gallery_host["ui"] + "/gallery", wait_until="networkidle")
        section = page.get_by_role("region", name="Layout and data display")
        toggle = page.get_by_test_id("theme-toggle")
        for theme, other in (("light", "dark"), ("dark", "light")):
            expect(page.locator("html")).to_contain_class(theme)
            expect(section).to_be_visible()
            expect(toggle).to_have_accessible_name(f"Switch to {other} theme")
            toggle.click()
        expect(page.locator("html")).to_contain_class("light")
        assert not requests
