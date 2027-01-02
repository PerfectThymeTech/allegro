"""Switch to text in Test Lab: the call ends and the same agent goes on by text."""

import json
import re
from datetime import UTC, datetime, timedelta

import pytest
from playwright.sync_api import expect

from tests.browser.test_configuration_editor import api_client
from tests.browser.test_frame import DISPLAY
from tests.browser.test_lab_text_cue import READY
from tests.browser.test_releases import check_axe
from tests.browser.test_theme import new_context, tab_to
from tests.conftest import configuration_graph_document

pytestmark = pytest.mark.browser

COPY = "text-copy-of-the-call"
LINE = "Switched to text, same conversation"
FAILED = "The switch to text failed, and the call goes on."
AGAIN = "Text didn't start. Choose Switch to text to try again."
NAMES = {"agent-routing": "Switchboard", "agent-alpha": "Parcels"}
# A microphone without a device, and the tickets that the page asks for.
PAGE = """() => {
    window.tickets = [];
    const ask = window.fetch;
    window.fetch = (path, options) => {
        if (String(path).endsWith('/v1/console/tickets')) tickets.push(JSON.parse(options.body));
        return ask(path, options);
    };
    navigator.mediaDevices.getUserMedia = async () => {
        const source = new AudioContext({sampleRate: 24000});
        const destination = source.createMediaStreamDestination();
        const tone = source.createOscillator();
        tone.connect(destination); tone.start();
        window.track = destination.stream.getAudioTracks()[0];
        return destination.stream;
    };
}"""
AWAY = """hidden => {
    Object.defineProperty(document, 'hidden', {value: hidden, configurable: true});
    Object.defineProperty(document, 'visibilityState',
        {value: hidden ? 'hidden' : 'visible', configurable: true});
    document.dispatchEvent(new Event('visibilitychange'));
}"""


class Runtime:
    """One connection. The first one is the call, and the next ones are text."""

    def __init__(self, lab, socket):
        self.lab, self.socket, self.sequence, self.received = lab, socket, 0, []
        self.speech = not lab.runtimes
        lab.runtimes.append(self)
        socket.on_message(self.receive)

    def send(self, kind, **fields):
        self.sequence += 1
        head = {"type": kind, "sequence": self.sequence, "sessionId": "session", "generation": 1}
        self.socket.send(json.dumps(head | fields))

    def receive(self, message):
        if isinstance(message, bytes):
            return
        kind = json.loads(message)["type"]
        self.received.append(kind)
        if kind == "authenticate" and self.lab.busy and not self.speech:
            self.lab.busy -= 1
            self.socket.close(code=1013, reason="manager_busy")
        elif kind == "authenticate":
            until = (datetime.now(UTC) + timedelta(minutes=9)).isoformat()
            ready = READY | {"agentId": "agent-routing", "revisionId": self.lab.revision}
            if self.speech:
                voice = {"codec": "pcm16le", "sampleRate": 24000, "channels": 1}
                ready |= {"mode": "speech", "audioFormat": voice}
            self.send("ready", **ready, expiresAt=until, idleExpiresAt=until)
        elif kind == "stop":
            self.end()

    def end(self, status="complete", **fields):
        self.send("ended", code="stopped", cleanupStatus=status, correlationId="one", **fields)

    def says(self, text, message="answer"):
        self.send("text.delta", messageId=message, text=text)
        self.send("text.completed", messageId=message, text="")


class Lab:
    def __init__(self, page, host, revision):
        self.page, self.revision, self.runtimes, self.busy = page, revision, [], 0
        page.add_init_script(f"({PAGE})()")
        page.route(
            "**/v1/console/recording-availability",
            lambda route: route.fulfill(json={"available": False}),
        )
        page.route_web_socket(
            re.compile("/v1/console/sessions"), lambda socket: Runtime(self, socket)
        )
        page.goto(host["ui"] + "/test", wait_until="networkidle")
        self.switch = page.locator("#test-switch-action")
        self.notice = page.locator("#test-switch-notice")
        self.thread = page.locator("#test-messages")
        self.error = page.locator("#test-error")
        self.hint = page.locator("#test-error-hint")
        self.status = page.locator("#test-status")
        self.text = page.get_by_label("Message", exact=True)
        self.mic = page.locator("#test-voice-action")

    def call(self):
        """A call in which the agent has said something."""
        expect(self.mic).to_be_enabled()
        self.mic.click()
        expect(self.status).to_contain_text("Live")
        self.runtimes[0].send(
            "transcript.delta",
            speaker="assistant",
            fragment="Your parcel is on its way.",
            start_ms=0,
            end_ms=900,
        )
        expect(self.thread).to_contain_text("Your parcel is on its way.")
        return self.runtimes[0]

    def press(self):
        """Press the button and wait until the runtime knows it."""
        self.switch.click()
        expect(self.switch).to_have_text("Switching…")
        self.page.wait_for_function("() => !track.enabled")
        call = self.runtimes[0]
        while "switch" not in call.received:
            self.settle()
        return call

    def settle(self):
        """Let everything that is on its way arrive."""
        self.page.evaluate("() => new Promise(done => requestAnimationFrame(() => done()))")

    def tickets(self, count):
        self.page.wait_for_function("count => tickets.length === count", arg=count)
        return self.page.evaluate("tickets")

    def no_text(self):
        for _ in range(5):
            self.settle()
        assert [ticket["mode"] for ticket in self.page.evaluate("tickets")] == ["speech"]
        expect(self.switch).to_be_hidden()

    def goes_on(self):
        """Text is live, and an answer appears below the words of the call."""
        expect(self.status).to_contain_text("Live")
        expect(self.text).to_be_editable()
        expect(self.text).to_be_focused()
        self.text.fill("When?")
        self.text.press("Enter")
        expect(self.thread).to_contain_text("When?")
        self.runtimes[-1].says("Tomorrow.")
        expect(self.thread).to_contain_text("Tomorrow.")
        words = self.thread.inner_text()
        said = ["Your parcel is on its way.", LINE, "When?", "Tomorrow."]
        places = [words.index(part) for part in said]
        assert places == sorted(places)


@pytest.fixture(scope="module")
def switch_host(editor_host_factory):
    graph = configuration_graph_document()
    for agent in graph["agents"]:
        agent["name"] = NAMES.get(agent["agentId"], agent["name"])
    with editor_host_factory(
        graph=graph,
        identities=("lab-switch",),
        mode="local",
        shell_v2=DISPLAY,
    ) as host:
        with api_client(host, "lab-switch") as client:
            client.get("/v1/status").raise_for_status()
            host["revision"] = client.get("/v2/configuration").json()["id"]
        yield host


@pytest.fixture
def open_lab(browser, switch_host):
    contexts = []

    def open_page(theme="light", width=1280):
        context = new_context(browser, switch_host, stored=theme)
        contexts.append(context)
        context.add_cookies(switch_host["sessions"]["lab-switch"])
        page = context.new_page()
        page.set_viewport_size({"width": width, "height": 900})
        return Lab(page, switch_host, switch_host["revision"])

    yield open_page
    for context in contexts:
        context.close()


def test_text_goes_on_below_the_call(open_lab):
    lab = open_lab()
    expect(lab.switch).to_be_hidden()
    expect(lab.notice).to_be_hidden()
    call = lab.call()
    expect(lab.switch).to_have_text("Switch to text")
    expect(lab.notice).to_contain_text("kept")
    expect(lab.notice).to_contain_text("deleted automatically")
    expect(lab.notice).to_contain_text("results of its tools")
    expect(lab.notice).to_contain_text("even if the call then ends")
    assert lab.switch.evaluate("item => item.previousElementSibling.id") == "test-voice-action"
    assert lab.switch.get_attribute("aria-describedby") == "test-switch-notice"
    assert lab.page.evaluate("""() => {
        const order = ['switch-notice', 'messages', 'voice-action', 'switch-action', 'text',
            'send-action'].map(name => document.getElementById('test-' + name));
        return order.every((item, index) => !index ||
            order[index - 1].compareDocumentPosition(item) & Node.DOCUMENT_POSITION_FOLLOWING);
    }""")

    lab.press()
    lab.switch.click(force=True)
    lab.switch.press("Enter")
    expect(lab.mic).to_be_disabled()
    lab.settle()
    assert call.received.count("switch") == 1
    expect(lab.thread).not_to_contain_text(LINE)
    call.end(conversationId=COPY)

    first, second = lab.tickets(2)
    assert first["mode"] == "speech" and "conversationId" not in first
    assert second["mode"] == "text" and second["conversationId"] == COPY
    expect(lab.page.locator("#test-completion")).to_contain_text(LINE)
    expect(lab.thread.locator("[data-kind=status]")).to_have_text(LINE)
    expect(lab.switch).to_be_hidden()
    expect(lab.notice).to_be_hidden()
    expect(lab.page.locator("#test-text-notice")).to_be_visible()
    lab.goes_on()

    # The text test ends like any other, and nothing can go on with it.
    lab.page.get_by_role("button", name="End", exact=True).click()
    expect(lab.status).to_contain_text("Ended")
    expect(lab.switch).to_be_hidden()
    lab.page.reload(wait_until="networkidle")
    expect(lab.thread).to_contain_text("No messages yet")
    expect(lab.switch).to_be_hidden()


def test_the_version_of_the_call_goes_on(open_lab):
    """The page tests another version by now, here because the live one has changed."""
    lab = open_lab()
    lab.revision = "version-of-the-call"

    def grant(route):
        asked = route.request.post_data_json
        until = (datetime.now(UTC) + timedelta(seconds=10)).isoformat()
        route.fulfill(
            json={
                "mode": asked["mode"],
                "requestId": asked["requestId"],
                "socketPath": "/v1/console/sessions",
                "permit": "permit",
                "admissionDeadlineUtc": until,
            }
        )

    lab.page.route("**/v1/console/tickets", grant)
    lab.call()
    lab.press().end(conversationId=COPY)
    first, second = lab.tickets(2)
    assert "revision" not in first
    assert second["revision"] == {"kind": "published", "revisionId": "version-of-the-call"}
    lab.goes_on()


def test_an_end_without_a_copy_starts_no_text(open_lab):
    lab = open_lab()
    lab.call()
    lab.press().end()
    expect(lab.status).to_contain_text("Ended")
    expect(lab.thread).to_contain_text("Your parcel is on its way.")
    expect(lab.thread).not_to_contain_text(LINE)
    lab.no_text()


@pytest.mark.parametrize("way", ["end", "hide", "leave"])
def test_whoever_ends_or_leaves_gets_no_text(open_lab, way):
    lab = open_lab()
    call = lab.call()
    lab.press()
    answers = []
    call.end, end = lambda: answers.append("stop"), call.end
    if way == "end":
        lab.page.get_by_role("button", name="End", exact=True).click()
    elif way == "hide":
        lab.page.evaluate(AWAY, True)
        lab.page.evaluate(AWAY, False)
    else:
        lab.page.get_by_role("link", name="Channels", exact=True).click()
    while not answers:
        lab.settle()
    end(conversationId=COPY)
    if way == "end":
        expect(lab.status).to_contain_text("Ended")
    elif way == "leave":
        expect(lab.thread).to_be_hidden()
        lab.page.get_by_role("link", name="Test Lab", exact=True).click()
        expect(lab.thread).to_contain_text("No messages yet")
    lab.no_text()
    expect(lab.thread).not_to_contain_text(LINE)


@pytest.mark.parametrize("muted", [False, True])
@pytest.mark.parametrize("unclear", [False, True])
def test_a_failed_switch_leaves_the_call_as_it_was(open_lab, muted, unclear):
    lab = open_lab()
    call = lab.call()
    if muted:
        lab.mic.click()
        expect(lab.mic).to_have_accessible_name("Unmute the microphone")
    lab.press()
    call.send("switch.failed", mayBeKept=unclear)
    expect(lab.switch).to_have_text("Switch to text")
    expect(lab.error).to_have_text(FAILED + (" Its words may have been kept." if unclear else ""))
    expect(lab.mic).to_be_enabled()
    expect(lab.mic).to_have_accessible_name(
        "Unmute the microphone" if muted else "Mute the microphone"
    )
    assert lab.page.evaluate("track.enabled") is not muted
    expect(lab.status).to_contain_text("Live")

    lab.switch.click()
    expect(lab.error).to_have_text("")
    while call.received.count("switch") < 2:
        lab.settle()
    call.end(conversationId=COPY)
    lab.goes_on()


@pytest.mark.parametrize("reason", ["busy", "pending"])
def test_the_button_tries_again_with_the_same_conversation(open_lab, reason):
    lab = open_lab()
    lab.busy = 1 if reason == "busy" else 0
    lab.call()
    lab.press().end("pending" if reason == "pending" else "complete", conversationId=COPY)
    expect(lab.hint).to_have_text(AGAIN)
    expect(lab.switch).to_have_text("Switch to text")
    expect(lab.thread).to_contain_text("Your parcel is on its way.")
    expect(lab.mic).to_be_disabled()
    expect(lab.text).not_to_be_editable()

    lab.switch.click()
    tickets = lab.tickets(3 if reason == "busy" else 2)
    assert {ticket["conversationId"] for ticket in tickets[1:]} == {COPY}
    expect(lab.hint).to_have_text("")
    lab.goes_on()


def test_the_agent_of_the_call_answers_under_its_own_name(open_lab):
    """The start of text names the first agent, and the runtime doesn't name the one that stays."""
    lab = open_lab()
    call = lab.call()
    label = lab.page.locator("#test-agent-label")
    expect(label).to_have_text("Switchboard")
    call.send("agent.changed", agentId="agent-alpha", communityId="community-alpha")
    expect(label).to_have_text("Parcels")
    lab.press().end(conversationId=COPY)
    lab.goes_on()
    expect(label).to_have_text("Parcels")
    answer = lab.thread.locator("article[data-turn=assistant]").last
    expect(answer).to_contain_text("Tomorrow.")
    expect(answer.locator("header")).to_contain_text("Parcels")


def test_a_call_that_is_not_closed_yet_says_so_and_the_next_message_goes_through(open_lab):
    lab = open_lab()
    lab.call()
    lab.press().end(conversationId=COPY)
    expect(lab.text).to_be_editable()
    lab.text.fill("Hello?")
    lab.text.press("Enter")
    expect(lab.thread).to_contain_text("Hello?")
    lab.runtimes[-1].send(
        "error",
        code="capacity_unavailable",
        reason="manager_busy",
        cleanupStatus="active",
        correlationId="one",
    )
    expect(lab.error).to_have_text(
        "The call isn't closed yet. Send your message again in a moment."
    )
    lab.goes_on()


def test_a_changed_draft_says_why_text_cannot_go_on(open_lab):
    lab = open_lab()
    lab.call()
    lab.press().end(conversationId=COPY)
    expect(lab.text).to_be_editable()
    lab.text.fill("When?")
    lab.text.press("Enter")
    expect(lab.thread).to_contain_text("When?")
    lab.runtimes[-1].send(
        "error",
        code="invalid_request",
        reason="conversation_not_found",
        cleanupStatus="active",
        correlationId="one",
    )
    expect(lab.error).to_contain_text("the draft has changed")
    expect(lab.thread).to_contain_text("Your parcel is on its way.")


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_the_switch_works_by_keyboard_on_a_narrow_page(open_lab, theme):
    lab = open_lab(theme, 320)
    call = lab.call()
    lab.mic.focus()
    tab_to(lab.page, lab.switch, 1)
    boxes = [item.bounding_box() for item in (lab.mic, lab.switch, lab.text)]
    mic, switch, text = boxes
    assert mic["x"] + mic["width"] <= switch["x"]
    assert switch["x"] + switch["width"] <= 320
    assert text["y"] >= max(mic["y"] + mic["height"], switch["y"] + switch["height"])
    assert switch["height"] >= 24
    assert lab.page.evaluate("document.documentElement.scrollWidth") <= 320
    check_axe(lab.page)

    lab.page.keyboard.press("Enter")
    expect(lab.switch).to_have_text("Switching…")
    expect(lab.switch).to_be_focused()
    expect(lab.switch).to_have_attribute("aria-disabled", "true")
    check_axe(lab.page)
    while "switch" not in call.received:
        lab.settle()
    call.end(conversationId=COPY)
    lab.goes_on()
    check_axe(lab.page)
