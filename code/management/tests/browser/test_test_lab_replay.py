"""Test Lab replays a session as a text test and compares both conversations."""

import json
import re

import pytest
import reflex as rx
from playwright.sync_api import expect

from tests.browser.test_drafts import save
from tests.browser.test_frame import DISPLAY, USERS, signed_in
from tests.browser.test_test_lab import (  # noqa: F401
    clip_markup,
    install_synthetic_microphone,
    lab_host,
    pick_revision,
    say,
    text_clock,
    turn_timing,
    two_revisions,
    voice_clock,
    voice_page,
)
from tests.browser.test_theme import tab_to, wait_until
from tests.conftest import configuration_graph_document

pytestmark = pytest.mark.browser


class HeldEnd:
    """Holds the confirmed end of a replay, the second session, until the test releases it."""

    def __init__(self):
        self.sockets, self.held, self.closed = [], [], []

    def watch(self, socket, server):
        """Add a session and keep the service's own close from overtaking the held message."""
        self.sockets.append(socket)

        def close(code, reason):
            self.closed.append(socket)
            server.close()

        socket.on_close(close)
        server.on_close(lambda code, reason: None)

    def holds(self, socket, event):
        if self.sockets.index(socket) != 1 or event["type"] != "ended":
            return False
        self.held.append(json.dumps(event))
        return True

    def release(self, page):
        """Wait until the page has handled the end: it closes the connection in the same task."""
        wait_until(page, lambda: self.held)
        assert self.sockets[1] not in self.closed
        self.sockets[1].send(self.held.pop())
        wait_until(page, lambda: self.sockets[1] in self.closed)


def steps(*agents, tools=(), **changes):
    """The timing of a text turn that only these agents and tools worked on."""
    phases = [
        *({"kind": "agent", "id": name, "startMs": 0, "durationMs": 9} for name in agents),
        *(
            {"kind": "tool", "id": name, "startMs": 0, "durationMs": 9, "ok": True}
            for name in tools
        ),
        {"kind": "reply", "id": None, "startMs": 0, "durationMs": 9, "ok": None},
    ]
    return {
        "mode": "text",
        "messageId": None,
        "delegated": True,
        "interrupted": False,
        "estimated": False,
        "truncated": False,
        "totalMs": 9,
        "phases": phases,
        "handovers": [],
        "limits": {"usedMs": 9, "allowedMs": 20000, "usedSteps": 1, "allowedSteps": 8},
    } | changes


def pairs(page, *turns):
    """Pair turns given as (original timing, replay state, replay timing)."""
    return page.evaluate(
        """turns => {
            const said = text => {
                const row = document.createElement('article');
                row.innerHTML = '<header>You</header><p data-speaker="user"></p>';
                row.lastChild.textContent = text;
                return row;
            };
            return labPairs(
                turns.map(([timing], index) => ({number: index + 1, answers: [], timing,
                    messages: [said('part ' + (index + 1)), said('and more')]})),
                turns.map(([, state, timing]) => ({state, turn: {answers: [], timing}}))
            ).map(({number, words, state, compared, differs}) =>
                [number, words, state, compared, differs.join()]);
        }""",
        [list(turn) for turn in turns],
    )


def test_only_known_differences_in_agents_or_tools_are_marked(voice_clock):  # noqa: F811
    one, two = steps("a", "b", tools=["x"]), steps("b", "a", "b", tools=["x", "x"])
    alone = steps(mode="speech", delegated=False)
    rows = pairs(
        voice_clock,
        (one, "answered", two),
        (one, "answered", steps("a", tools=["x"])),
        (one, "answered", steps("a", "b")),
        (one, "answered", steps("c")),
        (alone, "answered", steps("a")),
        (alone, "answered", steps()),
        (one, "answered", None),
        (steps("a", truncated=True), "answered", one),
        (steps("a", interrupted=True, totalMs=None), "answered", one),
        (one, "failed", steps("c")),
        (one, "answered", one),
    )
    assert [row[3:] for row in rows] == [
        [True, ""],
        [True, "agents"],
        [True, "tools"],
        [True, "agents,tools"],
        [True, "agents"],
        [True, ""],
        *[[False, ""]] * 4,
        # The failed turn before it doesn't shift this one.
        [True, ""],
    ]
    assert rows[9][:3] == [10, "part 10 and more", "failed"]
    assert len(pairs(voice_clock, *[(one, "answered", one)] * 23)) == 20


@pytest.fixture
def replaying(text_clock):  # noqa: F811
    """A text session with three answered turns, and a runtime double for its replay."""
    text_clock.evaluate("""() => {
        for (const name of ['error', 'comparison-note'])
            document.body.append(Object.assign(document.createElement('div'),
                {id: 'test-' + name}));
        window.sent = [];
        const start = CallerTestEngine.prototype.start;
        // The connection of a test has its own tests. Here it is ready at once.
        window.connect = replay => {
            replay.terminal = false; replay.mode = 'text';
            replay.socket = {readyState: WebSocket.OPEN, bufferedAmount: 0, close() {}};
            replay.authenticated = true;
            replay.snapshot = {sessionId: 'replay', generation: 1};
            replay.command = (type, fields) => sent.push(fields.text ?? type);
            replay.report('ready', null, 'active');
            window.replay = replay;
            let sequence = 1;
            window.answer = (type, fields) => replay.message(JSON.stringify({
                type, sequence: ++sequence, sessionId: 'replay', generation: 1, ...fields
            }), replay.epoch - (replay.terminal ? 1 : 0));
        };
        CallerTestEngine.prototype.start = function (...args) {
            return this === lab ? start.apply(this, args) : connect(this);
        };
        window.reply = (id, text) => {
            answer('text.delta', {messageId: id, text});
            answer('text.completed', {messageId: id, text: ''});
        };
        window.refuse = (code = 'internal_error') => answer('error',
            {code, cleanupStatus: 'active', correlationId: 'one'});
        window.end = (code, cleanupStatus = 'complete') =>
            answer(code === 'stopped' ? 'ended' : 'error',
                {code, cleanupStatus, correlationId: 'one'});
        window.states = () => lab.comparison.rows.map(row => row.state);
        window.answers = side => lab.comparison.rows.map(row =>
            row[side].answers.map(node => node.querySelector('[data-speaker]').textContent)
                .join());
        window.thread = () => document.getElementById('test-messages').innerHTML;
        window.notices = () => ['error', 'error-hint'].map(
            name => document.getElementById('test-' + name).textContent);
        // The words that the engine of the replay still holds.
        window.kept = () => [replay.turns.turns.length, replay.completed.size,
            replay.root.textContent];
        window.ask = (id, text) => { lab.submit(text); delta(id, 'Live ' + text); complete(id); };
        window.replayOn = (version = 'revision-2') => lab.comparison.start({kind: 'compare',
            version, original: 'R1', name: 'R2', names: {}});
        for (const [index, text] of ['one', 'two', 'three'].entries())
            ask('reply-' + (index + 1), text);
    }""")
    return text_clock


def test_a_replay_sends_one_turn_after_the_other_beside_the_session(replaying):
    page = replaying
    before = page.evaluate("thread()")
    page.evaluate("replayOn()")
    assert page.evaluate("replay.events.revision()") == "revision-2"
    # The greeting comes first and is no turn.
    assert page.evaluate("sent") == []
    page.evaluate("reply('hello', 'Welcome')")
    assert page.evaluate("[sent, states()]") == [["one"], ["sent", "waiting", "waiting"]]
    page.evaluate("reply('r1', 'Draft one'); refuse(); reply('r3', 'Draft three')")
    # The end waits for the steps of the last answer.
    assert page.evaluate("[sent, replay.terminal]") == [["one", "two", "three"], False]
    page.evaluate("timing => answer('turn.timing', {timing})", turn_timing(messageId="r3"))
    assert page.evaluate("[sent.at(-1), states()]") == ["stop", ["answered", "failed", "answered"]]
    page.evaluate("end('stopped')")
    assert page.evaluate("answers('original')") == ["Live one", "Live two", "Live three"]
    assert page.evaluate("answers('replay')") == ["Draft one", "", "Draft three"]
    assert page.evaluate("lab.canWrite()") is False
    page.evaluate("lab.comparison.back()")
    assert page.evaluate("thread()") == before
    page.evaluate("ask('reply-4', 'four')")
    assert page.evaluate("lab.turns.turns.length") == 4


def test_the_end_does_not_wait_for_ever_for_the_last_steps(replaying):
    page = replaying
    page.evaluate("replayOn(); reply('h', 'Hi'); reply('r1', 'A'); reply('r2', 'B')")
    page.evaluate("reply('r3', 'C')")
    page.clock.run_for(5000)
    assert page.evaluate("[sent.at(-1), lab.comparison.rows[2].compared]") == ["stop", False]


@pytest.mark.parametrize("leave", [False, True])
def test_stop_and_leaving_send_nothing_more_and_end_the_test(replaying, leave):
    page = replaying
    page.evaluate("replayOn(); reply('h', 'Hi'); reply('r1', 'A')")
    page.evaluate("answer('text.delta', {messageId: 'r2', text: 'half'})")
    page.evaluate("leave => leave ? lab.leave() : lab.comparison.stop()", leave)
    page.evaluate("reply('r2', ' and the rest')")
    assert page.evaluate("[sent, lab.canStart()]") == [["one", "two", "stop"], False]
    if leave:
        assert page.evaluate("[thread(), lab.comparison.rows]") == ["", []]
        assert page.evaluate("kept()") == [0, 0, ""]
        # The end of the test is still confirmed.
        assert page.evaluate("lab.comparison.ending") is True
        page.evaluate("end('stopped')")
        assert page.evaluate("lab.comparison.ending") is False
        return
    assert page.evaluate("states()") == ["answered", "stopped", "skipped"]
    assert page.evaluate("answers('replay')") == ["A", "", ""]
    # Writing goes on once the runtime has confirmed the end.
    page.evaluate("lab.comparison.back()")
    assert page.evaluate("lab.canWrite()") is False
    page.evaluate("end('stopped')")
    assert page.evaluate("lab.canWrite()") is True


def test_leaving_after_the_service_ended_the_replay_drops_its_words(replaying):
    page = replaying
    page.evaluate("replayOn(); reply('h', 'Hi'); reply('r1', 'A')")
    page.evaluate("""answer('ended',
        {code: 'time_limit', cleanupStatus: 'complete', correlationId: 'one'})""")
    assert page.evaluate("answers('replay')") == ["A", "", ""]
    page.evaluate("lab.leave()")
    assert page.evaluate("kept()") == [0, 0, ""]


def test_only_the_first_twenty_turns_are_sent_and_both_places_say_so(replaying):
    from management_app.components.lab_replay import replayed_turns

    page = replaying
    page.evaluate("for (let n = 4; n <= 21; n++) ask('reply-' + n, 'turn ' + n)")
    words = page.evaluate("lab.turns.turns.map(labWords)")
    assert len(words) == 21
    page.evaluate("replayOn(); reply('h', 'Hi')")
    page.evaluate("for (let n = 1; n <= 20; n++) reply('r' + n, 'Draft ' + n)")
    assert page.evaluate("sent") == words[:20]
    assert page.evaluate("states()") == ["answered"] * 20
    assert page.locator("#test-comparison-note").text_content() == (
        "Only the first 20 of 21 caller turns are replayed."
    )
    # The confirmation goes on with "replayed as a text test on" and the version.
    assert page.evaluate(str(replayed_turns(rx.Var.create(21)))) == (
        "The first 20 of 21 caller turns are"
    )


def test_a_full_runtime_and_a_long_turn_keep_every_row(replaying):
    page = replaying
    # Several understood parts together can be longer than one message.
    page.evaluate("""() => {
        const row = lab.turns.turns[1].messages[0].cloneNode(true);
        row.querySelector('[data-speaker]').textContent = 'ö'.repeat(2048);
        lab.turns.turns[1].messages.push(row);
        replayOn(); reply('h', 'Hi'); refuse('capacity_unavailable');
    }""")
    assert page.evaluate("[sent, states()]") == [["one", "three"], ["failed", "long", "sent"]]
    page.evaluate("end('internal_error')")
    assert page.evaluate("states()") == ["failed", "long", "failed"]
    page.evaluate("lab.comparison.back(); replayOn(); end('capacity_unavailable')")
    # A replay that can't start leaves no comparison, and the session is as it was.
    assert page.evaluate("[lab.comparison.shown, lab.canWrite()]") == [False, True]
    assert page.evaluate("lab.turns.turns.length") == 3


@pytest.mark.parametrize("code", ["internal_error", "unauthorized"])
def test_a_session_that_ends_behind_the_comparison_is_kept_with_its_reason(replaying, code):
    page = replaying
    page.evaluate("replayOn(); reply('h', 'Hi')")
    page.evaluate(
        "code => receive('error', {code, cleanupStatus: 'complete', correlationId: 'one'})", code
    )
    kept = code != "unauthorized"
    assert page.evaluate("replay.turns.turns.length") == (1 if kept else 0)
    page.evaluate("lab.comparison.stop(); end('stopped'); lab.comparison.back()")
    assert ("Live three" in page.evaluate("thread()")) is kept
    assert page.evaluate("[lab.canWrite(), lab.canChoose(), lab.snapshot.code]") == [
        False,
        True,
        "unavailable" if kept else "permission_denied",
    ]


def test_the_reason_of_an_ended_session_is_there_after_every_comparison(replaying):
    page = replaying
    page.evaluate("replayOn(); reply('h', 'Hi')")
    page.evaluate("""receive('error',
        {code: 'internal_error', cleanupStatus: 'complete', correlationId: 'one'})""")
    reason = page.evaluate("notices()")
    assert reason == ["Unavailable", "You can start a new test in a few seconds."]
    # Going back before the end is confirmed shows that for the time being.
    page.evaluate("lab.comparison.stop(); lab.comparison.back()")
    assert "still ending" in page.evaluate("notices()[1]")
    page.evaluate("end('stopped')")
    assert page.evaluate("notices()") == reason
    page.evaluate("replayOn(); end('capacity_unavailable')")
    assert "The replay didn't start." in page.evaluate("notices()[0]")
    page.evaluate("replayOn()")
    assert page.evaluate("notices()") == reason
    page.evaluate("lab.comparison.stop(); end('stopped'); lab.comparison.back()")
    assert page.evaluate("notices()") == reason


def test_a_replay_needs_a_quiet_session(replaying):
    page = replaying
    page.evaluate("lab.submit('four'); replayOn()")
    assert page.evaluate("[lab.comparison.shown, !!window.replay]") == [False, False]


@pytest.mark.parametrize(
    ("voice_page", "width"),
    [("lab-revision-light", 1280), ("lab-revision-dark", 1280), ("lab-trace-light", 320)],
    indirect=["voice_page"],
)
def test_keyboard_compares_with_another_version_and_goes_on_writing(
    two_revisions,  # noqa: F811
    voice_page,  # noqa: F811
    width,
):
    page, (earlier, live) = voice_page, two_revisions
    old, new = (f"R{version['revisionNumber']}" for version in (earlier, live))
    sockets, held, waiting, end = [], [], [True], HeldEnd()

    def relay(socket):
        sockets.append(socket)
        number, server = len(sockets), socket.connect_to_server()
        end.watch(socket, server)
        answers, completed = [], []
        socket.on_message(server.send)

        def receive(message):
            event = json.loads(message)
            if event["type"] == "turn.timing":
                answers.append(event["timing"]["messageId"])
                timing = turn_timing(messageId=answers[-1])
                if number == 2 and len(answers) == 1:
                    timing["phases"] = [one for one in timing["phases"] if one["kind"] != "tool"]
                event["timing"] = timing
            # The second answer of the replay waits until the test has seen the progress.
            if event["type"] == "text.completed":
                completed.append(event)
            # The greeting and the first answer pass.
            if held or (
                number == 2 and waiting and completed[1:] and event["type"] == "text.delta"
            ):
                held.append(event)
            elif not end.holds(socket, event):
                socket.send(json.dumps(event))

        server.on_message(receive)

    page.route_web_socket(re.compile("/v1/console/sessions"), relay)
    page.set_viewport_size({"width": width, "height": 900})
    page.reload(wait_until="networkidle")
    compare = page.get_by_role("button", name="Compare with…")
    dialog = page.get_by_role("alertdialog")
    title = page.locator("#test-comparison-title")
    status = page.locator("#test-comparison-status")
    header = page.locator("#test-revision-choice")
    expect(compare).to_be_hidden()
    say(page, "First")
    say(page, "Second")
    expect(compare).to_be_enabled()
    expect(page.get_by_role("button", name="Replay as text")).to_be_hidden()

    tab_to(page, compare)
    page.keyboard.press("Enter")
    expect(dialog).to_contain_text(f"2 caller turns are replayed as a text test on {old}")
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()
    expect(compare).to_be_focused()
    page.keyboard.press("Enter")
    start = dialog.get_by_role("button", name="Start replay")
    expect(start).to_be_enabled()
    tab_to(page, start)
    page.keyboard.press("Enter")

    expect(title).to_be_focused()
    expect(title).to_have_text(f"{new} and {old}")
    expect(status).to_have_text("Turn 2 of 2")
    expect(page.locator("#test-messages")).to_be_hidden()
    expect(header).to_be_disabled()
    expect(compare).to_be_disabled()
    page.keyboard.press("Space")
    waiting.clear()
    while held:
        sockets[1].send(json.dumps(held.pop(0)))
    expect(status).to_have_text("Replay finished.")
    end.release(page)
    expect(status).to_have_role("status")
    assert page.evaluate("[media.requests, media.tickets.length]") == [0, 2]
    first, second = (page.get_by_role("group", name=f"Turn {turn}") for turn in (1, 2))
    expect(first).to_contain_text("Other tools")
    expect(first).to_contain_text("Tools: none")
    expect(first.get_by_text("Synthetic shared reply")).to_have_count(2)
    expect(second).not_to_contain_text("Other")
    tops = first.evaluate("""row => ["original", "replay"].map(name =>
        row.querySelector(`[data-part=${name}]`).getBoundingClientRect().top)""")
    assert (tops[0] == tops[1]) is (width > 320)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    back = page.get_by_role("button", name="Back to session")
    tab_to(page, back)
    page.keyboard.press("Enter")
    expect(compare).to_be_focused()
    expect(header).to_be_enabled()
    say(page, "Third")
    expect(page.locator("#test-messages")).to_contain_text("First")

    expect(compare).to_be_enabled()
    compare.press("Enter")
    expect(start).to_be_enabled()
    start.press("Enter")
    expect(title).to_be_visible()
    page.reload(wait_until="networkidle")
    expect(title).to_be_hidden()
    expect(compare).to_be_hidden()


# A user of its own: the test before breaks a start off, and its ticket can refuse this one (#690).
@pytest.mark.parametrize("voice_page", ["lab-replay-end"], indirect=True)
def test_going_back_before_the_replay_has_ended_focuses_the_conversation(
    two_revisions,  # noqa: F811
    voice_page,  # noqa: F811
):
    page, end = voice_page, HeldEnd()

    def relay(socket):
        server = socket.connect_to_server()
        end.watch(socket, server)
        socket.on_message(server.send)
        server.on_message(
            lambda message: end.holds(socket, json.loads(message)) or socket.send(message)
        )

    page.route_web_socket(re.compile("/v1/console/sessions"), relay)
    page.reload(wait_until="networkidle")
    say(page, "First")
    compare = page.get_by_role("button", name="Compare with…")
    compare.press("Enter")
    page.get_by_role("alertdialog").get_by_role("button", name="Start replay").press("Enter")
    expect(page.locator("#test-comparison-status")).to_have_text("Replay finished.")
    wait_until(page, lambda: end.held)
    page.get_by_role("button", name="Back to session").press("Enter")
    messages = page.locator("#test-messages")
    expect(messages).to_be_focused()
    expect(compare).to_be_disabled()
    expect(compare).to_have_accessible_description("The last replay is still ending.")
    end.release(page)
    expect(compare).to_be_enabled()
    expect(messages).to_be_focused()


def test_a_voice_session_on_a_draft_is_replayed_as_the_understood_words(
    browser, editor_host_factory
):
    sent, end = [], HeldEnd()

    def relay(socket):
        server, added = socket.connect_to_server(), []
        end.watch(socket, server)

        def forward(message):
            if isinstance(message, str):
                sent.append(json.loads(message))
            server.send(message)

        def receive(message):
            if isinstance(message, bytes):
                return socket.send(message)
            event = json.loads(message)
            event["sequence"] += len(added)
            if end.holds(socket, event):
                return
            socket.send(json.dumps(event))
            if event["type"] == "ready" and event.get("mode") == "speech":
                added.append(1)
                base = {name: event[name] for name in ("sessionId", "generation")}
                words = {"speaker": "user", "fragment": "I moved", "start_ms": 0, "end_ms": 400}
                sequence = event["sequence"] + 1
                heard = base | words | {"type": "transcript.delta", "sequence": sequence}
                socket.send(json.dumps(heard))

        socket.on_message(forward)
        server.on_message(receive)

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
            page.add_init_script("window.media = {commands: [], frames: 0}")
            page.route_web_socket(re.compile("/v1/console/sessions"), relay)
            page.goto(host["ui"] + "/test", wait_until="networkidle")
            install_synthetic_microphone(page)
            pick_revision(page, "My draft")
            choice = page.locator("#test-revision-choice")
            expect(choice).to_have_accessible_name("Revision: My draft")
            page.locator("#test-voice-action").press("Enter")
            expect(page.locator("#test-status")).to_have_text("Live")
            compare = page.get_by_role("button", name="Compare with…")
            text = page.get_by_role("button", name="Replay as text")
            for button in (compare, text):
                expect(button).to_be_disabled()
                expect(button).to_have_accessible_description("The voice session has to end first.")
            page.get_by_role("button", name="End", exact=True).press("Enter")
            expect(compare).to_be_enabled()
            text.press("Enter")
            dialog = page.get_by_role("alertdialog")
            expect(dialog).to_contain_text("1 caller turn is replayed as a text test on My draft")
            expect(dialog).to_contain_text("This replay stores the caller's words")
            dialog.get_by_role("button", name="Start replay").press("Enter")
            expect(page.locator("#test-comparison-status")).to_have_text("Replay finished.")
            end.release(page)
            assert "I moved" in [message.get("text") for message in sent]
            page.get_by_role("button", name="Back to session").press("Enter")
            expect(text).to_be_focused()
            save(editing, 49)
            # The page looks again by itself every 15 seconds.
            expect(text).to_be_disabled(timeout=30000)
            expect(text).to_have_accessible_description(
                "My draft has changed or is gone since this session."
            )
            expect(compare).to_be_enabled()
        finally:
            context.close()
