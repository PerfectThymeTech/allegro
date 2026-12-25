"""The Channels page of the v2 shell in a real browser: sections, voice cards and publishing."""

import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.test_settings_page import client, open_page

pytestmark = pytest.mark.browser

USERS = tuple(f"channels-{number}" for number in range(1, 13))
DISPLAY = {
    "code": "INT",
    "name": "Synthetic test",
    "description": "Isolated browser fixture",
    "tenant": "Fixture",
}


@pytest.fixture(scope="module")
def channels_host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(), identities=USERS, mode="local", shell_v2=DISPLAY
    ) as host:
        host["unused"] = iter(USERS)
        yield host


@pytest.fixture
def service(channels_host):
    with client(channels_host, USERS[0]) as api:
        api.get("/_test/status/up").raise_for_status()
        yield channels_host
        api.get("/_test/status/up").raise_for_status()


@pytest.fixture
def channels(browser: Browser, service):
    """The page, signed in as an identity no other test uses."""
    context, page = open_page(browser, service, next(service["unused"]), "/channels")
    yield page
    context.close()


def active(host: dict) -> dict:
    with client(host, USERS[0]) as api:
        return api.get("/v2/configuration").json()


def settings(host: dict) -> dict:
    return active(host).get("conversationSettings") or {}


def publish(page: Page) -> None:
    page.get_by_role("button", name="Publish settings", exact=True).click()


def published(page: Page) -> None:
    expect(page.get_by_test_id("settings-status")).to_contain_text("Published revision")


def section(page: Page, name: str):
    return page.get_by_role("navigation", name="Channel sections").get_by_role("button", name=name)


def group(page: Page, name: str):
    return page.get_by_role("group", name=name, exact=True)


def changes(page: Page):
    return page.get_by_text("Changed", exact=True)


def test_voice_cards_filter_by_language_and_mark_changes(channels: Page) -> None:
    page = channels
    expect(section(page, "Voice")).to_have_attribute("aria-current", "true")
    expect(section(page, "Telephony")).to_be_disabled()
    expect(page.get_by_text("5 voices in 3 languages", exact=True)).to_be_visible()
    expect(page.get_by_role("radio")).to_have_count(5)
    marin, quartz = (page.get_by_role("radio", name=name) for name in ("Marin", "Quartz"))
    expect(marin).to_be_checked()
    expect(marin).to_have_accessible_name("Marin Default English")
    expect(quartz).to_have_accessible_name("Quartz English · Australian, Feminine")
    languages = group(page, "Filter voices by language")
    german = languages.get_by_role("button", name="German", exact=True)
    german.click()
    expect(german).to_have_attribute("aria-pressed", "true")
    expect(marin).to_have_count(0)
    expect(page.get_by_test_id("channels-voice-name")).to_have_text("Selected: Marin")
    expect(changes(page)).to_have_count(0)
    languages.get_by_role("button", name="All", exact=True).click()
    page.locator("label", has=quartz).click()
    expect(changes(group(page, "Voice"))).to_be_visible()
    expect(section(page, "Voice")).to_have_accessible_name("Voice Changed")
    page.locator("label", has=marin).click()
    expect(changes(page)).to_have_count(0)


def test_changed_rules_are_confirmed_and_can_be_restored(channels: Page, service) -> None:
    page = channels
    rules = group(page, "Voice platform rules")
    restore = rules.get_by_role("button", name="Restore default")
    dialog = page.get_by_role("alertdialog")
    before = active(service)["revisionNumber"]
    expect(restore).to_be_disabled()
    rules.get_by_role("textbox").fill("Synthetic voice rules")
    expect(rules.get_by_text("21 of 8,192 bytes")).to_be_visible()
    expect(changes(rules)).to_be_visible()
    publish(page)
    expect(dialog).to_contain_text("This can break voice or text behavior.")
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()
    assert active(service)["revisionNumber"] == before
    publish(page)
    dialog.get_by_role("button", name="Publish anyway").click()
    published(page)
    assert settings(service)["voicePlatformRules"] == "Synthetic voice rules"
    expect(changes(page)).to_have_count(0)
    restore.click()
    expect(rules.get_by_role("textbox")).not_to_have_value("Synthetic voice rules")
    expect(rules.get_by_text("Default", exact=True)).to_be_visible()
    publish(page)
    dialog.get_by_role("button", name="Publish anyway").click()
    expect(changes(page)).to_have_count(0)
    assert "voicePlatformRules" not in settings(service)


def test_voice_and_timeout_are_published_by_keyboard(channels: Page, service) -> None:
    """SC-001: from the section menu to the publication without a pointer."""
    page = channels
    slider = page.get_by_role("slider", name="Idle timeout")
    expect(slider).to_be_enabled()

    def tab_to(target, key: str = "Tab") -> None:
        for _step in range(40):
            if target.evaluate("node => node === document.activeElement"):
                return
            page.keyboard.press(key)
        raise AssertionError(f"{target} is not reachable with {key}")

    section(page, "Voice").focus()
    tab_to(page.locator("input[type=radio]:checked"))
    page.keyboard.press("ArrowRight")
    expect(page.locator("input[type=radio]:checked")).not_to_have_value("marin")
    voice = page.locator("input[type=radio]:checked").get_attribute("value")
    expect(page.locator("input[type=radio]:focus")).to_have_value(voice)
    tab_to(slider)
    page.keyboard.press("End")
    page.keyboard.press("ArrowLeft")
    expect(slider).to_have_attribute("aria-valuetext", "119 seconds")
    tab_to(page.get_by_role("button", name="Publish settings", exact=True), "Shift+Tab")
    page.keyboard.press("Enter")
    published(page)
    assert settings(service) == {"voice": voice, "idleTimeoutSeconds": 119}
