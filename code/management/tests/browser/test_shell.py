"""The exported frontend without a session: the login page at every width, nothing else."""

import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.test_configuration_editor import publish
from tests.browser.test_frame import DISPLAY, draft_outline
from tests.browser.test_settings_page import client
from tests.conftest import configuration_graph_document

pytestmark = pytest.mark.browser


def test_candidate_host_never_accepts_live_mode(editor_host_factory):
    with pytest.raises(ValueError, match="test_identity_live_mode_prohibited"):
        with editor_host_factory(graph={}, identities=(), mode="live", shell_v2={}):
            pytest.fail("live fixture started")


@pytest.mark.parametrize("display", [None, DISPLAY], ids=["release", "v2"])
def test_editors_still_publish_separately(browser: Browser, editor_host_factory, display):
    user = "shell-editor"
    with (
        editor_host_factory(
            graph=configuration_graph_document(), identities=(user,), mode="local", shell_v2=display
        ) as host,
        client(host, user) as api,
    ):
        api.get("/_test/status/up").raise_for_status()
        before = api.get("/v2/configuration").json()["revisionNumber"]
        with browser.new_context(ignore_https_errors=True) as context:
            context.add_cookies(host["sessions"][user])
            page = context.new_page()
            requests = []
            page.on(
                "request",
                lambda request: requests.append(request.url) if "/draft/" in request.url else None,
            )
            page.goto(host["ui"] + ("/studio" if display else "/communities"))
            personal = page.locator("#draft-pill, #draft-action, #draft-result")
            if display:
                page.get_by_role("button", name="Show outline", exact=True).click()
            draft_outline(page, "alpha").click()
            settings = (
                page.get_by_role("tabpanel", name="Settings", exact=True)
                if display
                else page.get_by_role("group", name="Community alpha", exact=True)
            )
            settings.get_by_label("Name", exact=True).fill("Edited alpha")
            expect(page.get_by_test_id("editor-status")).to_have_text("Unsaved")
            expect(personal).to_have_count(0)
            publish(page)
            page.goto(host["ui"] + ("/channels" if display else "/settings"))
            if display:
                page.get_by_role("slider", name="Idle timeout").fill("60")
            else:
                page.get_by_label("Idle timeout (seconds)", exact=True).fill("60")
            expect(personal).to_have_count(0)
            page.get_by_role("button", name="Publish settings", exact=True).click()
            expect(page.get_by_test_id("settings-status")).to_contain_text("Published revision")
            active = api.get("/v2/configuration").json()
            assert active["revisionNumber"] == before + 2
            assert active["communities"][0]["name"] == "Edited alpha"
            assert active["conversationSettings"]["idleTimeoutSeconds"] == 60
            context.clear_cookies()
            page.goto(host["ui"] + "/login?expired=1")
            expect(page.get_by_role("alert")).to_have_text(
                "Your session ended. Unpublished changes were discarded."
            )
            assert requests == []


@pytest.mark.parametrize("width", [360, 768, 1440])
def test_responsive_login_without_session(page: Page, shell_url: str, width: int) -> None:
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    data: list[str] = []
    page.on(
        "request",
        lambda request: (
            data.append(request.url)
            if "/v2/configuration" in request.url or "/v1/status" in request.url
            else None
        ),
    )
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(shell_url, wait_until="networkidle")
    expect(page.get_by_role("img", name="Allegro")).to_be_visible()
    sign_in = page.get_by_role("link", name="Sign in", exact=True)
    expect(sign_in).to_be_visible()
    expect(sign_in).to_have_attribute("href", "/auth/login?returnTo=%2F")
    expect(page.get_by_role("main")).to_be_visible()
    # The exported start page serves both modes, so it must not claim one.
    assert page.get_by_text("Local", exact=True).count() == 0
    # No management content before sign-in: no sidebar, no top bar, no page data.
    assert page.get_by_role("navigation").count() == 0
    assert page.get_by_role("banner").count() == 0
    assert data == []
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.textContent") == "Sign in"
    assert page.get_by_text("ReflexRuntimeError", exact=False).count() == 0
    assert errors == []
