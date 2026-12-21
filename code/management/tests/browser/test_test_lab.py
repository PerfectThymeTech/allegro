"""Single-channel Test Lab journeys on the explicitly opted-in editor double."""

import json
import re

import pytest
from playwright.sync_api import expect

from tests.browser.test_frame import DISPLAY, signed_in
from tests.conftest import configuration_graph_document

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def lab_host(editor_host_factory):
    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=("frame-one", "lab-click", "lab-role"),
        mode="local",
        shell_v2=DISPLAY,
        test_lab=True,
    ) as host:
        yield host


def test_lab_denies_tester_only_including_availability(browser, lab_host):
    context, page = signed_in(browser, lab_host, user="lab-role", roles="tester", target="/test")
    try:
        expect(page.get_by_text("Role required", exact=True)).to_be_visible()
        expect(page.get_by_label("Message", exact=True)).to_have_count(0)
        probe = lab_host["ui"] + "/v1/console/recording-availability"
        headers = {"Origin": lab_host["ui"]}
        denied = context.request.get(probe, headers=headers)
        assert denied.status == 403 and denied.json() == {"available": False}
        assert denied.headers["cache-control"] == "no-store"
        assert context.request.get(lab_host["ui"] + "/_test/tester-only/true").ok
        assert context.request.get(probe, headers=headers).status == 200
        page.reload()
        expect(page.get_by_label("Message", exact=True)).to_be_visible()
    finally:
        context.request.get(lab_host["ui"] + "/_test/tester-only/false")
        context.close()


def test_lab_keyboard_first_send_is_once_after_ready_and_leaving_stops(browser, lab_host):
    context = browser.new_context(ignore_https_errors=True)
    context.add_cookies(lab_host["sessions"]["frame-one"])
    page = context.new_page()
    tickets, wire = [], []

    def observe(socket):
        if socket.url.endswith("/v1/console/sessions"):
            wire.append("socket")
            for event in ("framesent", "framereceived"):
                socket.on(event, lambda data: wire.append(json.loads(data)["type"]))

    page.on("websocket", observe)
    page.on(
        "request", lambda req: tickets.append(req.method) if req.url.endswith("/tickets") else None
    )
    page.add_init_script("""window.captureCount = 0;
        navigator.mediaDevices.getUserMedia = async () => {
            window.captureCount++; throw Error();
        };""")
    try:
        page.goto(lab_host["ui"] + "/test")
        message = page.get_by_label("Message", exact=True)
        expect(message).to_be_visible()
        expect(page.get_by_test_id("nav-test")).to_have_attribute("aria-current", "page")
        message.fill("discard me")
        page.reload()
        expect(message).to_have_value("")
        expect(page.locator("#test-status")).to_have_text("Not started")
        expect(page.locator("#test-session")).to_be_hidden()
        assert not wire and not tickets and page.evaluate("captureCount") == 0
        message.fill("   ")
        message.press("Enter")
        message.fill("é" * 2048 + "x")
        message.press("Enter")
        expect(page.get_by_role("alert").filter(has_text="4 KiB")).to_be_visible()
        message.fill("  First")
        message.press("Space")
        message.press("Shift+Enter")
        message.press("a")
        message.dispatch_event("keydown", {"key": "Enter", "isComposing": True})
        message.dispatch_event("keydown", {"key": "Enter", "repeat": True})
        expect(message).to_have_value("  First \na")
        assert not wire and not tickets
        lookups = []
        page.on(
            "request", lambda req: lookups.append(req.url) if "/configuration" in req.url else None
        )
        message.press("Enter")
        message.press("Enter")
        expect(page.locator("#test-status")).to_contain_text("Live")
        expect(message).to_be_focused()
        expect(message).to_have_value("")
        thread = page.get_by_role("region", name="Conversation")
        expect(thread).to_contain_text("Synthetic shared reply")
        caller = thread.locator('[data-speaker="user"]')
        expect(caller).to_have_count(1)
        assert "First \na" in caller.inner_text() and "  First" not in caller.inner_text()
        assert wire.index("ready") < wire.index("text.submit")
        expect(page.get_by_role("button", name="Start voice")).to_be_disabled()
        message.press("Space")
        message.press("Enter")
        assert wire.count("text.submit") == wire.count("socket") == 1
        assert tickets == ["POST"] and page.evaluate("captureCount") == 0
        expect(thread).to_have_attribute("aria-live", "off")
        expect(thread.locator("article")).to_have_count(3)
        expect(thread.locator('[data-speaker="assistant"]')).to_have_count(2)
        expect(thread.get_by_text("· Agent", exact=True)).to_have_count(2)
        expect(thread).not_to_contain_text("agent-")
        bar = page.locator("#test-session")
        expect(bar).to_be_visible()
        expect(bar).to_contain_text("Text")
        expect(bar).to_contain_text("Now with")
        expect(bar.get_by_text("Agent", exact=True)).to_be_visible()
        expect(page.locator("#test-elapsed")).to_have_text(re.compile(r"00:\d\d"))
        expect(page.locator("#test-completion")).to_have_attribute("aria-live", "polite")
        expect(page.locator("#test-completion")).to_contain_text("Synthetic shared reply")
        assert "agent.changed" in wire and wire.count("text.completed") == 2 and not lookups
        page.get_by_test_id("nav-overview").click()
        expect(page.get_by_test_id("test-left-notice")).to_be_visible()
        page.get_by_test_id("nav-test").click()
        expect(page.locator("#test-status")).to_have_text("Not started")
        expect(thread).not_to_contain_text("First")
        expect(page.locator("#test-completion")).to_be_empty()
        assert tickets == ["POST"]
    finally:
        context.close()


def test_lab_send_button_accepts_exact_utf8_limit(browser, lab_host):
    context, page = signed_in(browser, lab_host, user="lab-click", target="/test")
    try:
        message = page.get_by_label("Message", exact=True)
        message.fill("é" * 2048)
        send = page.get_by_role("button", name="Send text")
        send.dblclick()
        expect(page.locator("#test-messages")).to_contain_text("Synthetic shared reply")
        expect(page.locator('[data-speaker="user"]')).to_have_count(1)
        expect(message).to_be_focused()
    finally:
        context.close()
