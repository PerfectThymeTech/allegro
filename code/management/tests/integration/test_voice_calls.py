"""One spoken call from its start to its stored ending, with a made-up runtime."""

import asyncio
import hashlib
import json
import logging

import pytest
from websockets.datastructures import Headers
from websockets.exceptions import ConnectionClosedError, InvalidStatus
from websockets.http11 import Response

from management_app.models.evaluation import EvaluationRefused
from management_app.observability import Telemetry
from tests.evaluation_double import CALLER, PRIVATE, TURN_TAKING_JUDGE
from tests.integration.test_caller_tries import Tries
from tests.integration.test_evaluation_runs import (
    CALLER_ID,
    EDITOR,
    FULL,
    NOBODY,
    TESTER,
    WRITTEN,
    play,
    refused,
)
from tests.integration.test_judging import Bench
from tests.unit.test_voice_conversation import long as stops_when_interrupted
from tests.voice_double import LOUD, Voices, written


class Calls(Tries):
    def __init__(self, lines=(), answers=("An answer",)):
        super().__init__()
        self.voices = Voices(lines, answers)

    async def add_voice(self, **fields):
        await self.add_caller(channel="voice", **fields)

    async def begun(self, texts=(), voices=2):
        """A run with a text caller for each number of turns, and with voice callers."""
        self.runtime.origins = {"simulated_caller", "quality_run"}
        for digit, turns in enumerate(texts, 20):
            await self.add_caller(digit=digit, turns=turns)
        for digit in range(40, 40 + voices):
            await self.add_voice(digit=digit)
        await self.service.start(EDITOR, conversations=1 if texts else None, calls=True)

    def broken(self, *errors):
        """The first connections fail with these errors."""
        errors, connect = list(errors), self.voices.connect

        async def connected(url, **options):
            if errors:
                raise errors.pop(0)
            return await connect(url, **options)

        self.voices.connect = connected

    def items(self):
        return [self.item(position) for position in range(len(self.run()["items"]))]

    def free(self):
        return len(self.service.places._free)

    async def speaking(self, call=1):
        """Until Allegro is in the middle of the answer of this call."""
        await self.until(lambda: len(self.voices.sessions) == 2 * call)
        await self.until(lambda: self.voices.allegro.played > 200)


async def long(allegro):
    await allegro.say("Long", 120)


def beside(calls):
    """Another instance of the app with the same storage."""
    other = Calls()
    other.records, other.store = calls.records, calls.store
    other.service.store = calls.store
    other.datasets = other.service.datasets = calls.datasets
    return other


def test_a_call_is_kept_with_its_times_and_requests_no_recording(caplog):
    caplog.set_level(logging.DEBUG)

    async def scenario():
        calls = Calls([("go_on", f"{PRIVATE} A card"), ("goal_reached", "Thanks")], ["Ordered"])
        calls.voices.greeting = f"{PRIVATE} Hello"
        started = []
        connect = calls.voices.connect

        async def connected(url, **options):
            session = await connect(url, **options)
            send = session.send

            async def first(data):
                started.append((url, options["subprotocols"], json.loads(data)))
                session.send = send
                await send(data)

            session.send = first
            return session

        calls.voices.connect = connected
        await calls.add_voice(persona=CALLER["persona"] | {"background": "Street"})
        telemetry = Telemetry("management", "local")
        # The call goes on in the span of the request that started it.
        with telemetry.span("http.request"):
            async with calls.working():
                assert await calls.start() == 1
                running = await calls.last()
                assert running.result == "running" and running.answering == "Welcome"
                found = await calls.over()
        assert found.result == "goal_reached"
        assert [(said.turn, said.agent_name, said.text) for said in found.messages] == [
            (0, "Welcome", f"{PRIVATE} Hello"),
            (1, None, f"{PRIVATE} A card"),
            (1, "Cards", "Ordered"),
            (2, None, "Thanks"),
        ]
        ends = [moment for said in found.messages for moment in (said.started_at, said.stopped_at)]
        assert ends == sorted(ends) and None not in ends
        assert calls.stored()["items"][0]["channel"] == "voice"
        assert calls.runtime.requests == []

        (url, protocols, caller), (other, _, allegro) = started
        assert url == "wss://runtime.example/v1/evaluation/caller-voice"
        assert protocols == ["caller.simulated.v1"] and other != url
        described, permit = json.loads(caller["caller"]), json.loads(caller["permit"])
        assert set(described) == {"instructions", "mood", "language", "interruptions"}
        assert described["instructions"] == WRITTEN
        assert permit["callerSha256"] == hashlib.sha256(caller["caller"].encode()).hexdigest()
        assert permit["actorId"] == "evaluation-voice-caller"
        assert "callerSha256" not in json.loads(allegro["permit"])
        for message in (caller, allegro):
            claims = json.loads(message["permit"])
            assert claims["mode"] == "speech" and claims["origin"] == "simulated_caller"
            assert "recording" not in claims
        # Neither words, sound nor the instructions reach a log, a span or an audit record.
        (span,) = telemetry.spans
        noted = caplog.text + span.to_json() + json.dumps(list(calls.audit.documents.values()))
        assert "evaluation.caller_try" in noted and "simulatedCaller" in noted
        assert format(span.context.trace_id, "032x") in caplog.text
        said = (PRIVATE, WRITTEN, "Ordered", "Thanks", "synthetic-workload-token")
        heard = (start for pcm in calls.voices.allegro.received for start in written(pcm))
        for private in (*said, *written(LOUD), *heard):
            assert private not in noted

    play(scenario)


class Judged(Calls, Bench):
    """Calls of a run that are judged after it."""


def test_a_call_of_a_run_is_judged_from_its_stretches_and_its_words_stay_out_of_the_logs(caplog):
    caplog.set_level(logging.DEBUG)
    again = f"{PRIVATE} card comes on Monday."

    async def scenario():
        calls = Judged(
            [("go_on", "Marigold"), ("go_on", "Tulip"), ("goal_reached", "Thanks")],
            [stops_when_interrupted(again), stops_when_interrupted(again), "Goodbye"],
        )
        calls.runtime.origins = {"simulated_caller", "quality_run"}
        await calls.add_voice(
            persona=CALLER["persona"] | {"interruptions": "Often"},
            judges=[await calls.add_judge(1, TURN_TAKING_JUDGE)],
        )
        telemetry = Telemetry("management", "local")
        with telemetry.span("http.request"):
            await calls.service.start(EDITOR, calls=True)
            async with calls.working(), calls.scoring():
                await calls.judged()
        assert calls.item() == ("finished", None) and calls.asked == []
        (result,) = await calls.judging.results(EDITOR, 1, 0)
        assert (result.outcome, result.turn) == ("fail", 2)
        assert "whole sentence again" in result.reason
        said = await calls.store.messages(1, 0)
        assert [one.text for one in said].count(again) == 2
        assert all(one.stretches for one in said)
        # The field holds only times and numbers.
        (stretch, *_) = calls.records.documents["run-1", "run-1-item-0-message-0"]["stretches"]
        assert stretch.keys() == {"startedAt", "stoppedAt", "words"} and stretch["words"] == 0

        noted = caplog.text + json.dumps(list(calls.audit.documents.values()))
        noted += "".join(span.to_json() for span in telemetry.spans)
        assert telemetry.spans and calls.audit.documents and "evaluation" in caplog.text
        for private in (PRIVATE, WRITTEN, "Marigold", "Tulip", "Thanks", *written(LOUD)):
            assert private not in noted and private not in result.reason

    play(scenario)


def test_end_call_cuts_a_speaking_side_at_once_also_from_another_instance():
    async def scenario():
        async def long(allegro):
            await allegro.say("Long", 120)

        for elsewhere in (False, True):
            calls = Calls([("go_on", "Tell me")], [long])
            await calls.add_voice()
            async with calls.working():
                await calls.start()
                await calls.until(lambda calls=calls: calls.voices.allegro.played > 500)
                loop = asyncio.get_running_loop()
                begun = loop.time()
                if elsewhere:
                    other = Tries()
                    other.records, other.store = calls.records, calls.store
                    other.service = calls.service
                    async with other.working():
                        await other.tries.end(EDITOR, 1)
                else:
                    await calls.tries.end(EDITOR, 1)
                await asyncio.sleep(3)
                found = await calls.over()
                for session in calls.voices.sessions:
                    assert session.closed_at - begun < 2
                    assert session.controls[-1]["type"] == "stop"
                assert found.result == "cancelled"
                assert [said.text for said in found.messages] == ["Hello", "Tell me"]

    play(scenario)


async def an_error(calls):
    calls.voices.allegro.put("error", code="internal_error")


async def end_call(calls):
    await refused(calls.tries.end(EDITOR, 1), "unavailable")


async def a_new_live_version(calls):
    calls.live = {"id": "made-up-next-revision", "revisionNumber": 5}


@pytest.mark.parametrize("follows", [an_error, end_call, a_new_live_version])
def test_the_first_reason_stays_the_result_while_the_last_parts_are_stored(follows):
    async def scenario():
        calls = Calls()
        await calls.add_voice(minutes=1, turns=50)
        async with calls.working():
            await calls.start()
            talk = calls.tries._held[1].talk
            await calls.until(lambda: talk.left < 10)
            calls.records.failing = True
            await calls.until(lambda: talk.left <= 0)
            await follows(calls)
            await asyncio.sleep(5)
            # The storage still doesn't answer, but other calls can use the places.
            assert calls.stored()["state"] == "active"
            assert len(calls.service.places._free) == 3
            calls.records.failing = False
            found = await calls.over()
            assert found.result == "minute_limit"
            texts = [said.text for said in found.messages]
            assert texts == ["Hello", *["More", "An answer"] * 50][: len(texts)]
            assert (found.ended_at - found.messages[-1].stopped_at).total_seconds() < 2
            assert 60 <= (found.ended_at - found.started_at).total_seconds() <= 64

    play(scenario)


def test_a_call_takes_two_of_the_three_places_and_gives_both_back():
    async def scenario():
        calls = Calls([("gave_up", "")] * 2)
        calls.runtime.origins = {"quality_run", "simulated_caller"}
        await calls.add_voice()
        async with calls.working():
            # Two cases of a dataset run leave one place.
            await calls.started(items=2)
            await calls.until(lambda: len(calls.service.places._free) == 1)
            await refused(calls.start(), "busy")
            assert calls.voices.sessions == []
            await calls.until(lambda: len(calls.service.places._free) == 3)
            number = await calls.start()
            assert len(calls.service.places._free) == 1
            other = await calls.add_caller(digit=6, channel="voice")
            await refused(calls.tries.start(EDITOR, other, 1), "busy")
            assert (await calls.over(number)).result == "gave_up"

    play(scenario)


@pytest.mark.parametrize("side", ["caller", "allegro"])
@pytest.mark.parametrize(
    ("refusal", "code"), [("capacity_unavailable", "busy"), ("forbidden", "unavailable")]
)
def test_a_full_runtime_or_a_refused_side_starts_nothing(side, refusal, code):
    async def scenario():
        calls = Calls()
        calls.voices.refusals[side] = refusal
        await calls.add_voice()
        async with calls.working():
            await refused(calls.start(), code)
            await asyncio.sleep(1)
            assert await calls.last() is None
            assert len(calls.service.places._free) == 3
            assert len(calls.voices.sessions) == (1 if side == "caller" else 2)
            assert all(session.closed_at is not None for session in calls.voices.sessions)

    play(scenario)


@pytest.mark.parametrize(
    ("status", "code"),
    [(401, "unavailable"), (403, "unavailable"), (404, "unavailable"), (503, "busy")],
)
def test_a_refused_connection_is_not_a_full_runtime(status, code):
    async def scenario():
        async def connect(url, **options):
            raise InvalidStatus(Response(status, "", Headers()))

        calls = Calls()
        calls.voices.connect = connect
        await calls.add_voice()
        async with calls.working():
            await refused(calls.start(), code)
            assert calls.stored()["items"][0]["state"] == "failed"
            assert len(calls.service.places._free) == 3

    play(scenario)


@pytest.mark.parametrize("moment", ["between the two sides", "console stops"])
def test_a_cancel_closes_every_connection(moment):
    async def scenario():
        calls = Calls()
        await calls.add_voice()
        async with calls.working():
            starting = asyncio.create_task(calls.start())
            if moment == "console stops":
                await starting
            else:
                await calls.until(lambda: calls.voices.sessions)
                await calls.tries.end(EDITOR, 1)
                await refused(starting, "unavailable")
        await asyncio.sleep(1)
        assert len(calls.voices.sessions) == (2 if moment == "console stops" else 1)
        assert all(session.closed_at is not None for session in calls.voices.sessions)
        assert len(calls.service.places._free) == 3

    play(scenario)


def test_testers_only_read_a_call_and_others_are_refused():
    async def scenario():
        calls = Calls()
        await calls.add_voice()
        async with calls.working():
            for actor in (TESTER, NOBODY):
                await refused(calls.tries.start(actor, CALLER_ID, 1), "forbidden")
            await calls.start()
            for actor in (TESTER, NOBODY):
                await refused(calls.tries.end(actor, 1), "forbidden")
            await refused(calls.tries.conversation(NOBODY, 1), "forbidden")
            assert (await calls.tries.conversation(TESTER, 1)).result == "running"

    play(scenario)


def test_the_calls_of_a_run_follow_its_texts_one_at_a_time_and_keep_their_times():
    async def scenario():
        calls = Calls([("goal_reached", "Thanks")] * 2)
        await calls.begun(texts=[1, 2, 3])
        full = calls.runtime
        # The first two greetings find a full runtime, so their conversations are put back.
        full.answer = lambda sent: FULL if len(full.requests) <= 2 else None
        connect, before = calls.voices.connect, []

        async def connected(url, **options):
            before.append((calls.items(), calls.free()))
            return await connect(url, **options)

        calls.voices.connect = connected
        async with calls.working():
            assert await calls.ended() == ("finished", None)
            assert calls.free() == 3
        items = calls.run()["items"]
        assert [item.get("channel") for item in items] == [None] * 3 + ["voice"] * 2
        assert [item["ending"] for item in items] == ["turn_limit"] * 3 + ["goal_reached"] * 2
        assert all(state != "waiting" for found, _ in before for state, _ in found[:3])
        assert all(free <= 1 for _, free in before) and len(before) == 4
        assert max(item["startedAt"] for item in items[:3]) < items[3]["startedAt"]
        assert items[3]["endedAt"] <= items[4]["startedAt"]
        said = await calls.service.store.messages(1, 3)
        assert [(one.turn, one.text) for one in said] == [(0, "Hello"), (1, "Thanks")]
        times = [moment for one in said for moment in (one.started_at, one.stopped_at)]
        assert None not in times and times == sorted(times)
        permits = [json.loads(session.start["permit"]) for session in calls.voices.sessions]
        assert {(permit["mode"], permit["origin"]) for permit in permits} == {
            ("speech", "simulated_caller")
        }

    play(scenario)


@pytest.mark.parametrize("storage", ["slow", "paused"])
def test_a_call_of_a_run_that_reaches_its_minutes_in_an_answer_keeps_result_and_parts(storage):
    async def scenario():
        calls = Calls([("go_on", "Tell me")], [long])
        await calls.add_voice(minutes=1)
        calls.runtime.origins = {"simulated_caller"}
        calls.store.add_message = slowly(calls.store.add_message)
        await calls.service.start(EDITOR, calls=True)
        async with calls.working():
            await calls.speaking()
            if storage == "paused":
                await asyncio.sleep(30)
                calls.records.failing = True
                await asyncio.sleep(40)
                # The storage still doesn't answer, but other calls can use the places.
                assert calls.free() == 3
                assert all(session.closed_at for session in calls.voices.sessions)
                calls.records.failing = False
            assert await calls.ended() == ("finished", None)
        found = calls.run()["items"][0]
        assert (calls.item(), found["ending"]) == (("finished", None), "minute_limit")
        said = await calls.store.messages(1, 0)
        assert [one.text for one in said] == ["Hello", "Tell me", "Long"]

    play(scenario)


def test_a_call_of_a_run_waits_for_a_try():
    async def scenario():
        calls = Calls([("gave_up", "")] * 2)
        await calls.add_voice()
        async with calls.working():
            await calls.start()
            await calls.begun(voices=0)
            await asyncio.sleep(1)
            assert calls.item(number=2) == ("waiting", None) and len(calls.voices.sessions) == 2
            assert await calls.ended(2) == ("finished", None)
            assert calls.stored()["endedAt"] <= calls.run(2)["items"][0]["startedAt"]
            assert calls.free() == 3

    play(scenario)


@pytest.mark.parametrize("problem", ["full", "absent"])
def test_a_call_that_finds_no_runtime_waits_and_is_made_once(problem):
    async def scenario():
        calls = Calls([("gave_up", "")])
        if problem == "full":
            calls.voices.refusals["allegro"] = "capacity_unavailable"
        else:
            calls.broken(*[OSError()] * 3)
        await calls.begun(voices=1)
        async with calls.working():
            await asyncio.sleep(12)
            assert calls.item() == ("waiting", None)
            calls.voices.refusals.clear()
            before = len(calls.voices.sessions)
            assert await calls.ended() == ("finished", None)
            assert calls.item() == ("finished", None)
            assert len(calls.voices.sessions) == before + 2 and calls.free() == 3

    play(scenario)


@pytest.mark.parametrize(
    ("problem", "reason"),
    [("refused", "refused"), ("lost", "conversation_broke"), ("unexpected", "interrupted")],
)
def test_a_failed_call_is_not_repeated_and_the_run_goes_on(problem, reason, caplog):
    async def scenario():
        calls = Calls([("go_on", "Tell me"), ("gave_up", "")], [long])
        if problem == "refused":
            calls.voices.refusals["caller"] = "forbidden"
        elif problem == "unexpected":
            calls.broken(RuntimeError(PRIVATE))
        await calls.begun()
        async with calls.working():
            if problem == "lost":
                await calls.speaking()
                calls.voices.allegro.waiting.put_nowait(ConnectionClosedError(None, None))
            else:
                calls.voices.lines.pop(0)
                await calls.until(lambda: calls.item()[0] == "failed")
                calls.voices.refusals.clear()
            assert await calls.ended() == ("finished", None)
        assert calls.items() == [("failed", reason), ("finished", None)]
        assert calls.free() == 3 and PRIVATE not in caplog.text

    play(scenario)


@pytest.mark.parametrize(
    "moment", ["connecting", "in a sentence", "between two calls", "slow storage", "elsewhere"]
)
def test_cancel_run_ends_its_call_within_two_seconds_and_no_other_begins(moment):
    async def scenario():
        first = ("gave_up", "") if moment == "between two calls" else ("go_on", "Tell me")
        calls = Calls([first], [long])
        await calls.begun()

        def slow():
            for name in ("run", "change"):
                setattr(calls.store, name, slowly(getattr(calls.store, name)))

        async with calls.working():
            if moment == "connecting":
                await calls.until(lambda: calls.voices.sessions)
            elif moment == "between two calls":
                # The next call is stored as running just before the cancel.
                slow()
                await calls.until(lambda: calls.item()[0] == "finished")
            else:
                await calls.speaking()
            if moment == "slow storage":
                slow()
            begun = asyncio.get_running_loop().time()
            other = beside(calls) if moment == "elsewhere" else calls
            await other.service.cancel(EDITOR, 1)
            assert await calls.ended() == ("cancelled", None)
            assert all(session.closed_at - begun < 2 for session in calls.voices.sessions)
            await asyncio.sleep(120)
        assert len(calls.voices.sessions) <= 2, "only the first call had its two sides"
        first = "finished" if moment == "between two calls" else "cancelled"
        assert calls.items() == [(first, None), ("cancelled", None)]
        assert calls.free() == 3

    play(scenario)


def slowly(work):
    async def slow(*args, **options):
        await asyncio.sleep(3)
        return await work(*args, **options)

    return slow


@pytest.mark.parametrize("storage", ["fails", "hangs"])
def test_a_cancel_that_is_not_stored_fails_the_call_and_the_run_goes_on(storage):
    async def scenario():
        calls = Calls([("go_on", "Tell me")] * 2, [long])
        await calls.begun()
        change = calls.store.change

        async def broken(*_):
            if storage == "hangs":
                await asyncio.sleep(3600)
            raise EvaluationRefused("unavailable")

        async with calls.working():
            await calls.speaking()
            calls.store.change = broken
            with pytest.raises((EvaluationRefused, TimeoutError)):
                async with asyncio.timeout(10):
                    await calls.service.cancel(EDITOR, 1)
            assert calls.item() == ("running", None)
            calls.store.change = change
            await calls.speaking(call=2)
            assert calls.items() == [("failed", "interrupted"), ("running", None)]
            await calls.service.cancel(EDITOR, 1)
            assert await calls.ended() == ("cancelled", None)
        assert calls.items() == [("failed", "interrupted"), ("cancelled", None)]
        assert calls.free() == 3

    play(scenario)


def test_only_an_editor_who_may_read_the_run_ends_its_call(monkeypatch):
    async def scenario():
        calls = Calls([("go_on", "Tell me")], [long])
        await calls.begun(voices=1)
        async with calls.working():
            await calls.speaking()
            await refused(calls.service.cancel(TESTER, 1), "forbidden")
            with monkeypatch.context() as patch:
                patch.setattr(calls.service, "readable", lambda actor, run: False)
                await refused(calls.service.cancel(EDITOR, 1), "not_found")
            await asyncio.sleep(5)
            assert calls.item() == ("running", None)

    play(scenario)


def test_another_live_version_ends_the_call_as_cancelled():
    async def scenario():
        calls = Calls([("go_on", "Tell me")], [long])
        await calls.begun()
        async with calls.working():
            await calls.speaking()
            calls.live = {"id": "made-up-other-revision", "revisionNumber": 5}
            assert await calls.ended() == ("stopped", "revision_changed")
        assert calls.items() == [("cancelled", None)] * 2 and len(calls.voices.sessions) == 2

    play(scenario)


def test_a_call_uses_the_version_of_its_caller_from_the_start_of_the_run():
    async def scenario():
        calls = Calls([("gave_up", "")])
        await calls.begun(voices=1)
        await calls.add_voice(digit=40, number=2, archived=True, instructions="Changed")
        async with calls.working():
            assert await calls.ended() == ("finished", None)
        described = json.loads(calls.voices.caller.start["caller"])
        assert described["instructions"] == WRITTEN

    play(scenario)


def test_a_second_instance_fails_the_call_and_the_first_one_stores_nothing_more():
    async def scenario():
        calls = Calls([("go_on", "Tell me"), ("gave_up", "")], [long])
        await calls.begun()
        async with calls.working():
            await calls.speaking()
            begun, stored = asyncio.get_running_loop().time(), await calls.store.messages(1, 0)
            async with beside(calls).working():
                await calls.until(lambda: calls.item()[0] == "failed")
                assert await calls.ended() == ("finished", None)
            assert calls.voices.sessions[1].closed_at - begun < 2
        assert calls.item() == ("failed", "interrupted")
        assert await calls.store.messages(1, 0) == stored
        items = calls.run()["items"]
        assert items[0]["endedAt"] <= items[1]["startedAt"]

    play(scenario)


def test_at_most_twenty_callers_can_be_called():
    async def scenario():
        calls = Calls()
        await calls.begun(voices=20)
        assert len(calls.run()["items"]) == 20
        await calls.add_voice(digit=60)
        await refused(calls.service.start(EDITOR, calls=True), "limit_reached")

    play(scenario)
