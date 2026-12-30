"""Where the time of a turn goes, measured through the real conversation (feature 125)."""

import asyncio
import base64
import hashlib
import json
import struct
from types import SimpleNamespace

import pytest

from caller_runtime.api.voice import VoiceWire
from caller_runtime.services import turn_timing
from caller_runtime.services.conversation import CLARIFY_LINE, WORK_FAILED_LINE
from caller_runtime.services.listening import ListeningState
from caller_runtime.services.speech_parts import ANSWER_NOTE, FIRST_NOTE, REST_NOTE
from tests.contract.test_text_endpoint import PATH, WORKLOAD
from tests.contract.test_text_endpoint import endpoint as endpoint
from tests.contract.test_voice_endpoint import endpoint as voice_endpoint
from tests.contract.test_voice_endpoint import (
    general_commentary,
    provider_event,
    release_model,
    wait_for,
    wait_for_failed_greeting,
)
from tests.doubles import parse_sse
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_voice_session_end import (
    GOODBYE,
    forwarded,
    past_the_question,
    said,
    start,
)
from tests.integration.test_voice_wait_feedback import ANSWER, commentary, remarks
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import handoff_to
from tests.unit.test_conversation import text_execution_case as text_execution_case

pytestmark = pytest.mark.usefixtures("answers_are_spoken")

__all__ = ["voice_endpoint"]

LOOKUP = "public_" + hashlib.sha256(b"beta-tool:public-lookup").hexdigest()[:32]


@pytest.fixture
def anyio_backend():
    return "asyncio"


def turns(telemetry):
    return [event for event in telemetry.events if event["event"] == "test.turn"]


def slow_model(adapter, clock, seconds):
    """Every model request takes `seconds`."""
    original = adapter._transport.handler

    async def handler(request):
        clock.advance(seconds)
        return await original(request)

    adapter._transport.handler = handler


class SlowTool:
    def __init__(self, clock, seconds):
        self.clock, self.seconds = clock, seconds

    async def execute(self, **request):
        self.clock.advance(self.seconds)
        return {"name": "Synthetic result"}


class Clock:
    """Time that passes only when a test says so, so a loaded machine can't change a delay."""

    def __init__(self):
        self.now, self.moments = 1000.0, []

    def advance(self, seconds):
        self.now += seconds

    def recorded(self, moment, action, *values):
        """Do something and wait until the runtime recorded it, before time goes on."""
        seen = self.moments.count(moment)
        action(*values)
        wait_for(lambda: self.moments.count(moment) > seen)

    def listening(self):
        """Wait until the runtime listens again and has renewed the idle clock for it."""
        self.recorded("listening", lambda: None)


@pytest.fixture
def clock(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(turn_timing, "loop_time", lambda: clock.now)

    def spy(name):
        original = getattr(turn_timing.TurnTiming, name)

        def record(self, *values, **options):
            result = original(self, *values, **options)
            clock.moments.append(name)
            return result

        monkeypatch.setattr(turn_timing.TurnTiming, name, record)

    for name in ("delegated", "caller_words", "audio_received", "audio_sent", "written"):
        spy(name)
    step = ListeningState.step

    async def stepped(self):
        await step(self)
        if self.listening and not self._was_busy:
            clock.moments.append("listening")

    monkeypatch.setattr(ListeningState, "step", stepped)
    return clock


def near(phase, start_ms, duration_ms):
    """Whether a phase is within 50 ms of the delays that were set (SC-001)."""
    measured = ((phase["startMs"], start_ms), (phase["durationMs"], duration_ms))
    return all(abs(value - expected) <= 50 for value, expected in measured)


@pytest.mark.anyio
async def test_a_text_turn_shows_each_agent_with_its_tool_calls(text_execution_case, clock):
    from caller_runtime.observability import Telemetry

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controller = await setup()
    # A first turn shows the tools that the model is offered.
    await controller.submit_text("text-0", "Synthetic first question")
    await controller.process_next(emit=emit)
    messages.clear()
    telemetry = controller._telemetry = Telemetry("caller-runtime", "local")
    # b-entry calls a tool between two model steps, then hands over to b-peer.
    controls["wire_actions"] = [
        (LOOKUP, {"inputs": {}}),
        (handoff_to(requests[0], "b-peer"), {}),
    ]
    slow_model(adapter, clock, 0.1)
    controller.capability_client = SlowTool(clock, 0.2)
    controller.timing.asked = True
    controller.timing.text_received(clock.now - 0.3)
    await controller.submit_text("text-1", "Synthetic user question")
    while await controller.process_next(emit=emit):
        pass

    kinds = [message["type"] for message in messages]
    assert kinds.count("turn.timing") == 1 and kinds[-2:] == ["turn.timing", "text.completed"]
    timing = messages[-2]["timing"]
    assert [(phase["kind"], phase["id"]) for phase in timing["phases"]] == [
        ("received", None),
        ("delegated", None),
        ("agent", "b-entry"),
        ("tool", "beta-tool"),
        ("agent", "b-peer"),
        ("reply", None),
    ]
    received, delegated, first, tool, second, reply = timing["phases"]
    assert near(received, 0, 300) and near(delegated, 300, 0)
    assert near(first, 300, 400) and near(second, 700, 100)
    assert near(tool, 400, 200) and tool["ok"] is True
    assert near(reply, 800, 0) and 750 <= timing["totalMs"] <= 850
    assert timing["messageId"] == messages[-1]["messageId"]
    assert timing["delegated"] and not timing["interrupted"] and not timing["estimated"]
    await controller.close()
    (entry,) = turns(telemetry)
    assert (entry["outcome"], entry["reason_code"]) == ("success", "completed")
    telemetry.close()


@pytest.mark.anyio
@pytest.mark.parametrize("asked", [True, False])
async def test_a_failed_text_turn_is_logged_and_sends_no_event(text_execution_case, asked):
    from caller_runtime.observability import Telemetry

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controls["telemetry"] = Telemetry("caller-runtime", "local")
    controls["stream_status"] = 400
    controller = await setup()
    controller.timing.asked = asked
    controller.timing.text_received(asyncio.get_running_loop().time())
    await controller.submit_text("text-1", "Synthetic user question")
    await controller.process_next(emit=emit)
    assert messages[-1]["type"] == "error"
    assert "turn.timing" not in [message["type"] for message in messages]
    await controller.close()
    (entry,) = turns(controls["telemetry"])
    assert (entry["outcome"], entry["reason_code"]) == ("failure", "failed")
    controls["telemetry"].close()


@pytest.mark.anyio
async def test_a_text_turn_whose_client_left_is_logged_as_failed(text_execution_case):
    from caller_runtime.observability import Telemetry
    from caller_runtime.services.text_conversation import TurnRecording

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controls["telemetry"] = Telemetry("caller-runtime", "local")
    controls["blocked"] = True
    controller = await setup()
    recording = TurnRecording(turn_timing=True)
    controller.timing.asked = True
    controller.timing.text_received(asyncio.get_running_loop().time())
    recording.time(controller.timing)
    await controller.submit_text("text-1", "Synthetic user question")
    work = asyncio.create_task(controller.process_next(emit=emit))
    await asyncio.wait_for(entered.wait(), 5)
    recording.disconnect()
    release.set()
    await work
    assert "turn.timing" not in [message["type"] for message in messages]
    await controller.close()
    (entry,) = turns(controls["telemetry"])
    assert (entry["outcome"], entry["reason_code"]) == ("failure", "failed")
    controls["telemetry"].close()


def test_the_text_endpoint_sends_the_timing_only_to_a_client_that_asks(endpoint):
    asked = parse_sse(endpoint.post(1, settings={"turnTiming": True}).text)
    plain = parse_sse(endpoint.post(2).text)
    kinds = [kind for kind, _ in asked]
    assert kinds[-2:] == ["turn.timing", "text.completed"]
    timing = dict(asked)["turn.timing"]["timing"]
    assert timing["mode"] == "text" and timing["messageId"] == asked[-1][1]["messageId"]
    kinds.remove("turn.timing")
    assert [kind for kind, _ in plain] == kinds
    # Both turns are logged; a greeting isn't a turn.
    assert len(turns(endpoint.runtime._telemetry)) == 2


def test_a_text_greeting_is_no_turn(endpoint):
    endpoint.controls["greeting"] = "Synthetic greeting"
    body = endpoint.body(1, settings={"turnTiming": True})
    del body["text"]
    events = parse_sse(endpoint.client.post(PATH, headers=WORKLOAD, json=body).text)
    assert events and "turn.timing" not in [kind for kind, _ in events]
    assert not turns(endpoint.runtime._telemetry)


def words(endpoint, start_ms, end_ms):
    """Caller words between two positions on the voice service's timeline."""
    provider_event(
        endpoint,
        {
            "type": "session.input_transcript.delta",
            "delta": f"Synthetic words {end_ms} ",
            "start_ms": start_ms,
            "end_ms": end_ms,
            "event_id": f"event_caller_{end_ms}",
        },
    )


def delegate(endpoint, delegation_id, offset_ms):
    provider_event(
        endpoint,
        {
            "type": "session.delegation.created",
            "delegation": {"id": delegation_id, "type": "delegation", "target": "client"},
            "offset_ms": offset_ms,
        },
    )


def sound(endpoint):
    pcm = base64.b64encode(b"\0\x10" * 480).decode()
    provider_event(endpoint, {"type": "session.output_audio.delta", "delta": pcm})


def answered(endpoint, provider, clock, delegation_id, text=ANSWER):
    """The answer is written and goes to the voice service, which starts to speak 0.3 s later."""
    release_model(endpoint)
    wait_for(lambda: ANSWER_NOTE + text in commentary(provider, delegation_id))
    clock.advance(0.3)
    clock.recorded("audio_sent", sound, endpoint)
    clock.advance(0.1)


def played(browser):
    """Play one frame, so that the runtime knows the caller heard it; return what came before."""
    events = []
    while (frame := browser.socket.receive()).get("bytes") is None:
        events.append(json.loads(frame["text"]))
    _protocol, generation, sequence = struct.unpack(">BII", frame["bytes"][:9])
    browser.command({"type": "audio.played", "generation": generation, "audioSequence": sequence})
    return events


def voice_test(endpoint, scenario, *, asked=True):
    """Run one voice test; return what the client received and the logged turns."""
    endpoint.controls["stream_block"] = True
    settings = {"settings": {"turnTiming": True}} if asked else {}
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket, **settings)
        endpoint.controls["prepare"] = False
        browser.capture()
        wait_for(lambda: forwarded(provider) == 1)
        if "greeting" in endpoint.controls:
            wait_for(lambda: general_commentary(provider))
            adapter = endpoint.runtime._sessions[browser.ready["sessionId"]].text_adapter
            wait_for(lambda: not adapter._active_operations)
        else:
            wait_for_failed_greeting(endpoint)
        events = scenario(browser, provider) or []
        browser.command({"type": "stop"})
        events += browser.until_ended()
        while events[-1]["type"] == "error":
            assert events[-1]["cleanupStatus"] == "active", events
            events += browser.until_ended()
    return events, turns(endpoint.client.app.state.telemetry)


def timings(events):
    return [event["timing"] for event in events if event["type"] == "turn.timing"]


def main_phases(timing):
    phases = [phase for phase in timing["phases"] if phase["kind"] not in {"agent", "tool"}]
    if not timing["interrupted"]:
        assert sum(phase["durationMs"] for phase in phases) == timing["totalMs"]
    return phases


@pytest.mark.parametrize("asked", [True, False])
def test_a_delegated_voice_turn_runs_from_caller_stops_to_the_first_audio_of_the_answer(
    voice_endpoint, clock, monkeypatch, asked
):
    endpoint = voice_endpoint

    def scenario(browser, provider):
        clock.recorded("caller_words", words, endpoint, 0, 1000)
        clock.advance(0.3)
        delegate(endpoint, "delegation-1", 1300)
        wait_for(endpoint.entered.is_set)
        clock.advance(0.1)
        # The rest of the sentence arrives after the delegation.
        clock.recorded("caller_words", words, endpoint, 1000, 1200)
        # Not caller speech: no caller audio was forwarded recently.
        with monkeypatch.context() as quiet:
            quiet.setattr("caller_runtime.api.voice.SPEECH_RECENCY_SECONDS", -1)
            words(endpoint, 50000, 60000)
            # A remark while the agents work is not the answer.
            clock.recorded("audio_sent", sound, endpoint)
        clock.advance(0.3)
        answered(endpoint, provider, clock, "delegation-1")

    events, entries = voice_test(endpoint, scenario, asked=asked)
    (entry,) = entries
    assert (entry["outcome"], entry["reason_code"]) == ("success", "completed")
    assert (entry["delegated"], entry["estimated"]) == ("true", "false")
    if not asked:
        assert not timings(events)
        return
    (timing,) = timings(events)
    end_of_turn, agents, speech_starts = main_phases(timing)
    assert [phase["kind"] for phase in timing["phases"]] == [
        "end_of_turn",
        "agents",
        "agent",
        "speech_starts",
    ]
    # The sentence ended 0.2 s after its first words arrived; the delegation came 0.1 s later.
    assert near(end_of_turn, 0, 100) and near(agents, 100, 400) and near(speech_starts, 500, 300)
    assert near(timing["phases"][2], 100, 400)
    assert timing["delegated"] and not timing["interrupted"] and not timing["estimated"]
    assert timing["messageId"] is None


def test_a_voice_turn_is_interrupted_when_the_caller_speaks_again_before_the_answer(
    voice_endpoint, clock
):
    endpoint = voice_endpoint

    def scenario(browser, provider):
        words(endpoint, 0, 1000)
        delegate(endpoint, "delegation-1", 1000)
        wait_for(endpoint.entered.is_set)
        clock.advance(0.3)
        words(endpoint, 1200, 1300)
        delegate(endpoint, "delegation-2", 1300)
        # The answer before it already says that Allegro is an AI.
        answered(endpoint, provider, clock, "delegation-2", "Synthetic shared streamed reply")

    events, entries = voice_test(endpoint, scenario)
    first, second = timings(events)
    assert first["interrupted"] and first["totalMs"] is None
    assert "speech_starts" not in [phase["kind"] for phase in first["phases"]]
    assert not second["interrupted"] and second["totalMs"] >= 300
    kinds = [
        (event["type"], event.get("fragment"))
        for event in events
        if event["type"] in {"turn.timing", "transcript.delta"}
    ]
    assert kinds.index(("turn.timing", None)) < kinds.index(
        ("transcript.delta", "Synthetic words 1300 ")
    )
    assert [entry["reason_code"] for entry in entries] == ["interrupted", "completed"]


@pytest.mark.parametrize("known", [False, True], ids=["unknown", "after the delegation"])
def test_a_voice_turn_without_a_usable_end_of_sentence_counts_from_the_delegation(
    voice_endpoint, clock, known
):
    endpoint = voice_endpoint

    def scenario(browser, provider):
        clock.recorded("delegated", delegate, endpoint, "delegation-1", 1000)
        clock.advance(0.1)
        if known:
            words(endpoint, 0, 2000)
        # Without words the runtime asks the caller to repeat the request; no agent runs.
        answered(endpoint, provider, clock, "delegation-1", ANSWER if known else CLARIFY_LINE)

    events, entries = voice_test(endpoint, scenario)
    (timing,) = timings(events)
    end_of_turn, agents, speech_starts = main_phases(timing)
    assert timing["estimated"] and near(end_of_turn, 0, 0)
    assert [phase["id"] for phase in timing["phases"] if phase["kind"] == "agent"] == (
        ["routing"] if known else []
    )
    assert [entry["estimated"] for entry in entries] == ["true"]


def test_a_failed_voice_turn_is_logged_and_sends_no_event(voice_endpoint, clock):
    endpoint = voice_endpoint
    endpoint.controls["stream_status"] = 400

    def scenario(browser, provider):
        words(endpoint, 0, 1000)
        delegate(endpoint, "delegation-1", 1000)
        wait_for(lambda: turns(endpoint.client.app.state.telemetry))
        # The failure line that follows is not the answer.
        clock.recorded("audio_sent", sound, endpoint)

    events, entries = voice_test(endpoint, scenario)
    assert not timings(events)
    assert [(entry["outcome"], entry["reason_code"]) for entry in entries] == [
        ("failure", "failed")
    ]


def test_a_delayed_failure_line_does_not_answer_the_next_caller_words(voice_endpoint, clock):
    endpoint = voice_endpoint
    endpoint.controls["stream_status"] = 503

    def scenario(browser, provider):
        clock.advance(1.0)
        clock.recorded("caller_words", words, endpoint, 0, 1000)
        delegate(endpoint, "delegation-1", 1000)
        release_model(endpoint)
        wait_for(lambda: ANSWER_NOTE + WORK_FAILED_LINE in commentary(provider, "delegation-1"))

        clock.advance(0.3)
        clock.recorded("caller_words", words, endpoint, 1200, 1300)
        clock.advance(0.3)
        clock.recorded("audio_sent", sound, endpoint)  # Delayed fallback.
        clock.advance(0.4)
        clock.recorded("audio_sent", sound, endpoint)  # The real undelegated answer.

    events, entries = voice_test(endpoint, scenario)
    (timing,) = timings(events)
    assert not timing["delegated"] and timing["totalMs"] == 700
    assert [entry["reason_code"] for entry in entries] == ["failed", "completed"]


def reply(endpoint, clock, start_ms, end_ms):
    """The caller says one sentence, and the voice service answers it itself 0.3 s later."""
    clock.recorded("caller_words", words, endpoint, start_ms, end_ms)
    clock.advance(0.3)
    clock.recorded("audio_sent", sound, endpoint)
    clock.advance(0.1)


@pytest.mark.parametrize("ending", ["next words", "stop", "goodbye"])
def test_an_undelegated_voice_turn_is_sent_when_it_is_final(
    voice_endpoint, admission_case, clock, ending
):
    endpoint = voice_endpoint
    endpoint.controls["goodbye"] = GOODBYE

    def scenario(browser, provider):
        clock.listening()
        clock.recorded("caller_words", words, endpoint, 0, 1000)
        clock.advance(0.3)
        clock.recorded("audio_sent", sound, endpoint)
        clock.advance(0.1)
        # The last words of the same sentence arrive after the answer started.
        clock.recorded("caller_words", words, endpoint, 1000, 1100)
        clock.advance(0.1)
        assert not turns(endpoint.client.app.state.telemetry)
        if ending == "next words":
            words(endpoint, 1400, 1450)
            wait_for(lambda: turns(endpoint.client.app.state.telemetry))
        if ending == "goodbye":
            events = played(browser)
            clock.listening()
            past_the_question(endpoint, admission_case[3], provider)
            wait_for(lambda: said(provider, GOODBYE))
            assert turns(endpoint.client.app.state.telemetry)
            sound(endpoint)
            return events + played(browser)

    events, entries = voice_test(endpoint, scenario)
    # Neither the greeting, the goodbye nor words without an answer count as a turn.
    (timing,), (entry,) = timings(events), entries
    end_of_turn, speech_starts = main_phases(timing)
    assert [phase["kind"] for phase in timing["phases"]] == ["end_of_turn", "speech_starts"]
    assert near(end_of_turn, 0, 200) and near(speech_starts, 200, 0)
    assert not (timing["delegated"] or timing["interrupted"] or timing["estimated"])
    assert (entry["reason_code"], entry["delegated"]) == ("completed", "false")
    order = [event.get("fragment", event["type"]) for event in events]
    following = "Synthetic words 1450 " if ending == "next words" else "ended"
    assert order.index("turn.timing") < order.index(following)


def test_an_undelegated_voice_turn_never_shows_a_negative_wait(voice_endpoint, clock):
    endpoint = voice_endpoint

    def scenario(browser, provider):
        reply(endpoint, clock, 0, 1000)
        clock.recorded("caller_words", words, endpoint, 1000, 1700)

    events, entries = voice_test(endpoint, scenario)
    (timing,) = timings(events)
    assert timing["estimated"] and main_phases(timing)[0]["durationMs"] == 0
    assert [entry["estimated"] for entry in entries] == ["true"]


def test_a_remark_before_a_delegation_is_not_the_answer(voice_endpoint, clock):
    endpoint = voice_endpoint

    def scenario(browser, provider):
        reply(endpoint, clock, 0, 1000)
        delegate(endpoint, "delegation-1", 1300)
        answered(endpoint, provider, clock, "delegation-1")

    events, entries = voice_test(endpoint, scenario)
    (timing,) = timings(events)
    assert timing["delegated"] and timing["totalMs"] >= 650
    assert timing["firstSoundMs"] < timing["totalMs"]
    assert [entry["delegated"] for entry in entries] == ["true"]


def test_a_quick_remark_and_a_late_answer_have_their_own_times(voice_endpoint, clock):
    endpoint = voice_endpoint

    def scenario(browser, provider):
        clock.recorded("caller_words", words, endpoint, 0, 1000)
        delegate(endpoint, "delegation-1", 1000)
        wait_for(endpoint.entered.is_set)
        clock.advance(1.9)
        clock.recorded("audio_sent", sound, endpoint)
        clock.advance(6.2)
        # The answer is spoken 0.3 s after the agents finished it.
        answered(endpoint, provider, clock, "delegation-1")

    events, _ = voice_test(endpoint, scenario)
    (timing,) = timings(events)
    assert (timing["firstSoundMs"], timing["totalMs"]) == (1900, 8400)


def test_an_undelegated_turn_whose_client_left_is_only_logged(voice_endpoint, clock):
    endpoint = voice_endpoint
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket, settings={"turnTiming": True})
        browser.capture()
        wait_for(lambda: forwarded(provider) == 1)
        reply(endpoint, clock, 0, 1000)
        socket.close()
        wait_for(lambda: turns(endpoint.client.app.state.telemetry))
    (entry,) = turns(endpoint.client.app.state.telemetry)
    assert (entry["outcome"], entry["reason_code"]) == ("success", "completed")


@pytest.mark.parametrize("ending", ["lost client", "failed call"])
@pytest.mark.parametrize("heard", [True, False], ids=["answered", "unanswered"])
def test_without_recording_the_last_voice_turn_ends_when_the_session_closes(
    voice_endpoint, clock, monkeypatch, ending, heard
):
    endpoint = voice_endpoint
    telemetry = endpoint.client.app.state.telemetry
    assert endpoint.runtime.records is None
    before = []
    dispose = VoiceWire.dispose

    def cleanup(wire):
        before.extend(telemetry.events)
        clock.advance(1)
        dispose(wire)

    monkeypatch.setattr(VoiceWire, "dispose", cleanup)
    endpoint.controls["stream_block"] = True
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        endpoint.controls["prepare"] = False
        browser.capture()
        wait_for(lambda: forwarded(provider) == 1)
        wait_for_failed_greeting(endpoint)
        if heard:
            reply(endpoint, clock, 0, 1000)
        else:
            clock.recorded("caller_words", words, endpoint, 0, 1000)
            clock.advance(0.3)
            delegate(endpoint, "delegation-1", 1300)
            release_model(endpoint)
            wait_for(lambda: ANSWER_NOTE + ANSWER in commentary(provider, "delegation-1"))
            wait_for(lambda: not endpoint.runtime._sessions[browser.ready["sessionId"]].working)
        if ending == "lost client":
            socket.close()
        else:
            browser.command({"type": "unsupported"})
            assert browser.until_ended()[-1]["type"] == "error"
        wait_for(lambda: "test.slot" in [event["event"] for event in telemetry.events])
    assert before and "test.turn" not in [event["event"] for event in before]
    closing = telemetry.events[len(before) :]
    assert [event["event"] for event in closing] == [
        "test.turn",
        "test.usage",
        "test.session",
        "test.latency",
        "test.cleanup",
        "test.slot",
    ]
    # A turn that nobody heard answered lasts until the session closes, after the cleanup.
    turn = closing[0]
    assert (turn["reason_code"], float(turn["value"])) == (
        ("completed", 0.3) if heard else ("failed", 1.3)
    )


def test_a_greeting_and_words_without_an_answer_are_no_turns(voice_endpoint, clock):
    endpoint = voice_endpoint
    endpoint.controls["greeting"] = "Hello, how can I help you?"

    def scenario(browser, provider):
        clock.recorded("audio_sent", sound, endpoint)
        clock.advance(0.3)
        clock.recorded("caller_words", words, endpoint, 900, 1000)

    events, entries = voice_test(endpoint, scenario)
    assert not timings(events) and not entries


@pytest.mark.parametrize("order", ["late words", "words first", "after its deadline"])
def test_the_greeting_does_not_answer_words_that_overlap_it(
    voice_endpoint, clock, monkeypatch, order
):
    from caller_runtime.services.greeting import GreetingState

    endpoint = voice_endpoint
    if order == "after its deadline":
        sent = GreetingState.sent

        def sent_at_the_deadline(self):
            sent(self)
            self.expires_at = self.ready_at

        monkeypatch.setattr(GreetingState, "sent", sent_at_the_deadline)
    endpoint.controls["greeting"] = "Hello, how can I help you?"

    def scenario(browser, provider):
        clock.advance(1.0)
        if order == "words first":
            clock.recorded("caller_words", words, endpoint, 500, 900)
        for _frame in range(3):
            clock.advance(0.1)
            clock.recorded("audio_sent", sound, endpoint)
        if order != "words first":
            clock.recorded("caller_words", words, endpoint, 500, 1200)

    events, entries = voice_test(endpoint, scenario)
    assert not timings(events) and not entries


def test_a_remark_for_an_interrupted_turn_is_no_answer(voice_endpoint, clock, monkeypatch):
    from caller_runtime.services import wait_feedback

    monkeypatch.setattr(wait_feedback, "FIRST_REMARK_SECONDS", 0.3)
    monkeypatch.setattr(wait_feedback, "SPEAKING_SECONDS", 0.3)
    endpoint = voice_endpoint

    def scenario(browser, provider):
        clock.advance(1.0)
        clock.recorded("caller_words", words, endpoint, 500, 900)
        delegate(endpoint, "delegation-1", 1000)
        wait_for(endpoint.entered.is_set)
        clock.advance(0.6)
        clock.recorded("caller_words", words, endpoint, 1200, 1500)
        wait_for(lambda: remarks(provider, "delegation-1"))
        clock.advance(0.5)
        clock.recorded("audio_sent", sound, endpoint)

    events, entries = voice_test(endpoint, scenario)
    assert [timing["interrupted"] for timing in timings(events)] == [True]
    assert [entry["reason_code"] for entry in entries] == ["interrupted"]


HANDOVERS = [("handover_0", {"other": "Synthetic value"}), ("handover_0", {})]


@pytest.mark.anyio
async def test_a_text_turn_shows_refused_and_applied_handovers_and_its_limits(text_execution_case):
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controller = await setup()
    controller.timing.asked = True
    controls["wire_actions"] = list(HANDOVERS)
    controller.timing.text_received(asyncio.get_running_loop().time())
    await controller.submit_text("text-1", "Synthetic user question")
    while await controller.process_next(emit=emit):
        pass

    (timing,) = timings(messages)
    # The refused handover leaves the first agent active, so its next step is the same run.
    assert [phase["id"] for phase in timing["phases"] if phase["kind"] == "agent"] == [
        "b-entry",
        "b-peer",
    ]
    assert timing["handovers"] == [
        {"from": "b-entry", "to": "b-peer", "result": "refused_graph"},
        {"from": "b-entry", "to": "b-peer", "result": "applied"},
    ]
    limits = timing["limits"]
    # Three model steps and the applied handover.
    assert (limits["usedSteps"], limits["allowedSteps"]) == (4, 8)
    assert limits["allowedMs"] == 20_000 and 0 <= limits["usedMs"] <= timing["totalMs"]
    await controller.close()


def test_voice_turns_show_handovers_and_the_configured_time_limit(voice_endpoint, clock):
    endpoint = voice_endpoint
    runtime = endpoint.runtime
    runtime.options = runtime.options.model_copy(update={"speech_work_seconds": 45})
    endpoint.controls["wire_actions"] = [
        ("handover_1", {"other": "Synthetic value"}),
        ("handover_1", {}),
    ]

    def scenario(browser, provider):
        words(endpoint, 0, 1000)
        clock.recorded("delegated", delegate, endpoint, "delegation-1", 1000)
        clock.advance(0.1)
        answered(endpoint, provider, clock, "delegation-1")
        # The voice service answers the next words itself.
        reply(endpoint, clock, 3000, 3100)

    events, _entries = voice_test(endpoint, scenario)
    delegated, undelegated = timings(events)
    assert delegated["handovers"] == [
        {"from": "routing", "to": "b-entry", "result": "refused_graph"},
        {"from": "routing", "to": "b-entry", "result": "applied"},
    ]
    # As in a text turn: three model steps and the applied handover.
    assert delegated["limits"]["usedMs"] > 0 and delegated["limits"]["usedSteps"] == 4
    assert undelegated["handovers"] == [] and undelegated["delegated"] is False
    used = {"usedMs": 0, "usedSteps": 0}
    assert undelegated["limits"] == used | {"allowedMs": 45_000, "allowedSteps": 8}
    assert delegated["limits"]["allowedMs"] == 45_000


def test_an_early_answer_after_one_handover_is_timed_by_its_first_sentence(voice_endpoint, clock):
    """Feature 587 (FR-012): the caller hears the first sentence while the agent writes."""
    endpoint = voice_endpoint
    first, rest = "Your order left the warehouse this morning. ", "It arrives tomorrow before noon."
    pause = SimpleNamespace(
        after=first + "It arrives", reached=asyncio.Event(), go=asyncio.Event(), fails=False
    )
    endpoint.controls |= {
        "wire_actions": [("handover_1", {})],
        "reply": first + rest,
        "pause": pause,
    }

    def scenario(browser, provider):
        words(endpoint, 0, 1000)
        clock.recorded("delegated", delegate, endpoint, "delegation-1", 1000)
        clock.advance(0.1)
        release_model(endpoint)
        begins = FIRST_NOTE + "I'm your digital assistant \u2013 " + first
        wait_for(lambda: begins in commentary(provider, "delegation-1"))
        clock.advance(0.3)
        clock.recorded("audio_sent", sound, endpoint)
        wait_for(pause.reached.is_set)
        clock.advance(1.0)
        assert not turns(endpoint.client.app.state.telemetry)
        clock.recorded("written", endpoint.client.portal.call, pause.go.set)
        wait_for(lambda: REST_NOTE + rest in commentary(provider, "delegation-1"))
        clock.advance(0.4)
        clock.recorded("audio_sent", sound, endpoint)

    events, (entry,) = voice_test(endpoint, scenario)
    (timing,) = timings(events)
    assert timing["handovers"] == [{"from": "routing", "to": "b-entry", "result": "applied"}]
    assert (entry["reason_code"], entry["handover"], entry["early"]) == ("completed",) + (
        "true",
    ) * 2
    heard = float(entry["value"])
    assert timing["totalMs"] == round(heard * 1000)
    assert heard == pytest.approx(0.4, abs=0.1)
    assert float(entry["written_seconds"]) == pytest.approx(heard + 1.0, abs=0.1)
    assert float(entry["pause_seconds"]) == pytest.approx(1.4, abs=0.1)
