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
        identities=("frame-one", "lab-click", "lab-role", "lab-denied", "lab-late", "lab-voice"),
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


@pytest.fixture
def voice_page(browser, lab_host, request):
    context = browser.new_context(ignore_https_errors=True)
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
                const {mode, record = false} = JSON.parse(init.body);
                media.tickets.push([mode, record, media.requests]);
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
    page.evaluate("""() => {
        window.dispatchEvent(new Event("pagehide"));
        media.resolve({getTracks: () => [{stop: () => media.stopped++}]});
    }""")
    page.wait_for_function("media.stopped === 1")
    assert page.evaluate("media.requests === 1 && !media.tickets.length")
    expect(page.locator("#test-record")).to_have_attribute("aria-checked", "false")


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


@pytest.mark.parametrize("voice_page", ["lab-voice"], indirect=True)
def test_lab_voice_controls_are_local_and_playback_stays_paced(voice_page):
    page = voice_page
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
    page.get_by_role("switch", name="Record this session").click()
    page.get_by_role("button", name="Start voice").press("Enter")
    expect(page.locator("#test-status")).to_have_text("Live")
    expect(page.locator("#test-session")).to_contain_text("Voice")
    expect(page.locator("#test-record-note")).to_have_text("This session is not recorded.")
    expect(page.get_by_label("Message", exact=True)).not_to_be_editable()
    assert page.evaluate("media.tickets") == [["speech", True, 1]]
    mic = page.get_by_role("button", name="Listening")
    mute = page.get_by_role("button", name="Mute microphone")
    output = page.get_by_role("button", name="Mute replies")
    expect(mic).to_have_attribute("aria-pressed", "true")
    output.click()
    expect(output).to_have_attribute("aria-pressed", "true")
    page.wait_for_function("media.frames > 0 && media.commands.includes('audio.played')")
    assert page.evaluate("media.gain.gain.value === 0 && media.track.enabled")
    page.wait_for_function("""() => {
        if (media.socket.bufferedAmount) return false;
        document.getElementById('test-mute').click();
        return true;
    }""")
    expect(mute).to_have_attribute("aria-pressed", "true")
    expect(mic).to_have_attribute("aria-pressed", "false")
    assert page.evaluate("!media.track.enabled")
    thread = page.get_by_role("region", name="Conversation")
    thread.dispatch_event("keydown", {"key": " ", "repeat": True})
    expect(mic).to_have_attribute("aria-pressed", "false")
    thread.press("Space")
    expect(mic).to_have_attribute("aria-pressed", "true")
    expect(mute).to_have_attribute("aria-pressed", "false")
    assert page.evaluate("media.track.enabled && media.gain.gain.value === 0")
    output.press("Space")
    expect(output).to_have_attribute("aria-pressed", "false")
    assert page.evaluate("media.gain.gain.value === 1 && media.requests === 1")
    assert not {"input.mute", "output.interrupt", "text.submit"} & set(
        page.evaluate("media.commands")
    )
    page.get_by_test_id("nav-overview").click()
    page.wait_for_function("media.stopped === 1")
