"""The cue of a text test in Test Lab: what is going on while someone waits."""

import json
import re
from datetime import UTC, datetime, timedelta

import pytest
from playwright.sync_api import expect

from tests.browser.test_configuration_editor import api_client
from tests.browser.test_frame import DISPLAY
from tests.browser.test_releases import check_axe
from tests.browser.test_theme import new_context
from tests.conftest import configuration_graph_document

pytestmark = pytest.mark.browser

NAMES = {
    "revisionId": "revision",
    "agents": {"welcome": "Welcome", "routing": "Routing", "orders": "Orders"},
    "tools": {"lookup": "Order lookup", "prices": "Price list"},
}
READY = {
    "mode": "text",
    "revisionId": "revision",
    "revisionNumber": 1,
    "agentId": "welcome",
    "bounds": {
        "controlBytes": 8192,
        "textBytes": 4096,
        "replyBytes": 65536,
        "captureBytes": 12000,
        "playbackBytes": 24000,
        "inputFrameBytes": 1920,
    },
}
# The parts of `pages/test_lab.py` that a text test uses.
MARKUP = (
    '<div id="test-messages"></div><div id="test-error"></div><div id="test-error-hint"></div>'
    '<div id="test-status"><span>Idle</span></div><textarea id="test-text"></textarea>'
    '<span id="test-voice-announcement" aria-live="polite"></span>'
)
SAMPLES = "#test-cue, #test-clip, #test-turn-samples, #test-trace"
LONG = "Orders, deliveries and returns of the whole online shop"
SETUP = r"""names => {
    window.stored = 0; window.timers = new Set(); window.announced = [];
    Storage.prototype.setItem = () => { stored++; };
    const {setTimeout: set, clearTimeout: clear} = window;
    window.setTimeout = (run, ...values) => {
        const timer = set(() => { timers.delete(timer); run(); }, ...values);
        timers.add(timer);
        return timer;
    };
    window.clearTimeout = timer => { timers.delete(timer); clear(timer); };
    new MutationObserver(records => {
        for (const record of records)
            for (const node of record.addedNodes) announced.push(node.textContent);
    }).observe(document.getElementById('test-voice-announcement'), {childList: true});

    // The connection: the test starts only when `admit` lets it in.
    window.fetch = async (path, options) => {
        if (window.refused) throw Error('refused');
        const asked = options.body && JSON.parse(options.body);
        return new Response(JSON.stringify(asked ? {mode: asked.mode, requestId: asked.requestId,
            socketPath: '/v1/console/sessions', permit: 'permit',
            admissionDeadlineUtc: new Date(Date.now() + 10000).toISOString()} :
            {csrf: 'c'.repeat(40)}), {headers: {'Content-Type': 'application/json'}});
    };
    window.WebSocket = class {
        static OPEN = 1;
        readyState = 1; bufferedAmount = 0;
        constructor() { window.socket = this; }
        send() {}
        close() { this.readyState = 3; }
    };
    let sequence = 0;
    window.receive = (type, fields = {}) => socket.onmessage({data: JSON.stringify({
        type, sequence: ++sequence, sessionId: 'fixture', generation: 1, ...fields
    })});
    window.admit = ready => {
        sequence = 0;
        socket.onopen();
        const until = new Date(Date.now() + 600000).toISOString();
        receive('ready', {...ready, expiresAt: until, idleExpiresAt: until});
    };
    window.lab = createLabEngine({begin: () => {}, control: () => {}}, names);
}"""
CUES = """() => [...document.querySelectorAll('[data-cue]')].map(cue => {
    if (cue !== document.getElementById('test-messages').lastElementChild) throw Error('place');
    return [cue.children[1].textContent, cue.children[2].textContent];
})"""
DOTS = ["", ""]


class Talk:
    """One text test on a stopped clock."""

    def __init__(self, page):
        self.page, self.printed = page, []
        page.on("console", lambda message: self.printed.append(message.text))
        page.on("pageerror", lambda error: self.printed.append(str(error)))

    def write(self, text="Hello"):
        self.page.evaluate(
            "text => { document.getElementById('test-text').value = text; lab.sendDraft(); }", text
        )

    def admit(self):
        self.page.wait_for_function("() => window.socket?.readyState === 1")
        self.page.evaluate("ready => admit(ready)", READY)

    def receive(self, kind, **fields):
        self.page.evaluate("([kind, fields]) => receive(kind, fields)", [kind, fields])

    def words(self, message, text="Words"):
        self.receive("text.delta", messageId=message, text=text)

    def complete(self, message):
        self.receive("text.completed", messageId=message, text="")

    def moves(self, agent):
        self.receive("agent.changed", agentId=agent, communityId=None)

    def tool(self, state, tool="lookup"):
        self.receive("tool.status", toolId=tool, state=state)

    def fails(self):
        self.receive("error", code="internal_error", cleanupStatus="active", correlationId="one")

    def wait(self, milliseconds):
        self.page.clock.run_for(milliseconds)

    def shows(self, *cues):
        assert self.page.evaluate(CUES) == [list(cue) for cue in cues]

    def greeted(self):
        """A test whose greeting is over and whose first message goes to Routing."""
        self.page.evaluate("() => { void lab.startFresh('text'); }")
        self.admit()
        self.words("greeting")
        self.complete("greeting")
        self.moves("routing")
        self.shows()

    @property
    def announced(self):
        return self.page.evaluate("() => announced")


@pytest.fixture(scope="module")
def cue_host(editor_host_factory):
    graph = configuration_graph_document()
    for agent in graph["agents"]:
        agent["name"] = f"{agent['name']}: {LONG}"
    with editor_host_factory(
        graph=graph, identities=("lab-cue",), mode="local", shell_v2=DISPLAY
    ) as host:
        yield host


@pytest.fixture(scope="module")
def samples(browser, cue_host):
    """The hidden parts of the real page that the code copies."""
    with new_context(browser, cue_host) as context:
        context.add_cookies(cue_host["sessions"]["lab-cue"])
        page = context.new_page()
        page.goto(cue_host["ui"] + "/test", wait_until="networkidle")
        expect(page.locator("#test-cue")).to_be_attached()
        return page.locator(SAMPLES).evaluate_all(
            "samples => samples.map(sample => sample.outerHTML).join('')"
        )


@pytest.fixture
def talk(page, samples):
    from management_app.components.lab_audio_js import LAB_CODE
    from management_app.components.live_audio_js import BUDGET_CODE, ENGINE_CODE

    page.route(
        "https://lab.test/",
        lambda route: route.fulfill(body=MARKUP + samples, content_type="text/html"),
    )
    page.goto("https://lab.test/")
    page.add_script_tag(content=BUDGET_CODE + ENGINE_CODE + LAB_CODE)
    page.clock.install(time="2029-12-31T23:59:59Z")
    page.clock.pause_at("2030-01-01T00:00:00Z")
    page.evaluate(SETUP, NAMES)
    return Talk(page)


def test_the_cue_follows_a_text_turn(talk):
    talk.write()
    talk.shows(DOTS)
    assert talk.announced == ["Checking"]
    talk.admit()
    talk.shows(DOTS)

    talk.words("greeting", "Welcome!")
    talk.shows()
    talk.complete("greeting")
    talk.shows(DOTS)
    talk.moves("routing")
    talk.shows(["Welcome → Routing", ""])
    talk.moves("orders")
    talk.shows(["Routing → Orders", ""])
    talk.wait(3000)
    talk.shows(["Routing → Orders", ""])
    talk.wait(1)
    talk.shows(["Routing → Orders", "3 s"])
    talk.tool("started")
    talk.shows(["Orders · Order lookup", "3 s"])
    talk.wait(2999)
    talk.shows(["Orders · Order lookup", "6 s"])
    talk.tool("ended")
    talk.shows(["Routing → Orders", "6 s"])

    talk.words("answer")
    talk.shows()
    talk.tool("started", "prices")
    talk.shows(["Orders · Price list", "6 s"])
    talk.tool("ended", "prices")
    talk.words("answer", " and more")
    talk.shows()
    talk.complete("answer")
    talk.shows()
    talk.wait(5000)
    talk.shows()
    assert talk.announced == ["Checking"]

    # The next message starts without the handover and the time of the one before.
    talk.write("And now?")
    talk.shows(DOTS)
    talk.wait(500)
    talk.tool("started")
    talk.wait(2501)
    talk.shows(["Orders · Order lookup", "3 s"])
    talk.tool("ended")
    talk.shows(["", "3 s"])
    talk.fails()
    talk.shows()
    assert talk.announced == ["Checking", "Checking"]
    # Only the messages are left: two of the caller, the greeting and one answer.
    assert talk.page.evaluate("() => document.querySelectorAll('article').length") == 4
    assert talk.page.locator("#test-messages").inner_text().count("→") == 0


def two_messages(talk):
    talk.greeted()
    talk.write()
    talk.wait(2000)
    talk.write("Another one")
    talk.wait(2000)
    talk.shows(["", "4 s"])
    talk.moves("orders")
    talk.words("one")
    talk.shows()
    assert talk.announced == ["Checking"]
    talk.complete("one")
    talk.shows(DOTS)
    assert talk.announced == ["Checking", "Checking"]
    talk.wait(3000)
    talk.shows(DOTS)
    talk.wait(1)
    talk.shows(["", "3 s"])


def message_during_the_greeting(talk):
    talk.page.evaluate("() => { void lab.startFresh('text'); }")
    talk.shows(DOTS)
    talk.admit()
    talk.wait(4000)
    talk.shows(DOTS)
    assert talk.announced == []
    talk.words("greeting")
    talk.write()
    talk.shows()
    assert talk.announced == []
    talk.complete("greeting")
    talk.shows(DOTS)
    assert talk.announced == ["Checking"]


def two_handovers(talk):
    talk.greeted()
    talk.write()
    talk.moves("orders")
    talk.moves("orders")
    talk.shows(["Routing → Orders", ""])
    talk.moves("routing")
    talk.shows(["Orders → Routing", ""])


def nobody_waits_for_the_agent(talk):
    talk.greeted()
    talk.write()
    talk.shows(DOTS)


def two_tools(talk):
    talk.greeted()
    talk.write()
    talk.tool("started")
    talk.tool("started", "prices")
    talk.tool("ended", "prices")
    talk.shows(["Routing · Order lookup", ""])
    talk.tool("started", "prices")
    talk.tool("ended")
    talk.shows(["Routing · Price list", ""])


def unknown_state(talk):
    talk.greeted()
    talk.write()
    talk.tool("paused")
    talk.shows()
    assert talk.page.evaluate("() => lab.snapshot.code") == "protocol_error"


def names_load_later(talk):
    talk.page.evaluate("() => lab.rename(null)")
    talk.greeted()
    talk.write()
    talk.moves("orders")
    talk.shows(["Agent → Agent", ""])
    talk.tool("started")
    talk.shows(["Agent · Tool", ""])
    talk.page.evaluate("names => lab.rename(names)", NAMES)
    talk.shows(["Orders · Order lookup", ""])


def voice_test(talk):
    talk.page.evaluate("""() => {
        lab.mode = 'speech'; lab.terminal = false;
        lab.snapshot = {status: 'ready', sessionId: 'fixture', generation: 1, agentId: 'routing'};
        let sequence = 0;
        window.socket = {onmessage: event => lab.message(event.data, lab.epoch), close() {}};
        receive('transcript.delta',
            {speaker: 'user', fragment: 'Hello', start_ms: 0, end_ms: 100});
        receive('agent.changed', {agentId: 'orders', communityId: null});
    }""")
    talk.shows()


def replay(talk):
    talk.page.evaluate("""() => {
        const entries = [{words: 'Hello', state: 'waiting'}];
        window.other = createLabReplay({entries, render() {}, settle() {}}, null);
        void other.start('text');
    }""")
    talk.admit()
    talk.complete("greeting")
    talk.tool("started")
    talk.shows()
    assert talk.page.evaluate(
        "() => [other.terminal, other.root.querySelectorAll('[data-cue]').length]"
    ) == [False, 0]
    assert talk.page.evaluate("() => LAB_PLACES[other.turns.turns.length && 'sent']") == (
        "Waiting for the answer…"
    )
    talk.page.evaluate("() => other.stop()")
    talk.receive("ended", code="stopped", cleanupStatus="complete", correlationId="one")


def failed_start(talk):
    talk.page.evaluate("() => { window.refused = true; }")
    talk.write()
    talk.page.wait_for_function("() => lab.terminal")
    talk.shows()


def stopped(talk):
    talk.greeted()
    talk.write()
    talk.moves("orders")
    talk.page.evaluate("() => lab.stop()")
    talk.shows()
    talk.receive("ended", code="stopped", cleanupStatus="complete", correlationId="one")


def ended_by_the_service(talk):
    talk.greeted()
    talk.write()
    talk.tool("started")
    talk.receive("ended", code="time_limit", cleanupStatus="complete", correlationId="one")


def left(talk):
    talk.write()
    talk.shows(DOTS)
    talk.page.evaluate("() => lab.leave()")


@pytest.mark.parametrize(
    "case",
    [
        two_messages,
        message_during_the_greeting,
        two_handovers,
        nobody_waits_for_the_agent,
        two_tools,
        unknown_state,
        names_load_later,
        voice_test,
        replay,
        failed_start,
        stopped,
        ended_by_the_service,
        left,
    ],
    ids=lambda case: case.__name__,
)
def test_the_cue_in_other_cases(talk, case):
    case(talk)
    # However the test ends, nothing of the cue stays behind.
    talk.page.evaluate("""() => {
        lab.stop();
        if (lab.snapshot.status === 'stopping')
            receive('ended', {code: 'stopped', cleanupStatus: 'complete', correlationId: 'one'});
    }""")
    talk.wait(20000)
    talk.shows()
    assert talk.page.evaluate(
        "() => [lab.terminal, timers.size, stored, "
        "document.getElementById('test-voice-announcement').textContent]"
    ) == [True, 0, 0, ""]
    assert talk.printed == []


class Runtime:
    """The other end of the real page's connection, which sends what the test wants."""

    def __init__(self, socket, revision):
        self.socket, self.sequence, self.revision = socket, 0, revision
        socket.on_message(self.receive)

    def send(self, kind, **fields):
        self.sequence += 1
        head = {"type": kind, "sequence": self.sequence, "sessionId": "session", "generation": 1}
        self.socket.send(json.dumps(head | fields))

    def receive(self, message):
        if self.sequence == 0:
            until = (datetime.now(UTC) + timedelta(minutes=9)).isoformat()
            self.send(
                "ready",
                **READY | {"agentId": "agent-routing", "revisionId": self.revision},
                expiresAt=until,
                idleExpiresAt=until,
            )
        elif json.loads(message)["type"] == "stop":
            self.send("ended", code="stopped", cleanupStatus="complete", correlationId="one")

    def answer(self, message, text):
        self.send("text.delta", messageId=message, text=text)
        self.send("text.completed", messageId=message, text="")


# What moves in the cue, whether it has one line, and how the seconds fit.
LOOK = """() => {
    const cue = document.querySelector('[data-cue]'), [, names, seconds] = cue.children;
    const {left, right, height} = cue.getBoundingClientRect();
    const time = seconds.getBoundingClientRect();
    return {
        rounds: cue.getAnimations({subtree: true}).map(item => item.effect.getComputedTiming())
            .map(({iterations, endTime}) => [iterations, endTime < 5000]),
        line: names.getClientRects().length === 1 && names.offsetHeight <= height,
        cut: names.scrollWidth > names.clientWidth,
        fits: time.width > 0 && time.left >= left && time.right <= right,
    };
}"""
PLACE = """() => {
    const thread = document.getElementById('test-messages');
    const rest = thread.scrollHeight - thread.clientHeight - thread.scrollTop;
    return [thread.scrollHeight > thread.clientHeight, thread.scrollTop, rest <= 1];
}"""


@pytest.mark.parametrize("theme,reduced", [("light", False), ("dark", False), ("light", True)])
def test_the_cue_is_calm_and_readable(browser, cue_host, theme, reduced):
    runtimes = []
    with api_client(cue_host, "lab-cue") as client:
        client.get("/v1/status").raise_for_status()
        revision = client.get("/v2/configuration").json()["id"]
    with new_context(browser, cue_host, stored=theme, reduced=reduced) as context:
        context.add_cookies(cue_host["sessions"]["lab-cue"])
        page = context.new_page()
        page.set_viewport_size({"width": 320, "height": 900})
        page.route_web_socket(
            re.compile("/v1/console/sessions"),
            lambda socket: runtimes.append(Runtime(socket, revision)),
        )
        page.goto(cue_host["ui"] + "/test", wait_until="networkidle")
        cue, message = page.locator("[data-cue]"), page.get_by_label("Message", exact=True)
        moving = [] if reduced else [[3, True]] * 3

        message.fill("Hello")
        message.press("Enter")
        expect(cue).to_be_visible()
        expect(page.locator("#test-status")).to_contain_text("Live")
        runtime = runtimes[0]
        runtime.answer("greeting", "Welcome! " * 200)
        runtime.send("agent.changed", agentId="agent-alpha", communityId="community-alpha")
        expect(cue).to_contain_text(f"routing: {LONG} → agent-alpha: {LONG}")
        assert page.evaluate(LOOK)["rounds"] == moving
        check_axe(page)
        # The conversation follows its end, also with the cue.
        scrolls, _, follows = page.evaluate(PLACE)
        assert scrolls and follows

        runtime.send("tool.status", toolId="lookup", state="started")
        expect(cue).to_contain_text(re.compile("· Tool[0-9]+ s$"))
        look = page.evaluate(LOOK)
        assert look["line"] and look["cut"] and look["fits"]
        check_axe(page)

        # The dots have come to rest and stay there when a new row comes in front of them.
        page.wait_for_function(f"() => !({LOOK})().rounds.length")
        message.fill("Another one")
        message.press("Enter")
        expect(page.locator("#test-messages article")).to_have_count(3)
        assert page.evaluate(LOOK)["rounds"] == []
        assert page.evaluate("() => !!document.querySelector('[data-cue]:last-child')")

        # Someone who has scrolled up stays there while the cue changes, goes and comes.
        page.evaluate("() => { document.getElementById('test-messages').scrollTop = 40; }")
        runtime.send("tool.status", toolId="lookup", state="ended")
        expect(cue).to_contain_text("→")
        assert page.evaluate(PLACE) == [True, 40, False]
        runtime.answer("one", "Words")
        expect(cue).not_to_contain_text("→")
        assert page.evaluate(PLACE) == [True, 40, False]
        runtime.answer("two", "Words")
        expect(cue).to_have_count(0)
        assert page.evaluate(PLACE) == [True, 40, False]
