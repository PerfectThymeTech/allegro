"""Making a simulated caller from a test in a real browser, over a double that writes it."""

import re

import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.test_frame import DISPLAY, signed_in
from tests.browser.test_releases import check_axe
from tests.browser.test_status_page import fixture_call
from tests.browser.test_test_lab import say
from tests.browser.test_theme import expect_theme, new_context, tab_to
from tests.conftest import configuration_graph_document

pytestmark = pytest.mark.browser

PRIVATE = "made-up-card-160"
FORM = re.compile(r"/callers/?\?caller=new$")


@pytest.fixture(scope="module")
def host(editor_host_factory):
    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=("writer-light", "writer-dark", "status-one"),
        mode="local",
        shell_v2=DISPLAY,
        privacy_marker=PRIVATE,
    ) as host:
        yield host
    host["check_privacy"]()


def press(page: Page, control) -> None:
    tab_to(page, control, limit=80)
    page.keyboard.press("Enter")


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_an_editor_makes_a_caller_from_a_test_with_the_keyboard(browser: Browser, host, theme):
    fixture_call(host, "/_test/judges/gates")
    fixture_call(host, "/_test/written/fail")
    with new_context(browser, host, stored=theme, reduced=True) as context:
        login = host["management"] + f"/_test/login/writer-{theme}"
        assert context.request.get(login, params={"roles": "editor+tester", "target": "/test"}).ok
        page = context.new_page()
        page.set_viewport_size({"width": 320, "height": 900})
        page.goto(host["ui"] + "/test", wait_until="networkidle")
        expect_theme(page, theme)
        actions = page.get_by_role("group", name="Session actions")
        make = actions.get_by_role("button", name="Make simulated caller")
        problem, status = actions.get_by_role("alert"), actions.get_by_role("status")
        notice = page.get_by_role("group", name=re.compile("A model wrote this"))
        name = page.get_by_role("textbox", name="Name", exact=True)
        callers = page.get_by_role("list", name="Simulated callers", exact=True)

        def check() -> None:
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            check_axe(page, "#caller-content")

        expect(make).to_have_attribute("aria-disabled", "true")
        expect(make).to_have_accessible_description("This session has no answer yet.")
        say(page, PRIVATE)
        expect(make).to_have_attribute("aria-disabled", "false")
        expect(make).to_have_accessible_description("")
        press(page, make)
        expect(problem).to_contain_text("Try again")
        check()
        say(page, "And now?")

        fixture_call(host, "/_test/written/hold")
        press(page, problem.get_by_role("button", name="Try again"))
        expect(status).to_contain_text("Opening the form ends this test")
        expect(problem).to_be_empty()
        expect(make).to_be_focused()
        check()
        fixture_call(host, "/_test/written/send")
        expect(page).to_have_url(FORM)
        expect(notice).to_be_focused()
        expect(name).to_have_value("Made-up lost card")
        expect(page.get_by_role("textbox", name="Instructions", exact=True)).to_have_value(
            "Say 2 things about your lost card."
        )
        expect(callers).to_have_count(0)
        check()
        for answer in ("dismiss", "accept"):
            expect(name).to_have_value("Made-up lost card")
            press(page, page.get_by_role("button", name="Menu", exact=True))
            page.once("dialog", lambda question, answer=answer: getattr(question, answer)())
            with page.expect_event("dialog"):
                press(page, page.get_by_test_id("nav-studio"))
        expect(page).to_have_url(host["ui"] + "/studio")
        page.goto(host["ui"] + "/callers?caller=new", wait_until="networkidle")
        expect(name).to_have_value("")
        expect(notice).to_have_count(0)
        expect(callers).to_have_count(0)

        # The next test has ended, and its dialog for a new session is open when the form arrives.
        fixture_call(host, "/_test/written/hold")
        page.goto(host["ui"] + "/test", wait_until="networkidle")
        say(page, "Again")
        press(page, page.get_by_role("button", name="End", exact=True))
        press(page, make)
        expect(status).to_contain_text("Opening the form ends this test")
        press(page, page.get_by_role("button", name="New session"))
        expect(page.get_by_role("dialog", name="New session")).to_be_visible()
        fixture_call(host, "/_test/written/send")
        expect(page).to_have_url(FORM)
        expect(notice).to_be_focused()
        expect(page.get_by_role("dialog")).to_have_count(0)
        scored_by = page.get_by_role("group", name="Scored by")
        expect(scored_by.get_by_role("button", pressed=True)).to_have_count(3)
        press(page, page.get_by_role("button", name="Save", exact=True))
        expect(callers.get_by_role("button")).to_have_count(1)
        expect(callers).to_contain_text("Made-up lost card")
        expect(notice).to_have_count(0)


def test_leaving_callers_after_a_failed_load_discards_the_waiting_caller(browser: Browser, host):
    fixture_call(host, "/_test/judges/gates")
    fixture_call(host, "/_test/written/hold")
    context, page = signed_in(browser, host, user="writer-light", target="/test")
    try:
        make = page.get_by_role("button", name="Make simulated caller")
        say(page, "I need to block a lost card.")
        expect(make).to_have_attribute("aria-disabled", "false")
        make.click()
        expect(
            page.get_by_role("group", name="Session actions").get_by_role("status")
        ).to_contain_text("Opening the form ends this test")
        fixture_call(host, "/_test/judges/fail")
        fixture_call(host, "/_test/written/send")
        expect(page).to_have_url(FORM)
        expect(
            page.get_by_text("The simulated callers can't be read right now. Try again.")
        ).to_be_visible()
        page.get_by_test_id("nav-studio").click()
        expect(page).to_have_url(host["ui"] + "/studio")

        fixture_call(host, "/_test/judges/work")
        page.go_back()
        expect(page).to_have_url(FORM)
        expect(page.get_by_role("textbox", name="Name", exact=True)).to_have_value("")
        expect(page.get_by_role("group", name=re.compile("A model wrote this"))).to_have_count(0)
    finally:
        fixture_call(host, "/_test/judges/work")
        fixture_call(host, "/_test/written/send")
        context.close()


def test_leaving_test_lab_drops_a_late_caller_without_opening_the_form(browser: Browser, host):
    fixture_call(host, "/_test/judges/gates")
    fixture_call(host, "/_test/written/hold")
    context, page = signed_in(browser, host, user="writer-light", target="/test")
    try:
        say(page, "I need to block a lost card.")
        actions = page.get_by_role("group", name="Session actions")
        make = actions.get_by_role("button", name="Make simulated caller")
        expect(make).to_have_attribute("aria-disabled", "false")
        make.click()
        expect(actions.get_by_role("status")).to_contain_text("Opening the form ends this test")

        page.evaluate("window.testLabVisit = true")
        page.get_by_test_id("nav-studio").click()
        studio = page.get_by_role("heading", name="Agent Studio", exact=True)
        expect(studio).to_be_visible()
        assert page.evaluate("window.testLabVisit"), "the sidebar must not reload the document"
        visited: list[str] = []
        page.on(
            "framenavigated",
            lambda frame: visited.append(frame.url) if frame == page.main_frame else None,
        )
        fixture_call(host, "/_test/written/send", complete=True)
        expect(page).to_have_url(host["ui"] + "/studio")
        expect(studio).to_be_visible()

        page.get_by_test_id("nav-callers").click()
        expect(page).to_have_url(re.compile(r"/callers/?$"))
        new = page.get_by_role("button", name="New caller", exact=True)
        expect(new).to_be_visible()
        assert not any(FORM.search(url) for url in visited), "the late reply opened the caller form"
        new.click()
        expect(page).to_have_url(FORM)
        expect(page.get_by_role("textbox", name="Name", exact=True)).to_have_value("")
        expect(page.get_by_role("group", name=re.compile("A model wrote this"))).to_have_count(0)
    finally:
        fixture_call(host, "/_test/written/send")
        context.close()


def test_the_button_needs_the_editor_role_and_the_evaluation_setting(browser: Browser, host):
    fixture_call(host, "/_test/judges/gates")
    context, page = signed_in(browser, host, user="writer-light", target="/test")

    def offered(count: int) -> None:
        page.goto(host["ui"] + "/test", wait_until="networkidle")
        say(page, "Hello")
        expect(page.get_by_role("tabpanel", name="Trace")).to_contain_text("Turn 1")
        expect(page.get_by_role("button", name="Make simulated caller")).to_have_count(count)

    try:
        offered(1)
        fixture_call(host, "/_test/judges/missing")
        offered(0)
        fixture_call(host, "/_test/judges/gates")
        assert context.request.get(host["ui"] + "/_test/tester-only/true").ok
        login = host["management"] + "/_test/login/writer-light"
        context.request.get(login, params={"roles": "tester", "target": "/test"})
        offered(0)
    finally:
        context.request.get(host["ui"] + "/_test/tester-only/false")
        context.close()
