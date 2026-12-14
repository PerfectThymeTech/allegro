"""Shared controls in both themes on the owned browser-test host."""

from collections.abc import Iterator

import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.test_theme import expect_ring, token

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


@pytest.fixture
def gallery(controls_page: Page) -> Page:
    response = controls_page.goto("/gallery", wait_until="networkidle")
    assert response is not None and response.ok
    expect(controls_page.get_by_role("heading", name="Component gallery", level=1)).to_be_visible()
    return controls_page


def test_signed_in_fixture_switches_theme(controls_page: Page, scheme):
    controls_page.goto("/", wait_until="networkidle")
    expect(controls_page.get_by_role("heading", name="Welcome to Allegro")).to_be_visible()
    expect(controls_page.get_by_test_id("control-styles")).to_have_count(0)
    root = controls_page.locator("html")
    expect(root).to_have_css("color-scheme", scheme)

    other = "dark" if scheme == "light" else "light"
    controls_page.get_by_role("button", name=f"Switch to {other} theme", exact=True).click()
    expect(root).to_have_css("color-scheme", other)
    expect(controls_page.get_by_role("button", name=f"Switch to {scheme} theme")).to_be_visible()


def test_gallery_switches_theme_without_reloading(gallery: Page, scheme):
    title = "Actions and form controls"
    section = gallery.get_by_role("region", name=title, exact=True)
    expect(section.get_by_role("heading", name=title, level=2)).to_be_visible()
    expect(section).to_have_css("color", token(gallery, "fg"))
    expect(gallery.get_by_test_id("control-styles")).to_have_count(1)
    root = gallery.locator("html")
    expect(root).to_have_css("color-scheme", scheme)
    toggle = gallery.get_by_test_id("theme-toggle")
    expect(toggle).to_have_count(1)
    other = "dark" if scheme == "light" else "light"
    expect(toggle).to_have_accessible_name(f"Switch to {other} theme")
    gallery.keyboard.press("Tab")
    expect(toggle).to_be_focused()
    expect_ring(gallery)
    gallery.evaluate("window.__galleryLoaded = true")
    gallery.keyboard.press("Enter")
    expect(root).to_have_css("color-scheme", other)
    expect(toggle).to_have_accessible_name(f"Switch to {scheme} theme")
    expect(toggle).to_be_focused()
    expect_ring(gallery)
    expect(section).to_have_css("color", token(gallery, "fg"))
    assert gallery.evaluate("window.__galleryLoaded === true")
