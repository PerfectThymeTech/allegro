"""Judging a turn of Test Lab in a real browser, over a double that answers for the runtime."""

import json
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

PRIVATE = "made-up-card-372"


@pytest.fixture(scope="module")
def host(editor_host_factory):
    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=("judge-light", "judge-dark", "status-one"),
        mode="local",
        shell_v2=DISPLAY,
        privacy_marker=PRIVATE,
    ) as host:
        yield host
    host["check_privacy"]()


def section(page: Page):
    return page.get_by_role("region", name="Judges on this turn")


def press(page: Page, control) -> None:
    tab_to(page, control, limit=80)
    page.keyboard.press("Enter")


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_an_editor_judges_a_turn_with_the_keyboard(browser: Browser, host, theme):
    fixture_call(host, "/_test/judges/empty")
    with new_context(browser, host, stored=theme, reduced=True) as context:
        login = host["management"] + f"/_test/login/judge-{theme}"
        assert context.request.get(login, params={"roles": "editor+tester", "target": "/test"}).ok
        page = context.new_page()
        page.set_viewport_size({"width": 320, "height": 900})
        silent = []

        def relay(socket):
            server = socket.connect_to_server()
            socket.on_message(server.send)

            def receive(message):
                kind = json.loads(message)["type"]
                if not silent or not kind.startswith(("text.", "turn.")):
                    socket.send(message)

            server.on_message(receive)

        page.route_web_socket(re.compile("/v1/console/sessions"), relay)
        page.goto(host["ui"] + "/test", wait_until="networkidle")
        expect_theme(page, theme)
        judges, rows = section(page), section(page).get_by_role("listitem")
        button = judges.get_by_role("button", name="Judge this turn")
        status = judges.get_by_role("status")
        first = page.get_by_role("button", name="Show trace, turn 1")
        second = page.get_by_role("button", name="Show trace, turn 2")

        say(page, PRIVATE)
        expect(judges).to_contain_text("No judge fits this turn.")
        expect(judges.get_by_role("link", name="Open Judges")).to_have_attribute("href", "/judges")
        fixture_call(host, "/_test/judges/gates")
        say(page, "And now?")

        press(page, button)
        expect(rows).to_have_count(3)
        expect(rows.filter(has_text="The calm one read 2 turns.")).to_contain_text("Pass")
        expect(rows.filter(has_text="The strict one read 2 turns.")).to_contain_text("Fail")
        expect(rows.filter(has_text="The busy one")).to_contain_text("Error")
        expect(status).to_have_text("Turn 2 is judged: 1 of 2 passed · 1 error.")
        expect(judges).to_contain_text("This turn is judged.")
        expect(button).to_be_focused()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        check_axe(page, "#caller-content")

        press(page, judges.get_by_role("button", name="Retry The busy one"))
        expect(rows.filter(has_text="The busy one read 2 turns.")).to_be_focused()
        expect(status).to_have_text("Turn 2 is judged: 2 of 3 passed.")
        expect(judges.get_by_role("button", name="Retry")).to_have_count(0)

        first.press("Enter")
        expect(rows).to_have_count(0)
        expect(button).to_have_attribute("aria-disabled", "false")
        second.press("Enter")
        expect(rows).to_have_count(3)

        # The reply to the third message never comes, and the session ends.
        silent.append(True)
        page.get_by_label("Message", exact=True).fill("Anyone?")
        page.get_by_label("Message", exact=True).press("Enter")
        expect(page.locator("#test-messages")).to_contain_text("Anyone?")
        page.get_by_role("button", name="End", exact=True).press("Enter")
        page.get_by_role("button", name="Show trace, turn 3").press("Enter")
        expect(judges).to_contain_text("This turn has no answer to judge.")
        expect(button).to_have_attribute("aria-disabled", "true")
        second.press("Enter")
        expect(rows).to_have_count(3)

        silent.clear()
        page.get_by_role("button", name="New session").press("Enter")
        page.get_by_role("dialog").get_by_role("button", name="Start").press("Enter")
        expect(judges).to_have_count(0)
        say(page, "Fresh")
        expect(button).to_have_attribute("aria-disabled", "false")
        expect(rows).to_have_count(0)
        button.press("Enter")
        expect(rows).to_have_count(3)
        page.reload(wait_until="networkidle")
        say(page, "Again")
        expect(button).to_have_attribute("aria-disabled", "false")
        expect(rows).to_have_count(0)


def test_the_section_needs_the_editor_role_and_the_evaluation_setting(browser: Browser, host):
    fixture_call(host, "/_test/judges/gates")
    context, page = signed_in(browser, host, user="judge-light", target="/test")

    def offered(count: int) -> None:
        page.goto(host["ui"] + "/test", wait_until="networkidle")
        say(page, "Hello")
        expect(page.get_by_role("tabpanel", name="Trace")).to_contain_text("Turn 1")
        expect(section(page)).to_have_count(count)

    try:
        offered(1)
        fixture_call(host, "/_test/judges/missing")
        offered(0)
        fixture_call(host, "/_test/judges/gates")
        assert context.request.get(host["ui"] + "/_test/tester-only/true").ok
        login = host["management"] + "/_test/login/judge-light"
        context.request.get(login, params={"roles": "tester", "target": "/test"})
        offered(0)
    finally:
        context.request.get(host["ui"] + "/_test/tester-only/false")
        context.close()


def test_sidebar_navigation_cancels_running_judges_without_starting_queued_work(browser, host):
    fixture_call(host, "/_test/judges/held")
    context, page = signed_in(browser, host, user="judge-light", target="/test")

    def wait_for_judges(cancelled: int) -> None:
        page.wait_for_function(
            """async cancelled => {
                const response = await fetch('/_test/judges/progress', {cache: 'no-store'});
                if (!response.ok) return false;
                const progress = await response.json();
                return progress.started === 2 && progress.cancelled === cancelled;
            }""",
            arg=cancelled,
        )

    try:
        say(page, "Synthetic question")
        section(page).get_by_role("button", name="Judge this turn").click()
        wait_for_judges(0)
        page.evaluate("window.testLabVisit = true")
        page.get_by_test_id("nav-judges").click()
        expect(page).to_have_url(re.compile(r"/judges/?$"))
        assert page.evaluate("window.testLabVisit"), "the sidebar must not reload the document"
        wait_for_judges(2)
    finally:
        fixture_call(host, "/_test/judges/release")
        context.close()
