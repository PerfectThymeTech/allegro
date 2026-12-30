"""The status of a voice test in Test Lab: what is going on in the call now."""

import pytest

pytestmark = pytest.mark.browser

CAPTURE_MS = 20
PACKET_MS = 40
# The longest wait for a change (FR-003), and how long a pause between words may last.
QUICK_MS = 200
PAUSE_MS = 600
# How long Checking stays after the end of a request while nobody speaks.
ANSWER_MS = 1500

# The status line of `pages/test_lab.py`, and stand-ins for the sound parts of the browser.
MARKUP = (
    '<div id="test-messages"></div><div id="test-error-hint"></div>'
    '<div id="test-status"><span>Idle</span></div><span id="test-elapsed"></span>'
    '<span id="test-capture"><span id="test-voice-bars"></span>'
    '<span id="test-voice-status"></span></span>'
    '<span id="test-voice-announcement" aria-live="polite"></span>'
)
SETUP = r"""() => {
    // The sound part confirms at once that it has emptied its buffers.
    const port = {close() {}, postMessage: value => value.type === 'clear' && queueMicrotask(() =>
        tell({type: 'cleared', clearSequence: value.clearSequence,
            captureEpoch: value.captureEpoch}))};
    // A smooth change of the volume, as the browser makes it, on the stopped clock.
    const seconds = () => performance.now() / 1000;
    const volume = () => {
        let from = 1, to = 1, since = 0, speed = 1;
        return {
            get value() { return to + (from - to) * Math.exp((since - seconds()) / speed); },
            set value(level) { from = to = level; },
            setTargetAtTime(level, start, constant) {
                [from, to, since, speed] = [this.value, level, start, constant];
            },
        };
    };
    const part = () => ({connect() {}, disconnect() {}, gain: volume()});
    const stream = {getTracks: () => [{enabled: true, stop() {}}]};
    window.AudioWorkletNode = function() { return {...part(), port}; };
    window.AudioContext = class {
        sampleRate = 24000; state = 'running'; audioWorklet = {addModule: async () => {}};
        resume = async () => {}; close = async () => {};
        createGain = part; createMediaStreamSource = part;
        get currentTime() { return seconds(); }
    };
    Object.defineProperty(window, 'isSecureContext', {value: true});
    Object.defineProperty(navigator, 'mediaDevices', {value: {getUserMedia: async () => stream}});
    window.CALLER_WORKLET_SOURCE = '';
    window.sent = []; window.stored = 0; window.timers = 0; window.announced = [];
    Storage.prototype.setItem = () => { stored++; };
    const setTimer = window.setTimeout;
    window.setTimeout = (...values) => { timers++; return setTimer(...values); };
    new MutationObserver(records => {
        for (const record of records)
            for (const node of record.addedNodes) announced.push(node.textContent);
    }).observe(document.getElementById('test-voice-announcement'), {childList: true});

    window.lab = createLabEngine({begin: () => {}, control: () => {}});
    let sequence = 0, packet = 0;
    const samples = (bytes, peak) => {
        const pcm = new ArrayBuffer(bytes);
        new DataView(pcm).setInt16(0, peak, true);
        return pcm;
    };
    const tell = data => port.onmessage?.({data: {generation: lab.budget.generation, ...data}});
    window.receive = (type, fields = {}) => {
        const epoch = lab.epoch;
        // As the socket does: a message that breaks the contract ends the test.
        try {
            lab.message(JSON.stringify({
                type, sequence: ++sequence, sessionId: 'fixture', generation: 1, ...fields
            }), epoch);
        } catch { lab.stop('protocol_error'); }
    };
    window.begin = async () => {
        sequence = packet = 0;
        lab.mode = 'speech'; lab.terminal = false; lab.authenticated = true;
        lab.snapshot = {status: 'starting'}; lab.deadline = performance.now() + 10000;
        lab.serverSequence = lab.clientSequence = lab.sentBytes = lab.muteLimit = 0;
        lab.muteTimers = [];
        lab.socket = {
            readyState: WebSocket.OPEN, bufferedAmount: 0, close() {},
            send: value => sent.push(typeof value === 'string' ? JSON.parse(value).type : 'sound'),
        };
        await lab.media(lab.epoch, '', '');
        const until = new Date(Date.now() + 600000).toISOString();
        receive('ready', {
            mode: 'speech', revisionId: 'revision', revisionNumber: 1, agentId: 'agent',
            expiresAt: until, idleExpiresAt: until,
            bounds: {controlBytes: 8192, textBytes: 4096, replyBytes: 65536,
                captureBytes: 12000, playbackBytes: 24000, inputFrameBytes: 1920},
            audioFormat: {codec: 'pcm16le', sampleRate: 24000, channels: 1},
        });
    };
    // 20 ms from the microphone. The runtime always takes them.
    window.hear = peak => {
        lab.budget.credit(6000, lab.budget.inputSequence);
        lab.grant();
        tell({type: 'capture', captureEpoch: lab.budget.captureEpoch, pcm: samples(960, peak)});
    };
    window.press = () => {
        lab.mute();
        tell({type: 'capture.flushed', captureEpoch: lab.budget.captureEpoch});
    };
    // 40 ms from the voice. The page has played them only later.
    window.arrive = peak => {
        const raw = new ArrayBuffer(1929), view = new DataView(raw);
        view.setUint8(0, 1); view.setUint32(1, 1); view.setUint32(5, ++packet);
        new Uint8Array(raw, 9).set(new Uint8Array(samples(1920, peak)));
        lab.message(raw, lab.epoch);
        return packet;
    };
    window.finished = number => tell({type: 'played', sequence: number});
}"""
# What the page still knows of the sound: the level of the bars and the packets not yet played.
SOUND = """() => [
    document.getElementById('test-voice-bars').style.getPropertyValue('--level'),
    lab.budget.audible.size,
]"""


class Call:
    """One voice test on a stopped clock."""

    def __init__(self, page):
        self.page = page
        self.printed = []
        page.on("console", lambda message: self.printed.append(message.text))
        page.on("pageerror", lambda error: self.printed.append(str(error)))

    def begin(self):
        self.page.evaluate("() => begin()")

    def wait(self, milliseconds):
        self.page.clock.run_for(milliseconds)

    def caller(self, milliseconds, level=0.2):
        for _ in range(milliseconds // CAPTURE_MS):
            self.page.evaluate("peak => hear(peak)", round(level * 32768))
            self.wait(CAPTURE_MS)

    def voice(self, milliseconds, peak=4000):
        for _ in range(milliseconds // PACKET_MS):
            number = self.page.evaluate("peak => arrive(peak)", peak)
            self.wait(PACKET_MS)
            self.page.evaluate("number => finished(number)", number)

    def both(self, milliseconds):
        for _ in range(milliseconds // PACKET_MS):
            self.page.evaluate("() => { hear(6000); hear(6000); }")
            self.voice(PACKET_MS)

    def request(self, state):
        self.page.evaluate("state => receive('request.status', {state})", state)

    def press(self):
        self.page.evaluate("() => press()")

    def shows(self, text):
        assert self.page.evaluate("() => document.getElementById('test-capture').textContent") == (
            text
        )

    def shows_after(self, milliseconds, before, after):
        """The text changes only when the time is over, and then at once."""
        self.wait(milliseconds - 10)
        self.shows(before)
        self.wait(20)
        self.shows(after)

    @property
    def announced(self):
        return self.page.evaluate("() => announced")


@pytest.fixture
def call(page):
    from management_app.components.lab_audio_js import LAB_CODE
    from management_app.components.live_audio_js import BUDGET_CODE, ENGINE_CODE

    page.set_content(MARKUP)
    page.add_script_tag(content=BUDGET_CODE + ENGINE_CODE + LAB_CODE)
    page.clock.install(time="2029-12-31T23:59:59Z")
    page.clock.pause_at("2030-01-01T00:00:00Z")
    page.evaluate(SETUP)
    call = Call(page)
    call.begin()
    return call


def test_the_voice_status_follows_the_call(call):
    call.caller(QUICK_MS)
    call.shows("Hearing you")
    call.shows_after(PAUSE_MS - CAPTURE_MS, "Hearing you", "Listening")
    assert call.announced == ["Listening"]

    call.caller(QUICK_MS)
    call.shows("Hearing you")
    # The seconds count from here, also while the caller still speaks.
    call.request("started")
    call.shows("Hearing you")
    call.shows_after(PAUSE_MS - CAPTURE_MS, "Hearing you", "Checking")
    call.wait(3000 - PAUSE_MS + CAPTURE_MS - 10)
    call.shows("Checking")
    call.wait(2)
    call.shows("Checking 3 s")
    call.wait(998)
    call.shows("Checking 4 s")
    assert call.announced == ["Listening", "Checking"]

    # A remark: the seconds go on behind it.
    call.voice(400)
    call.shows("Speaking")
    call.shows_after(PAUSE_MS, "Speaking", "Checking 5 s")
    call.wait(1000)
    call.shows("Checking 6 s")

    # The request ends before its answer is heard.
    call.request("ended")
    call.wait(1300)
    call.shows("Checking 7 s")
    call.voice(PACKET_MS)
    call.shows("Speaking")
    call.voice(400)
    call.shows_after(PAUSE_MS, "Speaking", "Listening")
    assert call.announced == ["Listening", "Checking"]

    call.press()
    call.shows("Muted")
    call.wait(2000)
    call.request("started")
    call.shows("Checking, muted")
    call.wait(7000)
    call.shows("Checking 7 s, muted")
    call.voice(PACKET_MS)
    call.shows("Speaking, muted")
    call.request("ended")
    call.voice(PACKET_MS)
    call.shows_after(PAUSE_MS, "Speaking, muted", "Muted")
    call.press()
    call.shows("Listening")
    assert call.announced == ["Listening", "Checking", "Muted", "Checking", "Listening"]

    # Both speak: the voice counts first.
    call.both(400)
    call.shows("Speaking")
    call.caller(PAUSE_MS + CAPTURE_MS)
    call.shows("Hearing you")
    call.shows_after(PAUSE_MS - CAPTURE_MS, "Hearing you", "Listening")

    call.wait(1100)
    assert call.page.evaluate(
        "() => document.getElementById('test-voice-announcement').textContent"
    ) == ("")
    assert call.announced == ["Listening", "Checking", "Muted", "Checking", "Listening"]
    # Nothing but the sound and its receipts goes to the server, and nothing stays behind.
    assert set(call.page.evaluate("() => sent")) == {"sound", "audio.played"}
    assert call.page.evaluate("() => stored") == 0
    assert call.printed == []


def pause_of_the_caller(call):
    call.caller(200)
    call.caller(500, level=0.001)
    call.shows("Hearing you")
    call.caller(200)
    call.shows("Hearing you")


def pause_of_the_voice(call):
    call.voice(200)
    call.voice(480, peak=0)
    call.shows("Speaking")
    call.voice(200)
    call.shows("Speaking")


def one_loud_value(call):
    call.caller(200, level=0.001)
    call.caller(CAPTURE_MS, level=0.9)
    call.caller(200, level=0.001)
    call.shows("Listening")


def silent_packets(call):
    call.voice(400, peak=255)
    call.shows("Listening")


def muted_replies(call):
    call.page.evaluate("() => lab.muteOutput()")
    call.voice(200)
    call.shows("Speaking")


def second_request(call):
    call.request("started")
    call.wait(5000)
    call.shows("Checking 5 s")
    call.request("started")
    call.shows("Checking")
    call.wait(3001)
    call.shows("Checking 3 s")
    # A new request right after the end keeps its own time.
    call.request("ended")
    call.wait(1000)
    call.request("started")
    call.wait(ANSWER_MS)
    call.shows("Checking")
    assert call.announced == ["Listening", "Checking", "Checking", "Checking"]


def end_without_an_answer(call):
    call.request("started")
    call.wait(1000)
    call.request("ended")
    call.shows_after(ANSWER_MS, "Checking", "Listening")


def end_while_someone_speaks(call):
    for speak in (call.caller, call.voice):
        call.request("started")
        call.wait(1000)
        call.request("ended")
        speak(200)
        call.wait(PAUSE_MS + 10)
        call.shows("Listening")


def end_shortly_after_someone_spoke(call):
    for speak, before in ((call.caller, "Hearing you"), (call.voice, "Speaking")):
        call.request("started")
        call.wait(1000)
        speak(400)
        call.wait(200)
        call.request("ended")
        call.shows(before)
        # Nobody speaks until the answer, 1 second later.
        shown = []
        for _ in range(50):
            call.wait(20)
            shown.append(call.page.evaluate("() => lab.element('voice-status').textContent"))
        assert list(dict.fromkeys(shown)) == [before, "Checking"]
        call.voice(PACKET_MS)
        call.shows_after(PAUSE_MS, "Speaking", "Listening")


def unmuting_during_a_request(call):
    call.press()
    call.request("started")
    call.wait(1500)
    call.shows("Checking, muted")
    call.press()
    call.shows("Checking")
    assert call.announced == ["Listening", "Muted", "Checking", "Listening"]


@pytest.mark.parametrize(
    "goes_on",
    [
        pause_of_the_caller,
        pause_of_the_voice,
        one_loud_value,
        silent_packets,
        muted_replies,
        second_request,
        end_without_an_answer,
        end_while_someone_speaks,
        end_shortly_after_someone_spoke,
        unmuting_during_a_request,
        "() => receive('request.status', {state: 'unknown'})",
        "() => lab.stop()",
        "() => receive('ended', "
        "{code: 'inactivity', cleanupStatus: 'complete', correlationId: 'one'})",
        "() => lab.stop('unavailable')",
        "() => lab.leave()",
    ],
    ids=lambda case: getattr(case, "__name__", case),
)
def test_the_voice_status_stays_calm(call, goes_on):
    if callable(goes_on):
        goes_on(call)
        assert call.page.evaluate("() => lab.terminal") is False
        return
    # The other cases end the voice test during a request.
    call.caller(200)
    call.voice(200)
    call.request("started")
    call.wait(4000)
    call.shows("Checking 4 s")
    # At the end the microphone is loud, and a packet with sound hasn't been played yet.
    call.page.evaluate("() => { hear(6000); arrive(4000); }")
    level, waiting = call.page.evaluate(SOUND)
    assert float(level) > 0.2 and waiting == 1
    call.page.evaluate(goes_on)
    assert call.page.evaluate("() => lab.terminal") is True
    call.shows("")
    assert call.page.evaluate(SOUND) == ["", 0]
    call.page.evaluate("() => { timers = 0; announced.length = 0; }")
    call.wait(5000)
    call.shows("")
    assert call.page.evaluate("() => timers") == 0
    assert call.announced == []
    # The stop is over by now, with or without a receipt.
    call.wait(6000)
    call.begin()
    call.shows("Listening")
    call.wait(5000)
    call.shows("Listening")
