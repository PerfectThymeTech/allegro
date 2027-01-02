"""Single-channel Test Lab journeys on the editor double of Console v2."""

import json
import re

import pytest
from playwright.sync_api import Error, expect

from management_app.services.configuration_validation import GRAPH_FIELDS
from tests.browser.test_command_palette import wait_until
from tests.browser.test_configuration_editor import api_client, publish_graph
from tests.browser.test_drafts import save
from tests.browser.test_frame import DISPLAY, USERS, signed_in
from tests.browser.test_theme import MOTION, expect_theme, new_context, tab_to, token
from tests.conftest import (
    EXPECT_TIMEOUT_MS,
    capability_graph_document,
    configuration_graph_document,
)

pytestmark = pytest.mark.browser
PRIVATE_MARKER = "synthetic-lab-private-132"
ENDED = "This session ended. Start a new session."


@pytest.fixture(scope="module")
def lab_host(editor_host_factory):
    graph = configuration_graph_document()
    # The stub routes to either community.
    names = {
        "agent-welcome": "Reception",
        "agent-alpha": "Switchboard A",
        "agent-beta": "Switchboard B",
    }
    for agent in graph["agents"]:
        agent["name"] = names.get(agent["agentId"], agent["name"])
    with editor_host_factory(
        graph=graph,
        identities=(
            "frame-one",
            "lab-click",
            "lab-role",
            "lab-denied",
            "lab-late",
            "lab-voice",
            "lab-no-model",
            "lab-clock",
            "lab-end",
            "lab-revoke",
            "lab-device",
            "lab-replace",
            "lab-missing",
            "lab-display",
            "lab-private",
            "lab-focus-text",
            "lab-focus-voice",
            "lab-focus-other",
            "lab-choice-light",
            "lab-choice-dark",
            "lab-choice-text",
            "lab-choice-newer",
            "lab-choice-language",
            "lab-revision-light",
            "lab-revision-dark",
            "lab-revision-more",
            "lab-replay-end",
            "lab-facts",
            "lab-trace-light",
            "lab-trace-dark",
            *(
                f"lab-race-{code}-{cleanup}"
                for code in ("inactivity", "time_limit", "ended_by_server")
                for cleanup in ("complete", "pending")
            ),
        ),
        mode="local",
        shell_v2=DISPLAY,
        privacy_marker=PRIVATE_MARKER,
    ) as host:
        yield host
    assert all(process.poll() is not None for process in host["processes"])
    host["check_privacy"]()


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("reduced", [False, True])
def test_lab_responsive_keyboard_and_motion(browser, lab_host, theme, reduced):
    with new_context(browser, lab_host, stored=theme, reduced=reduced) as context:
        context.add_cookies(lab_host["sessions"]["lab-display"])
        page = context.new_page()
        page.goto(lab_host["ui"] + "/configuration/test", wait_until="networkidle")
        new = page.get_by_role("button", name="New session")
        expect(new).to_be_enabled()
        expect_theme(page, theme)
        thread = page.get_by_role("region", name="Conversation")
        tabs = page.get_by_role("tablist", name="Behind the scenes")
        menu = page.get_by_role("button", name="Menu", exact=True)
        for width in (1181, 1180, 768, 767, 320):
            page.set_viewport_size({"width": width, "height": 800})
            expect(menu).to_be_visible(visible=width < 768)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
            conversation, panel = thread.bounding_box(), tabs.bounding_box()
            assert conversation and panel
            if width > 1180:
                assert panel["x"] >= conversation["x"] + conversation["width"]
            else:
                assert panel["y"] >= conversation["y"] + conversation["height"]
            if width == 1181:
                tab_to(page, new)
            else:
                for _ in range(10):
                    page.keyboard.press("Shift+Tab")
                    if new.evaluate("button => button === document.activeElement"):
                        break
            expect(new).to_be_focused()
            assert new.evaluate("button => getComputedStyle(button).outlineStyle !== 'none'")
            page.keyboard.press("Enter")
            dialog = page.get_by_role("dialog")
            expect(dialog.get_by_role("radio", name="Text")).to_be_focused()
            assert dialog.evaluate("d => d.scrollWidth <= d.clientWidth")
            page.keyboard.press("Escape")
            expect(new).to_be_focused()
            tab_to(page, page.get_by_role("tab", name="Trace"))
            page.keyboard.press("ArrowRight")
            expect(page.get_by_role("tab", name="Session")).to_be_focused()
            expect(page.get_by_text("Starts with the first message", exact=True)).to_be_visible()
            page.keyboard.press("ArrowLeft")
            expect(page.get_by_text("No trace yet", exact=True)).to_be_visible()
            if reduced:
                assert page.evaluate(MOTION) == {"animations": [], "transitions": []}
        assert page.evaluate("performance.getEntriesByType('navigation')[0].type") != "reload"


def test_lab_private_content_never_enters_shell_or_diagnostics(browser, lab_host):
    with browser.new_context(ignore_https_errors=True) as context:
        context.add_cookies(lab_host["sessions"]["lab-private"])
        page = context.new_page()
        leaks = []

        def inspect(value):
            if PRIVATE_MARKER in str(value):
                leaks.append(True)

        def observe(socket):
            inspect(socket.url)
            if not socket.url.endswith("/v1/console/sessions"):
                socket.on("framesent", inspect)
                socket.on("framereceived", inspect)

        page.on("websocket", observe)
        page.on("request", lambda request: inspect((request.url, request.post_data_buffer)))
        page.on("console", lambda message: inspect(message.text))
        page.on("pageerror", inspect)
        page.goto(lab_host["ui"] + "/test", wait_until="networkidle")
        message = page.get_by_label("Message", exact=True)
        message.fill(PRIVATE_MARKER)
        message.press("Enter")
        expect(page.locator("#test-messages")).to_contain_text("Synthetic shared reply")
        page.get_by_role("button", name="End", exact=True).click()
        expect(page.locator("#test-status")).to_have_text("Ended")
        assert page.locator("#test-messages").evaluate(
            "(thread, marker) => thread.textContent.includes(marker)", PRIVATE_MARKER
        )
        inspect(page.evaluate("JSON.stringify([location.href, localStorage, sessionStorage])"))
        page.reload(wait_until="networkidle")
        expect(page.locator("#test-status")).to_have_text("Not started")
        inspect(page.locator("body").inner_text())
        inspect(context.storage_state(indexed_db=True))
        lab_host["check_privacy"]()
        assert not leaks


def test_lab_unselected_host_preserves_published_test(browser, editor_host_factory):
    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=("frame-one",),
        mode="local",
    ) as host:
        context, page = signed_in(browser, host, target="/test")
        try:
            page.evaluate("localStorage.setItem('test_lab', 'true')")
            page.goto(host["ui"] + "/test?test_lab=true#lab", wait_until="networkidle")
            start = page.get_by_role("button", name="Start published test")
            expect(start).to_be_enabled()
            expect(page.get_by_role("button", name="New session")).to_have_count(0)
            expect(page.get_by_label("Mode", exact=True)).to_have_value("text")
            start.press("Enter")
            expect(page.locator("#test-status")).to_have_text("ready")
            page.get_by_role("button", name="Stop test").press("Enter")
            expect(page.locator("#test-status")).to_have_text("ended")
            expect(page.locator("#test-messages")).to_be_empty()
            expect(start).to_be_enabled()
        finally:
            context.close()


def test_lab_denies_tester_only_but_answers_availability(browser, lab_host):
    context, page = signed_in(browser, lab_host, user="lab-role", roles="tester", target="/test")
    try:
        expect(page.get_by_text("Role required", exact=True)).to_be_visible()
        expect(page.get_by_label("Message", exact=True)).to_have_count(0)
        probe = lab_host["ui"] + "/v1/console/recording-availability"
        headers = {"Origin": lab_host["ui"]}
        answer = context.request.get(probe, headers=headers)
        assert answer.status == 200 and answer.json().keys() == {"available"}
        assert answer.headers["cache-control"] == "no-store"
        assert context.request.get(lab_host["ui"] + "/_test/tester-only/true").ok
        assert context.request.get(probe, headers=headers).status == 200
        page.reload()
        message = page.get_by_label("Message", exact=True)
        expect(message).to_be_visible()
        message.fill("Unsent fixture draft")
        assert context.request.get(lab_host["ui"] + "/_test/tester-only/false").ok
        page.evaluate("window.dispatchEvent(new Event('focus'))")
        expect(page.get_by_text("Role required", exact=True)).to_be_visible(timeout=5000)
        expect(message).to_have_count(0)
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
        # The greeting keeps its agent's name after the handover that the first message causes.
        expect(thread.locator('article[data-turn="assistant"] header strong')).to_have_text(
            ["Reception", re.compile("^Switchboard [AB]$")]
        )
        page.get_by_role("tab", name="Session").click()
        expect(page.get_by_role("tabpanel", name="Session")).to_contain_text("Reception")
        expect(thread).not_to_contain_text("agent-")
        bar = page.locator("#test-session")
        expect(bar).to_be_visible()
        expect(bar).to_contain_text("Text")
        expect(bar).to_contain_text("Now with")
        answered = thread.locator('article[data-turn="assistant"] header strong').last.inner_text()
        expect(bar.locator("#test-agent-label")).to_have_text(answered)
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


@pytest.mark.parametrize("departure", ["hide", "revoke"])
def test_lab_end_keeps_only_read_only_thread_until_departure(browser, lab_host, departure):
    user = "lab-revoke" if departure == "revoke" else "lab-end"
    context, page = signed_in(browser, lab_host, user=user, target="/test")
    try:
        end = page.get_by_role("button", name="End", exact=True)
        expect(end).to_be_hidden()
        message = page.get_by_label("Message", exact=True)
        message.fill("Synthetic review")
        message.press("Enter")
        thread = page.locator("#test-messages")
        expect(thread).to_contain_text("Synthetic shared reply")
        message.fill("unsent")
        end.press("Enter", timeout=3000)
        expect(page.locator("#test-status")).to_have_text("Ended")
        expect(thread).to_contain_text("Synthetic review")
        expect(thread).to_contain_text("Synthetic shared reply")
        expect(page.locator("#test-session")).to_be_visible()
        expect(end).to_be_hidden()
        expect(message).to_have_value("")
        expect(message).to_be_disabled()
        expect(message).to_have_attribute("placeholder", ENDED)
        expect(page.get_by_role("button", name="Start voice")).to_be_disabled()
        expect(page.locator("#test-completion")).to_contain_text("Synthetic shared reply")
        if departure == "hide":
            page.evaluate("""() => {
                Object.defineProperty(document, 'visibilityState', {value: 'hidden'});
                document.dispatchEvent(new Event('visibilitychange'));
            }""")
            expect(thread).to_be_empty()
            expect(page.locator("#test-completion")).to_be_empty()
            with page.expect_navigation():
                page.evaluate(
                    "dispatchEvent(new PageTransitionEvent('pageshow', {persisted:true}))"
                )
            expect(page.locator("#test-status")).to_have_text("Not started")
        else:
            login = lab_host["management"] + "/_test/login/lab-revoke?roles=editor"
            assert context.request.get(login).ok
            page.evaluate("window.dispatchEvent(new Event('focus'))")
            expect(page.get_by_text("Role required", exact=True)).to_be_visible()
            expect(message).to_have_count(0)
        expect(page.locator("body")).not_to_contain_text("Synthetic review")
        expect(page.locator("body")).not_to_contain_text("Synthetic shared reply")
    finally:
        context.close()


def test_lab_ended_field_hands_over_the_focus_and_comes_back(browser, lab_host):
    context, page = signed_in(browser, lab_host, user="lab-end", target="/test")
    release = []

    def relay(socket):
        server = socket.connect_to_server()
        socket.on_message(server.send)

        def receive(event):
            if json.loads(event)["type"] == "ended":
                release.append(lambda: socket.send(event))
            else:
                socket.send(event)

        server.on_message(receive)
        # The service closes the socket right after `ended`, which would overtake the held message.
        server.on_close(lambda code, reason: None)

    page.route_web_socket(re.compile("/v1/console/sessions"), relay)
    try:
        page.reload(wait_until="networkidle")
        message = page.get_by_label("Message", exact=True)
        usual = message.get_attribute("placeholder")
        message.fill("Synthetic review")
        message.press("Enter")
        expect(page.locator("#test-messages")).to_contain_text("Synthetic shared reply")
        page.get_by_role("button", name="End", exact=True).click()
        expect(page.locator("#test-status")).to_have_text("Stopping…")
        # The person returns to the field before the end is confirmed.
        message.focus()
        expect(message).to_have_attribute("placeholder", usual)
        wait_until(page, lambda: bool(release))
        release.pop()()
        new = page.get_by_role("button", name="New session")
        expect(new).to_be_focused()
        expect(message).to_be_disabled()

        new.press("Enter")
        page.get_by_role("dialog").get_by_role("button", name="Start", exact=True).click()
        expect(page.locator("#test-status")).to_have_text("Live")
        expect(message).to_be_editable()
        expect(message).to_have_attribute("placeholder", usual)
        expect(message).to_be_focused()
    finally:
        context.close()


@pytest.fixture
def voice_page(browser, lab_host, request):
    context = new_context(
        browser, lab_host, stored="dark" if request.param.endswith("-dark") else "light"
    )
    context.add_cookies(lab_host["sessions"][request.param])
    page = context.new_page()
    page.route(
        "**/v1/console/recording-availability",
        lambda route: (
            route.abort()
            if request.param == "lab-denied"
            else route.fulfill(json={"available": True})
        ),
    )
    page.add_init_script("""
        window.media = {requests: 0, stopped: 0, tickets: [], commands: [], frames: 0};
        navigator.mediaDevices.getUserMedia = async () => {
            media.requests++;
            throw new DOMException("Synthetic", "NotAllowedError");
        };
        const nativeFetch = window.fetch;
        window.fetch = (url, init) => {
            if (url === '/v1/console/tickets') {
                const {mode, record = false, voice = null, revision = null, language = null} =
                    JSON.parse(init.body);
                media.tickets.push([mode, record, media.requests]);
                (media.revisions ??= []).push(revision);
                (media.voices ??= []).push(voice);
                (media.languages ??= []).push(language);
            }
            return nativeFetch(url, init);
        };
    """)
    try:
        page.goto(lab_host["ui"] + "/test", wait_until="networkidle")
        expect(page.get_by_role("button", name="Start voice")).to_be_enabled(timeout=5000)
        yield page
    finally:
        context.close()


@pytest.mark.parametrize("voice_page", ["lab-denied"], indirect=True)
def test_lab_failed_probe_devices_and_denied_mic_leave_text_available(voice_page):
    page = voice_page
    expect(page.get_by_role("switch", name="Record this session")).to_be_hidden()
    page.evaluate("""() => {
        navigator.mediaDevices.enumerateDevices = async () => {
            throw Error("Synthetic device failure");
        };
    }""")
    devices = page.get_by_role("button", name="Audio devices")
    devices.press("Space")
    microphone = page.get_by_label("Microphone", exact=True)
    expect(microphone).to_be_focused()
    expect(microphone).to_have_value("")
    expect(page.get_by_label("Output", exact=True)).to_have_value("")
    expect(page.locator("#test-device-status")).to_contain_text("Unavailable")
    page.keyboard.press("Escape")
    expect(devices).to_be_focused()
    page.get_by_role("tab", name="Trace").press("Space")
    page.get_by_label("Message", exact=True).press("Space")
    assert page.evaluate("media.requests") == 0
    page.get_by_role("region", name="Conversation").press("Space")
    expect(page.locator("#test-error")).to_contain_text("Permission denied")
    assert page.evaluate("media.requests === 1 && !media.tickets.length")
    message = page.get_by_label("Message", exact=True)
    message.fill("Text instead")
    message.press("Enter")
    expect(page.locator("#test-messages")).to_contain_text("Synthetic shared reply")
    assert page.evaluate("media.tickets") == [["text", False, 1]]


@pytest.mark.parametrize("voice_page", ["lab-late"], indirect=True)
def test_lab_permission_locks_consent_and_disposes_late_tracks(voice_page):
    page = voice_page
    page.evaluate("""() => {
        navigator.mediaDevices.getUserMedia = () => {
            media.requests++;
            return new Promise(resolve => media.resolve = resolve);
        };
    }""")
    choice = page.get_by_role("switch", name="Record this session")
    expect(choice).not_to_be_checked()
    expect(page.locator("#test-record-note")).to_contain_text("30 days")
    choice.press("Space")
    expect(choice).to_be_checked()
    assert page.evaluate("media.requests") == 0
    page.get_by_role("button", name="Start voice").click()
    expect(choice).to_be_disabled()
    expect(page.locator("#test-status")).to_have_text("Connecting…")
    page.get_by_role("region", name="Conversation").press("Space")
    # Check the reset synchronously: pagehide can unmount the authorized controls.
    assert choice.evaluate("""choice => {
        window.dispatchEvent(new Event("pagehide"));
        media.resolve({getTracks: () => [{stop: () => media.stopped++}]});
        return choice.ariaChecked === "false";
    }""")
    page.wait_for_function("media.stopped === 1")
    assert page.evaluate("media.requests === 1 && !media.tickets.length")


@pytest.mark.parametrize("voice_page", ["lab-late"], indirect=True)
def test_lab_retry_needs_fresh_voice_consent(voice_page):
    page = voice_page
    choice = page.get_by_role("switch", name="Record this session")
    choice.click()
    page.get_by_role("button", name="Start voice").click()
    expect(page.locator("#test-error")).to_contain_text("Permission denied")
    expect(choice).to_be_visible()
    expect(choice).not_to_be_checked()
    expect(page.get_by_role("button", name="Start voice")).to_be_enabled()
    assert page.evaluate("media.requests === 1 && !media.tickets.length")


def install_synthetic_microphone(page):
    page.evaluate("""() => {
        const send = WebSocket.prototype.send;
        WebSocket.prototype.send = function(value) {
            if (this.url.endsWith('/v1/console/sessions')) {
                media.socket = this;
                if (value instanceof ArrayBuffer) media.frames++;
                else media.commands.push(JSON.parse(value).type);
            }
            return send.call(this, value);
        };
        const createGain = AudioContext.prototype.createGain;
        AudioContext.prototype.createGain = function() {
            return media.gain = createGain.call(this);
        };
        navigator.mediaDevices.getUserMedia = async () => {
            media.requests++;
            const source = new AudioContext({sampleRate: 24000});
            const oscillator = source.createOscillator();
            const destination = source.createMediaStreamDestination();
            oscillator.connect(destination); oscillator.start(); await source.resume();
            const track = media.track = destination.stream.getAudioTracks()[0];
            const stop = track.stop.bind(track);
            track.stop = () => { stop(); oscillator.stop(); void source.close(); media.stopped++; };
            return destination.stream;
        };
    }""")


def test_lab_session_facts_are_copied_and_stay_after_the_end(browser, lab_host):
    with browser.new_context(ignore_https_errors=True) as context:
        context.grant_permissions(["clipboard-read", "clipboard-write"], origin=lab_host["ui"])
        context.add_cookies(lab_host["sessions"]["lab-facts"])
        page = context.new_page()
        page.goto(lab_host["ui"] + "/test", wait_until="networkidle")
        page.get_by_role("tab", name="Session").click()
        panel = page.get_by_role("tabpanel", name="Session")
        toast = page.locator(".allegro-toast-region")
        expect(panel).to_contain_text("Starts with the first message")
        expect(panel).to_contain_text("2 minutes")
        message = page.get_by_label("Message", exact=True)
        message.fill("First")
        message.press("Enter")
        expect(page.locator("#test-messages")).to_contain_text("Synthetic shared reply")
        expect(panel).to_contain_text("Only its owner can see the conversation, and it is deleted")
        expect(panel).to_contain_text("editors can see a short summary for 30 days.")
        for name in ("revision", "conversation"):
            page.get_by_role("button", name=f"Copy {name} id").press("Enter")
            expect(toast).to_have_text(f"{name.capitalize()} id copied")
            shown = page.locator(f"#test-session-{name}").inner_text()
            assert shown and page.evaluate("navigator.clipboard.readText()") == shown
        page.get_by_role("button", name="End", exact=True).click()
        expect(page.locator("#test-status")).to_have_text("Ended")
        pick_voice(page, "Quartz")
        expect(page.locator("#test-voice-choice")).to_contain_text("Quartz")
        expect(page.locator("#test-session-conversation")).to_have_text(shown)
        expect(panel).not_to_contain_text("test only")
        page.evaluate("""() => {
            navigator.clipboard.writeText = () => Promise.reject(Error('refused'));
        }""")
        page.get_by_role("button", name="Copy revision id").click()
        expect(toast).to_have_text("Couldn't copy. Select the id and copy it.")
        # The Trace tab was filled while the other one was open.
        page.get_by_role("tab", name="Trace").click()
        expect(page.get_by_role("tabpanel", name="Trace")).to_contain_text(NO_TIMING)


def say(page, words):
    replies = page.locator("#test-messages").get_by_text("Synthetic shared reply")
    count = replies.count()
    page.get_by_label("Message", exact=True).fill(words)
    page.get_by_label("Message", exact=True).press("Enter")
    expect(replies).to_have_count(count + 1)


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_lab_keyboard_selects_an_earlier_turn_and_goes_back(browser, lab_host, theme):
    with new_context(browser, lab_host, stored=theme, reduced=True) as context:
        context.add_cookies(lab_host["sessions"][f"lab-trace-{theme}"])
        page = context.new_page()
        page.set_viewport_size({"width": 320, "height": 900})

        def relay(socket):
            # The first message is sent while the greeting is written. Each answer keeps its own
            # event, with known numbers. The event of the second one gets lost.
            answers = []
            server = socket.connect_to_server()
            socket.on_message(server.send)

            def receive(message):
                event = json.loads(message)
                if event["type"] == "turn.timing":
                    answers.append(event["timing"]["messageId"])
                    if len(answers) == 2:
                        return
                    event["timing"] = turn_timing(messageId=answers[-1])
                socket.send(json.dumps(event))

            server.on_message(receive)

        page.route_web_socket(re.compile("/v1/console/sessions"), relay)
        page.goto(lab_host["ui"] + "/test", wait_until="networkidle")
        panel = page.get_by_role("tabpanel", name="Trace")
        title = panel.get_by_role("heading")
        back = panel.get_by_role("button", name="Show last turn")
        marked = page.locator("#test-messages").get_by_text("Selected", exact=True)
        say(page, "First")
        say(page, "Second")
        expect(title).to_have_text("Turn 2")
        expect(back).to_be_hidden()
        expect(marked.filter(visible=True)).to_have_count(0)

        page.get_by_role("tab", name="Session").press("Enter")
        first = page.get_by_role("button", name="Show trace, turn 1")
        tab_to(page, first)
        page.keyboard.press("Enter")
        expect(title).to_have_text("Turn 1")
        expect(panel).to_contain_text("Total 900 ms")
        expect(first).to_be_focused()
        expect(first).to_have_attribute("aria-pressed", "true")
        expect(marked.filter(visible=True)).to_have_count(1)
        left = "part => Math.round(part.getBoundingClientRect().left)"
        chip = page.locator("#test-messages [data-kind=turn] li").first
        reply = page.locator("#test-messages article[data-turn=assistant] > div").first
        assert chip.evaluate(left) == reply.evaluate(left)
        say(page, "Third")
        third = page.get_by_role("button", name="Show trace, turn 3")
        expect(third).to_have_attribute("aria-pressed", "false")
        expect(title).to_have_text("Turn 1")
        for region in ("#test-messages", "#test-trace"):
            assert page.locator(region).evaluate("part => part.scrollWidth <= part.clientWidth")
        assert page.evaluate(MOTION) == {"animations": [], "transitions": []}

        tab_to(page, back)
        page.keyboard.press("Enter")
        expect(title).to_have_text("Turn 3")
        expect(title).to_be_focused()
        expect(back).to_be_hidden()
        expect(first).to_have_attribute("aria-pressed", "false")
        expect(marked.filter(visible=True)).to_have_count(0)

        page.get_by_role("button", name="Show trace, turn 2").press("Space")
        expect(title).to_have_text("Turn 2")
        expect(panel).to_contain_text(NO_TIMING)
        page.get_by_role("button", name="New session").press("Enter")
        dialog = page.get_by_role("dialog")
        dialog.get_by_role("radio", name="Text").check()
        dialog.get_by_role("button", name="End and start").press("Enter")
        expect(panel).to_contain_text(NO_TRACE[0])
        expect(page.get_by_role("button", name="Show trace")).to_have_count(0)
        say(page, "Fresh")
        expect(title).to_have_text("Turn 1")
        expect(back).to_be_hidden()


def pick_voice(page, name):
    page.locator("#test-voice-choice").press("Enter")
    page.get_by_role("option", name=name).press("Enter")


@pytest.mark.parametrize("voice_page", ["lab-choice-light", "lab-choice-dark"], indirect=True)
def test_lab_voice_choice_restarts_a_voice_session_only_after_confirmation(voice_page):
    page = voice_page
    install_synthetic_microphone(page)
    choice = page.locator("#test-voice-choice")
    status = page.locator("#test-status")
    dialog = page.get_by_role("alertdialog")
    mic = page.locator("#test-voice-action")
    message = page.get_by_label("Message", exact=True)
    expect(choice).to_contain_text("Marin")
    tab_to(page, choice)
    page.keyboard.press("Enter")
    expect(page.get_by_role("option", name="Marin")).to_contain_text("Published voice")
    page.keyboard.press("Escape")
    # Space types in the field and talks on the microphone, which comes first.
    tab_to(page, mic)
    tab_to(page, message)
    page.keyboard.press("Space")
    expect(message).to_have_value(" ")
    expect(status).to_have_text("Not started")
    mic.press("Space")
    expect(status).to_have_text("Live")
    assert page.evaluate("media.voices") == [None]
    for key in ("Escape", "Enter"):
        pick_voice(page, "Quartz")
        expect(dialog).to_have_accessible_name("Restart the session?")
        expect(dialog.get_by_role("button", name="Cancel")).to_be_focused()
        page.keyboard.press(key)
        expect(dialog).to_be_hidden()
        expect(choice).to_be_focused()
        expect(choice).to_contain_text("Marin")
        expect(status).to_have_text("Live")
    assert page.evaluate("media.stopped") == 0
    mic.click()
    expect(mic).to_have_accessible_name("Unmute the microphone")
    pick_voice(page, "Quartz")
    expect(dialog.get_by_role("button", name="Cancel")).to_be_focused()
    page.keyboard.press("Tab")
    expect(dialog.get_by_role("button", name="Restart")).to_be_focused()
    page.keyboard.press("Enter")
    expect(choice).to_contain_text("Quartz")
    expect(mic).to_be_focused()
    expect(status).to_have_text("Press the mic to start Voice.")
    expect(mic).to_have_accessible_name("Start voice")
    expect(choice).to_be_enabled()
    # One stop, and nothing starts or records before the tester presses the microphone.
    assert page.evaluate("media.stopped === 1 && media.tickets.length === 1")
    expect(page.get_by_role("switch", name="Record this session")).not_to_be_checked()
    page.keyboard.press("Enter")
    expect(status).to_have_text("Live")
    expect(mic).to_have_accessible_name("Mute the microphone")
    assert page.evaluate("media.voices") == [None, "quartz"]
    # The voice in use asks nothing.
    pick_voice(page, "Quartz")
    expect(dialog).to_be_hidden()
    # The list returns focus as it closes, which would swallow the next key.
    expect(choice).to_be_focused()
    page.evaluate("navigator.clipboard.writeText = async text => { window.copied = text; }")
    page.get_by_role("tab", name="Trace").focus()
    page.keyboard.press("ArrowRight")
    copy = page.get_by_role("button", name="Copy revision id")
    tab_to(page, copy)
    page.keyboard.press("Enter")
    expect(page.locator(".allegro-toast-region")).to_have_text("Revision id copied")
    assert page.evaluate("copied") == page.locator("#test-session-revision").inner_text()
    page.get_by_role("button", name="End", exact=True).press("Enter")
    expect(status).to_have_text("Ended")


@pytest.fixture
def german_voice(lab_host):
    """A live revision with a voice of its own for German."""
    with api_client(lab_host, "frame-one") as client:
        client.get("/v1/status").raise_for_status()
        active = client.get("/v2/configuration").json()
    graph = {name: active[name] for name in GRAPH_FIELDS if name in active}
    voices = {"conversationSettings": {"languageVoices": {"German": "nuri"}}}
    publish_graph(lab_host, graph | voices, "frame-one")
    try:
        yield
    finally:
        publish_graph(lab_host, graph, "frame-one")


@pytest.mark.parametrize("voice_page", ["lab-choice-language"], indirect=True)
def test_lab_starts_one_voice_test_in_german_with_the_keyboard(german_voice, voice_page):
    page = voice_page
    install_synthetic_microphone(page)
    voice = page.locator("#test-voice-choice")
    language = page.locator("#test-language-choice")
    expect(language).to_have_accessible_name("Expected language: Published language")
    expect(voice).to_contain_text("Marin")
    tab_to(page, language)
    choose_next(page, "g", "German")
    expect(language).to_have_accessible_name("Expected language: German")
    expect(language).to_be_focused()
    expect(voice).to_contain_text("Nuri")
    tab_to(page, page.locator("#test-voice-action"))
    page.keyboard.press("Space")
    expect(page.locator("#test-status")).to_have_text("Live")
    assert page.evaluate("[media.languages, media.voices]") == [["German"], [None]]
    expect(language).to_be_disabled()
    expect(page.locator("#test-language-reason")).to_contain_text("next test")
    expect(voice).to_contain_text("Nuri")
    page.get_by_role("tab", name="Session").click()
    expect(page.get_by_role("tabpanel")).to_contain_text("Nuri")
    page.get_by_role("button", name="End", exact=True).click()
    expect(language).to_be_enabled()
    # A text test has no expected language, and the choice is gone after a reload.
    page.reload(wait_until="networkidle")
    expect(language).to_contain_text("Published language")
    expect(voice).to_contain_text("Marin")


@pytest.mark.parametrize("voice_page", ["lab-choice-text"], indirect=True)
def test_lab_voice_choice_leaves_a_text_session_alone(voice_page):
    page = voice_page
    choice = page.locator("#test-voice-choice")
    message = page.get_by_label("Message", exact=True)
    message.fill("First")
    message.press("Enter")
    expect(page.locator("#test-messages")).to_contain_text("Synthetic shared reply")
    pick_voice(page, "Nuri")
    expect(choice).to_contain_text("Nuri")
    expect(page.get_by_role("alertdialog")).to_be_hidden()
    expect(page.locator("#test-status")).to_have_text("Live")
    page.evaluate("""() => {
        const send = WebSocket.prototype.send;
        WebSocket.prototype.send = function(value) {
            const deliver = this.onmessage;
            this.onmessage = event => {
                if (typeof event.data === 'string' && JSON.parse(event.data).type === 'ended')
                    window.release = () => deliver(event);
                else deliver(event);
            };
            WebSocket.prototype.send = send;
            return send.call(this, value);
        };
    }""")
    message.fill("Second")
    message.press("Enter")
    page.get_by_role("button", name="End", exact=True).click()
    expect(choice).to_be_disabled()
    expect(page.locator("#test-voice-reason")).to_contain_text("The session is stopping")
    expect(page.locator("#test-revision-choice")).to_be_disabled()
    expect(page.locator("#test-revision-reason")).to_contain_text("The session is stopping")
    page.wait_for_function("!!window.release")
    page.evaluate("release()")
    expect(choice).to_be_enabled()
    expect(choice).to_contain_text("Nuri")
    assert page.evaluate("media.voices") == [None]


@pytest.mark.parametrize("voice_page", ["lab-choice-newer"], indirect=True)
def test_lab_voice_names_a_newer_publication_once_a_start_begins(voice_page, lab_host):
    page = voice_page
    choice = page.locator("#test-voice-choice")
    expect(choice).to_contain_text("Marin")
    pick_voice(page, "Quartz")
    expect(choice).to_contain_text("Quartz")
    with api_client(lab_host, "frame-one") as client:
        # Publishing checks a voice against the catalog of the last status read.
        client.get("/v1/status").raise_for_status()
        active = client.get("/v2/configuration").json()
    graph = {name: active[name] for name in GRAPH_FIELDS if name in active}
    try:
        publish_graph(lab_host, graph | {"conversationSettings": {"voice": "nuri"}}, "frame-one")
        # The page still marks the older publication's voice, so this removes the choice.
        pick_voice(page, "Marin")
        expect(choice).to_contain_text("Marin")
        # The microphone prompt stays open, so nothing but the start itself can correct the page.
        page.evaluate(
            "() => { navigator.mediaDevices.getUserMedia = () => new Promise(() => {}); }"
        )
        page.locator("#test-voice-action").click()
        expect(choice).to_be_disabled()
        expect(choice).to_contain_text("Nuri", timeout=5000)
        assert page.evaluate("media.tickets.length") == 0
    finally:
        publish_graph(lab_host, graph, "frame-one")


def pick_revision(page, name):
    page.locator("#test-revision-choice").press("Enter")
    page.get_by_role("option", name=re.compile(rf"^{name}\b")).press("Enter")


@pytest.fixture
def two_revisions(lab_host):
    """A live revision with another name and voice and without the tool of the one before it."""
    with api_client(lab_host, "frame-one") as client:
        client.get("/v1/status").raise_for_status()
        active = client.get("/v2/configuration").json()
    graph = {name: active[name] for name in GRAPH_FIELDS if name in active}
    granted = capability_graph_document()
    grants = {agent["agentId"]: agent["capabilityAssignments"] for agent in granted["agents"]}
    earlier = publish_graph(
        lab_host,
        graph
        | {name: granted[name] for name in ("tools", "mcpConnections")}
        | {
            "agents": [
                agent | {"capabilityAssignments": grants[agent["agentId"]]}
                for agent in graph["agents"]
            ]
        },
        "frame-one",
    )
    agents = [
        agent | {"name": "New " + agent["name"]} if agent["role"] != "routing" else agent
        for agent in graph["agents"]
    ]
    changed = graph | {"agents": agents, "conversationSettings": {"voice": "nuri"}}
    live = publish_graph(lab_host, changed, "frame-one")
    try:
        yield earlier, live
    finally:
        publish_graph(lab_host, graph, "frame-one")


def choose_next(page, key, name):
    """From the choice that has the focus, move one entry with `key` and pick it."""
    page.keyboard.press("Enter")
    expect(page.locator("[role=option][data-state=checked]")).to_be_focused()
    page.keyboard.press(key)
    expect(page.get_by_role("option", name=re.compile(rf"^{name}\b"))).to_be_focused()
    page.keyboard.press("Enter")


@pytest.mark.parametrize("voice_page", ["lab-revision-light", "lab-revision-dark"], indirect=True)
def test_lab_keyboard_tests_an_earlier_revision_and_asks_before_a_restart(
    two_revisions, voice_page
):
    page = voice_page
    earlier, live = two_revisions
    old, new = (f"R{item['revisionNumber']}" for item in two_revisions)
    choice = page.locator("#test-revision-choice")
    voice = page.locator("#test-voice-choice")
    status = page.locator("#test-status")
    dialog = page.get_by_role("alertdialog")
    message = page.get_by_label("Message", exact=True)
    replies = page.locator("#test-messages").get_by_text("Synthetic shared reply")
    trace = page.get_by_role("tab", name="Trace")
    install_synthetic_microphone(page)
    expect(choice).to_have_accessible_name(f"Revision: {new} · Live")
    expect(voice).to_contain_text("Nuri")
    # Before a start the choice asks nothing.
    tab_to(page, choice)
    choose_next(page, "ArrowDown", old)
    expect(choice).to_have_accessible_name(f"Revision: {old}")
    expect(dialog).to_be_hidden()
    expect(choice).to_be_focused()
    expect(voice).to_contain_text("Marin")
    tab_to(page, message)
    page.keyboard.type("Earlier")
    page.keyboard.press("Enter")
    expect(replies).to_have_count(1)
    tab_to(page, trace)
    expect(page.locator("#test-trace")).to_contain_text("→ Switchboard A")
    page.keyboard.press("ArrowRight")
    session = page.get_by_role("tabpanel")
    expect(session).to_contain_text(f"Revision {earlier['revisionNumber']}")
    expect(session).to_contain_text("Earlier revision")
    expect(page.locator("#test-session-revision")).to_have_text(earlier["id"])
    expect(session).to_contain_text("Reception")
    expect(session).not_to_contain_text("New Reception")
    # The revision in use asks nothing, and a cancelled question changes nothing.
    tab_to(page, choice)
    page.keyboard.press("Enter")
    expect(page.locator("[role=option][data-state=checked]")).to_be_focused()
    page.keyboard.press("Enter")
    expect(dialog).to_be_hidden()
    expect(choice).to_be_focused()
    choose_next(page, "ArrowUp", new)
    expect(dialog).to_contain_text(f"a new one starts with {new}")
    expect(dialog).to_contain_text("right away")
    expect(dialog.get_by_role("button", name="Cancel")).to_be_focused()
    page.keyboard.press("Enter")
    expect(dialog).to_be_hidden()
    expect(choice).to_be_focused()
    expect(choice).to_have_accessible_name(f"Revision: {old}")
    for key, name in (("ArrowUp", new), ("ArrowDown", old)):
        choose_next(page, key, name)
        expect(dialog.get_by_role("button", name="Cancel")).to_be_focused()
        page.keyboard.press("Tab")
        page.keyboard.press("Enter")
        expect(choice).to_contain_text(name)
        expect(message).to_be_focused()
        expect(status).to_have_text("Live")
        page.keyboard.type("Restarted")
        page.keyboard.press("Enter")
        expect(replies).to_have_count(1)
        tab_to(page, choice)
    # Voice keeps the choice, and going back to live asks the same way.
    tab_to(page, page.get_by_role("button", name="New session"))
    page.keyboard.press("Enter")
    replace = page.get_by_role("dialog")
    expect(replace.get_by_role("radio", name="Text")).to_be_focused()
    page.keyboard.press("ArrowDown")
    expect(replace.get_by_role("radio", name="Voice")).to_be_checked()
    tab_to(page, replace.get_by_role("button", name="End and start new"))
    page.keyboard.press("Enter")
    expect(status).to_have_text("Press the mic to start Voice.")
    tab_to(page, page.locator("#test-voice-action"))
    page.keyboard.press("Space")
    expect(status).to_have_text("Live")
    tab_to(page, choice)
    choose_next(page, "ArrowUp", new)
    expect(dialog).to_contain_text("once you press the microphone")
    expect(dialog.get_by_role("button", name="Cancel")).to_be_focused()
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    expect(status).to_have_text("Press the mic to start Voice.")
    expect(choice).to_have_accessible_name(f"Revision: {new} · Live")
    page.keyboard.press("Enter")
    expect(status).to_have_text("Live")
    chosen = {"kind": "published", "revisionId": earlier["id"]}
    assert page.evaluate("media.revisions") == [chosen, None, chosen, chosen, None]


def test_lab_tests_the_own_draft_and_says_when_it_has_changed(browser, editor_host_factory):
    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=USERS,
        mode="local",
        shell_v2=DISPLAY,
        synthetic_drafts=True,
    ) as host:
        context, editing = signed_in(browser, host, target="/channels")
        try:
            save(editing, 47)
            page = context.new_page()
            page.goto(host["ui"] + "/test", wait_until="networkidle")
            choice = page.locator("#test-revision-choice")
            expect(choice).to_contain_text("Live")
            pick_revision(page, "My draft")
            expect(choice).to_have_accessible_name("Revision: My draft")
            message = page.get_by_label("Message", exact=True)
            message.fill("On my draft")
            with page.expect_request("**/v1/console/tickets") as ticket:
                message.press("Enter")
            assert ticket.value.post_data_json["revision"] == {"kind": "draft"}
            expect(page.locator("#test-messages")).to_contain_text("Synthetic shared reply")
            page.get_by_role("tab", name="Session").click()
            session = page.get_by_role("tabpanel")
            changed = session.get_by_text("The draft has changed since this test started.")
            expect(session).to_contain_text("My draft")
            expect(session).to_contain_text("47 seconds")
            expect(changed).to_be_hidden()
            save(editing, 49)
            # The page looks again by itself every 15 seconds.
            expect(changed).to_be_visible(timeout=30000)
            expect(session).to_contain_text("47 seconds")
        finally:
            context.close()


@pytest.mark.parametrize("voice_page", ["lab-revision-more"], indirect=True)
def test_lab_lists_more_revisions_and_says_when_one_cannot_be_tested(
    lab_host, two_revisions, voice_page
):
    page = voice_page
    earlier, live = two_revisions
    old = f"R{earlier['revisionNumber']}"
    graph = {name: live[name] for name in GRAPH_FIELDS if name in live}
    for _ in range(20):
        publish_graph(lab_host, graph, "frame-one")
    page.reload(wait_until="networkidle")
    choice = page.locator("#test-revision-choice")
    message = page.get_by_label("Message", exact=True)
    notes = page.locator("#test-revision-notes")
    expect(notes).to_have_text("")
    # A longer list that can't be read closes the choice until Retry has read it.
    unread = {"path": "revision-list", "fail": True}
    with api_client(lab_host, "frame-one") as client:
        client.get("/_test/fault", params=unread).raise_for_status()
    pick_revision(page, "Show more")
    reason = page.locator("#test-revision-reason")
    expect(reason).to_have_text("Revisions can't be read. Tests use the live revision.")
    expect(choice).to_be_disabled()
    group = page.get_by_role("group", name="Revision choice")
    expect(group).to_be_focused()
    with api_client(lab_host, "frame-one") as client:
        client.get("/_test/fault", params=unread | {"fail": False}).raise_for_status()
    group.get_by_role("button", name="Retry").press("Enter")
    expect(choice).to_be_enabled()
    expect(reason).to_be_empty()
    expect(group).to_be_focused()
    pick_revision(page, old)
    expect(choice).to_have_accessible_name(f"Revision: {old}")
    expect(notes).to_have_text(
        "Public lookup can't run in this test for agents that may not use it live."
    )
    # The runtime can't read the revision, so the test fails instead of using the live one.
    fault = {"path": f"/v2/runtime/test-revisions/{earlier['id']}", "fail": True}
    with api_client(lab_host, "frame-one") as client:
        client.get("/_test/fault", params=fault).raise_for_status()
    message.fill("Refused")
    message.press("Enter")
    expect(page.locator("#test-error-hint")).to_contain_text("live revision wasn't used instead")
    expect(choice).to_have_accessible_name(f"Revision: {old}")
    expect(page.locator("#test-messages")).not_to_contain_text("Synthetic shared reply")
    expect(page.locator("#test-status")).to_have_text("Failed")
    expect(message).not_to_be_editable()
    # Nothing but the failed read was in the way, and a new start reads the revision again.
    with api_client(lab_host, "frame-one") as client:
        client.get("/_test/fault", params=fault | {"fail": False}).raise_for_status()
    page.get_by_role("button", name="New session").press("Enter")
    dialog = page.get_by_role("dialog")
    dialog.get_by_role("radio", name="Text").check()
    with page.expect_request("**/v1/console/tickets") as ticket:
        dialog.get_by_role("button", name="Start").click()
    assert ticket.value.post_data_json["revision"]["revisionId"] == earlier["id"]
    expect(page.locator("#test-status")).to_have_text("Live")
    say(page, "Readable")
    expect(page.locator("#test-error-hint")).to_be_empty()


@pytest.mark.parametrize(
    ("voice_page", "missing"),
    [("lab-replace", False), ("lab-missing", True)],
    indirect=["voice_page"],
)
def test_lab_new_session_serializes_replacement_and_requires_fresh_consent(voice_page, missing):
    page = voice_page
    install_synthetic_microphone(page)
    page.evaluate("""() => {
        media.identities = new Set();
        const send = WebSocket.prototype.send;
        WebSocket.prototype.send = function(value) {
            if (this.url.endsWith('/v1/console/sessions') && typeof value === 'string' &&
                JSON.parse(value).type === 'authenticate') {
                const deliver = this.onmessage;
                this.onmessage = event => {
                    if (typeof event.data === 'string') {
                        const message = JSON.parse(event.data);
                        if (message.type === 'ready') media.identities.add(message.sessionId);
                        if (message.type === 'ended') {
                            media.release = () => { deliver(event); deliver(event); };
                            return;
                        }
                    }
                    deliver(event);
                };
            }
            return send.call(this, value);
        };
    }""")
    new = page.get_by_role("button", name="New session")
    dialog = page.get_by_role("dialog")
    status = page.locator("#test-status")
    message = page.get_by_label("Message", exact=True)
    thread = page.locator("#test-messages")
    new.press("Enter", timeout=3000)
    dialog.get_by_role("radio", name="Text").check()
    dialog.get_by_role("button", name="Start").click()
    expect(status).to_have_text("Live")
    message.fill("Previous thread")
    message.press("Enter")
    expect(thread).to_contain_text("Synthetic shared reply")
    message.fill("Previous draft")
    for index, channel in enumerate(("Voice", "Text"), 1):
        new.press("Enter")
        expect(dialog).to_have_accessible_name("End this session and start a new one?")
        dialog.get_by_role("radio", name=channel).check()
        if index == 1:
            page.keyboard.press("Escape")
            expect(message).to_have_value("Previous draft")
            expect(thread).to_contain_text("Previous thread")
        else:
            dialog.get_by_role("button", name="Cancel").click()
            assert page.evaluate("media.track.enabled && !media.stopped")
        expect(new).to_be_focused()
        expect(status).to_have_text("Live")
        new.click()
        dialog.get_by_role("radio", name=channel).check()
        dialog.get_by_role("button", name="End and start new").evaluate(
            "button => {button.click(); button.click()}"
        )
        page.wait_for_function("!!media.release")
        expect(status).to_have_text("Stopping…")
        expect(new).to_be_disabled()
        assert page.evaluate("media.tickets.length") == index
        assert page.evaluate("media.stopped") == index - 1
        if missing:
            expect(status).to_have_text("Cleanup pending", timeout=15000)
            page.evaluate("media.release()")
            expect(new).to_be_disabled()
            expect(thread).to_be_empty()
            assert page.evaluate("media.tickets.length === 1 && !media.requests")
            return
        page.evaluate("media.release(); media.release = null")
        if channel == "Voice":
            mic = page.get_by_role("button", name="Start voice")
            expect(mic).to_be_focused()
            expect(thread).to_be_empty()
            expect(page.locator("#test-completion")).to_be_empty()
            assert page.evaluate("media.requests") == 0
            page.get_by_role("switch", name="Record this session").click()
            mic.press("Enter")
        expect(status).to_have_text("Live")
        expect(message).to_have_value("")
        expect(thread).not_to_contain_text("Previous thread")
        assert page.evaluate("media.identities.size") == index + 1
    page.get_by_role("button", name="End", exact=True).click()
    page.wait_for_function("!!media.release")
    page.evaluate("media.release()")
    expect(status).to_have_text("Ended")
    new.click()
    dialog.get_by_role("radio", name="Voice").check()
    dialog.get_by_role("button", name="Start").click()
    expect(page.get_by_role("button", name="Start voice")).to_be_focused()
    expect(page.get_by_role("switch", name="Record this session")).not_to_be_checked()
    assert page.evaluate("media.tickets") == [
        ["text", False, 0],
        ["speech", True, 1],
        ["text", False, 1],
    ]


@pytest.mark.parametrize(
    ("voice_page", "code", "cleanup"),
    [
        (f"lab-race-{code}-{cleanup}", code, cleanup)
        for code in ("inactivity", "time_limit", "ended_by_server")
        for cleanup in ("complete", "pending")
    ],
    indirect=["voice_page"],
)
def test_lab_server_end_after_replacement_stop_starts_once_after_cleanup(voice_page, code, cleanup):
    page = voice_page
    install_synthetic_microphone(page)
    # The service can end the call while the tester's stop is in flight. Hold
    # the stop receipt, then deliver it as that normal server end, twice.
    page.evaluate(
        """([code, cleanupStatus]) => {
        media.identities = [];
        const send = WebSocket.prototype.send;
        WebSocket.prototype.send = function(value) {
            if (this.url.endsWith('/v1/console/sessions') && typeof value === 'string' &&
                JSON.parse(value).type === 'authenticate') {
                const deliver = this.onmessage;
                this.onmessage = event => {
                    if (typeof event.data === 'string') {
                        const message = JSON.parse(event.data);
                        if (message.type === 'ready') media.identities.push(message.sessionId);
                        if (message.type === 'ended') {
                            const data = JSON.stringify({...message, code, cleanupStatus});
                            media.release = () => {
                                deliver(new MessageEvent('message', {data}));
                                deliver(new MessageEvent('message', {data}));
                            };
                            return;
                        }
                    }
                    deliver(event);
                };
            }
            return send.call(this, value);
        };
    }""",
        [code, cleanup],
    )
    new = page.get_by_role("button", name="New session")
    dialog = page.get_by_role("dialog")
    status = page.locator("#test-status")
    message = page.get_by_label("Message", exact=True)
    thread = page.locator("#test-messages")
    message.fill("Previous thread")
    message.press("Enter")
    expect(status).to_have_text("Live")
    expect(thread).to_contain_text("Synthetic shared reply")
    message.fill("Previous draft")
    new.click()
    dialog.get_by_role("radio", name="Text").check()
    dialog.get_by_role("button", name="End and start new").click()
    page.wait_for_function("!!media.release")
    expect(status).to_have_text("Stopping…")
    expect(new).to_be_disabled()
    starts = []
    page.on(
        "request", lambda sent: starts.append(1) if sent.url.endswith("/auth/session") else None
    )
    # Read the view in the receipt's own task: the purge precedes any fresh start, and until the
    # receipt there is only the first session.
    released = page.evaluate("""() => {
        const started = [media.tickets.length, media.identities.length];
        media.release();
        const thread = document.querySelector('#test-messages');
        return [...started, thread.querySelectorAll('article').length,
            thread.textContent.includes('Previous thread'),
            document.querySelector('#test-completion').textContent,
            document.querySelector('#test-text').value];
    }""")
    assert released == [1, 1, 0, False, "", ""]
    if cleanup == "pending":
        expect(status).to_have_text("Cleanup pending")
        expect(new).to_be_disabled()
        # A pending end may keep only its public reason row, never earlier turns.
        expect(thread.locator("article")).to_have_count(0)
        expect(page.locator("#test-completion")).to_be_empty()
    else:
        expect(status).to_have_text("Live")
        expect(message).to_be_focused()
        # Only the fresh session's greeting, with fresh consent.
        expect(thread.locator('[data-speaker="assistant"]')).to_have_count(1)
        expect(thread.locator('[data-speaker="user"]')).to_have_count(0)
        expect(page.locator("#test-error-hint")).to_be_empty()
        expect(page.locator("#test-record")).to_have_attribute("aria-checked", "false")
    expect(thread).not_to_contain_text("Previous thread")
    expect(message).to_have_value("")
    if cleanup == "pending":
        # A start asks for the session in the receipt's own task, long before this request.
        page.wait_for_function(
            """() => fetch('/v1/status', {cache: 'no-store'})
                .then(answer => answer.text()).then(() => true)""",
            timeout=EXPECT_TIMEOUT_MS,
        )
    else:
        # A second session would come before the answer to a message in the first one.
        say(page, "Later")
    sessions = 1 if cleanup == "pending" else 2
    assert len(starts) == sessions - 1
    assert page.evaluate("[media.identities.length, new Set(media.identities).size]") == [
        sessions,
        sessions,
    ]
    assert page.evaluate("media.tickets") == [["text", False, 0]] * sessions
    assert page.evaluate("media.requests") == 0


@pytest.mark.parametrize(
    ("voice_page", "voice"),
    [("lab-focus-text", False), ("lab-focus-voice", True)],
    indirect=["voice_page"],
)
def test_lab_window_focus_reloads_only_for_another_user(voice_page, lab_host, voice):
    page = voice_page
    install_synthetic_microphone(page)
    navigations = []
    page.on(
        "request",
        lambda req: navigations.append(req.url) if req.is_navigation_request() else None,
    )

    def refocus():
        # The page compares the users in the task that reads the answer, so the next task knows.
        reloads = page.evaluate("""async () => {
            let reloads = 0;
            const count = () => reloads++;
            navigation.addEventListener('navigate', count);
            const nativeFetch = window.fetch;
            const used = new Promise(resolve => {
                window.fetch = async (url, init) => {
                    const response = await nativeFetch(url, init);
                    const json = response.json.bind(response);
                    response.json = () => { const value = json(); resolve(value); return value; };
                    return response;
                };
            });
            window.dispatchEvent(new Event('focus'));
            window.fetch = nativeFetch;
            await used;
            await new Promise(resolve => setTimeout(resolve));
            navigation.removeEventListener('navigate', count);
            return reloads;
        }""")
        assert reloads == 0

    status, thread = page.locator("#test-status"), page.locator("#test-messages")
    message = page.get_by_label("Message", exact=True)
    refocus()
    if voice:
        tab_to(page, page.get_by_role("button", name="Start voice"))
    else:
        tab_to(page, message)
        page.keyboard.type("Synthetic review")
    page.keyboard.press("Enter")
    expect(status).to_have_text("Live")
    if voice:
        page.wait_for_function("media.frames > 0")
        mute = page.locator("#test-mute")
        tab_to(page, mute)
        page.keyboard.press("Space")
        expect(mute).to_have_attribute("aria-pressed", "true")
    else:
        expect(thread).to_contain_text("Synthetic shared reply")
    refocus()
    tab_to(page, page.get_by_role("button", name="End", exact=True))
    expect(status).to_have_text("Live")
    page.keyboard.press("Enter")
    expect(status).to_have_text("Ended")
    refocus()
    if not voice:
        expect(thread).to_contain_text("Synthetic review")
    assert page.evaluate("media.tickets.length") == 1
    assert not navigations

    login = lab_host["management"] + "/_test/login/lab-focus-other?roles=editor%2Btester"
    assert page.context.request.get(login).ok
    with page.expect_navigation():
        page.evaluate("window.dispatchEvent(new Event('focus'))")
    expect(page.get_by_text("Unavailable", exact=True)).to_be_visible()
    expect(message).to_have_count(0)
    expect(page.locator("body")).not_to_contain_text("Synthetic review")


@pytest.mark.parametrize("voice_page", ["lab-device"], indirect=True)
def test_lab_device_loss_stops_tracks_and_keeps_failure_reason(voice_page):
    page = voice_page
    install_synthetic_microphone(page)
    page.get_by_role("button", name="Start voice").click()
    expect(page.locator("#test-status")).to_have_text("Live")
    assert page.evaluate("""() => {
        navigator.mediaDevices.dispatchEvent(new Event('devicechange'));
        return media.stopped === 1 && media.track.readyState === 'ended';
    }""")
    expect(page.locator("#test-status")).to_have_text("Failed")
    expect(page.locator("#test-error")).to_have_text("Unavailable")
    expect(page.locator("#test-error-hint")).to_contain_text("a few seconds")
    expect(page.locator("#test-messages")).to_be_empty()


@pytest.mark.parametrize("voice_page", ["lab-no-model"], indirect=True)
def test_lab_says_that_no_model_was_available_when_the_call_cannot_start(voice_page):
    # Feature 740: the relay closes with this reason before the call is ready.
    page = voice_page
    install_synthetic_microphone(page)
    page.route_web_socket(
        "**/v1/console/sessions",
        lambda socket: socket.on_message(
            lambda _: socket.close(code=1000, reason="service_unavailable")
        ),
    )
    page.get_by_role("button", name="Start voice").click()
    expect(page.locator("#test-status")).to_have_text("Ended")
    row = page.locator("#test-messages [data-kind=status]")
    expect(row).to_have_text("The conversation ended because no model was available.")
    expect(page.locator("#test-error-hint")).to_be_empty()
    # Nothing is left of the call, so a new one can start at once.
    assert page.evaluate("media.stopped") == 1
    expect(page.get_by_role("button", name="New session")).to_be_enabled()


@pytest.mark.parametrize("voice_page", ["lab-voice"], indirect=True)
def test_lab_voice_controls_are_local_and_playback_stays_paced(voice_page):
    page = voice_page
    install_synthetic_microphone(page)
    page.get_by_role("switch", name="Record this session").click()
    page.get_by_role("button", name="Start voice").press("Enter")
    expect(page.locator("#test-status")).to_have_text("Live")
    expect(page.locator("#test-session")).to_contain_text("Voice")
    expect(page.locator("#test-record-note")).to_have_text("This session is not recorded.")
    expect(page.get_by_label("Message", exact=True)).not_to_be_editable()
    assert page.evaluate("media.tickets") == [["speech", True, 1]]
    mic = page.locator("#test-voice-action")
    mute = page.get_by_role("button", name="Mute microphone")
    output = page.get_by_role("button", name="Mute replies")
    light = token(page, "surface-2")

    def says(name):
        """The button names the action, and only its look shows whether the microphone is on."""
        muted = name == "Unmute the microphone"
        expect(mic).to_have_accessible_name(name)
        assert mic.get_attribute("aria-pressed") is None
        if muted:
            expect(mic).to_have_css("background-color", light)
        else:
            expect(mic).not_to_have_css("background-color", light)
        page.emulate_media(forced_colors="active")
        expect(mic).to_have_css("outline-style", "none" if muted else "solid")
        page.emulate_media(forced_colors="none")

    says("Mute the microphone")
    output.click()
    expect(output).to_have_attribute("aria-pressed", "true")
    page.wait_for_function("media.frames > 0 && media.commands.includes('audio.played')")
    assert page.evaluate("media.gain.gain.value === 0 && media.track.enabled")
    mute.click()
    expect(mute).to_have_attribute("aria-pressed", "true")
    says("Unmute the microphone")
    assert page.evaluate("!media.track.enabled")
    thread = page.get_by_role("region", name="Conversation")
    thread.dispatch_event("keydown", {"key": " ", "repeat": True})
    says("Unmute the microphone")
    thread.press("Space")
    says("Mute the microphone")
    expect(mute).to_have_attribute("aria-pressed", "false")
    assert page.evaluate("media.track.enabled && media.gain.gain.value === 0")
    mic.click()
    says("Unmute the microphone")
    expect(mute).to_have_attribute("aria-pressed", "true")
    assert not page.evaluate("media.track.enabled")
    mic.click()
    says("Mute the microphone")
    expect(mute).to_have_attribute("aria-pressed", "false")
    assert page.evaluate("media.track.enabled")
    output.press("Space")
    expect(output).to_have_attribute("aria-pressed", "false")
    assert page.evaluate("media.gain.gain.value === 1 && media.requests === 1")
    assert not {"input.mute", "output.interrupt", "text.submit"} & set(
        page.evaluate("media.commands")
    )
    page.get_by_test_id("nav-overview").click()
    page.wait_for_function("media.stopped === 1")


@pytest.fixture(scope="module")
def clip_markup(browser, lab_host):
    context, page = signed_in(browser, lab_host, user="lab-clock", target="/test")
    try:
        return page.locator("#test-clip, #test-turn-samples, #test-trace").evaluate_all(
            "samples => samples.map(sample => sample.outerHTML).join('')"
        )
    finally:
        context.close()


@pytest.fixture
def voice_clock(page, clip_markup):
    from management_app.components.lab_audio_js import LAB_CODE
    from management_app.components.live_audio_js import BUDGET_CODE, ENGINE_CODE

    page.set_content(
        '<div id="test-messages"></div><div id="test-completion"></div>'
        '<div id="test-error-hint" role="status"></div>'
        '<div id="test-status"><span>Live</span></div><span id="test-elapsed"></span>' + clip_markup
    )
    page.add_script_tag(content=BUDGET_CODE + ENGINE_CODE + LAB_CODE)
    page.clock.install(time="2029-12-31T23:59:59Z")
    page.clock.pause_at("2030-01-01T00:00:00Z")
    page.evaluate("""() => {
        window.lab = createLabEngine({begin: () => {}, control: () => {}});
        lab.mode = 'speech'; lab.terminal = false; lab.outputMuted = true;
        lab.snapshot = {status: 'ready', mode: 'speech', sessionId: 'fixture', generation: 1};
        window.spoken = [];
        new MutationObserver(records => {
            for (const r of records) for (const n of r.addedNodes) spoken.push(n.textContent);
        }).observe(document.getElementById('test-completion'), {childList: true});
        let sequence = 1;
        window.receive = (type, fields) => lab.message(JSON.stringify({
            type, sequence: ++sequence, sessionId: 'fixture', generation: 1, ...fields
        }), lab.epoch - (lab.terminal ? 1 : 0)); // The socket keeps the epoch it was opened in.
        window.words = (speaker, fragment, start_ms, end_ms) =>
            receive('transcript.delta', {speaker, fragment, start_ms, end_ms});
    }""")
    return page


@pytest.fixture
def text_clock(voice_clock):
    voice_clock.evaluate("""() => {
        let sent = 0;
        lab.mode = lab.snapshot.mode = 'text';
        lab.command = () => ++sent;
        window.delta = (messageId, text) => receive('text.delta', {messageId, text});
        window.complete = messageId => receive('text.completed', {messageId, text: ''});
        window.timed = timing => receive('turn.timing', {timing});
        window.fail = () => receive('error',
            {code: 'internal_error', cleanupStatus: 'active', correlationId: 'one'});
        fail(); // The opening failed, so these conversations start without a greeting.
    }""")
    return voice_clock


@pytest.fixture
def voice_wire(voice_clock):
    """A voice test on a slow connection: `wire` keeps what the page sends until `leave`."""
    voice_clock.evaluate("""async () => {
        const size = value => value.byteLength ?? new TextEncoder().encode(value).length;
        window.wire = {
            readyState: WebSocket.OPEN, bufferedAmount: 0, waiting: [], sent: [], close() {},
            send(value) {
                this.bufferedAmount += size(value); this.waiting.push(size(value));
                this.sent.push(typeof value === 'string' ? JSON.parse(value).type :
                    new DataView(value).getUint32(5));
            },
        };
        const port = {postMessage() {}, close() {}};
        const part = () => ({connect() {}, disconnect() {}, gain: {value: 1}});
        const track = window.track = {enabled: true, stop() {}};
        const stream = {getTracks: () => [track]};
        window.AudioWorkletNode = function() { return {...part(), port}; };
        window.AudioContext = class {
            sampleRate = 24000; state = 'running'; audioWorklet = {addModule: async () => {}};
            resume = async () => {}; close = async () => {};
            createGain = part; createMediaStreamSource = part;
        };
        Object.defineProperty(window, 'isSecureContext', {value: true});
        Object.defineProperty(navigator, 'mediaDevices',
            {value: {getUserMedia: async () => stream}});
        window.CALLER_WORKLET_SOURCE = '';
        lab.socket = wire;
        await lab.media(lab.epoch, '', '');
        const tell = data => port.onmessage?.({data: {generation: lab.budget.generation, ...data}});
        window.step = {
            speak(frames, captureEpoch = lab.budget.captureEpoch) {
                while (frames--) {
                    lab.budget.credit(6000, lab.budget.inputSequence);
                    lab.grant();
                    tell({type: 'capture', captureEpoch, pcm: new ArrayBuffer(960)});
                }
            },
            mute() {
                step.before = lab.budget.captureEpoch;
                lab.mute();
                tell({type: 'capture.flushed', captureEpoch: lab.budget.captureEpoch});
            },
            unmute() { step.mute(); },
            late(frames) { step.speak(frames, step.before); },
            discard() { receive('generation.changed', {generation: 2, reason: 'interrupted'}); },
            async again() {
                lab.stop();
                lab.terminal = false; lab.budget.reset(1); lab.socket = wire;
                lab.snapshot = {status: 'ready', mode: 'speech', sessionId: 'next', generation: 1};
                await lab.media(lab.epoch, '', '');
            },
            reply(messages) { while (messages--) lab.command('audio.played', {}); },
            leave(messages) {
                for (const bytes of wire.waiting.splice(0, messages)) wire.bufferedAmount -= bytes;
            },
        };
    }""")
    return voice_clock


# Thirteen pieces of audio fill the connection, so the page itself keeps the next ones. A step is
# an action on `step`, or how long the clock runs. The last column is what the page sent, by
# audio sequence number, and whether the test goes on.
@pytest.mark.parametrize(
    ("steps", "sent", "goes_on"),
    [
        pytest.param([("mute", 1), ("wait", 5000)], [], True, id="nothing-waits"),
        pytest.param(
            [("speak", 3), ("mute", 1), ("wait", 1999), ("leave", 3), ("wait", 5000)],
            [1, 2, 3],
            True,
            id="leaves-in-time",
        ),
        pytest.param(
            [
                *[("speak", 15), ("mute", 1), ("wait", 1900), ("leave", 13), ("wait", 20)],
                *[("leave", 2), ("reply", 1), ("wait", 5000)],
            ],
            [*range(1, 16), "audio.played"],
            True,
            id="leaves-from-the-page-before-a-later-message",
        ),
        pytest.param(
            [("speak", 3), ("mute", 1), ("leave", 2), ("wait", 1999)],
            [1, 2, 3],
            True,
            id="still-waits-before-the-limit",
        ),
        pytest.param(
            [("speak", 3), ("mute", 1), ("leave", 2), ("wait", 2000)],
            [1, 2, 3, "stop"],
            False,
            id="does-not-leave",
        ),
        pytest.param(
            [("speak", 2), ("mute", 1), ("late", 2), ("speak", 2), ("leave", 2), ("wait", 5000)],
            [1, 2],
            True,
            id="recorded-after-the-press",
        ),
        pytest.param(
            [
                *[("speak", 15), ("mute", 1), ("wait", 1000), ("unmute", 1), ("speak", 2)],
                *[("wait", 960), ("leave", 13), ("wait", 20), ("leave", 4), ("wait", 5000)],
            ],
            [*range(1, 18)],
            True,
            id="unmuted-within-the-limit",
        ),
        pytest.param(
            [("speak", 3), ("mute", 1), ("wait", 1000), ("unmute", 1), ("mute", 1), ("wait", 1000)],
            [1, 2, 3, "stop"],
            False,
            id="pressed-again-within-the-limit",
        ),
        pytest.param(
            [
                *[("speak", 15), ("mute", 1), ("discard", 1), ("wait", 1900), ("leave", 13)],
                *[("reply", 1), ("wait", 5000)],
            ],
            [*range(1, 14), "audio.played"],
            True,
            id="dropped-by-a-new-generation",
        ),
        pytest.param(
            [("speak", 3), ("mute", 1), ("wait", 1000), ("again", 1), ("speak", 1), ("wait", 5000)],
            [1, 2, 3, "stop", 1],
            True,
            id="next-test-within-the-limit",
        ),
    ],
)
def test_mute_lets_waiting_audio_leave(voice_wire, steps, sent, goes_on):
    page = voice_wire
    for action, amount in steps:
        if action == "wait":
            page.clock.run_for(amount)
            continue
        page.evaluate("([action, amount]) => step[action](amount)", [action, amount])
        if action in {"mute", "unmute"}:
            assert page.evaluate("[!lab.terminal, track.enabled]") == [True, action == "unmute"]
    assert page.evaluate("wire.sent") == sent
    assert page.evaluate("[!lab.terminal, lab.snapshot.code ?? null]") == (
        [True, None] if goes_on else [False, "unavailable"]
    )


def turn_timing(mode="text", **changes):
    """A turn with two agents, two tool calls and one refused handover, as the runtime sends it."""
    from management_app.models.test_session import valid_turn_timing

    def phase(kind, start, duration, name=None, ok=None):
        return {"kind": kind, "id": name, "startMs": start, "durationMs": duration, "ok": ok}

    work = [
        phase("agent", 100, 200, "routing"),
        phase("agent", 300, 550, "billing"),
        phase("tool", 320, 260, "invoice-lookup", True),
        phase("tool", 600, 140, "refund-check", False),
    ]
    text = mode == "text"
    value = {
        "mode": mode,
        "messageId": "reply-1" if text else None,
        "delegated": True,
        "interrupted": False,
        "estimated": False,
        "truncated": False,
        "totalMs": 900,
        "phases": [phase("received", 0, 40), phase("delegated", 40, 60), *work]
        + [phase("reply", 850, 50)]
        if text
        else [phase("end_of_turn", 0, 90), phase("agents", 90, 760), *work]
        + [phase("speech_starts", 850, 50)],
        "handovers": [
            {"from": "routing", "to": "billing", "result": "applied"},
            {"from": "billing", "to": "routing", "result": "refused_graph"},
        ],
        "limits": {"usedMs": 860, "allowedMs": 20000, "usedSteps": 2, "allowedSteps": 8},
    } | changes
    assert valid_turn_timing(value, mode)
    return value


HANDOVERS_AND_TOOLS = [
    "Agent → Agent",
    "Agent → Agent, refused",
    "Tool 0.3 s",
    "Tool 0.1 s, failed",
]


def thread_rows(page):
    """The conversation from top to bottom: words of a message, or the chips of an ended turn."""
    return page.locator("#test-messages").evaluate("""thread => [...thread.children].map(row =>
        row.dataset.kind === 'turn' ? [...row.querySelectorAll('li')].map(li => li.innerText) :
        (row.querySelector('[data-speaker]') || row).innerText)""")


def test_lab_voice_deadline_ignores_blank_status_audio_and_handover(voice_clock):
    page = voice_clock
    page.evaluate("words('assistant', 'First', 100, 600)")
    page.clock.run_for(500)
    page.evaluate("""() => {
        receive('history.condensed', {});
        words('assistant', ' reply', 0, 3400);
    }""")
    page.clock.run_for(999)
    page.evaluate("""() => {
        words('user', '  ', 0, 9999);
        receive('agent.changed', {agentId: 'next', communityId: null});
        const frame = new ArrayBuffer(11), view = new DataView(frame);
        view.setUint8(0, 1); view.setUint32(1, 1); view.setUint32(5, 1);
        view.setInt16(9, -16384, true);
        lab.budget.receive(frame);
    }""")
    assert page.evaluate("spoken") == []
    page.clock.run_for(1)
    assert page.evaluate("spoken") == ["Agent: First reply"]
    clip = page.locator("article [data-clip]")
    assert clip.inner_text() == "3.4 s"
    assert clip.locator('[aria-hidden="true"] > span').evaluate("bar => bar.style.height") == "50%"
    assert page.locator("article").count() == 1
    page.evaluate("words('assistant', 'Later', 3400, 3600)")
    page.clock.run_for(2000)
    assert page.evaluate("spoken") == ["Agent: First reply", "Agent: Later"]
    assert clip.last.inner_text() == "0.2 s"
    assert clip.last.locator('[aria-hidden="true"]').count() == 0


def test_lab_text_chips_follow_the_message_and_match_their_own_reply(text_clock):
    page = text_clock
    slow = turn_timing(messageId="reply-2", totalMs=950, estimated=True)
    slow["phases"][-1]["durationMs"] = 100
    page.evaluate(
        """timing => {
        timed(timing);
        lab.submit('First'); lab.submit('Second');
        delta('reply-1', 'One');
    }""",
        turn_timing(),
    )
    assert thread_rows(page) == ["First", "Second", "One"]
    page.evaluate("timing => { timed(timing); complete('reply-1'); }", turn_timing())
    chips = [*HANDOVERS_AND_TOOLS, "Reply in 0.9 s"]
    assert thread_rows(page) == ["First", chips, "Second", "One"]
    # The second event comes after its reply, and once more.
    page.evaluate(
        "timing => { delta('reply-2', 'Two'); complete('reply-2'); timed(timing); timed(timing); }",
        slow,
    )
    late = [*HANDOVERS_AND_TOOLS, "Reply in about 1.0 s"]
    assert thread_rows(page) == ["First", chips, "Second", late, "One", "Two"]
    assert page.evaluate("spoken") == ["You: First", "You: Second", "Agent: One", "Agent: Two"]
    assert page.evaluate("lab.rowCount") == 4
    names = page.locator("[data-kind=turn] ul").evaluate_all("rows => rows.map(r => r.ariaLabel)")
    assert names == ["Turn 1", "Turn 2"]


def misfit(**phase):
    value = turn_timing()
    value["phases"][-2] |= phase
    return value


@pytest.mark.parametrize(
    "timing",
    [
        misfit(durationMs=301),
        turn_timing(totalMs=901),
        turn_timing(phases=turn_timing()["phases"][:-1]),
        turn_timing(messageId="reply-of-another-turn"),
    ],
    ids=["phase after the total", "reply before the total", "no reply", "other reply"],
)
def test_lab_timing_that_does_not_belong_shows_no_chips(text_clock, timing):
    page = text_clock
    page.evaluate(
        """timing => {
        lab.submit('First'); delta('reply-1', 'One'); timed(timing); complete('reply-1');
    }""",
        timing,
    )
    assert thread_rows(page) == ["First", [], "One"]
    page.evaluate("lab.submit('Next')")
    assert thread_rows(page) == ["First", [], "One", "Next"]
    assert page.locator("[data-kind=turn]").inner_text() == "Show trace"
    assert page.evaluate("lab.terminal") is False


def test_lab_failed_text_turn_has_no_chips_and_the_next_one_gets_its_own(text_clock):
    page = text_clock
    page.evaluate(
        """timing => {
        lab.submit('First'); lab.submit('Second');
        fail();
        delta('reply-1', 'Two'); timed(timing); complete('reply-1');
    }""",
        turn_timing(handovers=[], phases=turn_timing()["phases"][-1:]),
    )
    assert thread_rows(page) == ["First", [], "Second", ["Reply in 0.9 s"], "Two"]


def test_lab_message_sent_during_the_greeting_gets_its_own_timing(text_clock):
    page = text_clock
    page.evaluate("""() => {
        lab.purge(); // A new session, which opens with a greeting.
        lab.submit('First'); delta('greeting-1', 'Welcome'); complete('greeting-1');
    }""")
    assert thread_rows(page) == ["First", "Welcome"]
    assert trace(page) == NO_TRACE
    page.evaluate(
        "timing => { delta('reply-1', 'One'); timed(timing); complete('reply-1'); }", turn_timing()
    )
    chips = [*HANDOVERS_AND_TOOLS, "Reply in 0.9 s"]
    assert thread_rows(page) == ["First", chips, "Welcome", "One"]


def test_lab_two_messages_sent_during_the_greeting_get_their_own_timing(text_clock):
    page = text_clock
    slow = turn_timing(messageId="reply-2", totalMs=1000)
    slow["phases"][-1]["durationMs"] = 150
    page.evaluate("""() => {
        lab.purge(); // A new session, which opens with a greeting.
        lab.submit('First'); delta('greeting-1', 'Welcome');
        lab.submit('Second'); complete('greeting-1');
    }""")
    assert thread_rows(page) == ["First", "Welcome", "Second"]
    page.evaluate(
        "timing => { delta('reply-1', 'One'); timed(timing); complete('reply-1'); }", turn_timing()
    )
    chips = [*HANDOVERS_AND_TOOLS, "Reply in 0.9 s"]
    assert thread_rows(page) == ["First", chips, "Welcome", "Second", "One"]
    page.evaluate("delta('reply-2', 'Two'); complete('reply-2')")
    assert thread_rows(page) == ["First", chips, "Welcome", "Second", [], "One", "Two"]
    page.evaluate("timing => timed(timing)", slow)
    late = [*HANDOVERS_AND_TOOLS, "Reply in 1.0 s"]
    assert thread_rows(page) == ["First", chips, "Welcome", "Second", late, "One", "Two"]


@pytest.mark.parametrize(
    "opening", ["fail()", "delta('greeting-1', 'Welcome'); complete('greeting-1')"]
)
def test_lab_opening_and_a_failed_answer_leave_the_next_message_its_timing(text_clock, opening):
    page = text_clock
    page.evaluate("lab.purge(); lab.submit('First'); lab.submit('Second')")
    page.evaluate(opening)
    assert page.locator("[data-kind=turn]").count() == 0
    page.evaluate(
        """timing => {
        fail(); delta('reply-1', 'Two'); timed(timing); complete('reply-1');
    }""",
        turn_timing(),
    )
    chips = [*HANDOVERS_AND_TOOLS, "Reply in 0.9 s"]
    rows = [row for row in thread_rows(page) if row != "Welcome"]
    assert rows == ["First", [], "Second", chips, "Two"]


def test_lab_timing_after_stop_still_counts_and_clearing_removes_it(text_clock):
    page = text_clock
    page.evaluate(
        """timing => {
        window.WebSocket = {OPEN: 1};
        lab.socket = {readyState: 1, close: () => {}}; lab.authenticated = true;
        lab.submit('First'); delta('reply-1', 'One');
        lab.stop(); timed(timing);
        receive('ended', {code: 'stopped', cleanupStatus: 'complete', correlationId: 'end'});
        timed({...timing, messageId: 'reply-2'});
    }""",
        turn_timing(),
    )
    assert thread_rows(page) == ["First", [*HANDOVERS_AND_TOOLS, "Reply in 0.9 s"], "One"]
    page.evaluate("""() => {
        lab.purge(); lab.terminal = false;
        lab.snapshot = {status: 'ready', mode: 'text', sessionId: 'next', generation: 1};
        lab.submit('New');
    }""")
    with pytest.raises(Error, match="invalid_control"):
        page.evaluate("timing => timed(timing)", turn_timing())
    assert thread_rows(page) == ["New"]


@pytest.mark.parametrize(
    ("events", "shown"),
    [
        ("timed(timing); delta('reply-1', 'One'); complete('reply-1')", True),
        ("timed(timing); complete('reply-1')", True),
        ("lab.stop(); timed(timing); stopped()", True),
        (
            """timed(timing); timed(timing); delta('reply-1', 'One');
            lab.submit('Next'); lab.stop(); stopped()""",
            True,
        ),
        (
            """timed({...timing, messageId: 'greeting-1'});
            delta('greeting-1', 'Welcome'); complete('greeting-1');
            delta('reply-1', 'One'); complete('reply-1')""",
            False,
        ),
        (
            """timed({...timing, messageId: 'unknown'});
            delta('reply-1', 'One'); complete('reply-1');
            lab.submit('Next'); lab.stop(); stopped()""",
            False,
        ),
    ],
    ids=[
        "before the text",
        "no text",
        "stop before the first word",
        "stop after matching",
        "greeting",
        "unknown reply",
    ],
)
def test_lab_timing_before_the_id_of_its_reply(text_clock, events, shown):
    page = text_clock
    page.evaluate(
        """([timing, greets, events]) => {
        window.WebSocket = {OPEN: 1};
        lab.socket = {readyState: 1, close: () => {}}; lab.authenticated = true;
        const stopped = () => receive('ended',
            {code: 'stopped', cleanupStatus: 'complete', correlationId: 'end'});
        if (greets) lab.purge(); // A new session, which opens with a greeting.
        lab.submit('First');
        eval(events);
    }""",
        [turn_timing(), "greeting" in events, events],
    )
    chips = [row for row in thread_rows(page) if isinstance(row, list)]
    assert chips[0] == ([*HANDOVERS_AND_TOOLS, "Reply in 0.9 s"] if shown else [])
    assert not any(chips[1:])


def test_lab_chips_name_agents_and_tools_of_the_running_revision_only(text_clock):
    page = text_clock
    names = {
        "revisionId": "revision-1",
        "agents": {"routing": "Routing", "billing": "<b>Billing</b> Desk"},
        "tools": {"invoice-lookup": "Invoice lookup"},
    }
    page.evaluate(
        """timing => {
        lab.snapshot.revisionId = 'revision-1';
        lab.submit('First'); delta('reply-1', 'One'); timed(timing);
    }""",
        turn_timing(),
    )

    def chips(**changes):
        page.evaluate("names => lab.rename(names)", names | changes)
        return thread_rows(page)[1]

    neutral = [*HANDOVERS_AND_TOOLS, "Reply in 0.9 s"]
    # Another revision was published during the session.
    assert chips(revisionId="revision-2") == neutral
    # The names arrive after the chips, and the revision has no name for one tool.
    assert chips() == [
        "Routing → <b>Billing</b> Desk",
        "<b>Billing</b> Desk → Routing, refused",
        "Invoice lookup 0.3 s",
        "Tool 0.1 s, failed",
        "Reply in 0.9 s",
    ]
    page.evaluate(
        """timing => {
        complete('reply-1'); lab.submit('Second'); delta('reply-2', 'Two'); timed(timing);
    }""",
        turn_timing(messageId="reply-2"),
    )
    assert thread_rows(page)[4][2:4] == ["Invoice lookup 0.3 s", "Tool 0.1 s, failed"]
    # The editor role was taken away.
    assert chips(agents={}, tools={}) == neutral


def voice_timing(end_of_turn=700, agents=None, speech_starts=900, **changes):
    """A voice turn. Without agents the voice model answered itself."""
    parts = {"end_of_turn": end_of_turn, "agents": agents, "speech_starts": speech_starts}
    phases, start = [], 0
    for kind, duration in parts.items():
        if duration is not None:
            phases.append(
                {"kind": kind, "id": None, "startMs": start, "durationMs": duration, "ok": None}
            )
            start += duration
    undelegated = {"delegated": False, "handovers": []} if agents is None else {}
    return turn_timing("speech", **{"totalMs": start, "phases": phases, **undelegated, **changes})


@pytest.mark.parametrize(
    ("timing", "text", "family"),
    [
        (voice_timing(), "Audible 1.6 s", "voice"),
        (voice_timing(estimated=True), "Audible about 1.6 s", "voice"),
        (voice_timing(speech_starts=1300), "Audible 2.0 s", "voice"),
        (voice_timing(speech_starts=1301), "Audible 2.0 s, above the 2.0 s target", "warn"),
        (
            voice_timing(speech_starts=1700, estimated=True),
            "Audible about 2.4 s, above the 2.0 s target",
            "warn",
        ),
    ],
    ids=["within", "estimated", "at the target", "just above", "estimated above"],
)
def test_lab_voice_chip_marks_only_a_time_above_the_target(voice_clock, timing, text, family):
    page = voice_clock
    page.evaluate(
        """timing => {
        words('user', 'Where is', 0, 400); words('user', ' my invoice?', 400, 900);
        receive('turn.timing', {timing});
        words('assistant', 'Here', 2500, 2900);
    }""",
        timing,
    )
    assert thread_rows(page) == ["Where is my invoice?", [text], "Here"]
    assert page.locator(f"[data-kind=turn] .allegro-family-{family}").count() == 1


def test_lab_voice_turn_answered_by_the_voice_model_gets_its_chips_with_the_next_words(voice_clock):
    page = voice_clock
    page.evaluate(
        """([itself, delegated]) => {
        words('assistant', 'Welcome', 0, 400);
        words('user', 'Hello', 500, 900); words('assistant', 'Hi there', 1000, 1500);
        receive('turn.timing', {timing: itself});
        receive('turn.timing', {timing: delegated});
        words('user', 'My invoice', 2000, 2600);
    }""",
        [voice_timing(), turn_timing("speech")],
    )
    first = ["Welcome", "Hello", ["Audible 1.6 s"], "Hi there", "My invoice"]
    assert thread_rows(page) == first
    # A pause within the question starts a new message, not a new turn.
    page.clock.run_for(1500)
    page.evaluate(
        """timing => {
        words('user', 'from May', 4000, 4600);
        receive('turn.timing', {timing});
    }""",
        turn_timing("speech"),
    )
    chips = [*HANDOVERS_AND_TOOLS, "Audible 0.9 s"]
    assert thread_rows(page) == [*first, "from May", chips]


def test_lab_interrupted_voice_turn_keeps_its_chips_apart_from_the_new_words(voice_clock):
    page = voice_clock
    interrupted = voice_timing(400, 300, None, totalMs=None, interrupted=True)
    page.evaluate(
        """([interrupted, answered]) => {
        words('user', 'Cancel it', 0, 400);
        receive('turn.timing', {timing: interrupted});
        words('user', 'No, wait', 500, 900);
        receive('turn.timing', {timing: answered});
        words('assistant', 'Sure', 2500, 2900);
    }""",
        [interrupted, voice_timing()],
    )
    handovers = HANDOVERS_AND_TOOLS[:2]
    assert thread_rows(page) == [
        "Cancel it",
        [*handovers, "Interrupted"],
        "No, wait",
        ["Audible 1.6 s"],
        "Sure",
    ]
    assert page.evaluate("spoken") == ["You: Cancel it", "You: No, wait"]


def trace(page):
    """What the Trace tab says, line by line. Hidden parts don't count."""
    return [line for line in page.locator("#test-trace").inner_text().splitlines() if line.strip()]


def trace_bars(page):
    """Start and width of each step in percent, rounded to one decimal."""
    return page.locator("#test-trace-timing ol").first.evaluate("""list =>
        [...list.children].map(row => row.lastElementChild.firstElementChild.style)
            .map(bar => [bar.left, bar.width].map(side => Math.round(parseFloat(side) * 10) / 10))
    """)


def split_bar(page):
    """The parts of the time to the first audio, each with its color's step and its share."""
    return page.locator("#test-trace").evaluate("""trace => {
        const [, bar, list] = trace.querySelector('#test-trace-samples').children[1].children;
        const colors = [...bar.children].map(part => part.className);
        const steps = [...list.children].map(entry => entry.lastChild.textContent);
        const total = [...trace.querySelectorAll('#test-trace-timing strong')]
            .find(part => part.textContent.startsWith('Time to first audio'));
        return [...total?.nextElementSibling.children ?? []].map(part =>
            [steps[colors.indexOf(part.className)].replace(' 1 ms', ''), +part.style.flexGrow]);
    }""")


NO_TRACE = ["No trace yet", "After a turn, its agents, steps, times and limits show here."]
NO_TIMING = "Timing isn't available for this turn."
TEXT_STEPS = [
    "Received 40 ms · start 0 ms",
    "Handed to the agents 60 ms · start 40 ms",
    "Agent 200 ms · start 100 ms",
    "Agent 550 ms · start 300 ms",
    "Substep: Tool 260 ms · start 320 ms",
    "Substep: Tool, failed 140 ms · start 600 ms",
    "Reply 50 ms · start 850 ms",
]
LIMITS = ["Time used 0.9 s of 20 s", "Model steps used 2 of 8"]


def test_lab_trace_shows_every_value_of_the_last_text_turn(text_clock):
    page = text_clock
    assert trace(page) == NO_TRACE
    page.evaluate("lab.submit('First'); delta('reply-1', 'One')")
    assert trace(page) == NO_TRACE
    page.evaluate("timing => timed(timing)", turn_timing())
    first = ["Turn 1", "Text", "Agents: Agent → Agent", *TEXT_STEPS, "Total 900 ms", *LIMITS]
    assert trace(page) == first
    assert trace_bars(page) == [
        [0, 4.4],
        [4.4, 6.7],
        [11.1, 22.2],
        [33.3, 61.1],
        [35.6, 28.9],
        [66.7, 15.6],
        [94.4, 5.6],
    ]
    # The turn before stays until the newest one has ended.
    page.evaluate("complete('reply-1'); lab.submit('Second'); delta('reply-2', 'Two')")
    assert trace(page) == first
    page.evaluate("complete('reply-2')")
    assert trace(page) == ["Turn 2", NO_TIMING]
    limits = {"usedMs": 21500, "allowedMs": 2500, "usedSteps": 9, "allowedSteps": 8}
    page.evaluate(
        "timing => timed(timing)",
        turn_timing(messageId="reply-2", limits=limits, truncated=True, estimated=True),
    )
    assert trace(page) == [
        "Turn 2",
        "Text",
        "Agents: Agent → Agent",
        *TEXT_STEPS,
        "Total about 900 ms",
        "Some steps aren't shown.",
        "Time used 21.5 s of 2.5 s",
        "Model steps used 9 of 8",
    ]
    fills = page.locator("#test-trace-timing > div > span [aria-hidden] span span")
    assert fills.evaluate_all("fills => fills.map(fill => fill.style.width)") == ["100%", "100%"]
    names = {
        "revisionId": "revision-1",
        "agents": {"billing": "<b>Billing</b> Desk"},
        "tools": {"invoice-lookup": "Invoice lookup"},
    }
    page.evaluate("names => { lab.snapshot.revisionId = 'revision-1'; lab.rename(names); }", names)
    assert trace(page)[2] == "Agents: Agent → <b>Billing</b> Desk"
    assert trace(page)[7] == "Substep: Invoice lookup 260 ms · start 320 ms"
    page.evaluate("lab.purge()")
    assert trace(page) == NO_TRACE
    assert page.locator("#test-trace-timing > *").count() == 0


@pytest.mark.parametrize(
    ("timing", "lines", "bars", "split"),
    [
        (
            voice_timing(agents=0),
            [
                "End of turn 700 ms · start 0 ms",
                "Agents 0 ms · start 700 ms",
                "Speech starts 900 ms · start 700 ms",
                "Total 1600 ms",
                *LIMITS,
                "Time to first audio 1600 ms",
                "End of turn 700 ms",
                "Agents 0 ms",
                "Speech starts 900 ms",
            ],
            [[0, 43.8], [43.8, 0], [43.8, 56.3]],
            [["End of turn", 700], ["Speech starts", 900]],
        ),
        (
            voice_timing(agents=300, speech_starts=0),
            [
                "End of turn 700 ms · start 0 ms",
                "Agents 300 ms · start 700 ms",
                "Speech starts 0 ms · start 1000 ms",
                "Total 1000 ms",
                *LIMITS,
                "Time to first audio 1000 ms",
                "End of turn 700 ms",
                "Agents 300 ms",
                "Speech starts 0 ms",
            ],
            [[0, 70], [70, 30], [100, 0]],
            [["End of turn", 700], ["Agents", 300]],
        ),
        (
            voice_timing(agents=0, speech_starts=0),
            [
                "End of turn 700 ms · start 0 ms",
                "Agents 0 ms · start 700 ms",
                "Speech starts 0 ms · start 700 ms",
                "Total 700 ms",
                *LIMITS,
                "Time to first audio 700 ms",
                "End of turn 700 ms",
                "Agents 0 ms",
                "Speech starts 0 ms",
            ],
            [[0, 100], [100, 0], [100, 0]],
            [["End of turn", 700]],
        ),
        (
            voice_timing(estimated=True),
            [
                "The voice model answered itself.",
                "End of turn 700 ms · start 0 ms",
                "Speech starts 900 ms · start 700 ms",
                "Total about 1600 ms",
                "Time to first audio about 1600 ms",
                "End of turn 700 ms",
                "Speech starts 900 ms",
            ],
            [[0, 43.8], [43.8, 56.3]],
            [["End of turn", 700], ["Speech starts", 900]],
        ),
        (
            voice_timing(0, None, 0),
            [
                "The voice model answered itself.",
                "End of turn 0 ms · start 0 ms",
                "Speech starts 0 ms · start 0 ms",
                "Total 0 ms",
                "Time to first audio 0 ms",
                "End of turn 0 ms",
                "Speech starts 0 ms",
            ],
            [[0, 0], [0, 0]],
            [],
        ),
        (
            voice_timing(200, 600, None, interrupted=True, totalMs=None),
            [
                "End of turn 200 ms · start 0 ms",
                "Agents 600 ms · start 200 ms",
                "Interrupted",
                *LIMITS,
            ],
            [[0, 25], [25, 75]],
            [],
        ),
    ],
    ids=[
        "agents 0 ms",
        "speech starts 0 ms",
        "both 0 ms",
        "voice model",
        "no time at all",
        "interrupted",
    ],
)
def test_lab_trace_splits_a_voice_turn_and_shows_no_total_if_interrupted(
    voice_clock, timing, lines, bars, split
):
    page = voice_clock
    page.evaluate(
        "timing => { words('user', 'Hello', 0, 400); receive('turn.timing', {timing}); }", timing
    )
    assert trace(page) == ["Turn 1", "Voice", *lines]
    assert trace_bars(page) == bars
    assert split_bar(page) == split


def test_lab_trace_says_when_a_voice_turn_ended_without_timing(voice_clock):
    page = voice_clock
    page.evaluate("words('user', 'One', 0, 400); words('assistant', 'First', 900, 1200)")
    assert trace(page) == NO_TRACE
    # The next turn starts, so nothing can arrive for the first one anymore.
    page.evaluate("words('user', 'Two', 2000, 2400)")
    assert trace(page) == ["Turn 1", NO_TIMING]
    page.evaluate(
        """timing => {
        receive('turn.timing', {timing});
        words('assistant', 'Second', 4100, 4400); words('user', 'Three', 5000, 5400);
    }""",
        voice_timing(700, None, 900),
    )
    assert trace(page)[:2] == ["Turn 2", "Voice"]
    page.evaluate("lab.snapshot.status = 'stopping'; lab.snapshot.code = 'stopped'")
    page.evaluate("lab.finish('stopped', 'complete')")
    assert trace(page) == ["Turn 3", NO_TIMING]


@pytest.mark.parametrize("mode", ["speech", "text"])
def test_lab_timing_for_closed_turn_requires_a_matching_reply_id(page, mode):
    from management_app.components.lab_turns_js import TURNS_CODE

    page.add_script_tag(content=TURNS_CODE)
    timing = voice_timing() if mode == "speech" else turn_timing()
    assert page.evaluate(
        """timing => {
            const engine = {mode: timing.mode, trace: {update() {}}, renderThread() {}};
            const turns = new LabTurns(engine);
            turns.asked(document.createElement('article'));
            if (timing.mode === 'text') {
                turns.ended(); // The greeting.
                turns.answered(timing.messageId);
            }
            turns.close();
            turns.receive(timing);
            return turns.last().timing ?? null;
        }""",
        timing,
    ) == (timing if mode == "text" else None)


def test_lab_voice_timing_that_does_not_add_up_shows_no_chips(voice_clock):
    page = voice_clock
    page.evaluate(
        """timing => {
        receive('turn.timing', {timing});
        words('user', 'Hello', 0, 400);
        receive('turn.timing', {timing: {...timing, totalMs: 1601}});
        receive('turn.timing', {timing});
        words('user', 'Again', 500, 900);
    }""",
        voice_timing(),
    )
    assert thread_rows(page) == ["Hello", [], "Again"]


@pytest.mark.parametrize("gap", [1000, 1500])
def test_lab_late_timer_speaker_change_and_end_never_repeat(voice_clock, gap):
    page = voice_clock
    page.evaluate(
        """gap => {
        window.setTimeout = callback => { window.late = callback; return 1; };
        let now = 0;
        performance.now = () => now;
        words('user', 'One', 0, 400);
        const stale = late;
        now = gap;
        words('user', 'Two', 500, 600);
        stale();
        words('assistant', 'Goodbye', 700, 1500);
        receive('ended', {code: 'ended_by_server', cleanupStatus: 'complete',
            correlationId: 'fixture-end'});
        late();
    }""",
        gap,
    )
    assert page.evaluate("spoken") == ["You: One", "You: Two", "Agent: Goodbye"]
    assert page.locator("article").count() == 3
    assert page.locator("[data-kind=status]").count() == 1


def test_lab_departure_suppresses_unfinished_voice(voice_clock):
    page = voice_clock
    page.evaluate("""() => {
        window.setTimeout = callback => { window.late = callback; return 1; };
        words('user', 'Discard', 10, 500);
        const stale = late;
        lab.leave();
        stale();
    }""")
    page.clock.run_for(2000)
    assert page.evaluate("spoken") == []
    assert page.locator("#test-messages").inner_text() == ""


def test_lab_ten_minute_watchdog_purges_unfinished_words(voice_clock):
    page = voice_clock
    page.evaluate("""() => {
        lab.snapshot.expiresAt = new Date(Date.now() + 600000).toISOString();
        lab.clock = {utc: Date.now(), tick: performance.now()};
        lab.watch();
    }""")
    page.clock.run_for(598900)
    assert page.evaluate("!lab.terminal")
    page.evaluate("words('user', 'Discard', 0, 10)")
    page.clock.run_for(1100)
    assert page.evaluate("lab.terminal && lab.snapshot.code === 'lifetime_expired'")
    assert page.locator("#test-status").inner_text() == "Failed"
    assert page.locator("#test-messages").inner_text() == ""
    assert page.evaluate("spoken") == []


@pytest.mark.parametrize(
    ("code", "limit"),
    [
        ("stopped", None),
        ("inactivity", None),
        ("time_limit", None),
        ("ended_by_server", None),
        ("service_unavailable", None),
        ("inactivity", "rows"),
        ("time_limit", "bytes"),
    ],
)
def test_lab_confirmed_end_freezes_voice_and_fences_late_events(voice_clock, code, limit):
    from management_app.state.test_console import SERVER_END_ROWS

    page = voice_clock
    page.evaluate("lab.report('ready', null, 'active')")
    page.clock.run_for(2500)
    page.evaluate(
        """([code, limit]) => {
        if (limit === 'rows') for (let i = 0; i < 127; i++) lab.status('Checking.');
        if (limit === 'bytes') lab.contentBytes = 262144 - 'Agent: Goodbye'.length;
        words('assistant', 'Goodbye', 0, 500);
        receive('ended', {code, cleanupStatus: 'complete', correlationId: 'fixture-end'});
        receive('error', {code:'forbidden', cleanupStatus:'complete', correlationId:'late'});
    }""",
        [code, limit],
    )
    page.clock.run_for(3000)
    assert page.locator("#test-status").inner_text() == "Ended"
    assert page.locator("#test-elapsed").inner_text() == "00:02"
    assert not page.evaluate("lab.canWrite()")
    assert page.locator("article").count() == 1
    assert page.locator("article [data-speaker]").inner_text() == "Goodbye"
    assert page.locator("[data-clip]").inner_text() == "0.5 s"
    assert page.evaluate("spoken") == ["Agent: Goodbye"]
    if code in SERVER_END_ROWS:
        assert page.locator("body").inner_text().count(SERVER_END_ROWS[code]) == 1
    if limit:
        assert page.locator("#test-error-hint").inner_text() == SERVER_END_ROWS[code]
        assert page.locator("#test-messages > *").count() == (128 if limit == "rows" else 1)
        assert page.evaluate("lab.rowCount <= 128 && lab.contentBytes <= 262144")
    page.evaluate("lab.startFresh('speech')" if limit == "bytes" else "lab.leave()")
    assert page.locator("#test-error-hint").inner_text() == ""
    assert page.locator("#test-messages").inner_text() == ""
    assert page.locator("#test-completion").inner_text() == ""


def test_lab_voice_limit_counts_overhead_before_rendering(voice_clock):
    page = voice_clock
    page.evaluate("""() => {
        for (let i = 0; i < 15; i++) words('user', 'x'.repeat(4096), 0, 100);
        words('user', 'x'.repeat(4096 - 'You: '.length), 100, 200);
    }""")
    assert page.evaluate("lab.transcriptBytes") == 65536
    with pytest.raises(Error, match="volatile_content_limit"):
        page.evaluate("words('user', '!', 200, 300)")
    assert "!" not in page.locator("#test-messages").inner_text()
    assert page.evaluate("spoken") == []
