"""The review of a prompt on the Instructions tab in a real browser, over a double."""

import re

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from tests.browser.test_configuration_editor import keyboard_reach
from tests.browser.test_frame import DISPLAY, signed_in
from tests.browser.test_releases import check_axe
from tests.browser.test_status_page import fixture_call
from tests.browser.test_studio import inspector, node, studio_graph
from tests.browser.test_studio_inspector import layer, tab
from tests.browser.test_theme import expect_theme

pytestmark = pytest.mark.browser

PRIVATE = "made-up-prompt-722"
USERS = tuple(f"review-{number}" for number in range(8))
PROMPT = "Help with fees.\nRead out the list.\n"


@pytest.fixture(scope="module")
def host(editor_host_factory):
    graph = studio_graph()
    for agent in graph["agents"]:
        if agent["agentId"] == "agent-peer":
            agent |= {"prompt": PROMPT, "description": ""}
    with editor_host_factory(
        graph=graph,
        identities=(*USERS, "status-one"),
        mode="local",
        shell_v2=DISPLAY,
        privacy_marker=PRIVATE,
    ) as host:
        yield host
    host["check_privacy"]()


class Tab:
    """The Instructions tab at 320 px, opened and used with the keyboard."""

    def __init__(self, page: Page, theme: str) -> None:
        self.page = page
        if theme == "dark":
            page.get_by_test_id("theme-toggle").click()
        expect_theme(page, theme)
        card = node(page, "a-agent-peer")
        expect(card).to_be_visible()
        page.set_viewport_size({"width": 320, "height": 900})
        self.press(card)
        instructions = tab(page, "Instructions")
        keyboard_reach(page, instructions)
        self.press(layer(page, "Agent prompt"))
        self.prompt = inspector(page).get_by_label("Agent prompt", exact=True)
        self.panel = inspector(page).get_by_role("group", name="Review of the prompt")
        self.start = self.button("Review prompt")
        self.status = self.panel.get_by_role("status")
        self.cards = self.panel.get_by_role("listitem")

    def press(self, target: Locator) -> None:
        keyboard_reach(self.page, target)
        self.page.keyboard.press("Enter")

    def button(self, name: str) -> Locator:
        return self.panel.get_by_role("button", name=name, exact=True)

    def check(self) -> None:
        assert self.page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        check_axe(self.page, "body")


@pytest.fixture
def opened(browser: Browser, host):
    contexts = []

    def open_as(user: str, theme: str) -> Tab:
        context, page = signed_in(browser, host, user=user, target="/studio")
        contexts.append(context)
        return Tab(page, theme)

    yield open_as
    for context in contexts:
        context.close()


@pytest.mark.parametrize(("theme", "user"), [("light", USERS[0]), ("dark", USERS[1])])
def test_an_editor_has_a_prompt_reviewed_with_the_keyboard(host, opened, theme, user):
    fixture_call(host, "/_test/review/hold")
    review = opened(user, theme)
    page = review.page
    review.press(review.start)
    expect(review.status).to_contain_text("You can go on editing")
    expect(review.start).to_have_attribute("aria-disabled", "true")
    expect(review.start).to_be_focused()
    keyboard_reach(page, review.prompt)
    page.keyboard.press("Control+End")
    page.keyboard.type(PRIVATE)
    expect(review.prompt).to_have_value(PROMPT + PRIVATE)
    review.check()

    review.press(review.button("Cancel review"))
    expect(review.status).to_have_text("Review cancelled.")
    expect(review.start).to_be_focused()
    expect(review.button("Cancel review")).to_have_count(0)
    expect(review.cards).to_have_count(0)

    fixture_call(host, "/_test/review/fail")
    page.keyboard.press("Enter")
    expect(review.panel.get_by_role("alert")).to_contain_text("can't be reached")
    review.check()

    fixture_call(host, "/_test/review/send")
    page.keyboard.press("Enter")
    expect(review.status).to_have_text("Review finished: 3 suggestions.")
    expect(review.panel.get_by_role("alert")).to_be_empty()
    expect(review.start).to_be_focused()
    expect(review.panel).to_contain_text("Clear, but a limit is missing.")
    expect(review.cards).to_have_count(3)
    for card, words in zip(
        review.cards.all(),
        (
            ("Important", "Say what to do", "may make up a fee", "Help with fees."),
            ("Optional", "Speak in short sentences", "can't follow a list", "Read out the list."),
            ("Optional", "Handover description", "Say when to hand over", "(nothing)"),
        ),
        strict=True,
    ):
        for word in words:
            expect(card).to_contain_text(word)
    expect(review.prompt).to_have_value(PROMPT + PRIVATE)
    review.check()


def test_the_focus_returns_when_the_review_ends_and_leaving_forgets_it(host, opened):
    fixture_call(host, "/_test/review/hold")
    review = opened(USERS[2], "light")
    review.press(review.start)
    keyboard_reach(review.page, review.button("Cancel review"))
    fixture_call(host, "/_test/review/release")
    expect(review.cards).to_have_count(3)
    expect(review.start).to_be_focused()

    page = review.page
    page.set_viewport_size({"width": 1440, "height": 900})
    page.get_by_role("link", name=re.compile("^Overview")).first.click()
    expect(page).to_have_url(re.compile(r"/$"))
    expect(review.panel).to_have_count(0)
    page.go_back()
    node(page, "a-agent-peer").click()
    tab(page, "Instructions").click()
    expect(review.start).to_be_visible()
    expect(review.cards).to_have_count(0)


@pytest.mark.parametrize(("theme", "user"), [("light", USERS[3]), ("dark", USERS[4])])
def test_an_editor_takes_over_suggestions_with_the_keyboard(host, opened, theme, user):
    fixture_call(host, "/_test/review/send")
    review = opened(user, theme)
    page = review.page
    review.press(review.start)
    expect(review.cards).to_have_count(3)
    first, second, third = review.cards.all()
    title = "Say what to do without an answer"

    new_text = first.get_by_label("New text")
    keyboard_reach(page, new_text)
    page.keyboard.press("Control+A")
    page.keyboard.type("Help with fees only.")
    review.press(review.button("Apply: " + title))
    changed = "Help with fees only.\nRead out the list.\n"
    expect(review.prompt).to_have_value(changed)
    expect(review.status).to_have_text("Applied: " + title)
    expect(review.button("Undo: " + title)).to_be_focused()
    expect(first.get_by_text("Applied", exact=True)).to_be_visible()
    expect(first).to_contain_text("Help with fees.")
    expect(new_text).to_have_value("Help with fees only.")
    expect(new_text).not_to_be_editable()
    expect(review.panel).to_contain_text("Try the changed draft in Test Lab")
    review.check()

    page.keyboard.press("Enter")
    expect(review.prompt).to_have_value(PROMPT)
    expect(review.status).to_have_text("Undone: " + title)
    expect(review.button("Apply: " + title)).to_be_focused()
    expect(new_text).to_be_editable()

    review.press(review.button("Dismiss: " + title))
    expect(review.cards).to_have_count(2)
    expect(review.status).to_have_text("Dismissed: " + title)
    expect(review.panel.get_by_role("heading", name="Speak in short sentences")).to_be_focused()

    keyboard_reach(page, review.prompt)
    page.keyboard.press("Control+A")
    page.keyboard.type("Another text.")
    off = review.button("Apply: Speak in short sentences")
    expect(off).to_have_attribute("aria-disabled", "true")
    expect(off).to_have_accessible_description("This no longer fits: the text has changed.")
    review.check()

    page.keyboard.press("Control+A")
    page.keyboard.type("Read out the list.")
    expect(off).to_have_attribute("aria-disabled", "false")
    review.press(review.button("Apply all"))
    expect(review.prompt).to_have_value("Name up to three points.")
    expect(review.status).to_have_text("Applied 2 of 2 suggestions.")
    expect(review.panel.locator("#prompt-review-summary")).to_be_focused()
    expect(review.button("Apply all")).to_have_count(0)
    expect(inspector(page)).to_contain_text("Questions about fees.")
    review.check()


def test_a_good_prompt_gets_only_the_summary(host, opened):
    fixture_call(host, "/_test/review/fine")
    review = opened(USERS[5], "light")
    review.press(review.start)
    expect(review.status).to_have_text("Review finished: no suggestions.")
    expect(review.panel).to_contain_text("This prompt is fine.")
    expect(review.panel.get_by_role("list")).to_have_count(0)
    expect(review.cards).to_have_count(0)
    expect(review.button("Apply all")).to_have_count(0)
    review.check()
