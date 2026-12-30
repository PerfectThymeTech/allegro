"""The status line of a voice test in Test Lab on the real page: its bars, colors and place."""

import json
import re
import struct
from datetime import UTC, datetime, timedelta

import pytest
from playwright.sync_api import expect

from tests.browser.test_frame import DISPLAY
from tests.browser.test_releases import check_axe
from tests.browser.test_theme import new_context
from tests.conftest import configuration_graph_document

pytestmark = pytest.mark.browser

# A made-up microphone on the real page, whose volume the test sets.
MICROPHONE = """() => {
    window.volume = null;
    navigator.mediaDevices.getUserMedia = async () => {
        const source = new AudioContext({sampleRate: 24000});
        const tone = source.createOscillator(), gain = source.createGain();
        const destination = source.createMediaStreamDestination();
        gain.gain.value = 0; volume = gain.gain;
        tone.connect(gain).connect(destination); tone.start(); await source.resume();
        return destination.stream;
    };
}"""
# How high each bar is now, of its full height, and what moves in the status line.
BARS = """() => {
    const line = document.getElementById('test-capture');
    const bars = [...document.getElementById('test-voice-bars').children];
    return {
        heights: bars.map(bar => new DOMMatrix(getComputedStyle(bar).transform).d),
        rounds: line.getAnimations({subtree: true}).filter(item => item.animationName)
            .map(item => item.effect.getComputedTiming())
            .map(({iterations, endTime}) => [iterations, endTime < 5000]),
        transitions: bars.map(bar => getComputedStyle(bar).transitionDuration),
    };
}"""
# Measured inside the composer: the page above it moves when the notes of the start go away.
PLACES = """() => {
    const composer = document.getElementById('test-capture').parentElement;
    const from = composer.getBoundingClientRect();
    const parts = ['test-voice-action', 'test-text', 'test-send-action', 'test-capture'];
    return [composer, ...parts.map(id => document.getElementById(id))].map(element => {
        const {x, y, height} = element.getBoundingClientRect();
        return [x - from.x, y - from.y, height];
    });
}"""
FLAT = pytest.approx([0.2] * 3)


class Runtime:
    """The other end of the page's connection, which sends what the test wants."""

    def __init__(self, socket):
        self.socket, self.sequence, self.packet = socket, 0, 0
        socket.on_message(self.receive)

    def send(self, kind, **fields):
        self.sequence += 1
        head = {"type": kind, "sequence": self.sequence, "sessionId": "session", "generation": 1}
        self.socket.send(json.dumps(head | fields))

    def receive(self, message):
        if isinstance(message, bytes):
            accepted = struct.unpack(">BII", message[:9])[2]
            self.send("audio.credit", availableSamples=6000, acceptedAudioSequence=accepted)
        elif self.sequence == 0:
            until = (datetime.now(UTC) + timedelta(minutes=9)).isoformat()
            self.send(
                "ready",
                mode="speech",
                revisionId="revision",
                revisionNumber=1,
                agentId="agent",
                expiresAt=until,
                idleExpiresAt=until,
                bounds={
                    "controlBytes": 8192,
                    "textBytes": 4096,
                    "replyBytes": 65536,
                    "captureBytes": 12000,
                    "playbackBytes": 24000,
                    "inputFrameBytes": 1920,
                },
                audioFormat={"codec": "pcm16le", "sampleRate": 24000, "channels": 1},
            )
            self.send("audio.credit", availableSamples=6000, acceptedAudioSequence=0)
        elif json.loads(message)["type"] == "stop":
            self.send("ended", code="stopped", cleanupStatus="complete", correlationId="one")

    def speak(self):
        """0.4 seconds of sound."""
        for _ in range(20):
            self.packet += 1
            head = struct.pack(">BII", 1, 1, self.packet)
            self.socket.send(head + struct.pack("<h", 6000) * 480)


@pytest.fixture(scope="module")
def status_host(editor_host_factory):
    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=("lab-status",),
        mode="local",
        shell_v2=DISPLAY,
    ) as host:
        yield host


@pytest.fixture
def live_call(browser, status_host, request):
    """A running voice test on the real page: the page and what the runtime sends."""
    theme, reduced = request.param
    runtimes = []
    with new_context(browser, status_host, stored=theme, reduced=reduced) as context:
        context.add_cookies(status_host["sessions"]["lab-status"])
        page = context.new_page()
        page.set_viewport_size({"width": 320, "height": 900})
        page.route_web_socket(
            re.compile("/v1/console/sessions"), lambda socket: runtimes.append(Runtime(socket))
        )
        page.goto(status_host["ui"] + "/test", wait_until="networkidle")
        page.evaluate(MICROPHONE)
        page.get_by_role("button", name="Start voice").press("Enter")
        expect(page.locator("#test-voice-status")).to_have_text("Listening")
        yield page, runtimes[0]


def states(page, runtime):
    """Go through every state; the caller checks each one while it is shown."""
    text = page.locator("#test-voice-status")
    mute = page.get_by_role("button", name=re.compile("ute microphone"))

    def shown(expected):
        expect(text).to_have_text(re.compile(f"^{expected}$"))
        return expected

    yield shown("Listening")
    page.evaluate("() => { volume.value = 0.5; }")
    yield shown("Hearing you")
    page.evaluate("() => { volume.value = 0; }")
    runtime.send("request.status", state="started")
    yield shown("Checking")
    mute.click()
    yield shown("Checking( [0-9]+ s)?, muted")
    runtime.speak()
    yield shown("Speaking, muted")
    runtime.send("request.status", state="ended")
    yield shown("Muted")
    mute.click()
    shown("Listening")
    runtime.speak()
    yield shown("Speaking")


@pytest.mark.parametrize("live_call", [("light", False)], indirect=True)
def test_the_bars_follow_the_microphone_and_come_to_rest(live_call):
    page, runtime = live_call
    seen = {}
    for state in states(page, runtime):
        seen[state] = page.evaluate(BARS)
        if state == "Listening":
            assert seen[state]["heights"] == FLAT
            # Sound that is too quiet for a caller's words moves them too.
            page.evaluate("() => { volume.value = 0.02; }")
            page.wait_for_function(f"() => ({BARS})().heights.every(height => height > .3)")
            expect(page.locator("#test-voice-status")).to_have_text("Listening")
        if state == "Hearing you":
            page.wait_for_function(f"() => ({BARS})().heights.every(height => height > .8)")
    assert seen["Muted"]["heights"] == FLAT
    moving = {state for state, bars in seen.items() if bars["rounds"]}
    assert moving == {state for state in seen if state.startswith(("Checking", "Speaking"))}
    assert all(seen[state]["rounds"] == [[3, True]] * 3 for state in moving)


@pytest.mark.parametrize("live_call", [("light", True), ("dark", True)], indirect=True)
def test_the_status_line_is_calm_readable_and_keeps_its_place(live_call):
    page, runtime = live_call
    places = page.evaluate(PLACES)
    mic = page.locator("#test-voice-action")
    for state in states(page, runtime):
        action = "Unmute" if "muted" in state.lower() else "Mute"
        expect(mic).to_have_accessible_name(f"{action} the microphone")
        assert page.evaluate(BARS) == {"heights": FLAT, "rounds": [], "transitions": ["0s"] * 3}
        assert page.evaluate(PLACES) == places, state
        check_axe(page)
    fits = page.evaluate("""() => {
        const line = document.getElementById('test-capture');
        document.getElementById('test-voice-status').textContent = 'Checking 125 s, muted';
        return line.scrollWidth <= line.clientWidth;
    }""")
    assert fits and page.evaluate(PLACES) == places
