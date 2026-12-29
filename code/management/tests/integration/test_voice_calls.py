"""One spoken call from its start to its stored ending, with a made-up runtime."""

import asyncio
import hashlib
import json
import logging

import pytest
from websockets.datastructures import Headers
from websockets.exceptions import InvalidStatus
from websockets.http11 import Response

from management_app.observability import Telemetry
from tests.evaluation_double import CALLER, PRIVATE
from tests.integration.test_caller_tries import Tries
from tests.integration.test_evaluation_runs import (
    CALLER_ID,
    EDITOR,
    NOBODY,
    TESTER,
    WRITTEN,
    play,
    refused,
)
from tests.voice_double import LOUD, Voices, written


class Calls(Tries):
    def __init__(self, lines=(), answers=("An answer",)):
        super().__init__()
        self.voices = Voices(lines, answers)

    async def add_voice(self, **fields):
        await self.add_caller(channel="voice", **fields)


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
