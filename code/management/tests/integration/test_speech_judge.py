"""How the agent sounds in the calls of a run, judged with a stand-in for the runtime's model."""

import asyncio
import json
import logging
import struct
import weakref
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from websockets.exceptions import ConnectionClosedError

from management_app.adapters.judge_client import JudgeClient
from management_app.models import evaluation_runs as stored_runs
from management_app.models.evaluation import parse
from management_app.models.evaluation_runs import JudgeRef
from management_app.services import agent_sound, evaluation_runs, run_figures
from management_app.services.agent_sound import AgentSound
from management_app.services.judging import Judging, JudgingTask
from tests.evaluation_double import JUDGE_ID, PRIVATE, SPEECH_JUDGE
from tests.integration.test_evaluation_runs import EDITOR, play
from tests.integration.test_judging import BUSY, REVISION, UNUSABLE, refusal
from tests.integration.test_voice_calls import Calls, beside, long
from tests.voice_double import written

REASON = "The voice is clear and warm."
SCORE = {"outcome": "score", "score": 4, "turn": 1, "reason": REASON, "model": "made-up-audio"}
TWO_TURNS = (("go_on", "A card"), ("goal_reached", "Thanks"))


class Listened(Calls):
    """Calls with their judging, and a stand-in for the runtime that listens."""

    def __init__(self, lines=TWO_TURNS, answers=("An answer",)):
        super().__init__(lines, answers)
        self.heard, self.replies = [], []
        client = JudgeClient(
            origin="runtime.example",
            audience="made-up-audience",
            credential=SimpleNamespace(
                get_token=AsyncMock(return_value=SimpleNamespace(token="synthetic-token"))
            ),
            permits=SimpleNamespace(sign_hash=lambda digest, **who: json.dumps(who)),
            transport=httpx.MockTransport(self.listen),
        )

        async def revision(_):
            return REVISION

        self.judging = Judging(self.service, client, revision, parse)

    async def listen(self, request):
        assert request.url.path == "/v1/evaluation/listen"
        assert int(request.headers["Content-Length"]) == len(request.content)
        assert "Transfer-Encoding" not in request.headers
        head, _, pcm = request.content.partition(b"\n")
        self.heard.append((json.loads(head), json.loads(request.headers["X-Listen-Permit"]), pcm))
        await asyncio.sleep(2)
        reply = self.replies.pop(0) if len(self.replies) > 1 else (self.replies or [SCORE])[0]
        return reply if isinstance(reply, httpx.Response) else httpx.Response(200, json=reply)

    @asynccontextmanager
    async def working(self):
        async with super().working():
            task = asyncio.create_task(JudgingTask(self.judging).run())
            try:
                yield
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def judged(self):
        """The results of the only conversation, once the run has all of them."""
        await self.add_judge(1, SPEECH_JUDGE)
        await self.begun(voices=1)
        async with self.working():
            await self.until(lambda: self.run().get("judgedAt"))
        assert self.items() == [("finished", None)]
        assert self.service.sounds._waiting == {}
        return await self.store.results(1, 0)


def test_the_model_hears_only_the_agent_and_its_score_is_stored(caplog):
    caplog.set_level(logging.DEBUG)

    async def scenario():
        said = (("go_on", f"{PRIVATE} A card"), ("goal_reached", "Thanks"))
        calls = Listened(said, [f"{PRIVATE} An answer"])
        (result,) = await calls.judged()
        assert (result.outcome, result.score, result.reason) == ("score", 4, REASON)
        assert result.model == "made-up-audio" and result.judge.id == JUDGE_ID
        ((head, permit, pcm),) = calls.heard
        assert head == {"rubric": SPEECH_JUDGE["rubric"], "turns": 1}
        assert permit["purpose"] == "listen" and permit["conversation_id"]
        samples = struct.unpack(f"<{len(pcm) // 2}h", pcm)
        # Both sides speak for two seconds. A mix of them would have four.
        loud = sum(sample > 2000 for sample in samples) / 16_000
        assert loud == pytest.approx(2, abs=0.1) and len(samples) > 4 * 16_000
        noted = caplog.text + json.dumps(list(calls.audit.documents.values()))
        for private in (REASON, SPEECH_JUDGE["rubric"], PRIVATE):
            assert private not in noted
        # What was said is only in the transcript, and the sound is nowhere.
        kept = [(row["recordType"], json.dumps(row)) for row in calls.records.documents.values()]
        kinds = {kind for kind, _ in kept}
        assert {"evaluation-run-v1", "evaluation-result-v1"} < kinds
        assert {kind for kind, text in kept if PRIVATE in text} == {"evaluation-message-v1"}
        # From every third sample on, base64 looks like that of the whole sound.
        first = next(at for at, sample in enumerate(samples) if sample > 2000)
        everything = noted + "".join(text for _, text in kept)
        for form in written(pcm[2 * (first + -first % 3) :]):
            assert form not in everything and json.dumps(form)[1:-1] not in everything

    play(scenario)


@pytest.mark.parametrize(
    ("problem", "replies", "found", "asked"),
    [
        ("long", [], ("not_applicable", "call_too_long"), 0),
        ("silent", [], ("not_applicable", "agent_silent"), 0),
        ("fourth", [], ("error", "sound_gone"), 0),
        # The ten minutes count from the end of the call, also while its last parts are stored.
        ("slow storage", [], ("error", "sound_gone"), 0),
        (None, [UNUSABLE, SCORE | {"score": 9}], ("error", "no_usable_answer"), 2),
        (None, [UNUSABLE, BUSY, BUSY, SCORE], ("score", None), 4),
        (None, [httpx.Response(403, json={})], ("error", "refused"), 1),
        # The model refuses for good.
        (None, [refusal(502, "refused")], ("error", "refused"), 1),
        # Asked again until the sound is gone after ten minutes.
        (None, [BUSY], ("error", "sound_gone"), None),
    ],
)
def test_what_a_call_gets_without_a_usable_score(problem, replies, found, asked, monkeypatch):
    if problem == "long":
        monkeypatch.setattr(agent_sound, "LIMIT", 32_000)
    if problem == "fourth":
        monkeypatch.setattr(agent_sound, "WAITING_CALLS", 0)

    async def scenario():
        calls = Listened([("gave_up", "")] if problem == "silent" else [("goal_reached", "Bye")])
        if problem == "silent":
            calls.voices.greeting = None
        if problem == "slow storage":
            add_message = calls.store.add_message

            async def slowly(message):
                await asyncio.sleep(11 * 60 if message.position else 0)
                return await add_message(message)

            calls.store.add_message = slowly
        calls.replies = replies
        (result,) = await calls.judged()
        assert (result.outcome, result.cause) == found
        assert len(calls.heard) == asked if asked is not None else len(calls.heard) > 5

    play(scenario)


@pytest.mark.parametrize("replies", [[SCORE], [BUSY]])
def test_a_scored_run_with_this_judge_keeps_its_response_time(replies, monkeypatch):
    for module in (run_figures, stored_runs):
        monkeypatch.setattr(module, "MIN_VOICE_TURNS", 1)

    async def scenario():
        calls = Listened()
        calls.replies = replies
        await calls.add_judge(1, SPEECH_JUDGE)
        calls.runtime.origins = {"quality_run"}
        await calls.add_voice()
        await calls.service.start(EDITOR, calls=True, purpose="quality")
        async with calls.working():
            await calls.until(lambda: calls.run().get("judgedAt"))
        assert len(await calls.store.results(1, 0)) == 1
        # This judge never decides, so without another one there is no pass rate. The runtime of
        # this test sends no times, so the only answer has none.
        none = {"count": 0}
        answers = {"handover": none, "direct": none, "untimed": 1, "estimated": 0}
        figures = {"passRate": None, "responseMs": 500, "voiceTurns": 1, "answers": answers}
        assert calls.run()["figures"] == figures

    play(scenario)


def test_a_text_conversation_is_not_applicable():
    async def scenario():
        calls = Listened()
        await calls.add_judge(1, SPEECH_JUDGE)
        await calls.begun(texts=[1], voices=0)
        async with calls.working():
            await calls.ended()
        run, _ = await calls.store.run(1)
        talk = await calls.judging.conversation(run, run.items[0])
        result = await calls.judging.score(
            run, run.items[0], talk, JudgeRef(id=JUDGE_ID, version=1)
        )
        assert (result.outcome, result.cause) == ("not_applicable", "channel")
        assert calls.heard == []

    play(scenario)


@pytest.mark.parametrize(("status", "part"), [(True, True), (False, False), (OSError(), True)])
def test_without_a_speech_model_the_judge_is_not_part_of_the_run(status, part):
    async def scenario():
        calls = Listened()
        calls.service._has_speech_model = AsyncMock(side_effect=[status] * 9)
        results = await calls.judged()
        assert len(results) == len(calls.heard) == part
        # The page says before the start that this call can't decide anything.
        _, (planned,), _ = await calls.service.callers()
        assert planned.unjudged and len(planned.entry.judges) == part

    play(scenario)


def test_an_expired_sound_is_gone_while_its_judge_waits_to_ask_again():
    class Sound(bytearray):
        """A bytearray that can be watched."""

    async def scenario():
        calls = Listened()
        calls.replies = [BUSY]
        await calls.add_judge(1, SPEECH_JUDGE)
        await calls.begun(voices=1)
        waiting = calls.service.sounds._waiting
        async with calls.working():
            await calls.until(lambda: waiting)
            waiting[1, 0].sound = Sound(waiting[1, 0].sound)
            sound = weakref.ref(waiting[1, 0].sound)
            await calls.until(lambda: not waiting)
            # Its judge hasn't noticed yet, because it waits for its next try.
            assert len(calls.heard) > 5 and await calls.store.results(1, 0) == []
            assert sound() is None
            await calls.until(lambda: calls.run().get("judgedAt"))
        (result,) = await calls.store.results(1, 0)
        assert (result.outcome, result.cause) == ("error", "sound_gone")

    play(scenario)


def test_a_call_that_ends_at_its_time_limit_is_still_scored():
    async def scenario():
        calls = Listened([("go_on", "Tell me")], [long])
        await calls.add_judge(1, SPEECH_JUDGE)
        await calls.add_voice(minutes=1)
        calls.runtime.origins = {"simulated_caller"}
        await calls.service.start(EDITOR, calls=True)
        async with calls.working():
            await calls.until(lambda: calls.run().get("judgedAt"))
        assert calls.run()["items"][0]["ending"] == "minute_limit"
        assert [result.score for result in await calls.store.results(1, 0)] == [4]

    play(scenario)


@pytest.mark.parametrize(
    ("call", "recorded"),
    [("no such judge", 0), ("try", 0), ("broken", 1), ("cancelled", 1), ("cancelled elsewhere", 1)],
)
def test_a_call_that_no_judge_hears_keeps_no_sound(call, recorded, monkeypatch):
    made = []

    def recording():
        made.append(AgentSound())
        return made[-1]

    monkeypatch.setattr(evaluation_runs, "AgentSound", recording)

    async def scenario():
        calls, storage = Listened(answers=[long]), asyncio.Event()
        add_message = calls.store.add_message

        async def slowly(message):
            if message.position:
                await storage.wait()
            return await add_message(message)

        calls.store.add_message = slowly
        if call != "no such judge":
            await calls.add_judge(1, SPEECH_JUDGE)
        if call == "try":
            await calls.add_voice()
        else:
            await calls.begun(voices=1)
        async with Calls.working(calls):
            if call == "try":
                await calls.start()
            await calls.speaking()
            if call == "broken":
                calls.voices.allegro.waiting.put_nowait(ConnectionClosedError(None, None))
            elif call == "cancelled":
                await calls.service.cancel(EDITOR, 1)
            elif call == "cancelled elsewhere":
                await beside(calls).service.cancel(EDITOR, 1)
            # The call is over, and its last part isn't stored yet.
            await calls.until(lambda: calls.free() == 3)
            assert [len(sound.pcm) for sound in made] == [0] * recorded
            assert calls.service.sounds._waiting == {}
            storage.set()
            await (calls.over() if call == "try" else calls.ended())
        assert (len(made), calls.service.sounds._waiting) == (recorded, {})

    play(scenario)
