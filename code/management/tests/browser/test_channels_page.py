"""The Channels page of the v2 shell in a real browser: sections, voice cards and publishing."""

import re

import pytest
from playwright.sync_api import Browser, Locator, Page, Route, expect

from management_app.services.brand_voice import STYLE_EXAMPLES
from management_app.services.configuration_validation import GRAPH_FIELDS as PUBLISHED_FIELDS
from tests.browser.test_overview import HEALTHY, expect_states, health, refresh
from tests.browser.test_releases import check_axe
from tests.browser.test_settings_page import client, open_page
from tests.browser.test_theme import contrast, wait_until
from tests.conftest import EXPECT_TIMEOUT_MS

pytestmark = pytest.mark.browser

USERS = tuple(f"channels-{number}" for number in range(1, 38))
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
    status(channels_host, "up")
    yield channels_host
    break_checks(channels_host, fail=False)
    status(channels_host, "up")
    with client(channels_host, USERS[0]) as api:
        api.get("/_test/voice-samples/off").raise_for_status()


@pytest.fixture
def channels(browser: Browser, service):
    """The page, signed in as an identity no other test uses."""
    context, page = open_page(browser, service, next(service["unused"]), "/channels")
    yield page
    context.close()


# The colours as painted: every ancestor's background from the root down, then the property.
PAINTED = """(element, property) => {
  const context = Object.assign(document.createElement('canvas'), {width: 1, height: 1})
    .getContext('2d', {willReadFrequently: true});
  const paint = (colour) => {
    context.fillStyle = colour;
    context.fillRect(0, 0, 1, 1);
    return [...context.getImageData(0, 0, 1, 1).data];
  };
  const layers = [];
  for (let node = element; node; node = node.parentElement) layers.unshift(node);
  let background = paint('white');
  for (const node of layers) background = paint(getComputedStyle(node).backgroundColor);
  return [background, paint(getComputedStyle(element)[property])];
}"""


def status(host: dict, mode: str, *, expire: bool = True) -> None:
    with client(host, USERS[0]) as api:
        api.get(f"/_test/status/{mode}", params={"expire": expire}).raise_for_status()


def break_checks(host: dict, *, fail: bool = True) -> None:
    with client(host, USERS[0]) as api:
        params = {"path": "/v1/status", "fail": fail}
        api.get("/_test/fault", params=params).raise_for_status()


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


def use_theme(page: Page, theme: str) -> None:
    page.emulate_media(color_scheme=theme)
    page.evaluate("theme => localStorage.setItem('theme', theme)", theme)
    page.reload()
    expect(page.locator("html")).to_have_class(re.compile(rf"\b{theme}\b"))


def changes(page: Page):
    return page.get_by_text("Changed", exact=True)


def tab_to(page: Page, target, key: str = "Tab") -> None:
    for _step in range(60):
        if target.evaluate("node => node === document.activeElement"):
            return
        page.keyboard.press(key)
    raise AssertionError(f"{target} is not reachable with {key}")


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


# Keeps every player the page creates, so that a test can tell which ones sound.
RECORD_PLAYERS = """
window.players = [];
window.sounded = [];
const Original = window.Audio;
window.Audio = function (url) {
  const player = new Original(url);
  const voice = url.split('/').at(-2);
  window.players.push({player, voice});
  player.addEventListener('playing', () => window.sounded.push(voice));
  return player;
};
"""


def samples(page: Page, host: dict) -> None:
    """Adds the synthetic clips and records the players from the next load on."""
    with client(host, USERS[0]) as api:
        api.get("/_test/voice-samples/on").raise_for_status()
    page.add_init_script(RECORD_PLAYERS)


def fault(host: dict, voice: str, **options: str) -> None:
    with client(host, USERS[0]) as api:
        api.get(
            "/_test/fault", params={"path": f"/v2/voices/{voice}/sample", **options}
        ).raise_for_status()


def sample(page: Page, action: str, name: str):
    return page.get_by_role("button", name=f"{action} sample of {name}", exact=True)


def voice_card(page: Page, name: str):
    return page.locator(".allegro-voice", has=page.get_by_role("radio", name=name))


def sounding(page: Page, *voices: str) -> None:
    """Waits until exactly these voices sound; with none, every player is stopped."""
    page.wait_for_function(
        """voices => {
          const active = players.filter(({player}) => !player.paused);
          return active.every(({player}) => player.currentTime > 0)
            && JSON.stringify(active.map(({voice}) => voice)) === JSON.stringify(voices);
        }""",
        arg=list(voices),
    )


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_samples_are_compared_by_keyboard(channels: Page, service, theme: str) -> None:
    """One sample at a time, stopped on purpose or by leaving; voice and unpublished edit stay."""
    page = channels
    samples(page, service)
    use_theme(page, theme)
    expect(sample(page, "Play", "Marin")).to_be_enabled()
    assert page.evaluate("players.length") == 0
    missing = voice_card(page, "Nuri").get_by_text("Sample unavailable", exact=True)
    expect(missing).to_be_visible()
    expect(sample(page, "Play", "Nuri")).to_be_disabled()
    assert contrast(*missing.evaluate(PAINTED, "color")) >= 4.5
    assert contrast(*sample(page, "Play", "Marin").evaluate(PAINTED, "color")) >= 3

    live = active(service)["revisionNumber"]
    timeout = page.get_by_role("slider", name="Idle timeout")
    tab_to(page, timeout)
    page.keyboard.press("End")
    page.keyboard.press("ArrowLeft")

    def edit_is_kept() -> None:
        expect(timeout).to_have_attribute("aria-valuetext", "119 seconds")
        expect(changes(group(page, "Idle timeout"))).to_be_visible()
        expect(page.get_by_role("button", name="Publish settings", exact=True)).to_be_enabled()
        assert active(service)["revisionNumber"] == live

    edit_is_kept()
    tab_to(page, sample(page, "Play", "Marin"), "Shift+Tab")
    page.keyboard.press("Enter")
    expect(sample(page, "Stop", "Marin")).to_be_focused()
    sounding(page, "marin")
    tab_to(page, sample(page, "Play", "Quartz"))
    page.keyboard.press("Space")
    expect(sample(page, "Play", "Marin")).to_be_visible()
    sounding(page, "quartz")
    page.keyboard.press("Enter")
    expect(sample(page, "Play", "Quartz")).to_be_focused()
    sounding(page)
    edit_is_kept()

    # The first clip still loads when the second one starts, and must stay silent.
    # Brise hasn't played yet, so the browser has to ask for its audio.
    held: list[Route] = []
    clip = "**/v2/voices/brise/sample"
    page.route(clip, lambda route: held.append(route))
    tab_to(page, sample(page, "Play", "Brise"))
    page.keyboard.press("Enter")
    wait_until(page, lambda: bool(held), attempts=EXPECT_TIMEOUT_MS // 100)
    tab_to(page, sample(page, "Play", "Quartz"), "Shift+Tab")
    page.keyboard.press("Enter")
    held[0].continue_()
    page.unroute(clip)
    # The player of Brise has dropped its clip for good, or it sounds.
    page.wait_for_function(
        """() => sounded.includes("brise") || players.some(({player, voice}) =>
            voice === "brise" && player.networkState === HTMLMediaElement.NETWORK_EMPTY)""",
        timeout=EXPECT_TIMEOUT_MS,
    )
    assert "brise" not in page.evaluate("sounded")
    sounding(page, "quartz")
    expect(sample(page, "Play", "Brise")).to_be_visible()

    german = group(page, "Filter voices by language").get_by_role("button", name="German")
    tab_to(page, german, "Shift+Tab")
    page.keyboard.press("Enter")
    expect(sample(page, "Stop", "Quartz")).to_have_count(0)
    sounding(page)
    group(page, "Filter voices by language").get_by_role("button", name="All").press("Enter")
    sample(page, "Play", "Brise").press("Enter")
    expect(sample(page, "Play", "Brise")).to_be_focused()
    sounding(page)

    sample(page, "Play", "Quartz").press("Enter")
    sounding(page, "quartz")
    section(page, "Text").press("Enter")
    expect(section(page, "Text")).to_have_attribute("aria-current", "true")
    sounding(page)
    section(page, "Voice").press("Enter")
    expect(page.get_by_text("Sample unavailable", exact=True)).to_have_count(1)
    expect(page.get_by_role("radio", name="Marin")).to_be_checked()
    expect(changes(group(page, "Voice"))).to_have_count(0)
    edit_is_kept()
    sample(page, "Play", "Quartz").press("Enter")
    sounding(page, "quartz")
    page.get_by_test_id("nav-overview").press("Enter")
    expect(page.get_by_role("heading", name="Overview", exact=True)).to_be_visible()
    sounding(page)


def test_a_sample_that_fails_can_be_played_again(channels: Page, service) -> None:
    page = channels
    samples(page, service)
    page.reload()
    fault(service, "quartz", fail="true")
    for name in ("Quartz", "Vesper"):
        unavailable = voice_card(page, name).get_by_role("status")
        expect(unavailable).to_have_text("")
        sample(page, "Play", name).press("Enter")
        expect(unavailable).to_have_text("Sample unavailable")
        expect(sample(page, "Play", name)).to_be_focused()
        sounding(page)
    fault(service, "quartz")
    sample(page, "Play", "Quartz").press("Enter")
    sounding(page, "quartz")
    expect(voice_card(page, "Quartz").get_by_role("status")).to_have_text("")


def test_a_voice_is_chosen_and_published_without_any_sample(channels: Page, service) -> None:
    page = channels
    expect(page.get_by_text("Sample unavailable", exact=True)).to_have_count(5)
    for name in ("Marin", "Quartz", "Vesper", "Nuri", "Brise"):
        expect(sample(page, "Play", name)).to_be_disabled()
    for name, stored in (("Quartz", "quartz"), ("Marin", None)):
        page.locator("label", has=page.get_by_role("radio", name=name)).click()
        expect(page.get_by_test_id("channels-voice-name")).to_have_text(f"Selected: {name}")
        publish(page)
        expect(changes(page)).to_have_count(0)
        published(page)
        assert settings(service).get("voice") == stored


def test_voice_and_text_explain_the_order_of_the_instruction_layers(channels: Page) -> None:
    page = channels
    explainer = page.get_by_role("heading", name="How a voice turn is built", exact=True)
    expect(explainer).to_be_visible()
    expect(page.locator("section[aria-label='Frontend model'] li")).to_contain_text(
        [
            "Frontend model instructions",
            "Speaking style and pronunciation",
            "What each community handles",
        ]
    )
    expect(page.locator("section[aria-label='Backend agent'] li")).to_contain_text(
        ["Voice platform rules", "Voice global prompt", "Agent prompt", "Voice addition"]
    )
    receivers = page.locator(
        "section:is([aria-label='Frontend model'], [aria-label='Backend agent'])"
    )
    assert receivers.evaluate_all("all => all.map(node => node.ariaLabel)") == [
        "Frontend model",
        "Backend agent",
    ]
    section(page, "Text").click()
    expect(section(page, "Text")).to_have_attribute("aria-current", "true")
    expect(explainer).to_have_count(0)
    text = page.get_by_role("heading", name="How a text turn is built", exact=True)
    expect(text).to_be_visible()
    layers = page.locator("section[aria-label='Agent'] li")
    expect(layers).to_have_count(4)
    for layer, (part, place) in zip(
        layers.all(),
        (
            ("Text platform rules", "this page"),
            ("Text global prompt", "this page"),
            ("Agent prompt", "Studio"),
            ("Text addition", "Studio"),
        ),
        strict=True,
    ):
        expect(layer).to_contain_text(part)
        expect(layer).to_contain_text(place)
    for name in ("Handovers", "Introduction", "Service"):
        section(page, name).click()
        expect(section(page, name)).to_have_attribute("aria-current", "true")
        expect(page.get_by_role("heading", name="How a")).to_have_count(0)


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


def test_the_confirmation_is_operated_by_keyboard(channels: Page, service) -> None:
    page = channels
    action = page.get_by_role("button", name="Publish settings", exact=True)
    dialog = page.get_by_role("alertdialog")
    cancel = dialog.get_by_role("button", name="Cancel", exact=True)
    before = active(service)["revisionNumber"]
    rules = group(page, "Voice platform rules").get_by_role("textbox")
    tab_to(page, rules)
    page.keyboard.press("ControlOrMeta+A")
    page.keyboard.type("Rules by keyboard")
    tab_to(page, action, "Shift+Tab")
    for key in ("Escape", "Enter"):
        page.keyboard.press("Enter")
        expect(cancel).to_be_focused()
        page.keyboard.press(key)
        expect(dialog).to_be_hidden()
        expect(action).to_be_focused()
    assert active(service)["revisionNumber"] == before
    page.keyboard.press("Enter")
    expect(cancel).to_be_focused()
    page.keyboard.press("Tab")
    expect(dialog.get_by_role("button", name="Publish anyway")).to_be_focused()
    page.keyboard.press("Enter")
    published(page)
    expect(action).to_be_focused()
    assert settings(service)["voicePlatformRules"] == "Rules by keyboard"
    group(page, "Voice platform rules").get_by_role("button", name="Restore default").click()
    publish(page)
    dialog.get_by_role("button", name="Publish anyway").click()
    expect(changes(page)).to_have_count(0)
    assert "voicePlatformRules" not in settings(service)


def test_returning_to_channels_opens_voice_and_keeps_the_text_draft(channels: Page) -> None:
    page = channels
    section(page, "Text").click()
    prompt = group(page, "Text global prompt")
    prompt.get_by_role("textbox").fill("Unpublished text prompt")
    expect(changes(prompt)).to_be_visible()
    page.get_by_test_id("nav-overview").click()
    expect(page.get_by_role("heading", name="Overview", exact=True)).to_be_visible()
    page.get_by_test_id("nav-channels").click()
    expect(section(page, "Voice")).to_have_attribute("aria-current", "true")
    section(page, "Text").click()
    expect(prompt.get_by_role("textbox")).to_have_value("Unpublished text prompt")


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_every_section_is_operated_by_keyboard(channels: Page, service, theme: str) -> None:
    """SC-001 and SC-003: from the top of the page to the publication without a pointer."""
    page = channels
    use_theme(page, theme)
    slider = page.get_by_role("slider", name="Idle timeout")
    expect(slider).to_be_enabled()

    tab_to(page, section(page, "Text"))
    page.keyboard.press("Tab")
    expect(section(page, "Handovers")).to_be_focused()
    tab_to(page, section(page, "Voice"), "Shift+Tab")
    english = page.get_by_role("button", name="English", exact=True)
    tab_to(page, english)
    page.keyboard.press("Enter")
    expect(english).to_have_attribute("aria-pressed", "true")
    chosen = page.locator("input[type=radio]:checked")
    before = chosen.get_attribute("value")
    tab_to(page, chosen)
    page.keyboard.press("ArrowRight")
    expect(chosen).not_to_have_value(before)
    voice = chosen.get_attribute("value")
    expect(page.locator("input[type=radio]:focus")).to_have_value(voice)
    tab_to(page, slider)
    page.keyboard.press("End")
    page.keyboard.press("ArrowLeft")
    expect(slider).to_have_attribute("aria-valuetext", "119 seconds")
    tab_to(page, page.get_by_role("button", name="Publish settings", exact=True), "Shift+Tab")
    page.keyboard.press("Enter")
    published(page)
    stored = {"idleTimeoutSeconds": 119} | ({"voice": voice} if voice != "marin" else {})
    assert settings(service) == stored

    for name, control in (
        ("Text", page.get_by_label("Reply length limit (tokens)", exact=True)),
        ("Handovers", page.get_by_role("switch", name="Announce agent changes")),
        ("Introduction", page.get_by_role("textbox", name="Introduction as an AI")),
        ("Service", None),
    ):
        tab_to(page, section(page, name))
        page.keyboard.press("Enter")
        expect(section(page, name)).to_have_attribute("aria-current", "true")
        if control is not None:
            tab_to(page, control)
            tab_to(page, section(page, name), "Shift+Tab")

    expect_states(page, HEALTHY)
    status(service, "voice-down")
    tab_to(page, refresh(page))
    page.keyboard.press("Enter")
    expect_states(page, ["Healthy", "Healthy", "Unreachable"])
    expect(health(page).locator("[role=status].allegro-sr-only")).to_contain_text(
        "Voice model: Unreachable."
    )
    expect(refresh(page)).to_be_focused()


def test_service_shows_every_status_fact_and_no_secret(channels: Page, service) -> None:
    """SC-002: one model is down while the others answer."""
    page = channels
    status(service, "voice-down")
    section(page, "Service").click()
    expect_states(page, ["Healthy", "Healthy", "Unreachable"])
    runtime, text, voice = health(page).get_by_role("listitem").all()
    expect(runtime.locator("dt")).to_have_text(["Checked"])
    for row, facts in (
        (text, ["caller-fixture-foundry.openai.azure.com", "gpt-fixture-text", "Succeeded at"]),
        (voice, ["swedencentral", "gpt-live-1", "Failed at"]),
    ):
        expect(row.locator("dt", has_text="Foundry service")).to_be_visible()
        expect(row.locator("dt", has_text="Checked")).to_be_visible()
        for fact in facts:
            expect(row.locator("dd", has_text=fact)).to_be_visible()
    shown = page.get_by_role("main").inner_text().lower()
    for secret in ("token", "secret", "password", "https://", "bearer"):
        assert secret not in shown


def fact(row: Locator, label: str) -> Locator:
    return row.locator(f"xpath=.//dt[.='{label}']/following-sibling::dd[1]")


def expect_time(value: Locator, instant: str) -> None:
    expect(value.locator("time")).to_be_visible()
    expect(value.locator("time")).to_have_attribute("datetime", instant)


def test_a_jump_to_service_loads_health_through_and_after_an_outage(
    channels: Page, service
) -> None:
    page = channels
    expect(section(page, "Voice")).to_have_attribute("aria-current", "true")
    status(service, "down")
    page.goto(service["ui"] + "/channels?section=service")
    expect(section(page, "Service")).to_have_attribute("aria-current", "true")
    expect_states(page, ["Unreachable", "Not checked", "Not checked"])
    runtime = health(page).get_by_role("listitem").first
    expect_time(fact(runtime, "Checked"), "2026-11-11T10:02:05Z")
    expect_time(fact(runtime, "Last success"), "2026-11-11T10:00:05Z")

    def expect_answer() -> None:
        expect_states(page, ["Healthy", "Healthy", "Unreachable"])
        voice = health(page).get_by_role("listitem").last
        host = fact(voice, "Foundry service")
        expect(host).to_have_text("caller-fixture-foundry.openai.azure.com")
        expect_time(fact(voice, "Checked"), "2026-11-11T10:02:00Z")
        expect(fact(voice, "Last call")).to_contain_text("Failed at")
        expect_time(fact(voice, "Last call"), "2026-11-11T10:01:42Z")
        expect_time(fact(runtime, "Checked"), "2026-11-11T10:02:05Z")
        expect(health(page).get_by_role("alert")).to_have_count(0)

    status(service, "voice-down")
    refresh(page).click()
    expect_answer()

    # A new check would now find the service down, but this Refresh comes too early for one.
    status(service, "down", expire=False)
    with client(service, USERS[0]) as api:
        slow = {"path": "/v1/status", "delay": 1}
        api.get("/_test/fault", params=slow).raise_for_status()
    refresh(page).click()
    expect(refresh(page)).to_have_attribute("aria-busy", "true")
    expect(refresh(page)).not_to_have_attribute("aria-busy", "true")
    expect_answer()


def test_a_failed_check_is_retried_without_losing_edits(channels: Page, service) -> None:
    page = channels
    section(page, "Text").click()
    limit = page.get_by_label("Reply length limit (tokens)", exact=True)
    limit.fill("512")
    break_checks(service)
    section(page, "Service").click()
    expect(health(page).get_by_role("alert")).to_contain_text("Status unavailable")
    expect(health(page).get_by_role("listitem")).to_have_count(0)
    break_checks(service, fail=False)
    health(page).get_by_role("button", name="Retry", exact=True).click()
    expect_states(page, HEALTHY)
    expect(health(page)).to_be_focused()
    expect(section(page, "Text")).to_have_accessible_name("Text Changed")
    section(page, "Text").click()
    expect(limit).to_have_value("512")


def language_voice(page: Page, language: str):
    return page.get_by_role("combobox", name=f"Voice for {language}", exact=True)


def test_a_voice_for_a_language_is_chosen_played_and_published_by_keyboard(
    channels: Page, service
) -> None:
    page = channels
    samples(page, service)
    page.reload()
    before, usual = settings(service), page.get_by_test_id("channels-voice-name")
    voices = group(page, "Voices for single languages")
    expected = page.get_by_role("combobox", name="Expected language", exact=True)
    expect(expected).to_have_value("English")
    expect(group(page, "Expected language")).to_have_accessible_description(
        re.compile("change the start language")
    )
    expect(expected.locator("option")).to_have_text(["English", "German", "French"])
    offered = {
        "English": ["Marin", "Quartz · Australian, Feminine", "Vesper · British, Masculine"],
        "German": ["Nuri · Feminine"],
        "French": ["Brise · Feminine"],
    }
    expect(voices.get_by_role("combobox")).to_have_count(len(offered))
    for language, names in offered.items():
        options = language_voice(page, language).locator("option")
        expect(options).to_have_text(["Same as otherwise", *names])
    # Before the catalog has loaded, the page names the voice by its id.
    name = usual.inner_text()
    expect(voices.get_by_role("button")).to_have_count(0)

    french = language_voice(page, "French")
    tab_to(page, expected)
    tab_to(page, french)
    page.keyboard.press("ArrowDown")
    expect(french).to_have_value("brise")
    expect(changes(voices)).to_be_visible()
    play = voices.get_by_role("button", name="Play sample of Brise", exact=True)
    page.keyboard.press("Tab")
    expect(play).to_be_focused()
    page.keyboard.press("Enter")
    page.wait_for_function("players.length === 1 && players[0].voice === 'brise'")

    german = language_voice(page, "German")
    tab_to(page, german, "Shift+Tab")
    page.keyboard.press("ArrowDown")
    expect(german).to_have_value("nuri")
    expect(voices.get_by_text("Sample unavailable", exact=True)).to_have_count(1)
    expect(voices.get_by_role("button", name="Play sample of Nuri", exact=True)).to_be_disabled()
    tab_to(page, expected, "Shift+Tab")
    page.keyboard.press("ArrowDown")
    expect(expected).to_have_value("German")
    expect(changes(group(page, "Expected language"))).to_be_visible()
    expect(usual).to_have_text(name)
    page.set_viewport_size({"width": 320, "height": 900})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    publish(page)
    published(page)
    choices = before | {
        "expectedLanguage": "German",
        "languageVoices": {"French": "brise", "German": "nuri"},
    }
    assert settings(service) == choices
    expect(changes(page)).to_have_count(0)

    # While the catalog can't be read, the page names the choices by their ids.
    status(service, "down")
    page.reload()
    expect(page.get_by_test_id("settings-read-only")).to_be_visible()
    for control, stored in ((german, "nuri"), (french, "brise"), (expected, "German")):
        expect(control).to_be_disabled()
        expect(control.locator("option:checked")).to_have_text(stored)
    status(service, "up")
    page.reload()
    page.get_by_role("slider", name="Idle timeout").press("Home")
    publish(page)
    published(page)
    assert settings(service) == choices | {"idleTimeoutSeconds": 30}

    for control, value in ((german, ""), (french, ""), (expected, "English")):
        control.select_option(value)
    publish(page)
    published(page)
    expect(changes(page)).to_have_count(0)
    assert settings(service) == before | {"idleTimeoutSeconds": 30}


def test_a_voice_that_is_no_longer_offered_is_named_until_it_is_removed(
    channels: Page, service
) -> None:
    page = channels
    # Earlier tests may have published another voice for the other languages.
    page.locator("label", has=page.get_by_role("radio", name="Marin")).click()
    voices = group(page, "Voices for single languages")
    expected = page.get_by_role("combobox", name="Expected language", exact=True)
    english, german = language_voice(page, "English"), language_voice(page, "German")
    english.select_option("vesper")
    german.select_option("nuri")
    expected.select_option("German")
    publish(page)
    published(page)
    choices = {
        "expectedLanguage": "German",
        "languageVoices": {"English": "vesper", "German": "nuri"},
    }
    before = settings(service)
    assert before.items() >= choices.items()
    notes = page.get_by_role("note", name="Warning", exact=True)
    expect(notes).to_have_count(0)

    status(service, "voices-gone")
    page.reload()
    rows = voices.get_by_role("listitem")
    for language, voice in choices["languageVoices"].items():
        # German has no voice left, and its row stays because of the choice.
        note = rows.filter(has=language_voice(page, language)).get_by_role("note")
        expect(note).to_have_text(
            f"The voice {voice} for {language} is no longer offered. "
            f"Calls that start in {language} use Marin instead."
        )
    expect(group(page, "Expected language").get_by_role("note")).to_have_text(
        "The voice catalog no longer has German. Calls still greet in German, with the voice Marin."
    )
    expect(notes).to_have_count(3)
    page.set_viewport_size({"width": 320, "height": 900})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    # The missing voices don't stand in the way of another change.
    page.get_by_role("slider", name="Idle timeout").press("End")
    page.get_by_role("slider", name="Idle timeout").press("ArrowLeft")
    publish(page)
    published(page)
    kept = settings(service)
    assert {key: kept[key] for key in choices} == choices
    assert kept["idleTimeoutSeconds"] != before.get("idleTimeoutSeconds")
    expect(notes).to_have_count(3)

    german.focus()
    page.keyboard.press("Home")
    expect(german).to_have_value("")
    expect(german).to_be_focused()
    english.select_option("")
    expected.select_option("English")
    expect(notes).to_have_count(0)
    publish(page)
    published(page)
    expect(german).to_have_count(0)
    assert not choices.keys() & settings(service).keys()


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_a_missing_general_voice_is_named_until_another_is_chosen_by_keyboard(
    channels: Page, service, theme: str
) -> None:
    page = channels
    page.locator("label", has=page.get_by_role("radio", name="Nuri")).click()
    publish(page)
    published(page)
    assert settings(service)["voice"] == "nuri"
    note = page.get_by_role("note", name="Warning", exact=True)
    expect(note).to_have_count(0)

    status(service, "voices-gone")
    use_theme(page, theme)
    expect(note).to_have_text(
        "The voice nuri is no longer offered. Calls that would use it start with Marin instead. "
        "Choose another voice."
    )
    cards = page.get_by_role("radio")
    expect(cards).to_have_count(3)
    expect(page.get_by_role("radio", checked=True)).to_have_count(0)
    for width in (320, 1280):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        above, first = note.bounding_box(), voice_card(page, "Marin").bounding_box()
        assert above and first and above["y"] + above["height"] <= first["y"]
    check_axe(page)

    # The missing voice doesn't stand in the way of another change.
    before = settings(service).get("idleTimeoutSeconds")
    page.get_by_role("slider", name="Idle timeout").press("Home")
    if before == 30:
        page.get_by_role("slider", name="Idle timeout").press("ArrowRight")
    publish(page)
    published(page)
    kept = settings(service)
    assert kept["voice"] == "nuri" and kept["idleTimeoutSeconds"] != before
    expect(note).to_have_count(1)

    marin = page.get_by_role("radio", name="Marin")
    tab_to(page, marin)
    page.keyboard.press("Space")
    expect(marin).to_be_checked()
    expect(note).to_have_count(0)
    publish(page)
    published(page)
    assert settings(service).get("voice") in (None, "marin")


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_the_introduction_is_explained_changed_and_restored_by_keyboard(
    channels: Page, service, theme: str
) -> None:
    """Feature 604: the editor chooses the words, and sees that they can't be switched off."""
    page = channels
    use_theme(page, theme)
    expect(page.get_by_role("slider", name="Idle timeout")).to_be_enabled()
    tab_to(page, section(page, "Introduction"))
    page.keyboard.press("Enter")
    setting = group(page, "Introduction as an AI")
    words = setting.get_by_role("textbox", name="Introduction as an AI")
    restore = setting.get_by_role("button", name="Restore default")
    default = setting.get_by_text("Default", exact=True)
    for text in (
        "says once at the start that Allegro is an AI. It can't be switched off.",
        "A rule for honest answers is always added",
        '"your digital assistant" in English, "Ihr digitaler Assistent" in German',
    ):
        expect(setting).to_contain_text(text)
    expect(words).to_have_value("")
    expect(words).to_have_accessible_description(re.compile("^Your own words, in one line"))
    expect(default).to_be_visible()
    check_axe(page)

    tab_to(page, words)
    page.keyboard.type("your friendly helper")
    expect(changes(setting)).to_be_visible()
    expect(default).to_have_count(0)
    before = active(service)["revisionNumber"]
    tab_to(page, page.get_by_role("button", name="Publish settings", exact=True), "Shift+Tab")
    page.keyboard.press("Enter")
    expect(words).to_have_attribute("aria-invalid", "true")
    expect(words).to_have_accessible_description(re.compile("Say clearly that it is an AI"))
    expect(words).to_have_value("your friendly helper")
    assert active(service)["revisionNumber"] == before
    check_axe(page)
    for width in (1180, 320):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        for part in (words, restore):
            box = part.bounding_box()
            assert box and box["x"] >= 0 and box["x"] + box["width"] <= width

    words.fill("your virtual concierge assistant")
    publish(page)
    published(page)
    expect(changes(page)).to_have_count(0)
    assert settings(service)["aiIntroduction"] == "your virtual concierge assistant"
    own = setting.get_by_text("Own words, in place of the defaults.")
    expect(own).to_be_visible()
    tab_to(page, restore)
    page.keyboard.press("Enter")
    expect(words).to_have_value("")
    expect(default).to_be_visible()
    expect(own).to_have_count(0)
    expect(changes(setting)).to_be_visible()
    publish(page)
    published(page)
    expect(changes(page)).to_have_count(0)
    assert "aiIntroduction" not in settings(service)


def test_one_publication_covers_the_changes_of_every_section(channels: Page, service) -> None:
    """SC-002: all eleven settings can be changed here and are published together."""
    page = channels
    texts = {
        "Voice": ("Frontend model instructions", "Voice platform rules", "Voice global prompt"),
        "Text": ("Text platform rules", "Text global prompt"),
    }

    def rewrite(name: str) -> None:
        section(page, name).click()
        for label in texts[name]:
            group(page, label).get_by_role("textbox").fill(f"Synthetic {label}")
            expect(changes(group(page, label))).to_be_visible()

    before = active(service)["revisionNumber"]
    rewrite("Voice")
    page.locator("label", has=page.get_by_role("radio", name="Vesper")).click()
    page.get_by_role("slider", name="Idle timeout").press("Home")
    page.get_by_role("switch", name="Quiet update on delegation").click()
    rewrite("Text")
    page.get_by_label("Reply length limit (tokens)", exact=True).fill("512")
    section(page, "Handovers").click()
    page.get_by_role("switch", name="Announce agent changes").click()
    section(page, "Introduction").click()
    page.get_by_role("textbox", name="Introduction as an AI").fill("your chatbot")
    for name in ("Voice", "Text", "Handovers", "Introduction"):
        expect(section(page, name)).to_have_accessible_name(f"{name} Changed")
    publish(page)
    page.get_by_role("alertdialog").get_by_role("button", name="Publish anyway").click()
    published(page)
    assert active(service)["revisionNumber"] == before + 1
    assert settings(service) == {
        "voice": "vesper",
        "idleTimeoutSeconds": 30,
        "quietHandover": False,
        "voiceInstructions": "Synthetic Frontend model instructions",
        "voicePlatformRules": "Synthetic Voice platform rules",
        "voiceGlobalPrompt": "Synthetic Voice global prompt",
        "maxOutputTokens": 512,
        "textPlatformRules": "Synthetic Text platform rules",
        "textGlobalPrompt": "Synthetic Text global prompt",
        "announceAgentChanges": True,
        "aiIntroduction": "your chatbot",
    }
    expect(changes(page)).to_have_count(0)


def test_refusals_open_their_section_and_conflicts_keep_the_edits(channels: Page, service) -> None:
    page = channels
    section(page, "Text").click()
    limit = page.get_by_label("Reply length limit (tokens)", exact=True)
    limit.fill("5000")
    section(page, "Service").click()
    expect_states(page, HEALTHY)
    before = active(service)["revisionNumber"]
    publish(page)
    expect(section(page, "Text")).to_have_attribute("aria-current", "true")
    expect(page.get_by_role("alert")).to_contain_text("Not published.")
    expect(limit).to_have_value("5000")
    expect(limit).to_have_accessible_description("Integer, 1 to 1024.")
    assert active(service)["revisionNumber"] == before

    limit.fill("700")
    with client(service, next(service["unused"])) as api:
        current = api.get("/v2/configuration")
        graph = current.json()
        graph["communities"][0]["routingDescription"] += " Published elsewhere."
        api.put(
            "/v2/configuration",
            json={key: graph[key] for key in graph if key in PUBLISHED_FIELDS},
            headers={
                "If-Match": current.headers["ETag"],
                "X-CSRF-Token": api.get("/auth/session").json()["csrf"],
                "Origin": service["ui"],
            },
        ).raise_for_status()
    publish(page)
    conflict = page.get_by_test_id("settings-conflict")
    expect(conflict).to_be_visible()
    conflict.get_by_role("button", name="Reload").click()
    expect(conflict).to_have_count(0)
    expect(limit).to_have_value("700")
    publish(page)
    published(page)
    assert settings(service)["maxOutputTokens"] == 700


def store(host: dict, **brand: object) -> None:
    """Publish with these settings, as another editor would."""
    with client(host, next(host["unused"])) as api:
        current = api.get("/v2/configuration")
        graph = {key: value for key, value in current.json().items() if key in PUBLISHED_FIELDS}
        graph["conversationSettings"] = (graph.get("conversationSettings") or {}) | brand
        headers = {
            "If-Match": current.headers["ETag"],
            "X-CSRF-Token": api.get("/auth/session").json()["csrf"],
            "Origin": host["ui"],
        }
        api.put("/v2/configuration", json=graph, headers=headers).raise_for_status()


def words(count: int) -> list[dict]:
    return [{"word": f"Nuvia {n}", "sayAs": "NOO-vee-ah"} for n in range(1, count + 1)]


def test_words_are_added_changed_and_removed_by_keyboard(channels: Page, service) -> None:
    page = channels
    card = group(page, "Pronunciation")
    add = card.get_by_role("button", name="Add a word", exact=True)
    expect(card.get_by_role("status")).to_have_text("0 of 50 words")
    tab_to(page, add)
    page.keyboard.press("Enter")
    expect(card.get_by_role("textbox", name="Word 1", exact=True)).to_be_focused()
    page.keyboard.type("Nuvia")
    page.keyboard.press("Tab")
    expect(card.get_by_role("textbox", name="How to say Nuvia", exact=True)).to_be_focused()
    page.keyboard.type("NOO-vee-ah")
    page.keyboard.press("Tab")
    language = card.get_by_role("combobox", name="Language for Nuvia", exact=True)
    expect(language).to_be_focused()
    page.keyboard.type("German")
    expect(language).to_have_value("German")
    tab_to(page, add)
    page.keyboard.press("Enter")
    expect(card.get_by_role("textbox", name="Word 2", exact=True)).to_be_focused()
    page.keyboard.type("Brisa")
    expect(changes(card)).to_be_visible()

    # Half an entry is refused with its number, and the page keeps everything.
    publish(page)
    expect(card).to_contain_text("ntry 2")
    expect(card.get_by_role("textbox", name="How to say Nuvia")).to_have_value("NOO-vee-ah")
    expect(card.get_by_role("textbox", name="Word 2", exact=True)).to_have_value("Brisa")
    assert not settings(service).get("pronunciations")

    remove = card.get_by_role("button", name="Remove Brisa", exact=True)
    tab_to(page, remove)
    page.keyboard.press("Enter")
    expect(add).to_be_focused()
    expect(card.get_by_role("status")).to_have_text("1 of 50 words")
    # An empty row is no entry.
    page.keyboard.press("Enter")
    expect(card.get_by_role("textbox", name="Word 2", exact=True)).to_be_focused()
    publish(page)
    published(page)
    expect(card.get_by_role("textbox", name=re.compile("^Word"))).to_have_count(1)
    expect(changes(card)).to_have_count(0)
    assert settings(service)["pronunciations"] == [
        {"word": "Nuvia", "sayAs": "NOO-vee-ah", "language": "German"}
    ]


def test_an_example_of_the_style_is_chosen_changed_and_published(channels: Page, service) -> None:
    page = channels
    style = page.get_by_role("textbox", name="How the brand speaks", exact=True)
    examples = page.get_by_role("group", name="Examples").get_by_role("button")
    expect(examples).to_have_text(list(STYLE_EXAMPLES))
    for number, text in enumerate(STYLE_EXAMPLES):
        examples.nth(number).click()
        expect(style).to_have_value(text)
        expect(page.get_by_text(f"{len(text)} of 300 characters", exact=True)).to_be_visible()
    tab_to(page, style, "Shift+Tab")
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("Warm and brief.")
    expect(page.get_by_text("15 of 300 characters", exact=True)).to_be_visible()
    check_axe(page)
    publish(page)
    published(page)
    expect(style).to_have_value("Warm and brief.")
    assert settings(service)["speakingStyle"] == "Warm and brief."


@pytest.mark.parametrize("refused", ["x" * 301, " ".join(("Bearer", "a1B2c3D4" * 4))])
def test_a_refused_style_has_one_sentence_under_the_field(
    channels: Page, service, refused: str
) -> None:
    page = channels
    before = settings(service).get("speakingStyle")
    style = page.get_by_role("textbox", name="How the brand speaks", exact=True)
    style.fill(refused)
    expect(page.get_by_text(f"{len(refused)} of 300 characters", exact=True)).to_be_visible()
    publish(page)
    expect(style).to_have_attribute("aria-invalid", "true")
    sentence = style.evaluate(
        """node => node.getAttribute("aria-describedby").split(" ")
            .map(id => document.getElementById(id)).filter(node => node?.matches(".allegro-error"))
            .map(node => node.textContent).join("|")"""
    )
    assert sentence.count(".") >= 1 and "|" not in sentence and refused not in sentence
    expect(style).to_have_value(refused)
    assert settings(service).get("speakingStyle") == before


def test_a_full_list_takes_no_more_words_until_one_is_removed(browser: Browser, service) -> None:
    store(service, pronunciations=words(50))
    context, page = open_page(browser, service, next(service["unused"]), "/channels")
    try:
        card = group(page, "Pronunciation")
        add = card.get_by_role("button", name="Add a word", exact=True)
        expect(card.get_by_role("status")).to_have_text("50 of 50 words")
        expect(add).to_be_disabled()
        card.get_by_role("button", name="Remove Nuvia 50", exact=True).focus()
        page.keyboard.press("Enter")
        expect(card.get_by_role("status")).to_have_text("49 of 50 words")
        expect(add).to_be_focused()
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_the_words_are_readable_and_fit_in_both_themes(
    browser: Browser, service, theme: str
) -> None:
    store(service, pronunciations=words(2))
    context, page = open_page(browser, service, next(service["unused"]), "/channels")
    try:
        use_theme(page, theme)
        card = group(page, "Pronunciation")
        expect(card.get_by_role("status")).to_have_text("2 of 50 words")
        check_axe(page)
        for width in (1280, 320):
            page.set_viewport_size({"width": width, "height": 900})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
            edge = card.bounding_box()
            for control in card.locator("input, select, button").all():
                box = control.bounding_box()
                assert box["width"] >= 24 and box["x"] >= edge["x"], (width, box)
                assert box["x"] + box["width"] <= edge["x"] + edge["width"] + 1, (width, box)
            # An example wraps in its button. Otherwise it is cut off and repeated below.
            examples = page.get_by_role("group", name="Examples")
            expect(examples).to_have_text("".join(STYLE_EXAMPLES))
            for example in examples.get_by_role("button").all():
                assert example.evaluate("node => node.scrollWidth <= node.clientWidth"), width
                assert example.evaluate("node => node.scrollHeight <= node.clientHeight"), width
    finally:
        context.close()


def test_unreachable_service_makes_every_section_read_only(browser: Browser, service) -> None:
    store(service, pronunciations=words(1), speakingStyle=STYLE_EXAMPLES[0])
    status(service, "down")
    context, page = open_page(browser, service, next(service["unused"]), "/channels")
    try:
        expect(page.get_by_test_id("settings-read-only")).to_contain_text("read-only")
        expect(page.get_by_role("button", name="Publish settings", exact=True)).to_be_disabled()
        expect(page.get_by_role("radio")).to_have_count(0)
        expect(page.get_by_role("switch", name="Quiet update on delegation")).to_be_disabled()
        rules = group(page, "Voice platform rules").get_by_role("textbox")
        expect(rules).not_to_be_editable()
        card = group(page, "Pronunciation")
        expect(card.get_by_role("textbox", name="How to say Nuvia 1")).not_to_be_editable()
        for control in card.locator("select, button").all():
            expect(control).to_be_disabled()
        style = page.get_by_role("textbox", name="How the brand speaks", exact=True)
        expect(style).to_have_value(STYLE_EXAMPLES[0])
        expect(style).not_to_be_editable()
        for control in page.get_by_role("group", name="Examples").get_by_role("button").all():
            expect(control).to_be_disabled()
        section(page, "Text").click()
        limit = page.get_by_label("Reply length limit (tokens)", exact=True)
        expect(limit).not_to_be_editable()
        section(page, "Service").click()
        expect_states(page, ["Unreachable", "Not checked", "Not checked"])
        expect(health(page).locator("dt")).to_have_text(["Checked", "Last success"])
        expect(changes(page)).to_have_count(0)
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_every_section_is_readable_and_fits_in_both_themes(channels: Page, theme: str) -> None:
    """SC-003: marks and the selected card stand out, and nothing scrolls sideways."""
    page = channels
    use_theme(page, theme)
    brise = page.get_by_role("radio", name="Brise")
    card = page.locator(".allegro-voice", has=brise)
    page.locator("label", has=brise).click()
    expect(brise).to_be_checked()
    mark = changes(group(page, "Voice"))
    expect(mark).to_be_visible()
    page.wait_for_function(
        """() => document.getAnimations().every(animation => animation.playState !== "running"
            || animation.effect.getComputedTiming().endTime === Infinity)""",
        timeout=EXPECT_TIMEOUT_MS,
    )
    assert contrast(*mark.evaluate(PAINTED, "color")) >= 4.5
    assert contrast(*card.evaluate(PAINTED, "borderTopColor")) >= 3
    for width in (1180, 360):
        page.set_viewport_size({"width": width, "height": 900})
        for name in ("Voice", "Text", "Handovers", "Introduction", "Service"):
            section(page, name).click()
            expect(section(page, name)).to_have_attribute("aria-current", "true")
            if name == "Service":
                expect_states(page, HEALTHY)
                label = health(page).locator("dt").first
                assert contrast(*label.evaluate(PAINTED, "color")) >= 4.5
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
                name,
                width,
            )


@pytest.fixture(scope="module")
def drafts_host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=USERS[:1],
        mode="local",
        shell_v2=DISPLAY,
        synthetic_drafts=True,
    ) as host:
        yield host


def test_a_draft_whose_new_voice_is_gone_opens_and_works_after_another_choice(
    browser: Browser, drafts_host
) -> None:
    context, page = open_page(browser, drafts_host, USERS[0], "/channels")
    try:

        def save(page, voice):
            page.locator("label", has=page.get_by_role("radio", name=voice)).click()
            page.get_by_role("button", name="Save draft").click()
            expect(page.get_by_test_id("settings-status")).to_have_text("Draft saved")

        def publishing():
            overview = context.new_page()
            overview.goto(drafts_host["ui"] + "/")
            overview.get_by_role("button", name="Review and publish").click()
            card = overview.get_by_role("region", name="Ready to publish?", exact=True)
            return card.get_by_role("button", name=re.compile("^Publish R"))

        save(page, "Nuri")
        status(drafts_host, "voices-gone")
        # A new tab has no settings yet, so it reads the draft.
        page = context.new_page()
        page.goto(drafts_host["ui"] + "/channels")
        note = page.get_by_role("note", name="Warning", exact=True)
        expect(note).to_contain_text("The voice nuri is no longer offered.")
        expect(page.get_by_role("radio")).to_have_count(3)
        expect(publishing()).to_be_disabled()

        save(page, "Quartz")
        expect(note).to_have_count(0)
        expect(publishing()).to_be_enabled()
    finally:
        context.close()
