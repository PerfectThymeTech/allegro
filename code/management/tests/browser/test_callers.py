"""The Simulated callers page in a real browser: a tester reads, an editor changes callers."""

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
        reach(page, button("One minute more")).press("Enter")
        write("textbox", "Criterion 1", "The refund is confirmed.")
        reach(page, button("Save")).press("Enter")
        expect(editor(page)).to_contain_text("Text · Version 1")
        expect(heading).to_have_text("Made-up refund")
        expect(rows(page)).to_have_count(1)
        badge = page.get_by_test_id("nav-callers").locator(".allegro-badge")
        expect(badge).to_have_text("1")
        check()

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
        expect(kept).to_be_visible()
        expect(listen).not_to_be_checked()
        expect(listen).to_be_disabled()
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
