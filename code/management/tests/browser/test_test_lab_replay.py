"""Test Lab replays a session as a text test and compares both conversations."""

import pytest

from tests.browser.test_test_lab import (  # noqa: F401
    clip_markup,
    lab_host,
    text_clock,
    turn_timing,
    voice_clock,
)

pytestmark = pytest.mark.browser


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
        return
    assert page.evaluate("states()") == ["answered", "stopped", "skipped"]
    assert page.evaluate("answers('replay')") == ["A", "", ""]
    # Writing goes on once the runtime has confirmed the end.
    page.evaluate("lab.comparison.back()")
    assert page.evaluate("lab.canWrite()") is False
    page.evaluate("end('stopped')")
    assert page.evaluate("lab.canWrite()") is True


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
    page.evaluate("lab.comparison.stop(); end('stopped'); lab.comparison.back()")
    kept = code != "unauthorized"
    assert ("Live three" in page.evaluate("thread()")) is kept
    assert page.evaluate("[lab.canWrite(), lab.canChoose(), lab.snapshot.code]") == [
        False,
        True,
        "unavailable" if kept else "permission_denied",
    ]


def test_a_replay_needs_a_quiet_session(replaying):
    page = replaying
    page.evaluate("lab.submit('four'); replayOn()")
    assert page.evaluate("[lab.comparison.shown, !!window.replay]") == [False, False]
