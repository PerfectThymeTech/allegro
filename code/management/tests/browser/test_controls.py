"""Shared controls in both themes on the owned browser-test host."""

from collections.abc import Iterator

import pytest
from playwright.sync_api import Browser, Page, expect

pytestmark = pytest.mark.browser

USER = "controls-editor"


@pytest.fixture(scope="module")
def controls_host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(), identities=(USER,), mode="local"
    ) as host:
        yield host


@pytest.fixture(params=["light", "dark"])
def scheme(request):
    return request.param


@pytest.fixture
def controls_page(browser: Browser, controls_host, scheme) -> Iterator[Page]:
    with browser.new_context(
        base_url=controls_host["ui"], ignore_https_errors=True, color_scheme=scheme
    ) as context:
        login = controls_host["management"] + f"/_test/login/{USER}"
        assert context.request.get(login, params={"target": "/"}).ok
        yield context.new_page()


def test_signed_in_fixture_switches_theme(controls_page: Page, scheme):
    controls_page.goto("/", wait_until="networkidle")
    expect(controls_page.get_by_role("heading", name="Welcome to Allegro")).to_be_visible()
    root = controls_page.locator("html")
    expect(root).to_have_css("color-scheme", scheme)

    other = "dark" if scheme == "light" else "light"
    controls_page.get_by_role("button", name=f"Switch to {other} theme", exact=True).click()
    expect(root).to_have_css("color-scheme", other)
    expect(controls_page.get_by_role("button", name=f"Switch to {scheme} theme")).to_be_visible()
