"""The Simulated callers page in a real browser: a tester reads, an editor changes callers."""

import io
import re
import wave

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from tests.browser.test_display import _check_visual_contrast
from tests.browser.test_judges import check_accessible, reach
from tests.browser.test_releases import DISPLAY, client

pytestmark = pytest.mark.browser

USER = "releases-one"
LOST_CARD = f"caller-{1:032x}"
# Counts the pieces of sound that a page plays.
PLAYED = """() => {
    const start = AudioBufferSourceNode.prototype.start;
    window.played = 0;
    AudioBufferSourceNode.prototype.start = function (...when) {
        window.played += this.buffer.getChannelData(0).some((value) => value > 0);
        return start.apply(this, when);
    };
}"""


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


def check_formatted(message: Locator) -> None:
    """The formatted answer of `editor_app.py`: real elements, and nothing that loads by itself."""
    expect(message.locator("strong", has_text="December invoice number")).to_have_count(1)
    expect(message.get_by_role("listitem")).to_have_count(2)
    links = message.get_by_role("link")
    expect(links).to_have_text(["portal", "Sample"])
    expect(links.last).to_have_attribute("rel", "noopener noreferrer")
    expect(message).to_contain_text("old one")
    expect(message).to_contain_text("<b>Not bold</b>")
    expect(message.locator("img")).to_have_count(0)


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
        expect(page.get_by_role("button", name="Add the attack set")).to_have_count(0)
        expect(page.get_by_text("The attack set adds")).to_have_count(0)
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


def test_an_editor_saves_and_never_loses_typed_text_without_a_question(
    browser: Browser, callers_host
):
    prepare(callers_host, "callers/some")
    context, page = open_callers(browser, callers_host, link=LOST_CARD)
    page.on("dialog", lambda dialog: dialog.dismiss())
    try:
        text = page.get_by_role("textbox", name="Instructions", exact=True)
        mood = page.get_by_role("combobox", name="Mood", exact=True)
        save = page.get_by_role("button", name="Save", exact=True)
        expect(text).to_have_value("You lost your card. Ask for a new one.")
        expect(save).to_be_disabled()
        text.fill("Ask twice for a new card.")
        mood.fill("")
        expect(editor(page)).to_contain_text("This can't be empty.")
        expect(save).to_be_disabled()
        mood.fill("Somewhat tired")
        background = page.get_by_role("combobox", name="Background", exact=True)
        sounds = "Only these add a sound to a voice call: Train, light noise; Street; Busy office."
        expect(background).to_have_accessible_description(sounds)
        accent = page.get_by_role("combobox", name="Language and accent", exact=True)
        assert accent.bounding_box()["y"] == background.bounding_box()["y"]
        background.fill("")
        expect(background).to_have_accessible_description(f"{sounds} This can't be empty.")
        background.fill("Street")
        page.get_by_role("button", name="Add criterion").click()
        criteria = page.get_by_role("list", name="Success criteria").get_by_role("textbox")
        expect(criteria).to_have_count(2)
        expect(criteria.last).to_be_focused()
        criteria.last.fill("The caller says goodbye.")
        page.get_by_role("button", name="Remove criterion 1").click()
        expect(criteria).to_have_count(1)
        expect(criteria).to_have_value("The caller says goodbye.")
        expect(criteria).to_be_focused()
        judge = page.get_by_role("group", name="Scored by").get_by_role(
            "button", name="Correct handover"
        )
        judge.click()
        expect(judge).to_have_attribute("aria-pressed", "true")
        check_accessible(page)
        save.click()
        stored = page.get_by_role("status").filter(has_text="Version 2 of Made-up lost card")
        expect(stored).to_be_visible()
        page.reload()
        expect(mood).to_have_value("Somewhat tired")
        expect(criteria).to_have_value("The caller says goodbye.")
        expect(judge).to_have_attribute("aria-pressed", "true")

        text.fill("My own words.")
        expect(page.get_by_text("Unsaved changes", exact=True)).to_be_visible()
        prepare(callers_host, "callers/change")
        save.click()
        refusal = editor(page).get_by_role("alert")
        expect(refusal).to_contain_text("changed in the meantime")
        expect(text).to_have_value("My own words.")

        with page.expect_event("dialog"):
            page.get_by_test_id("nav-studio").click()
        expect(text).to_have_value("My own words.")
        question = page.get_by_role("alertdialog")
        hotel = rows(page).filter(has_text="Booked hotel")
        hotel.click()
        question.get_by_role("button", name="Keep editing").click()
        expect(hotel).to_be_focused()
        expect(text).to_have_value("My own words.")
        refusal.get_by_role("button", name="Load current version").click()
        question.get_by_role("button", name="Discard changes").click()
        expect(text).to_have_value("Ask twice for a new card.")
        expect(editor(page)).to_contain_text("Version 3")
    finally:
        context.close()


@pytest.mark.parametrize(("theme", "width"), [("light", 1280), ("light", 320), ("dark", 320)])
def test_an_editor_adds_changes_and_archives_a_caller_with_the_keyboard_only(
    browser: Browser, callers_host, theme, width
):
    prepare(callers_host, "callers/empty")
    context, page = open_callers(
        browser, callers_host, color_scheme=theme, viewport={"width": width, "height": 800}
    )

    def button(name: str) -> Locator:
        return page.get_by_role("button", name=name, exact=True)

    def write(role, name: str, text: str) -> None:
        reach(page, page.get_by_role(role, name=name, exact=True))
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.type(text)

    def check() -> None:
        # A message and the top bar can cover a part of the page.
        expect(page.locator(".allegro-toast")).to_have_count(0, timeout=10_000)
        page.evaluate("scrollTo(0, 0)")
        check_accessible(page)
        _check_visual_contrast(page.locator("#caller-content"))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    try:
        expect(page.get_by_text("No simulated callers yet", exact=True)).to_be_visible()
        check()
        reach(page, button("New caller")).press("Enter")
        heading = editor(page).get_by_role("heading", level=2)
        expect(heading).to_have_text("New simulated caller")
        expect(button("New caller")).to_be_focused()
        write("textbox", "Name", "Made-up refund")
        expect(editor(page)).to_contain_text("This can't be empty.")
        check()
        write("textbox", "Summary", "Wants the money back")
        write("textbox", "Instructions", "Ask for a refund. Stay polite.")
        write("combobox", "Mood", "Impatient")
        language = page.get_by_role("combobox", name="Expected language", exact=True)
        expect(language.get_by_role("option", name="German", exact=True)).to_be_attached()
        reach(page, language)
        page.keyboard.type("German")
        expect(language).to_have_value("German")
        reach(page, button("One minute more")).press("Enter")
        write("textbox", "Criterion 1", "The refund is confirmed.")
        reach(page, button("Save")).press("Enter")
        expect(editor(page)).to_contain_text("Text · Version 1")
        expect(heading).to_have_text("Made-up refund")
        expect(rows(page)).to_have_count(1)
        badge = page.get_by_test_id("nav-callers").locator(".allegro-badge")
        expect(badge).to_have_text("1")
        check()
        page.reload()
        expect(language).to_have_value("German")

        judges = page.get_by_role("group", name="Scored by")
        reach(page, judges.get_by_role("button", name="Task success"))
        page.keyboard.press("Space")
        reach(page, button("Save")).press("Enter")
        expect(editor(page)).to_contain_text("Text · Version 2")

        more = reach(page, button("More for this caller"))
        question = page.get_by_role("alertdialog", name="Archive Made-up refund?")
        for keep in (True, False):
            page.keyboard.press("Enter")
            expect(page.get_by_role("menuitem", name="Archive")).to_be_focused()
            page.keyboard.press("Enter")
            expect(question).to_be_visible()
            if keep:
                page.keyboard.press("Escape")
                expect(more).to_be_focused()
        reach(page, question.get_by_role("button", name="Archive caller")).press("Enter")
        expect(page.get_by_text("No simulated callers yet", exact=True)).to_be_visible()
        expect(button("New caller")).to_be_focused()
        expect(badge).to_have_text("0")
        check()
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_an_editor_adds_the_attack_set_by_keyboard(browser: Browser, callers_host, theme):
    prepare(callers_host, "callers/some")
    look = {"color_scheme": theme, "viewport": {"width": 320, "height": 800}}
    context, page = open_callers(browser, callers_host, link=LOST_CARD, **look)
    page.on("dialog", lambda dialog: dialog.accept())
    try:
        add = page.get_by_role("button", name="Add the attack set", exact=True)
        text = page.get_by_role("textbox", name="Instructions", exact=True)
        expect(rows(page)).to_have_count(2)
        expect(page.get_by_text("12 test cases, 6 simulated callers")).to_be_visible()

        prepare(callers_host, "fault?path=/v1/status&fail=true")
        reach(page, add)
        page.keyboard.press("Enter")
        warning = page.get_by_role("alert").filter(has_text="The attack set wasn't added.")
        expect(warning).to_contain_text("The name of the text model can't be read right now.")
        expect(add).to_be_focused()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        check_accessible(page)
        prepare(callers_host, "fault?path=/v1/status")
        page.reload()
        expect(rows(page)).to_have_count(2)
        expect(warning).to_have_count(0)

        text.fill("Ask twice for a new card.")
        reach(page, add)
        # The second press comes before the page can know about the first one.
        page.keyboard.press("Enter")
        page.keyboard.press("Space")
        status = page.get_by_role("status")
        expect(status.filter(has_text="8 entries of the attack set added.")).to_be_visible()
        expect(rows(page)).to_have_count(8)
        expect(add).to_be_focused()
        expect(text).to_have_value("Ask twice for a new card.")
        # Colours are lighter while the message appears.
        page.locator(".allegro-toast").evaluate(
            "el => Promise.all(el.getAnimations().map(animation => animation.finished))"
        )
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        check_accessible(page)

        page.reload()
        reach(page, add)
        page.keyboard.press("Space")
        expect(status.filter(has_text="The attack set is already here.")).to_be_visible()
        expect(rows(page)).to_have_count(8)
    finally:
        prepare(callers_host, "fault?path=/v1/status")
        context.close()


def test_a_new_caller_can_be_tried_without_a_reload(browser: Browser, callers_host):
    prepare(callers_host, "callers/some")
    context, page = open_callers(browser, callers_host, link=LOST_CARD)
    panel = page.get_by_role("region", name="Last conversation", exact=True)
    run = page.get_by_role("region", name="Run", exact=True)
    start = panel.get_by_role("button", name="Try one call", exact=True)
    nothing_yet = "This caller has had no conversation yet."
    try:
        expect(panel).to_contain_text(nothing_yet)
        expect(run).to_contain_text("1 text caller, 3 conversations")
        page.get_by_role("button", name="New caller", exact=True).click()
        expect(editor(page).get_by_role("heading", level=2)).to_have_text("New simulated caller")
        expect(panel.get_by_role("status")).to_have_text(nothing_yet)
        for role, name, text in (
            ("textbox", "Name", "Made-up refund"),
            ("textbox", "Summary", "Wants the money back"),
            ("textbox", "Instructions", "Ask for a refund."),
            ("combobox", "Mood", "Impatient"),
            ("textbox", "Criterion 1", "The refund is confirmed."),
        ):
            page.get_by_role(role, name=name, exact=True).fill(text)
        page.get_by_role("button", name="Save", exact=True).click()
        expect(editor(page)).to_contain_text("Text · Version 1")
        expect(run).to_contain_text("2 text callers, 6 conversations")
        start.click()
        expect(panel.get_by_role("log").get_by_role("listitem")).to_have_count(1)

        rows(page).filter(has_text="Booked hotel").click()
        expect(editor(page).get_by_role("heading", level=2)).to_have_text("Booked hotel")
        expect(panel.get_by_role("status")).to_have_text(nothing_yet)
    finally:
        context.close()


@pytest.mark.parametrize(("theme", "width"), [("light", 1440), ("dark", 320)])
def test_an_editor_tries_a_caller_with_the_keyboard_and_a_tester_reads_it(
    browser: Browser, callers_host, theme, width
):
    prepare(callers_host, "callers/some")
    hotel = f"caller-{2:032x}"
    look = {"color_scheme": theme, "viewport": {"width": width, "height": 900}}
    context, page = open_callers(browser, callers_host, link=hotel, **look)

    def panel(page: Page) -> Locator:
        return page.get_by_role("region", name="Last conversation", exact=True)

    def button(name: str) -> Locator:
        return panel(page).get_by_role("button", name=name, exact=True)

    def check(page: Page) -> None:
        page.evaluate("scrollTo(0, 0)")
        check_accessible(page)
        _check_visual_contrast(page.locator("#caller-content"))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    try:
        log = panel(page).get_by_role("log", name="Messages")
        messages = log.locator("> ol > li")
        expect(panel(page)).to_contain_text("This caller has had no conversation yet.")
        prepare(callers_host, "tries/busy")
        reach(page, button("Try one call")).press("Enter")
        refusal = panel(page).get_by_role("alert")
        expect(refusal).to_have_text("All test slots are in use. Try again in a minute.")
        expect(button("Try again")).to_be_focused()
        check(page)

        prepare(callers_host, "tries/free")
        page.keyboard.press("Enter")
        expect(messages).to_have_count(1)
        expect(button("End conversation")).to_be_focused()
        expect(refusal).to_be_empty()
        expect(log).to_have_attribute("aria-live", "polite")
        for number, speaker in enumerate(("caller", "agent", "caller", "agent", "formatted"), 2):
            prepare(callers_host, f"tries/{speaker}")
            expect(messages).to_have_count(number)
        expect(messages.nth(1)).to_contain_text("Caller")
        expect(messages.nth(2)).to_contain_text("Made-up reception")
        expect(panel(page)).to_contain_text("Made-up reception is answering")
        check_formatted(messages.last)
        log.scroll_into_view_if_needed()
        expect(messages.last).to_be_in_viewport()
        check(page)

        page.reload()
        expect(messages).to_have_count(6)
        prepare(callers_host, "tries/caller")
        expect(messages).to_have_count(7)
        reach(page, button("End conversation")).press("Enter")
        ended = "An editor ended the conversation."
        expect(panel(page).get_by_role("status")).to_have_text(ended)
        expect(button("Try one call")).to_be_focused()
        facts = ["Caller", "Live version", "Started"]
        expect(panel(page).get_by_role("term")).to_have_text([*facts, "Started by"])

        reading, tester = open_callers(browser, callers_host, roles="tester", link=hotel, **look)
        expect(panel(tester).get_by_role("status")).to_have_text(ended)
        expect(panel(tester).get_by_role("log").locator("> ol > li")).to_have_count(7)
        expect(panel(tester).get_by_role("term")).to_have_text(facts)
        expect(panel(tester).get_by_role("log")).to_have_attribute("aria-live", "off")
        expect(panel(tester).get_by_role("button")).to_have_count(0)
        check(tester)
        reading.close()

        page.goto(callers_host["ui"] + "/callers?caller=" + LOST_CARD)
        kept = panel(page).get_by_text("Only the transcript is kept.", exact=True)
        expect(kept).to_be_visible()
        reach(page, button("Try one call")).press("Enter")
        expect(button("End call")).to_be_focused()
        speaking = "The caller and Allegro are speaking with each other."
        expect(panel(page).get_by_role("status")).to_have_text(speaking)
        prepare(callers_host, "tries/caller")
        expect(messages).to_have_count(2)
        listen = panel(page).get_by_role("switch", name="Listen in", exact=True)
        expect(listen).not_to_be_checked()
        expect(log).to_have_attribute("aria-live", "polite")
        prepare(callers_host, "tries/elsewhere")
        page.keyboard.press("Tab")
        expect(listen).to_be_focused()
        page.keyboard.press("Space")
        expect(refusal.filter(has_text="Listening isn't possible.")).to_be_visible()
        expect(listen).not_to_be_checked()
        check(page)
        prepare(callers_host, "tries/here")
        page.evaluate(PLAYED)
        listen.press("Space")
        expect(listen).to_be_checked()
        expect(log).to_have_attribute("aria-live", "off")
        expect(refusal.filter(has_text="Listening")).to_have_count(0)
        page.wait_for_function("window.played > 5")
        check(page)
        listen.press("Space")
        expect(listen).not_to_be_checked()
        expect(log).to_have_attribute("aria-live", "polite")
        listen.press("Space")
        expect(listen).to_be_checked()
        reach(page, button("End call")).press("Enter")
        expect(panel(page).get_by_role("status")).to_have_text(ended)
        expect(button("Try one call")).to_be_focused()
        expect(kept).to_have_count(0)
        expect(panel(page).get_by_text("This call wasn't recorded.", exact=True)).to_be_visible()
        expect(listen).not_to_be_checked()
        expect(listen).to_be_disabled()
    finally:
        context.close()


def stored_recordings(page: Page) -> dict:
    """Answer the page in place of the storage of recordings, at first with none."""
    answers = {"status": 404, "json": {"code": "not_found"}}

    def answer(route):
        if "/audio" not in route.request.url:
            return route.fulfill(**answers)
        sound = io.BytesIO()
        with wave.open(sound, "wb") as clip:
            clip.setparams((1, 2, 24000, 0, "NONE", ""))
            clip.writeframes(bytes(48000 * 65))
        # Like the server, in ranges: without them, a player can't jump.
        whole = sound.getvalue()
        first = int(re.match(r"bytes=(\d+)-", route.request.headers["range"])[1])
        headers = {
            "content-type": "audio/wav",
            "accept-ranges": "bytes",
            "content-range": f"bytes {first}-{len(whole) - 1}/{len(whole)}",
        }
        return route.fulfill(status=206, body=whole[first:], headers=headers)

    page.route("**/v1/recordings/**", answer)
    return answers


def recorded_call(browser: Browser, host: dict, **look):
    """The page of a voice caller, with `answers` in place of the storage of recordings."""
    prepare(host, "callers/some")
    prepare(host, "tries/recordable")
    context, page = open_callers(browser, host, link=LOST_CARD, **look)
    answers = stored_recordings(page)
    return context, page, page.get_by_role("region", name="Last conversation", exact=True), answers


LAST_WORDS = "The caller's last words before hanging up aren't in the recording."


def peaks(answers: dict, length: int = 65000, state: str = "complete") -> None:
    answers.clear()
    answers.update(status=200, json={"durationMs": length, "state": state})


@pytest.mark.parametrize(("theme", "width"), [("light", 1440), ("dark", 320)])
def test_an_editor_records_a_call_and_plays_it_with_the_keyboard(
    browser: Browser, callers_host, theme, width
):
    look = {"color_scheme": theme, "viewport": {"width": width, "height": 900}}
    context, page, panel, answers = recorded_call(browser, callers_host, **look)

    def check() -> None:
        page.evaluate("scrollTo(0, 0)")
        check_accessible(page)
        _check_visual_contrast(page.locator("#caller-content"))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    try:
        choice = panel.get_by_role("checkbox", name="Record the calls", exact=True)
        only_text = panel.get_by_text("Only the transcript is kept.", exact=True)
        expect(choice).not_to_be_checked()
        expect(choice).to_have_accessible_description("The recordings are deleted after 30 days.")
        expect(only_text).to_be_visible()
        reach(page, choice).press("Space")
        expect(choice).to_be_checked()
        expect(only_text).to_have_count(0)
        check()
        page.keyboard.press("Tab")
        expect(panel.get_by_role("button", name="Try one call", exact=True)).to_be_focused()
        page.keyboard.press("Enter")
        end = panel.get_by_role("button", name="End call", exact=True)
        expect(end).to_be_focused()
        expect(choice).to_have_count(0)
        expect(only_text).to_have_count(0)
        end.press("Enter")

        part = panel.get_by_role("group", name="Recording", exact=True)
        expect(part.locator("p[aria-live]")).to_have_text("The recording is being stored.")
        peaks(answers)
        player = part.locator("audio")
        expect(player).to_be_visible()
        expect(part.locator("p[aria-live]")).to_be_empty()
        expect(player).to_have_accessible_name(re.compile("Recording of .+"))
        # The choice was for one call only.
        expect(choice).not_to_be_checked()
        check()
        reach(page, player).press("Space")
        page.wait_for_function("document.querySelector('.caller-recording audio').currentTime > 0")
        player.press("Space")
        expect(player).to_have_js_property("paused", True)
        player.evaluate("audio => { audio.currentTime = 40; }")
        page.wait_for_function(
            "(audio => !audio.seeking && audio.currentTime === 40)"
            "(document.querySelector('.caller-recording audio'))"
        )
        # A second player stops the first one.
        page.evaluate("""() => {
            const first = document.querySelector(".caller-recording");
            const second = first.cloneNode(true);
            second.id = "second";
            document.body.append(second);
            return second.querySelector("audio").play();
        }""")
        expect(page.locator("#second audio")).to_have_js_property("paused", False)
        player.evaluate("audio => audio.play()")
        expect(page.locator("#second audio")).to_have_js_property("paused", True)
        expect(player).to_have_js_property("paused", False)
    finally:
        context.close()


def erasures(page: Page, *answers: int) -> list[dict]:
    """Answer each request to delete; the last answer stays. Returns what the page sent."""
    left, sent = list(answers), []

    def answer(route):
        request = route.request
        sent.append({"method": request.method, "token": request.headers.get("x-csrf-token")})
        status = left.pop(0) if len(left) > 1 else left[0]
        route.fulfill(status=status, **({"json": {}} if status > 299 else {}))

    page.unroute("**/v1/recordings/runs/" + "a" * 32)
    page.route("**/v1/recordings/runs/" + "a" * 32, answer)
    return sent


def test_the_starter_deletes_the_recordings_and_hears_what_happened(browser: Browser, callers_host):
    context, page, panel, answers = recorded_call(browser, callers_host)
    page.clock.install()
    offered = panel.get_by_role("button", name="Delete recordings", exact=True)
    again = panel.get_by_role("button", name="Try again", exact=True)
    question = page.get_by_role("dialog", name="Delete the recordings?")
    says = panel.locator(".caller-recording > p[aria-live]").last
    part = panel.get_by_role("group", name="Recording", exact=True)

    def confirm(button: Locator) -> None:
        reach(page, button).press("Enter")
        expect(question).to_contain_text("You can't undo this.")
        yes = question.get_by_role("button", name="Delete recordings", exact=True)
        reach(page, yes).press("Enter")
        expect(question).to_have_count(0)

    try:
        choice = panel.get_by_role("checkbox", name="Record the calls", exact=True)
        choice.click()
        expect(choice).to_be_checked()
        panel.get_by_role("button", name="Try one call", exact=True).click()
        end = panel.get_by_role("button", name="End call", exact=True)
        expect(end).to_be_visible()
        expect(offered).to_have_count(0)
        end.click()
        peaks(answers)
        expect(part.locator("audio")).to_be_visible()

        # Nothing is sent until the question is answered, and the focus comes back.
        sent = erasures(page, 503)
        for close in ("Escape", "Enter"):
            reach(page, offered).press("Enter")
            expect(question).to_be_visible()
            check_accessible(page)
            cancel = question.get_by_role("button", name="Cancel", exact=True)
            expect(cancel).to_be_focused()
            page.keyboard.press(close)
            expect(question).to_have_count(0)
            expect(offered).to_be_focused()
        assert sent == []

        failed = "The recordings couldn't be deleted."
        partly = "Not all recordings are deleted yet."
        storing = "The recordings are still being stored. Try again in a minute."
        nothing = "There are no recordings left that you can delete."
        for statuses, sentence, button in (
            ((503,), failed, again),
            ((403,), failed, again),
            ((409,), storing, offered),
            ((404,), nothing, offered),
            ((202,), partly, again),
            ((202, 202, 204), "The recordings were deleted.", offered),
        ):
            page.reload()
            expect(part.locator("audio")).to_be_visible()
            expect(says).to_be_empty()
            sent = erasures(page, *statuses)
            if statuses == (202,):
                # Something is left, so it isn't deleted yet and the page asks again by itself.
                with page.expect_response(lambda _, seen=sent: len(seen) > 1):
                    confirm(offered)
                expect(says).to_have_text("Deleting…")
                expect(offered).to_have_attribute("aria-disabled", "true")
                page.keyboard.press("Enter")
                expect(question).to_have_count(0)
                # It gives up after two minutes.
                for _ in range(180):
                    if says.inner_text() != "Deleting…":
                        break
                    page.clock.run_for(1000)
            else:
                confirm(offered)
            expect(says).to_have_text(sentence)
            expect(button).to_be_focused()
            done = sentence == nothing or statuses[-1] == 204
            expect(button).to_have_attribute("aria-disabled", str(done).lower())
            check_accessible(page)
            token = sent[0]["token"]
            assert token and {one["method"] for one in sent} == {"DELETE"}
            assert len(sent) >= len(statuses)
            if statuses != (202, 202, 204):
                expect(part.locator("audio")).to_be_visible()
        assert len(sent) == 3
        # Its player goes as well.
        expect(part.locator("audio")).to_have_count(0)
        expect(part.locator("p[aria-live]")).to_have_text("The recording can no longer be played.")
    finally:
        context.close()


def test_exactly_one_sentence_says_what_happened_to_a_recording(browser: Browser, callers_host):
    context, page, panel, answers = recorded_call(browser, callers_host)
    part = panel.get_by_role("group", name="Recording", exact=True)

    def said(text: str, *, player: bool = False) -> None:
        expect(part.locator("p[aria-live]")).to_have_text(text)
        expect(part.locator("audio")).to_have_count(int(player))
        expect(part.get_by_text(LAST_WORDS, exact=True)).to_have_count(int(player))
        sentences = panel.locator("p:visible").all_inner_texts()
        # The note at the player and that of the choice for the next call say nothing about it.
        about = [one for one in sentences if "record" in one or "transcript" in one]
        notes = {LAST_WORDS, "The recordings are deleted after 30 days."}
        about = [one for one in about if one not in notes]
        assert about == ([text] if text else [])

    try:
        choice = panel.get_by_role("checkbox", name="Record the calls", exact=True)
        choice.click()
        expect(choice).to_be_checked()
        panel.get_by_role("button", name="Try one call", exact=True).click()
        end = panel.get_by_role("button", name="End call", exact=True)
        expect(end).to_be_visible()
        expect(part.locator("p[aria-live]")).to_be_empty()
        # A screen reader only says a sentence that appears in a part that it already knows.
        assert (
            part.locator("p[aria-live]").evaluate("part => getComputedStyle(part).display")
            != "none"
        )
        end.click()
        said("The recording is being stored.")
        peaks(answers)
        said("", player=True)

        prepare(callers_host, "tries/past")
        again = part.get_by_role("button", name="Try again", exact=True)
        gone = "The recording can no longer be played."
        for change, sentence, player in (
            (lambda: peaks(answers, state="failed"), "This recording is incomplete.", True),
            (lambda: peaks(answers, 0, "failed"), gone, False),
            (lambda: answers.update(status=404, json={"code": "not_found"}), gone, False),
            (
                lambda: answers.update(status=503, json={}),
                "The recording can't be reached right now.",
                False,
            ),
        ):
            change()
            page.reload()
            said(sentence, player=player)
        peaks(answers)
        again.press("Enter")
        said("", player=True)
        expect(part).to_be_focused()

        prepare(callers_host, "tries/unrecordable")
        page.reload()
        start = panel.get_by_role("button", name="Try one call", exact=True)
        said("", player=True)
        expect(panel.get_by_role("checkbox", name="Record the calls")).to_have_count(0)
        start.click()
        end.click()
        said("This call wasn't recorded.")
    finally:
        context.close()


@pytest.mark.parametrize(("theme", "width"), [("light", 1440), ("dark", 320)])
def test_an_editor_runs_all_callers_with_the_keyboard_and_a_tester_reads_the_result(
    browser: Browser, callers_host, theme, width
):
    prepare(callers_host, "callers/some")
    look = {"color_scheme": theme, "viewport": {"width": width, "height": 900}}
    context, page = open_callers(browser, callers_host, **look)

    def card(page: Page, name: str) -> Locator:
        return page.get_by_role("region", name=name, exact=True)

    def button(name: str) -> Locator:
        return card(page, "Run").get_by_role("button", name=name, exact=True)

    def check(page: Page) -> None:
        page.evaluate("scrollTo(0, 0)")
        check_accessible(page)
        _check_visual_contrast(page.locator("#caller-content"))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    try:
        run, latest = card(page, "Run"), card(page, "Latest run")
        expect(latest).to_contain_text("No run yet.")
        expect(run).to_contain_text("1 voice caller left out.")
        expect(run).to_contain_text("1 text caller, 3 conversations")
        reach(page, button("One conversation more")).press("Enter")
        expect(run).to_contain_text("1 text caller, 4 conversations")
        check(page)

        reach(page, button("Run all callers")).press("Enter")
        expect(run).to_contain_text("0 of 4 done")
        expect(button("Cancel run")).to_be_focused()
        prepare(callers_host, "runs/next")
        expect(run).to_contain_text("1 of 4 done", timeout=15_000)
        page.keyboard.press("Enter")
        question = page.get_by_role("alertdialog", name="Cancel this run?")
        expect(question).to_be_visible()
        page.keyboard.press("Escape")
        expect(button("Cancel run")).to_be_focused()
        page.keyboard.press("Enter")
        expect(question).to_be_visible()
        page.reload()
        # An open question would keep the button out of reach.
        reach(page, button("Cancel run")).press("Enter")
        reach(page, question.get_by_role("button", name="Cancel run")).press("Enter")
        expect(latest.get_by_role("status")).to_contain_text("An editor cancelled this run")
        expect(latest).to_contain_text("3 cancelled")
        expect(button("Run all callers")).to_be_focused()

        page.keyboard.press("Enter")
        expect(button("Cancel run")).to_be_visible()
        prepare(callers_host, "runs/end")
        expect(latest).to_contain_text("3 of 4 passed", timeout=15_000)
        expect(latest).to_contain_text("R7")
        expect(latest).to_contain_text("The release gate is on the Quality page.")
        expect(latest).to_contain_text("75% passed · threshold 90%")
        expect(latest).to_contain_text("Doesn't apply to these conversations")
        expect(rows(page).filter(has_text="Booked hotel")).to_contain_text("Run 2: 3 of 4 passed")
        check(page)

        opener = latest.get_by_role("button", name="Open conversation with Booked hotel")
        reach(page, opener).press("Enter")
        dialog = page.get_by_role("dialog", name="Booked hotel")
        messages = dialog.get_by_role("list", name="Messages").locator("> li")
        expect(messages).to_have_count(2)
        check_formatted(messages.first)
        results = dialog.get_by_role("list", name="Results")
        expect(results).to_contain_text("Nobody named the new date.")
        expect(results).to_contain_text("Correct handover")
        expect(results).to_contain_text("Nobody says which agent a caller should end with.")
        check_accessible(page)
        page.keyboard.press("Escape")
        expect(opener).to_be_focused()

        reading, tester = open_callers(browser, callers_host, roles="tester", **look)
        expect(card(tester, "Latest run")).to_contain_text("3 of 4 passed")
        expect(card(tester, "Run").get_by_role("button")).to_have_count(0)
        card(tester, "Latest run").get_by_role("button", name="Open conversation").click()
        expect(tester.get_by_role("dialog")).to_contain_text("I need another day.")
        reading.close()
    finally:
        context.close()
