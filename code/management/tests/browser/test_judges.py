"""The Judges page in a real browser: a tester reads, an editor changes, nothing typed is lost."""

import re
from collections.abc import Callable
from typing import NamedTuple

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Browser, Locator, Page, expect
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from tests.browser import test_configuration_editor as todays
from tests.browser.test_command_palette import wait_until
from tests.browser.test_display import _check_visual_contrast
from tests.browser.test_releases import DISPLAY, client

pytestmark = pytest.mark.browser

USER = "releases-one"
TASK_SUCCESS = f"judge-{1:032x}"


@pytest.fixture(scope="module")
def judges_host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(), identities=(USER,), mode="local", shell_v2=DISPLAY
    ) as host:
        yield host


draft_host = todays.draft_host


def judges(host: dict, mode: str) -> None:
    with client(host) as api:
        api.get("/_test/judges/" + mode).raise_for_status()


def open_judges(browser: Browser, host: dict, *, roles: str = "editor", link: str = "", **options):
    context = browser.new_context(ignore_https_errors=True, locale="en-US", **options)
    login = host["management"] + "/_test/login/" + USER
    assert context.request.get(login, params={"roles": roles, "target": "/judges"}).ok
    page = context.new_page()
    page.goto(host["ui"] + "/judges" + (f"?judge={link}" if link else ""))
    return context, page


def rows(page: Page):
    return page.get_by_role("list", name="Judges", exact=True).get_by_role("button")


def editor(page: Page):
    return page.get_by_role("region", name="Judge", exact=True)


def try_it(page: Page):
    return page.get_by_role("region", name="Try it", exact=True)


def check_accessible(page: Page, context: str = "#caller-content") -> None:
    result = Axe().run(
        page,
        context=context,
        options={"runOnly": ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]},
    )
    assert result.violations_count == 0, result.generate_report()


def test_a_tester_opens_a_link_and_only_reads(browser: Browser, judges_host):
    judges(judges_host, "missing")
    context, page = open_judges(browser, judges_host, roles="tester")
    try:
        expect(page.get_by_text("Judges aren't set up here", exact=True)).to_be_visible()
        link = page.get_by_test_id("nav-judges")
        expect(link.locator(".allegro-badge")).to_have_count(0)

        judges(judges_host, "empty")
        page.goto(judges_host["ui"] + "/judges?judge=" + TASK_SUCCESS)
        expect(page.get_by_text("No judges yet", exact=True)).to_be_visible()
        gone = page.get_by_text("This judge doesn't exist or was archived.", exact=True)
        expect(gone).to_be_visible()

        judges(judges_host, "some")
        page.goto(judges_host["ui"] + "/judges?judge=" + TASK_SUCCESS)
        expect(rows(page)).to_have_count(3)
        expect(editor(page).get_by_role("heading", level=2)).to_have_text("Task success")
        expect(editor(page)).to_contain_text("Was the goal of the caller met?")
        expect(editor(page).get_by_role("textbox")).to_have_count(0)
        expect(editor(page).get_by_role("button")).to_have_count(0)
        expect(try_it(page)).to_have_count(0)
        expect(link.locator(".allegro-badge")).to_have_text("3")

        rows(page).filter(has_text="Correct handover").click()
        expect(editor(page)).to_contain_text("Passes with at most 1 handover.")
        expect(page).to_have_url(judges_host["ui"] + f"/judges?judge=judge-{2:032x}")
        check_accessible(page)
        _check_visual_contrast(page.locator("#caller-content"))

        judges(judges_host, "fail")
        page.reload()
        retry = page.get_by_role("button", name="Retry", exact=True)
        expect(retry).to_be_visible()
        judges(judges_host, "work")
        retry.click()
        expect(editor(page)).to_contain_text("Correct handover")
    finally:
        context.close()


def test_an_editor_saves_and_never_loses_typed_text_without_a_question(
    browser: Browser, judges_host
):
    judges(judges_host, "some")
    context, page = open_judges(browser, judges_host)
    answers: list[bool] = []
    asked: list[str] = []

    def answer(dialog) -> None:
        asked.append(dialog.type)
        dialog.accept() if answers.pop(0) else dialog.dismiss()

    page.on("dialog", answer)
    try:
        # A sign-in opens the first judge by name; a link then opens its own.
        expect(editor(page).get_by_role("heading", level=2)).to_have_text("Correct handover")
        page.goto(judges_host["ui"] + "/judges?judge=" + TASK_SUCCESS)
        text = page.get_by_role("textbox", name="Instructions", exact=True)
        save = page.get_by_role("button", name="Save", exact=True)
        expect(text).to_have_value("Was the goal of the caller met?")
        expect(save).to_be_disabled()
        expect(page.get_by_role("switch", name="Can block a release")).not_to_be_checked()
        expect(editor(page)).to_contain_text("Nobody has compared this judge with people yet.")
        text.fill("Pass when the caller got a new card.")
        page.get_by_role("group", name="Scale").get_by_role("button", name="1 to 5").click()
        expect(editor(page)).to_contain_text("a score of 4 or more counts as passed")
        trace = page.get_by_role("group", name="Reads").get_by_role("button", name="Trace")
        datasets = page.get_by_role("group", name="Applies to").get_by_role(
            "button", name="Datasets", exact=True
        )
        trace.click()
        datasets.click()
        expect(datasets).to_have_attribute("aria-pressed", "true")
        check_accessible(page)
        save.click()
        stored = page.get_by_role("status").filter(has_text="Version 2 of Task success is stored.")
        expect(stored).to_be_visible()
        expect(save).to_be_disabled()
        page.reload()
        expect(trace).to_have_attribute("aria-pressed", "true")
        expect(datasets).to_have_attribute("aria-pressed", "true")

        text.fill("My own words.")
        expect(page.get_by_text("Unsaved changes", exact=True)).to_be_visible()
        judges(judges_host, "change")
        save.click()
        refusal = editor(page).get_by_role("alert")
        expect(refusal).to_contain_text("changed in the meantime")
        expect(text).to_have_value("My own words.")

        question = page.get_by_role("alertdialog")
        rows(page).filter(has_text="Tool use").click()
        question.get_by_role("button", name="Keep editing").click()
        expect(question).to_be_hidden()
        expect(rows(page).filter(has_text="Tool use")).to_be_focused()
        expect(text).to_have_value("My own words.")

        answers[:] = [False]
        with page.expect_event("dialog"):
            page.get_by_test_id("nav-studio").click()
        expect(text).to_have_value("My own words.")
        assert asked == ["confirm"] and "/judges" in page.url

        refusal.get_by_role("button", name="Load current version").click()
        question.get_by_role("button", name="Discard changes").click()
        expect(text).to_have_value("Pass when the caller got a new card.")
        expect(editor(page)).to_contain_text("Version 3")
        expect(rows(page).filter(has_text="Task success")).to_be_focused()

        text.fill("Typed again.")
        expect(save).to_be_enabled()
        rows(page).filter(has_text="Tool use").click()
        question.get_by_role("button", name="Discard changes").click()
        failed_calls = page.get_by_role("switch", name="Failed calls count as a fail")
        expect(failed_calls).to_be_checked()
        failed_calls.click()
        expect(failed_calls).not_to_be_checked()
        expect(save).to_be_enabled()
        failed_calls.click()
        expect(failed_calls).to_be_checked()
        expect(save).to_be_disabled()
        page.get_by_role("group", name="Channels").get_by_role("button", name="Voice").click()
        expect(save).to_be_enabled()
        answers[:] = [True]
        with page.expect_event("dialog"):
            page.get_by_test_id("nav-studio").click()
        expect(page).not_to_have_url(judges_host["ui"] + f"/judges?judge=judge-{3:032x}")
        assert asked == ["confirm", "confirm"]
    finally:
        context.close()


def test_an_editor_tries_a_judge_before_saving_it(browser: Browser, judges_host):
    judges(judges_host, "some")
    context, page = open_judges(
        browser, judges_host, link=TASK_SUCCESS, viewport={"width": 1440, "height": 900}
    )
    try:
        picker = try_it(page).get_by_role("combobox", name="Test conversation")
        expect(picker).to_have_value("3-0")
        expect(try_it(page)).not_to_contain_text("Unsaved")
        text = page.get_by_role("textbox", name="Instructions", exact=True)
        text.fill("My own words.")
        text.blur()
        expect(try_it(page)).to_contain_text("Unsaved")
        reach(page, picker).press("ArrowDown")
        expect(picker).to_have_value("2-0")
        reach(page, try_it(page).get_by_role("button", name="Try it")).press("Enter")
        result = try_it(page).get_by_role("status")
        expect(result).to_contain_text("Unsure")
        expect(result).to_contain_text("Turn 2: Run 2 was judged with: My own words.")
        expect(editor(page)).to_contain_text("Version 1")

        for width in (1440, 1180, 320):
            page.set_viewport_size({"width": width, "height": 900})
            check_accessible(page)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            left, right = editor(page).bounding_box(), try_it(page).bounding_box()
            assert left and right
            beside = left["x"] + left["width"] <= right["x"]
            assert beside if width == 1440 else left["y"] + left["height"] <= right["y"]

        text.fill("Other words.")
        text.blur()
        expect(result).not_to_contain_text("Unsure")
    finally:
        context.close()


def reach(page: Page, target: Locator) -> Locator:
    """Move to a control with the Tab key only."""
    expect(target).to_be_visible()
    for _ in range(60):
        if target.evaluate("element => element === document.activeElement"):
            return target
        page.keyboard.press("Tab")
    raise AssertionError("The Tab key never reached the control.")


@pytest.mark.parametrize(("theme", "width"), [("light", 1280), ("dark", 320)])
def test_an_editor_builds_a_library_with_the_keyboard_only(
    browser: Browser, judges_host, theme, width
):
    judges(judges_host, "empty")
    context, page = open_judges(
        browser, judges_host, color_scheme=theme, viewport={"width": width, "height": 800}
    )

    def button(name: str) -> Locator:
        return page.get_by_role("button", name=name, exact=True)

    def check() -> None:
        # A message and the top bar can cover a part of the page.
        expect(page.locator(".allegro-toast")).to_have_count(0, timeout=10_000)
        page.evaluate("scrollTo(0, 0)")
        check_accessible(page)
        _check_visual_contrast(page.locator("#caller-content"))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    try:
        expect(button("Add starter set")).to_be_visible()
        check()
        reach(page, button("Add starter set")).press("Enter")
        expect(rows(page)).to_have_count(5)
        expect(rows(page).filter(has_text="Advisory")).to_have_count(5)
        expect(try_it(page)).to_contain_text("There is no finished test conversation yet.")
        check()

        reach(page, button("New judge")).press("Enter")
        dialog = page.get_by_role("dialog", name="New judge")
        expect(dialog).to_be_visible()
        page.keyboard.press("Escape")
        expect(button("New judge")).to_be_focused()
        page.keyboard.press("Enter")
        reach(page, dialog.get_by_role("button", name="Add judge")).press("Enter")
        expect(dialog.get_by_role("alert")).to_contain_text("Name can't be empty")
        check_accessible(page, "[role=dialog]")
        reach(page, dialog.get_by_role("textbox", name="Name"))
        page.keyboard.type("Made-up politeness")
        reach(page, dialog.get_by_role("button", name="Add judge")).press("Enter")
        expect(dialog).to_be_hidden()
        heading = editor(page).get_by_role("heading", level=2)
        expect(heading).to_have_text("Made-up politeness")
        expect(rows(page)).to_have_count(6)
        expect(button("New judge")).to_be_focused()
        expect(editor(page)).to_contain_text("gpt-fixture-text")

        reach(page, page.get_by_role("textbox", name="Instructions", exact=True))
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.type("Pass if the agent stays polite.")
        expect(button("Save")).to_be_enabled()
        reach(page, button("Save")).press("Enter")
        expect(editor(page)).to_contain_text("Version 2")
        check()

        more = reach(page, button("More for this judge"))
        question = page.get_by_role("alertdialog", name="Archive Made-up politeness?")
        for keep in (True, False):
            page.keyboard.press("Enter")
            expect(page.get_by_role("menuitem", name="Archive")).to_be_focused()
            page.keyboard.press("Enter")
            expect(question).to_be_visible()
            if keep:
                page.keyboard.press("Escape")
                expect(more).to_be_focused()
        reach(page, question.get_by_role("button", name="Archive judge")).press("Enter")
        expect(rows(page)).to_have_count(5)
        expect(heading).to_have_text("Correct handover")
        expect(button("New judge")).to_be_focused()
        expect(page.get_by_test_id("nav-judges").locator(".allegro-badge")).to_have_text("5")

        gate = page.get_by_role("switch", name="Can block a release")
        rate = page.get_by_role("slider", name="Pass rate")
        reach(page, gate)
        page.keyboard.press("Space")
        expect(gate).to_be_checked()
        reach(page, rate)
        expect(rate).to_have_value("95")
        page.keyboard.press("ArrowLeft")
        expect(rate).to_have_value("94")
        expect(editor(page)).to_contain_text("fewer than 94% of conversations pass")
        handovers = page.get_by_role("group", name="Most handovers")
        expect(handovers).to_contain_text("2")
        reach(page, button("One handover more")).press("Enter")
        expect(handovers).to_contain_text("3")
        reach(page, button("Save")).press("Enter")
        expect(editor(page)).to_contain_text("Version 2")
        page.reload()
        expect(heading).to_have_text("Correct handover")
        expect(gate).to_be_checked()
        expect(rate).to_have_value("94")
        expect(handovers).to_contain_text("3")
        expect(rows(page).filter(has_text="Correct handover")).to_contain_text("Gate")
        expect(page.get_by_text("Not checked against people")).to_have_count(0)
        check()
    finally:
        context.close()


@pytest.mark.parametrize(("theme", "width"), [("light", 320), ("dark", 320), ("dark", 1280)])
def test_an_editor_adds_a_judge_of_sound_with_the_keyboard(
    browser: Browser, judges_host, theme, width
):
    judges(judges_host, "some")
    context, page = open_judges(
        browser, judges_host, color_scheme=theme, viewport={"width": width, "height": 800}
    )
    try:
        reach(page, page.get_by_role("button", name="New judge", exact=True)).press("Enter")
        dialog = page.get_by_role("dialog", name="New judge")
        kind = dialog.get_by_role("button", name="Speech and tone", exact=True)
        reach(page, kind).press("Enter")
        expect(kind).to_have_attribute("aria-pressed", "true")
        expect(dialog).to_contain_text("It is advisory, so it never blocks a release.")
        check_accessible(page, "[role=dialog]")
        reach(page, dialog.get_by_role("textbox", name="Name"))
        page.keyboard.type("How it sounds")
        reach(page, dialog.get_by_role("button", name="Add judge")).press("Enter")

        expect(editor(page).get_by_role("heading", level=2)).to_have_text("How it sounds")
        row = rows(page).filter(has_text="How it sounds")
        expect(row).to_contain_text("Listens to calls · 1 to 5")
        expect(row).to_contain_text("Advisory")
        # The made-up environment has no speech model.
        for text in (
            "This judge is off.",
            "Advisory. It never blocks",
            "It never uses a recording",
        ):
            expect(editor(page)).to_contain_text(text)
        expect(page.get_by_role("switch")).to_have_count(0)
        expect(try_it(page)).to_have_count(0)

        reach(page, page.get_by_role("textbox", name="Instructions", exact=True))
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.type("Is the voice clear, friendly and without a foreign accent?")
        reach(page, page.get_by_role("button", name="Save", exact=True)).press("Enter")
        expect(editor(page)).to_contain_text("Version 2")
        expect(page.locator(".allegro-toast")).to_have_count(0, timeout=10_000)
        page.evaluate("scrollTo(0, 0)")
        check_accessible(page)
        _check_visual_contrast(page.locator("#caller-content"))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    finally:
        context.close()


@pytest.mark.parametrize(("theme", "width"), [("light", 1280), ("dark", 320)])
def test_an_editor_lets_a_judge_that_asks_a_model_block_a_release(
    browser: Browser, judges_host, theme, width
):
    judges(judges_host, "some")
    options = {"color_scheme": theme, "viewport": {"width": width, "height": 800}}
    context, page = open_judges(browser, judges_host, **options)
    note = "Not checked against people"
    gate = page.get_by_role("switch", name="Can block a release")
    rate = page.get_by_role("slider", name="Pass rate")
    question = page.get_by_role("alertdialog", name="Let this judge block a release?")

    def check_noted(shown: Page) -> None:
        for place in (rows(shown).filter(has_text="Task success"), editor(shown)):
            expect(place.locator(".allegro-chip").filter(has_text="Gate")).to_be_visible()
            expect(place.locator(".allegro-chip").filter(has_text=note)).to_be_visible()
        # The chips leave the name its room: it stays on one line.
        name = editor(shown).get_by_role("heading", level=2)
        assert name.evaluate("element => element.offsetHeight") < 30
        check_accessible(shown)
        _check_visual_contrast(shown.locator("#caller-content"))
        assert shown.evaluate("document.documentElement.scrollWidth <= innerWidth")

    try:
        page.goto(judges_host["ui"] + "/judges?judge=" + TASK_SUCCESS)
        expect(editor(page).get_by_role("heading", level=2)).to_have_text("Task success")
        expect(page.get_by_text(note, exact=True)).to_have_count(0)
        reach(page, gate).press("Space")
        expect(question).to_contain_text(
            "Nobody has compared this judge with people, so it can be wrong and stop a good "
            "version."
        )
        # The dialog fades in, and the contrast only counts once it is fully shown.
        expect(question).to_have_css("opacity", "1")
        check_accessible(page, "[role=alertdialog]")
        page.keyboard.press("Escape")
        expect(question).to_be_hidden()
        expect(gate).to_be_focused()
        expect(gate).not_to_be_checked()
        expect(rate).to_have_count(0)

        page.keyboard.press("Space")
        reach(page, question.get_by_role("button", name="Let it block")).press("Enter")
        expect(question).to_be_hidden()
        expect(gate).to_be_focused()
        expect(gate).to_be_checked()
        reach(page, rate).press("ArrowLeft")
        expect(rate).to_have_value("89")
        reach(page, page.get_by_role("button", name="Save", exact=True)).press("Enter")
        expect(editor(page)).to_contain_text("Version 2")
        page.reload()
        expect(gate).to_be_checked()
        expect(rate).to_have_value("89")
        check_noted(page)

        reader, shown = open_judges(browser, judges_host, roles="tester", **options)
        try:
            shown.goto(judges_host["ui"] + "/judges?judge=" + TASK_SUCCESS)
            expect(editor(shown)).to_contain_text("fewer than 89% of conversations pass")
            check_noted(shown)
            expect(shown.get_by_role("switch")).to_have_count(0)
        finally:
            reader.close()

        reach(page, gate).press("Space")
        expect(gate).not_to_be_checked()
        expect(question).to_have_count(0)
        reach(page, page.get_by_role("button", name="Save", exact=True)).press("Enter")
        expect(editor(page)).to_contain_text("Version 3")
        expect(page.get_by_text(note, exact=True)).to_have_count(0)
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_an_editor_adds_a_check_for_turn_taking_and_a_tester_reads_it(
    browser: Browser, judges_host, theme
):
    judges(judges_host, "some")
    options = {
        "color_scheme": theme,
        "reduced_motion": "reduce",
        "viewport": {"width": 320, "height": 800},
    }
    context, page = open_judges(browser, judges_host, **options)
    heading = editor(page).get_by_role("heading", level=2)

    def button(name: str) -> Locator:
        return page.get_by_role("button", name=name, exact=True)

    def check(shown: Page) -> None:
        check_accessible(shown)
        _check_visual_contrast(shown.locator("#caller-content"))
        assert shown.evaluate("document.documentElement.scrollWidth <= innerWidth")

    try:
        expect(heading).to_have_text("Correct handover")
        reach(page, button("New judge")).press("Enter")
        reach(page, button("Turn-taking")).press("Enter")
        reach(page, page.get_by_role("textbox", name="Name", exact=True)).fill("Good manners")
        reach(page, button("Add judge")).press("Enter")
        expect(heading).to_have_text("Good manners")
        row = rows(page).filter(has_text="Good manners")
        expect(row).to_contain_text("Audio check · timing, interruptions")
        expect(row).to_contain_text("Advisory")
        answer = page.get_by_role("textbox", name="Time until the answer starts", exact=True)
        expect(answer).to_have_value("2.0")
        expect(answer).to_have_accessible_description("Seconds, from 0.1 to 30.0")
        restart = page.get_by_role("switch", name="Starting the whole sentence again fails")
        expect(restart).to_be_checked()
        expect(restart).to_have_accessible_description(re.compile("first four words"))
        expect(editor(page)).to_contain_text("not while the caller interrupts")
        expect(page.get_by_role("group", name="Channels")).to_have_count(0)
        expect(try_it(page)).to_have_count(0)
        expect(page.get_by_text("checks the voice calls of a run")).to_be_visible()

        reach(page, answer).fill("5.4")
        reach(page, restart).press("Space")
        reach(page, button("Save")).press("Enter")
        expect(editor(page)).to_contain_text("Version 2")
        page.reload()
        expect(answer).to_have_value("5.4")
        expect(restart).not_to_be_checked()
        check(page)

        link = page.url.split("judge=")[1]
        reader, shown = open_judges(browser, judges_host, roles="tester", link=link, **options)
        try:
            expect(editor(shown)).to_contain_text("the answer starts within 5.4 seconds")
            for role in ("textbox", "switch", "button"):
                expect(editor(shown).get_by_role(role)).to_have_count(0)
            check(shown)
        finally:
            reader.close()
    finally:
        context.close()


class Editing(NamedTuple):
    """One editor page: how to open it, its field, a link away and how it saves."""

    host: str
    open: Callable
    field: Callable[[Page], Locator]
    link: Callable[[Page], Locator]
    asked_on_link: list[str]
    save: str
    saved: Callable[[Page], None]


def open_task_success(browser: Browser, host: dict):
    judges(host, "some")
    return open_judges(browser, host, link=TASK_SUCCESS)


def prompt(page: Page) -> Locator:
    todays.outline(page, "agent-alpha (Custom, Entry)").click()
    return page.locator("#agent-alpha-prompt")


EDITING = {
    "today": Editing(
        "draft_host",
        todays.open_editor,
        prompt,
        lambda page: page.get_by_role("link", name="Settings", exact=True),
        [],
        "Save draft",
        lambda page: expect(page.get_by_test_id("editor-status")).to_have_text("Draft saved"),
    ),
    "judges": Editing(
        "judges_host",
        open_task_success,
        lambda page: page.get_by_role("textbox", name="Instructions", exact=True),
        lambda page: page.get_by_test_id("nav-studio"),
        ["confirm"],
        "Save",
        lambda page: expect(editor(page)).to_contain_text("Version 2"),
    ),
}


@pytest.mark.parametrize("name", EDITING)
def test_a_change_without_an_answer_is_not_lost_without_a_question(
    browser: Browser, request, name: str
):
    row = EDITING[name]
    context, page = row.open(browser, request.getfixturevalue(row.host))
    asked: list[str] = []
    held: list | None = None

    def stay(dialog) -> None:
        asked.append(dialog.type)
        dialog.dismiss()

    def relay(socket) -> None:
        server = socket.connect_to_server()
        socket.on_message(server.send)
        server.on_message(
            lambda message: socket.send(message) if held is None else held.append((socket, message))
        )

    page.on("dialog", stay)
    try:
        page.route_web_socket(re.compile("_event"), relay)
        page.reload()
        field = row.field(page)
        expect(field).to_have_value(re.compile(r"\S"))
        typed = field.input_value() + "!"
        address = page.url

        held = []
        field.press("End")
        field.press_sequentially("!")
        with page.expect_event("dialog"):
            page.evaluate("() => { setTimeout(() => location.reload()) }")
        expect(field).to_have_value(typed)
        assert asked == ["beforeunload"]

        asked.clear()
        if row.asked_on_link:
            with page.expect_event("dialog"):
                row.link(page).click()
        else:
            row.link(page).click()
            expect(page).not_to_have_url(address)
        assert asked == row.asked_on_link
        answers, held = held, None
        for socket, message in answers:
            socket.send(message)
        if not row.asked_on_link:
            page.go_back()
            field = row.field(page)
        expect(page).to_have_url(address)
        expect(field).to_have_value(typed)

        # The next change opens the connection again that the browser closed with its question.
        field.press("End")
        field.press_sequentially("?")
        save = page.get_by_role("button", name=row.save, exact=True)
        try:
            save.click()
        except PlaywrightTimeoutError:
            state = "missing"
            if save.count():
                state = "enabled" if save.is_enabled() else "disabled"
            # CI shows only the line of a failure, so each page and state has its own.
            match name, state:
                case "today", "missing":
                    pytest.fail("Today's configuration page: Save draft is missing")
                case "today", "disabled":
                    pytest.fail("Today's configuration page: Save draft is disabled")
                case "today", "enabled":
                    pytest.fail("Today's configuration page: Save draft is enabled, not clickable")
                case "judges", "missing":
                    pytest.fail("Judges: Save is missing")
                case "judges", "disabled":
                    pytest.fail("Judges: Save is disabled")
                case "judges", "enabled":
                    pytest.fail("Judges: Save is enabled, not clickable")
            raise
        row.saved(page)
        asked.clear()
        page.reload()
        expect(row.field(page)).to_have_value(typed + "?")
        assert asked == []
    finally:
        context.close()


@pytest.mark.parametrize("change", ["typed", "save"])
def test_an_answer_during_the_question_does_not_ask_again_or_break_the_page(
    browser: Browser, judges_host, change: str
):
    context, page = open_task_success(browser, judges_host)
    save = page.get_by_role("button", name="Save", exact=True)
    asked: list[str] = []
    held: list | None = None

    def stay(dialog) -> None:
        nonlocal held
        asked.append(dialog.type)
        answers, held = held or [], None
        for socket, message in answers:
            socket.send(message)
        dialog.dismiss()

    def relay(socket) -> None:
        server = socket.connect_to_server()
        socket.on_message(server.send)
        server.on_message(
            lambda message: socket.send(message) if held is None else held.append((socket, message))
        )

    def answered(dirty: str) -> bool:
        return any(f'"dirty_rx_state_":{dirty}' in str(message) for _socket, message in held or [])

    page.on("dialog", stay)
    try:
        page.route_web_socket(re.compile("_event"), relay)
        page.reload()
        field = page.get_by_role("textbox", name="Instructions", exact=True)
        expect(field).to_have_value(re.compile(r"\S"))
        typed = field.input_value() + "!"
        address = page.url

        field.press("End")
        if change == "typed":
            held = []
            field.press_sequentially("!")
            wait_until(page, lambda: answered("true"))
        else:
            field.press_sequentially("!")
            expect(save).to_be_enabled()
            held = []
            save.click()
            wait_until(page, lambda: answered("false"))

        with page.expect_event("dialog"):
            page.get_by_test_id("nav-studio").click()
        if change == "save":
            expect(editor(page)).to_contain_text("Version 2")
        expect(field).to_have_value(typed)
        expect(page).to_have_url(address)

        field.press("End")
        field.press_sequentially("?")
        save.click()
        expect(editor(page)).to_contain_text("Version 2" if change == "typed" else "Version 3")
        expect(field).to_have_value(typed + "?")
        expect(page).to_have_url(address)
        assert asked == ["confirm"]
    finally:
        context.close()
