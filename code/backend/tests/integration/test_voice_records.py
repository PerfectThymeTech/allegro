"""Voice records exist only after ready, and cleanup never produces a second end."""

import asyncio
import base64
import struct
from unittest.mock import AsyncMock

import pytest

from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.domain.records import Record
from caller_runtime.services.conversation import CLARIFY_LINE
from caller_runtime.services.record_writer import RecordWriter
from caller_runtime.services.speech_parts import ANSWER_NOTE
from tests.contract.test_permit_vector import PERMITS
from tests.contract.test_record_reads import read_latency
from tests.contract.test_voice_endpoint import (
    admission_case as admission_case,
)
from tests.contract.test_voice_endpoint import (
    authority_store as authority_store,
)
from tests.contract.test_voice_endpoint import (
    endpoint as endpoint,
)
from tests.contract.test_voice_endpoint import (
    general_commentary,
    next_event_of,
    opened_voice,
    provider_event,
    refusal,
    wait_for,
)
from tests.contract.test_voice_endpoint import (
    live_case as live_case,
)
from tests.contract.test_voice_endpoint import (
    reviewed_runtime_options as reviewed_runtime_options,
)
from tests.contract.test_voice_endpoint import (
    signed_test_permit as signed_test_permit,
)
from tests.contract.test_voice_endpoint import (
    text_execution_case as text_execution_case,
)
from tests.integration.test_live_composition import GERMAN, publish
from tests.integration.test_turn_timing import clock as clock
from tests.integration.test_turn_timing import reply, sound, words
from tests.integration.test_voice_session_end import (
    GOODBYE,
    caller_says,
    forwarded,
    said,
    settle,
    speak,
    start,
)
from tests.integration.test_voice_session_end import renewals as renewals
from tests.integration.test_voice_wait_feedback import commentary, delegate
from tests.record_doubles import RecordStore
from tests.unit.test_record_model import START
from tests.unit.test_record_writer import waits

pytestmark = pytest.mark.usefixtures("answers_are_spoken")
SIMULATED = {name: PERMITS["simulated_caller"][name] for name in ("mode", "origin")}


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_refusal_then_ready_and_stop(endpoint):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, mode="text"))
        assert refusal(socket)[0]
    assert not endpoint.records.attempts
    with endpoint.connect() as socket:
        browser, _ = start(endpoint, socket, 2)
        settle(endpoint)
        key = browser.ready["sessionId"]
        endpoint.client.portal.call(endpoint.runtime.records.flush)
        created = endpoint.records._container.records[key]
        assert created["channels"] == ["voice"] and created["status"] == "active"
        assert "model:voice" not in endpoint.records._container.records

        async def exercise():
            executor = endpoint.runtime._sessions[key]
            policy = executor.policy
            executor._handover_event(
                policy.record(policy.active_agent_id, "peer", reason="refused_graph")
            )
            client = AsyncMock()
            client.execute.return_value = {"private": "synthetic result"}
            await policy.capability(client, "beta-tool", "public-lookup", {}, executor._budget())
            client.execute.side_effect = PermissionError("capability_not_allowed")
            with pytest.raises(PermissionError):
                await policy.capability(client, "unknown", "private", {}, executor._budget())
            for error in (
                RuntimeError("capability_unavailable"),
                PermissionError("capability_not_allowed"),
                TimeoutError("work_deadline_exceeded"),
            ):
                client = AsyncMock()
                client.execute.side_effect = error
                with pytest.raises(type(error)):
                    await policy.capability(
                        client,
                        "beta-tool",
                        "public-lookup",
                        {"private": 1},
                        executor._budget(),
                        source_agent_id=policy.active_agent_id,
                        source_agent_epoch=policy.agent_epoch,
                    )

        endpoint.client.portal.call(exercise)
        browser.command({"type": "stop"})
        assert browser.until_ended()[-1]["code"] == "stopped"
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    assert endpoint.records._container.records["model:voice"]["lastCallOutcome"] == "success"
    assert len(endpoint.records._versions["model:voice"]) == 1
    assert len(endpoint.records._versions[key]) == 2
    final = endpoint.records._container.records[key]
    assert final["endReason"] == "stopped" and final["outcome"] == "tool_timeout"
    assert final["interruptCount"] == 0
    assert final["handovers"][-1]["result"] == "refused_graph"
    assert [row["outcome"] for row in final["toolCalls"]] == ["ok", "error", "denied", "timeout"]
    assert all(
        row["durationMs"] >= 0 and row["actionName"] == "public-lookup"
        for row in final["toolCalls"]
    )
    assert final["handovers"][0]["result"] == "applied"
    assert "private" not in str(final)


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
@pytest.mark.parametrize("source", ["greeting", "reply"])
def test_verified_speech_interrupts_unplayed_audio(endpoint, source):
    if source == "greeting":
        endpoint.controls["greeting"] = "Welcome! How can I help?"
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        endpoint.controls["prepare"] = False
        if source == "greeting":
            wait_for(lambda: general_commentary(provider))
        else:
            browser.capture()
            wait_for(lambda: forwarded(provider))
            caller_says(endpoint, "A question", end_ms=20)
            provider_event(
                endpoint,
                {
                    "type": "session.delegation.created",
                    "delegation": {
                        "id": "delegation-answer",
                        "type": "delegation",
                        "target": "client",
                    },
                    "offset_ms": 20,
                },
            )
            wait_for(
                lambda: any(
                    e["type"] == "session.commentary.append"
                    and e["delegation_id"] == "delegation-answer"
                    for e in provider.sent
                )
            )
            wait_for(lambda: not endpoint.runtime._sessions[browser.ready["sessionId"]].working)
            next_event_of(socket, "transcript.delta")

        speak(endpoint, "Synthetic spoken part")
        while (audio := socket.receive().get("bytes")) is None:
            pass
        _, generation, sequence = struct.unpack(">BII", audio[:9])
        browser.capture()
        wait_for(lambda: forwarded(provider) == browser.audio)
        for end_ms in (40, 60):
            caller_says(endpoint, "Caller interruption", end_ms=end_ms)
            while next_event_of(socket, "transcript.delta")["speaker"] != "user":
                pass
        browser.command(
            {"type": "audio.played", "generation": generation, "audioSequence": sequence}
        )
        browser.capture()
        wait_for(lambda: forwarded(provider) == browser.audio)
        caller_says(endpoint, "After playback", end_ms=80)
        assert next_event_of(socket, "transcript.delta")["speaker"] == "user"
        browser.command({"type": "stop"})
        assert browser.until_ended()[-1]["code"] == "stopped"
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    assert endpoint.records._container.records[browser.ready["sessionId"]]["interruptCount"] == 1


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_the_callers_words_count_when_the_voice_clock_is_far_ahead(endpoint, renewals, monkeypatch):
    # Issue 580: after 147.7 s the clock was 13.9 s ahead, and every later request was dropped.
    ahead_ms = 60000
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        endpoint.controls["prepare"] = False
        settle(endpoint)
        renewals.clear()
        browser.capture()
        wait_for(lambda: forwarded(provider) == 1)
        caller_says(endpoint, "I need my invoice", end_ms=ahead_ms)
        delegate(endpoint, "clock-ahead")
        wait_for(lambda: commentary(provider, "clock-ahead"))
        assert commentary(provider, "clock-ahead") == [
            ANSWER_NOTE + "I'm your digital assistant \u2013 Synthetic shared streamed reply"
        ]
        assert renewals and set(renewals) == {"renewed"}
        wait_for(lambda: not endpoint.runtime._sessions[browser.ready["sessionId"]].working)

        speak(endpoint, "Synthetic spoken part")
        while socket.receive().get("bytes") is None:
            pass
        caller_says(endpoint, "Caller interruption", end_ms=ahead_ms + 40)
        while next_event_of(socket, "transcript.delta")["speaker"] != "user":
            pass
        # The entry about the clock doesn't hide that later words don't count.
        monkeypatch.setattr("caller_runtime.api.voice.SPEECH_RECENCY_SECONDS", -1)
        caller_says(endpoint, "Not caller speech", end_ms=ahead_ms + 80)
        while next_event_of(socket, "transcript.delta")["speaker"] != "user":
            pass
        browser.command({"type": "stop"})
        assert browser.until_ended()[-1]["code"] == "stopped"
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    assert endpoint.records._container.records[browser.ready["sessionId"]]["interruptCount"] == 1
    logged = [
        event["end_ms"]
        for event in endpoint.client.app.state.telemetry.events
        if event["event"] == "test.speech.unobserved"
    ]
    assert logged == [str(ahead_ms), str(ahead_ms + 80)]


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_words_not_newer_than_the_last_ones_do_not_count_again(endpoint, renewals):
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        endpoint.controls["prepare"] = False
        settle(endpoint)
        browser.capture()
        wait_for(lambda: forwarded(provider) == 1)
        caller_says(endpoint, "I need my invoice", end_ms=100)
        delegate(endpoint, "counted")
        wait_for(lambda: commentary(provider, "counted"))
        wait_for(lambda: not endpoint.runtime._sessions[browser.ready["sessionId"]].working)

        speak(endpoint, "Synthetic spoken part")
        while socket.receive().get("bytes") is None:
            pass
        renewals.clear()
        for end_ms in (100, 60):
            caller_says(endpoint, "I need my invoice", end_ms=end_ms)
            while next_event_of(socket, "transcript.delta")["speaker"] != "user":
                pass
        assert renewals == []
        delegate(endpoint, "stale")
        wait_for(lambda: commentary(provider, "stale"))
        assert commentary(provider, "stale") == [ANSWER_NOTE + CLARIFY_LINE]
        browser.command({"type": "stop"})
        assert browser.until_ended()[-1]["code"] == "stopped"
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    assert endpoint.records._container.records[browser.ready["sessionId"]]["interruptCount"] == 0


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
@pytest.mark.parametrize("ack_first", ["before_reply", "after_reply"])
def test_interrupt_each_delegated_reply_despite_pending_playback(
    endpoint, admission_case, ack_first
):
    clock = admission_case[3]
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        key = browser.ready["sessionId"]
        generation = browser.ready["generation"]
        endpoint.controls["prepare"] = False
        started = clock.monotonic()

        def speech(end_ms):
            browser.capture()
            wait_for(lambda: forwarded(provider) == browser.audio)
            caller_says(endpoint, "Synthetic caller", end_ms=end_ms)
            while next_event_of(socket, "transcript.delta")["speaker"] != "user":
                pass

        def answer(name):
            endpoint.controls["reply"] = name
            delegate(endpoint, name)
            said = "I'm your digital assistant \u2013 " if name == "first" else ""
            wait_for(lambda: ANSWER_NOTE + said + name in commentary(provider, name))
            wait_for(lambda: not endpoint.runtime._sessions[key].working)

        def audio(sample):
            pcm = struct.pack("<h", sample) * 480
            provider_event(
                endpoint,
                {"type": "session.output_audio.delta", "delta": base64.b64encode(pcm).decode()},
            )
            while (frame := socket.receive().get("bytes")) is None:
                pass
            _, actual, sequence = struct.unpack(">BII", frame[:9])
            assert actual == generation and frame[9:] == pcm
            return sequence

        def played(sequence):
            browser.command(
                {"type": "audio.played", "generation": generation, "audioSequence": sequence}
            )
            # A pong proves the reader processed the ACK before the next provider event.
            browser.command({"type": "ping", "nonce": f"sync{sequence}"})
            assert next_event_of(socket, "pong")["nonce"] == f"sync{sequence}"

        speech(40)
        answer("first")
        audio(1000)
        first = round((clock.monotonic() - started) * 1000)
        speech(60)
        delegate(endpoint, "first")  # Replay, followed by the tail of the interrupted answer.
        tail = audio(1100)
        speech(80)
        if ack_first == "before_reply":
            played(tail)

        answer("second")
        speech(100)  # A delegation alone isn't audible, even with the first reply outstanding.
        audio(0)
        speech(120)
        second_audio = audio(1200)
        if ack_first == "after_reply":
            played(tail)
        endpoint.client.portal.call(clock.advance, 1)
        second = round((clock.monotonic() - started) * 1000)
        speech(140)
        speech(160)
        played(second_audio)
        speech(180)
        browser.command({"type": "stop"})
        assert browser.until_ended()[-1]["code"] == "stopped"
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    final = endpoint.records._container.records[key]
    assert final["interruptCount"] == 2
    assert final["interruptOffsetsMs"] == [first, second]


async def advance_live_voice(endpoint, clock, seconds):
    """Advance the simulated conversation without skipping its ten-second heartbeats."""
    writer = endpoint.runtime.records
    await writer.flush()
    while seconds >= 10:
        clock.advance(10)
        writer.tick()
        await writer.flush()
        seconds -= 10
    clock.advance(seconds)


def queue_delegation(executor):
    slot = executor.policy.slot
    return executor.queue.accept(
        slot,
        task_id="queued-work",
        text=None,
        now=executor.utc_now(),
        provider_session_id=slot.resources["live"].attempt.provider_session_id,
        delegation_id="queued-work",
    ).receipt


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
@pytest.mark.parametrize(
    ("reason", "queued", "timeout", "code", "outcome"),
    [
        ("time_limit", True, False, "time_limit", "unresolved"),
        ("other", True, False, "ended_by_server", "unresolved"),
        ("other", False, False, "ended_by_server", "resolved"),
        ("inactivity", True, False, "inactivity", "caller_left"),
        ("time_limit", True, True, "time_limit", "tool_timeout"),
    ],
)
def test_server_close_after_community_answer(
    endpoint, monkeypatch, reason, queued, timeout, code, outcome
):
    from caller_runtime.api import voice

    endpoint.controls["goodbye"] = GOODBYE
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        settle(endpoint)
        key = browser.ready["sessionId"]

        def prepare_close():
            executor = endpoint.runtime._sessions[key]
            executor.policy.answered("b-entry")
            if queued:
                # Leave the delegation accepted but not yet taken by the worker.
                queue_delegation(executor)
            if timeout:
                executor.policy.observer.facts(tool_timeout=True)
            monkeypatch.setattr(voice, "due", lambda *args, **kwargs: reason)

        endpoint.client.portal.call(prepare_close)
        wait_for(lambda: said(provider, GOODBYE))
        speak(endpoint, GOODBYE)
        assert browser.until_ended()[-1]["code"] == code
        assert browser.closed().code == 1000
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    [final] = [
        v.document for v in endpoint.records._versions[key] if v.document["status"] == "ended"
    ]
    assert (final["endReason"], final["outcome"]) == (code, outcome)
    assert final["facts"]["community_answer"]
    assert final["facts"]["working"] is queued
    assert final["facts"]["last_answer"] is not queued


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_expired_queue_clears_the_previous_community_answer(endpoint, admission_case):
    with endpoint.connect() as socket:
        browser, _ = start(endpoint, socket)
        settle(endpoint)
        key = browser.ready["sessionId"]

        async def exercise():
            executor = endpoint.runtime._sessions[key]
            executor.policy.answered("b-entry")
            receipt = queue_delegation(executor)
            await advance_live_voice(
                endpoint, admission_case[3], receipt.work.remaining(executor.utc_now())
            )
            emit = AsyncMock()
            assert await executor.process_next(emit=emit)
            assert emit.call_args.args[0]["cleanupStatus"] == "active"

        endpoint.client.portal.call(exercise)
        browser.command({"type": "stop"})
        assert browser.until_ended()[-1]["code"] == "stopped"
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    final = endpoint.records._container.records[key]
    assert final["facts"]["community_answer"] and not final["facts"]["last_answer"]
    assert final["outcome"] == "unresolved"


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_server_goodbye_keeps_the_actual_end_code(endpoint, admission_case):
    from caller_runtime.services.idle_question import QUESTION

    endpoint.controls["goodbye"] = GOODBYE
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        settle(endpoint)
        clock = admission_case[3]
        listening = endpoint.runtime._sessions[browser.ready["sessionId"]].listening
        for line in (QUESTION, GOODBYE):
            remaining = (listening.idle_deadline - clock.utc_now()).total_seconds() - 0.5
            endpoint.client.portal.call(advance_live_voice, endpoint, clock, remaining)
            wait_for(lambda line=line: said(provider, line))
        speak(endpoint, GOODBYE)
        assert browser.until_ended()[-1]["code"] == "inactivity"
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    versions = endpoint.records._versions[browser.ready["sessionId"]]
    assert [v.document["endReason"] for v in versions if v.document["status"] == "ended"] == [
        "inactivity"
    ]
    final = versions[-1].document
    assert final["handovers"][-1]["toAgentId"] == "goodbye"
    assert final["outcome"] == "caller_left"


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_browser_disconnect_or_handler_cancellation_finalizes_once(endpoint):
    with endpoint.connect() as socket:
        browser, _ = start(endpoint, socket)
        key = browser.ready["sessionId"]
        settle(endpoint)
    wait_for(lambda: len(endpoint.records._versions.get(key, [])) == 2)
    final = endpoint.records._container.records[key]
    assert (final["endReason"], final["outcome"]) == ("lost_client", "error")


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
@pytest.mark.parametrize("ending", ["stop", "lost_client", "failure"])
def test_the_last_answered_turn_counts_however_the_call_ends(endpoint, clock, ending):
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        key = browser.ready["sessionId"]
        settle(endpoint)
        browser.capture()
        wait_for(lambda: forwarded(provider) == 1)
        reply(endpoint, clock, 0, 1000)
        if ending != "lost_client":
            browser.command({"type": "stop" if ending == "stop" else "unsupported"})
            assert browser.until_ended()[-1]["type"] == ("ended" if ending == "stop" else "error")
    wait_for(lambda: len(endpoint.records._versions.get(key, [])) == 2)
    final = endpoint.records._container.records[key]
    assert final["status"] == "ended" and waits(final) == {"audible": (1, 0)}
    assert (final["endReason"] == "stopped") is (ending == "stop")
    assert (final["endReason"] == "lost_client") is (ending == "lost_client")


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
@pytest.mark.parametrize(
    ("settings", "permit", "voice"),
    [
        ({}, {}, "marin"),
        (GERMAN, {}, "nuri"),
        (GERMAN, {"voice": "ripple"}, "ripple"),
        (GERMAN | {"languageVoices": {"German": "gone"}}, {}, "quartz"),
        ({"voice": "gone"}, {}, "marin"),
        ({"languageVoices": {"German": "nuri"}}, SIMULATED | {"language": "German"}, "nuri"),
    ],
)
def test_a_record_keeps_the_voice_that_answered(
    endpoint, runtime_revision_v2, settings, permit, voice
):
    publish(endpoint, runtime_revision_v2(2), **settings)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket, permit=permit)
        settle(endpoint)
        browser.command({"type": "stop"})
        assert browser.until_ended()[-1]["code"] == "stopped"
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    final = endpoint.records._container.records[browser.ready["sessionId"]]
    assert final["status"] == "ended"
    assert final["voice"] == voice == opened_voice(provider)


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_a_known_voice_wait_is_read_back(endpoint, clock):
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        settle(endpoint)
        browser.capture()
        wait_for(lambda: forwarded(provider) == 1)
        # From "caller stops" to the first audio.
        clock.recorded("caller_words", words, endpoint, 0, 1000)
        clock.advance(1.7)
        clock.recorded("audio_sent", sound, endpoint)
        browser.command({"type": "stop"})
        assert browser.until_ended()[-1]["code"] == "stopped"
    wait = pytest.approx(1700, rel=0.1)
    assert read_latency(endpoint, browser.ready["sessionId"]) == {
        "audible": {"turns": 1, "estimated": 0, "p50Ms": wait, "p95Ms": wait},
        "reply": None,
    }


@pytest.mark.parametrize(
    "reason", ["inactivity", "time_limit", "ended_by_server", "internal_error", None]
)
def test_server_end_or_restart(reason):
    async def run():
        store = RecordStore()
        now = store.clock.utc_now
        repo = RecordRepository(container=store.replica("a"), utc_now=now)
        async with RecordWriter(repo, utc_now=now) as writer:
            voice = Record.start(
                id="v", channel="voice", at=now(), revision=START, entry_agent_id="welcome"
            )
            observer = writer.begin(voice, new=True)
            await writer.flush()
            if reason:
                observer.end(reason)
                observer.end("lost_client")
            else:
                store.clock.advance(30)
                await writer.sweep()
            await writer.flush()
            assert (await repo.load("v")).record.end_reason == (reason or "runtime_restart")
            assert len(store.attempts) == 2

    asyncio.run(run())
