"""The console passes on a valid turn timing unchanged and drops any other without its values."""

import json
from copy import deepcopy

import pytest

from management_app.models.test_session import valid_turn_timing
from tests.unit.test_backend_connection import run_text_session, sse
from tests.unit.test_test_console import build_active_relay_case, run_relay

PLANTED = "Planted caller words"


def timing(mode="text"):
    """One valid event of a turn with an agent, a tool call and a handover."""
    text = mode == "text"
    phase = {"id": None, "ok": None}
    return {
        "mode": mode,
        "messageId": "message-1" if text else None,
        "delegated": True,
        "interrupted": False,
        "estimated": False,
        "truncated": False,
        "totalMs": 900,
        "phases": [
            phase | {"kind": "received" if text else "end_of_turn", "startMs": 0, "durationMs": 9},
            phase | {"kind": "agent", "id": "billing", "startMs": 9, "durationMs": 700},
            {"kind": "tool", "id": "lookup", "startMs": 20, "durationMs": 400, "ok": True},
        ],
        "handovers": [{"from": "billing", "to": "peer", "result": "refused_graph"}],
        "limits": {"usedMs": 700, "allowedMs": 30000, "usedSteps": 2, "allowedSteps": 8},
    }


def changed(**changes):
    return timing() | changes


def phases(**changes):
    value = deepcopy(timing())
    value["phases"][2] |= changes
    return value


INVALID = {
    "words": changed(transcript=PLANTED),
    "words as an id": phases(id=PLANTED),
    "words in a phase": phases(arguments=PLANTED),
    "words as a result": changed(handovers=[{"from": "a", "to": "b", "result": PLANTED}]),
    "python name": phases(start_ms=1),
    "unnamed tool": phases(id=None),
    "negative": phases(startMs=-1),
    "fraction": phases(durationMs=1.5),
    "other mode": timing("speech"),
    "no reply": changed(messageId=None),
    "total of an interrupted turn": changed(interrupted=True),
    "too many phases": changed(phases=timing()["phases"][1:2] * 33),
    "too large": changed(phases=[timing()["phases"][2] | {"id": "a" * 128}] * 25),
    "missing": {"mode": "text"},
    "not an object": PLANTED,
}


def spoken(**changes):
    return timing("speech") | changes


@pytest.mark.parametrize(
    ("value", "accepted"),
    [
        (spoken(), True),
        (spoken(firstSoundMs=0), True),
        (spoken(firstSoundMs=900), True),
        (spoken(firstSoundMs=901), False),
        (spoken(firstSoundMs=-1), False),
        (spoken(firstSoundMs=1.5), False),
        (spoken(firstSoundMs=None), False),
        (spoken(interrupted=True, totalMs=None), True),
        (spoken(interrupted=True, totalMs=None, firstSoundMs=None), True),
        (spoken(interrupted=True, totalMs=None, firstSoundMs=0), False),
        (changed(firstSoundMs=100), False),
        (changed(firstSoundMs=None), False),
    ],
)
def test_the_first_sound_is_optional_in_speech_and_never_after_the_answer(value, accepted):
    assert valid_turn_timing(value, value["mode"]) is accepted


def answer(value):
    return sse(
        ("conversation", {"conversationId": "conversation-1"}),
        ("text.delta", {"messageId": "message-1", "text": "Synthetic reply"}),
        ("turn.timing", value),
        ("text.completed", {"messageId": "message-1", "text": ""}),
    )


def run(value, texts, **options):
    from management_app.observability import Telemetry

    async def handler(_request):
        return answer(value)

    telemetry = Telemetry("management", "local")
    browser, _requests, _tokens = run_text_session(handler, texts, telemetry=telemetry, **options)
    return browser, telemetry.events


def test_a_valid_text_timing_reaches_the_browser_unchanged_before_the_completed_reply():
    browser, events = run({"timing": timing()}, ["Question"], v2=True)

    kinds = [message["type"] for message in browser.displayed]
    assert kinds[-4:] == ["text.delta", "turn.timing", "text.completed", "ended"]
    assert browser.displayed[-3]["timing"] == timing()
    assert not [event for event in events if event["event"] == "test.turn_timing.dropped"]


@pytest.mark.parametrize("value", INVALID.values(), ids=INVALID)
def test_an_invalid_text_timing_is_dropped_and_logged_and_the_conversation_goes_on(value):
    browser, events = run({"timing": value}, ["First", "Second"], v2=True)

    kinds = [message["type"] for message in browser.displayed]
    replies = ["text.delta", "text.completed"] * 3
    assert kinds == ["ready", "conversation.started", *replies, "ended"]
    assert browser.closed == (1000, "stopped")
    dropped = [event for event in events if event["event"] == "test.turn_timing.dropped"]
    assert [event["mode"] for event in dropped] == ["text", "text"]
    assert PLANTED not in json.dumps(events)


def test_a_timing_nobody_asked_for_is_refused_as_an_unknown_event():
    browser, _events = run({"timing": timing()}, ["Question"])

    assert "turn.timing" not in [message["type"] for message in browser.displayed]
    assert browser.closed[0] == 1008


def run_voice(*messages, asked=True):
    """Send `messages` between the runtime's `ready` and its credit; the test then stops."""
    from management_app.observability import Telemetry

    telemetry = Telemetry("management", "local")
    client, browser, runtime, permit, _credentials, _sent, shown, _clock, _ticks, envelope = (
        build_active_relay_case(v2=asked, telemetry=telemetry)
    )
    recv, waiting, count = runtime.recv, list(messages), 0

    async def altered():
        nonlocal count
        count += 1
        value = waiting.pop(0) if count > 1 and waiting else json.loads(await recv())
        head = {"sessionId": envelope["sessionId"], "generation": 1}
        return json.dumps(head | value | {"sequence": count})

    runtime.recv = altered
    run_relay(client, browser, permit)
    return shown, telemetry.events, browser


def notice(**changes):
    return {"type": "turn.timing", "timing": timing("speech")} | changes


def test_a_valid_voice_timing_reaches_the_browser_unchanged():
    shown, events, _browser = run_voice(notice())

    (event,) = [message for message in shown if message["type"] == "turn.timing"]
    assert event["timing"] == timing("speech") and shown[-1]["type"] == "ended"
    assert not [event for event in events if event["event"] == "test.turn_timing.dropped"]


@pytest.mark.parametrize(
    "value",
    [
        notice(timing=timing("speech") | {"transcript": PLANTED}),
        notice(timing=timing("text")),
        notice(transcript=PLANTED),
        notice(generation=2),
        notice(generation=0),
        notice(generation=-1),
        {"type": "turn.timing"},
    ],
    ids=[
        "words",
        "other mode",
        "words beside it",
        "unknown generation",
        "generation zero",
        "negative generation",
        "missing",
    ],
)
def test_an_invalid_voice_timing_is_dropped_and_logged_and_the_conversation_goes_on(value):
    words = {"speaker": "user", "fragment": "Next", "start_ms": 0, "end_ms": 1}
    shown, events, browser = run_voice(value, {"type": "transcript.delta"} | words)

    kinds = [message["type"] for message in shown]
    assert "turn.timing" not in kinds and "transcript.delta" in kinds and kinds[-1] == "ended"
    assert browser.close.await_args.kwargs == {"code": 1000, "reason": "stopped"}
    (dropped,) = [event for event in events if event["event"] == "test.turn_timing.dropped"]
    assert dropped["mode"] == "speech"
    assert PLANTED not in json.dumps(events)


def test_a_voice_timing_nobody_asked_for_is_refused_as_an_unknown_event():
    shown, _events, browser = run_voice(notice(), asked=False)

    assert "turn.timing" not in [message["type"] for message in shown]
    assert browser.close.await_args.kwargs["code"] == 1008
