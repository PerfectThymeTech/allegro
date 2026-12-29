"""Spoken cases for a dataset: all of them in one new version, or none and no clip."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from management_app.adapters.clip_store import ClipStore
from management_app.adapters.speech_client import SpeechClient, SpeechFailed
from management_app.models.evaluation import EvaluationRefused
from management_app.models.evaluation_speech import SpeechChoice
from management_app.services import evaluation_speech
from management_app.services.evaluation import EvaluationService
from management_app.services.evaluation_clips import Clips
from management_app.services.evaluation_runs import EvaluationRuns
from management_app.services.evaluation_speech import EvaluationSpeech
from tests.evaluation_double import DATASET, PRIVATE, BlobsDouble
from tests.integration.test_evaluation_runs import (
    DATASET_ID,
    EDITOR,
    NOBODY,
    NOW,
    TESTER,
    Queue,
    play,
    refused,
)

CHOICE = SpeechChoice(voices=["Coral", "Ash"], accent="Scottish")
WRONG = SpeechFailed("unusable_answer", "fewer_words")
BUSY = SpeechFailed("capacity_unavailable")
AWAY = SpeechFailed("upstream_unavailable")


@pytest.fixture(autouse=True)
def no_threads(monkeypatch):
    """The clock of these tests jumps, so it must not wait for a thread."""

    async def inline(function, *arguments):
        return function(*arguments)

    monkeypatch.setattr(asyncio, "to_thread", inline)


class Speaking(Queue):
    """The queue with a made-up model. `answers` are its next failures, `always` the later ones."""

    def __init__(self):
        super().__init__()
        self.answers, self.always, self.asked = [], None, []
        self.status, self.blobs = {"audio": {"deployment": "made-up"}}, BlobsDouble(now=NOW)
        self.detector = SimpleNamespace(text=lambda text, path: "secret" in text)
        self.clips = Clips(ClipStore(self.blobs), self.datasets, Mock(), clock=self.clock)
        self.evaluation = EvaluationService(
            self.datasets, self.detector, clips=self.clips, clock=self.clock
        )
        self.speech = self.instance(self.service)

    def instance(self, runs=None):
        """The speech of an instance that starts now, with its own lock and the same storage."""
        runs = runs or EvaluationRuns(
            self.datasets, self.store, self.read_active, environment="local", clock=self.clock
        )
        return EvaluationSpeech(
            runs, self.evaluation, self.clips, self, self.fetch_status, self.detector
        )

    async def fetch_status(self):
        return self.status

    async def speak(self, request, *, conversation_id):
        assert conversation_id.startswith("speech-")
        self.asked.append(request)
        await asyncio.sleep(2)
        failure = self.answers.pop(0) if self.answers else self.always
        if failure is not None:
            raise failure
        return bytes(4800)

    async def begin(self, cases=3, **fields):
        await self.add(channels=("text",) * cases)
        return await self.speech.start(EDITOR, (DATASET_ID, 1), CHOICE, **{"total": cases} | fields)

    @property
    def job(self):
        return self.records.documents["runs", "speech-1"]

    async def over(self):
        await self.until(lambda: self.job["settled"], minutes=24 * 60)
        return self.job["state"], self.job["reason"]

    def versions(self):
        return [
            document["content"]["cases"]
            for document in self.control.documents.values()
            if document["recordType"] == "evaluation-version-v1"
        ]

    async def cleaned(self):
        """After the waiting time of the clean-up."""
        await asyncio.sleep(23 * 3600)
        await self.clips.clean()

    def nothing_left(self):
        return len(self.versions()) == 1 and not self.blobs.blobs


@pytest.mark.parametrize("saved_meanwhile", [False, True])
def test_all_cases_come_in_one_version(saved_meanwhile):
    async def scenario():
        speaking = Speaking()
        await speaking.begin()
        if saved_meanwhile:
            await speaking.add(channels=("text",) * 4, number=2)
        async with speaking.working():
            assert await speaking.over() == ("finished", None)
        *_, before, after = speaking.versions()
        assert len(speaking.versions()) == 2 + saved_meanwhile
        assert after[: len(before)] == before
        added = after[len(before) :]
        assert [case["name"] for case in added] == [
            "Lost card · Coral, Scottish",
            "Lost card · Ash, Scottish",
            "Lost card (2) · Coral, Scottish",
        ]
        assert [case["clip"] for case in added] == speaking.job["clips"]
        source = DATASET["cases"][0]
        for case in added:
            assert case | {"name": "Lost card", "channel": "text"} == source | {
                "clip": case["clip"]
            }
        assert speaking.asked[0] == {
            "text": "\n".join(source["turns"]),
            "voice": "coral",
            "speed": "normal",
            "accent": "Scottish",
        }

    play(scenario)


@pytest.mark.parametrize("channels", [("voice",), ("voice", "text", "both")])
def test_only_text_cases_are_eligible_even_when_a_voice_case_has_no_clip(channels):
    async def scenario():
        speaking = Speaking()
        await speaking.add(channels=channels)
        total = len(channels) - 1
        if not total:
            with pytest.raises(EvaluationRefused, match="invalid") as invalid:
                await speaking.speech.start(EDITOR, (DATASET_ID, 1), CHOICE, total=1)
            assert invalid.value.problems == (("cases", "no_cases"),)
            assert not speaking.asked
            return
        await speaking.speech.start(EDITOR, (DATASET_ID, 1), CHOICE, total=total)
        async with speaking.working():
            assert await speaking.over() == ("finished", None)
        assert [request["voice"] for request in speaking.asked] == ["coral", "ash"]
        assert len(speaking.versions()[-1]) == len(channels) + total

    play(scenario)


def test_variants_keep_their_original_and_carry_the_mark():
    async def scenario():
        speaking = Speaking()
        await speaking.add(channels=("text", "audio"))
        choice = SpeechChoice(
            kind="variants",
            voices=["Coral"],
            speeds=["slow", "fast"],
            noises=["Street"],
            per_case=2,
        )
        await speaking.speech.start(EDITOR, (DATASET_ID, 1), choice, total=2)
        async with speaking.working():
            assert await speaking.over() == ("finished", None)
        before, after = speaking.versions()
        assert after[:2] == before
        assert [case["name"].split(" · ")[1] for case in after[2:]] == [
            "Coral, slow, Street",
            "Coral, fast, Street",
        ]
        assert [asked["speed"] for asked in speaking.asked] == ["slow", "fast"]
        for case in after[2:]:
            changed = {name: case[name] for name in ("name", "clip")}
            assert case == before[1] | changed | {"variant": True}
        for blob in speaking.blobs.blobs.values():
            assert any(blob.data[44:]), "the model answers with silence, so this is the noise"

    play(scenario)


@pytest.mark.parametrize(
    ("answers", "always", "result", "calls"),
    [
        ([WRONG], None, ("finished", None, None), 4),
        ([None, WRONG, BUSY, WRONG], None, ("failed", "unusable_answer", "fewer_words"), 4),
        ([None, SpeechFailed("refused")], None, ("failed", "refused", None), 2),
        ([BUSY, BUSY, AWAY, BUSY], None, ("finished", None, None), 7),
        ([None], AWAY, ("failed", "unavailable", None), None),
        ([None], BUSY, ("failed", "time_limit", None), None),
    ],
)
def test_a_wrong_text_is_tried_once_more_and_waiting_is_no_try(answers, always, result, calls):
    async def scenario():
        speaking = Speaking()
        speaking.answers, speaking.always = list(answers), always
        await speaking.begin()
        async with speaking.working():
            await speaking.over()
        job = speaking.job
        assert (job["state"], job["reason"], job.get("difference")) == result
        assert calls in {None, len(speaking.asked)}
        assert speaking.nothing_left() == (job["state"] == "failed")

    play(scenario)


@pytest.mark.parametrize("asked", [0, 1, 2])
def test_a_canceled_job_leaves_nothing_also_while_a_case_is_spoken(asked):
    async def scenario():
        speaking = Speaking()
        await speaking.begin()
        if not asked:
            await speaking.speech.cancel(EDITOR, 1)
        async with speaking.working():
            if asked:
                await speaking.until(lambda: len(speaking.asked) == asked)
                job = await speaking.speech.cancel(EDITOR, 1)
                assert (job.state, len(job.clips)) == ("cancelled", asked - 1)
            assert await speaking.over() == ("cancelled", None)
            await asyncio.sleep(10)
        assert speaking.nothing_left() and len(speaking.asked) == asked

    play(scenario)


def test_a_restart_and_an_archived_dataset_fail_the_job():
    async def scenario():
        speaking = Speaking()
        await speaking.begin()
        async with speaking.working():
            await speaking.until(lambda: len(speaking.asked) == 2)
        speaking.speech = speaking.instance()
        async with speaking.working():
            assert await speaking.over() == ("failed", "interrupted")
        assert speaking.nothing_left()

        speaking = Speaking()
        await speaking.begin()
        await speaking.evaluation.archive(EDITOR, "dataset", DATASET_ID, 1)
        async with speaking.working():
            assert await speaking.over() == ("failed", "archived")
        assert len(speaking.blobs.blobs) == 3, "another instance could still save them"
        await speaking.cleaned()
        assert speaking.nothing_left()

    play(scenario)


@pytest.mark.parametrize("stored", [True, False])
@pytest.mark.parametrize("then", ["goes_on", "cancel", "restart"])
def test_a_save_without_an_answer_gives_one_version_or_none(stored, then):
    async def scenario():
        speaking = Speaking()
        await speaking.begin()
        save, tried = speaking.evaluation.save, []

        async def lost(*arguments):
            tried.append(arguments)
            if stored or len(tried) > 1:
                await save(*arguments)
            if len(tried) == 1:
                raise EvaluationRefused("unavailable")

        speaking.evaluation.save = lost
        async with speaking.working():
            await speaking.until(lambda: tried)
            if then == "cancel":
                await speaking.speech.cancel(EDITOR, 1)
            if then != "restart":
                await speaking.over()
        if then == "restart":
            speaking.speech = speaking.instance()
        async with speaking.working():
            state, _ = await speaking.over()
        ended = {"goes_on": "finished", "cancel": "cancelled", "restart": "failed"}
        assert state == ("finished" if stored else ended[then])
        if state == "finished":
            assert (len(speaking.versions()), len(speaking.blobs.blobs)) == (2, 3)
        else:
            await speaking.cleaned()
            assert speaking.nothing_left()

    play(scenario)


def test_a_cancel_during_the_save_waits_and_changes_nothing():
    async def scenario():
        speaking = Speaking()
        await speaking.begin()
        save, saving = speaking.evaluation.save, asyncio.Event()

        async def slow(*arguments):
            saving.set()
            await asyncio.sleep(5)
            await save(*arguments)

        speaking.evaluation.save = slow
        async with speaking.working():
            await saving.wait()
            assert (await speaking.speech.cancel(EDITOR, 1)).state == "finished"
        assert (len(speaking.versions()), len(speaking.blobs.blobs)) == (2, 3)

    play(scenario)


def test_only_the_worker_that_claims_a_waiting_job_calls_the_model(monkeypatch):
    async def scenario():
        speaking = Speaking()
        await speaking.begin(1)
        other = speaking.instance()
        read = speaking.store.job
        both_read = asyncio.Event()
        reads = 0

        async def read_waiting(number):
            nonlocal reads
            found = await read(number)
            reads += 1
            if reads == 2:
                both_read.set()
            await both_read.wait()
            return found

        monkeypatch.setattr(speaking.store, "job", read_waiting)
        workers = (speaking.speech, other)
        outcomes = await asyncio.gather(*(worker.work() for worker in workers))

        assert outcomes.count(True) == 1
        assert len(speaking.asked) == len(speaking.job["clips"]) == 1
        assert not await workers[outcomes.index(False)].work()
        assert len(speaking.versions()) == 1
        assert await workers[outcomes.index(True)].work()
        assert speaking.job["state"] == "finished"
        assert len(speaking.versions()) == 2

    play(scenario)


def test_a_job_goes_on_if_the_answer_to_its_claim_is_lost(monkeypatch):
    async def scenario():
        speaking = Speaking()
        await speaking.begin(1)
        change = speaking.store.change_job

        async def lost(*arguments):
            await change(*arguments)
            monkeypatch.setattr(speaking.store, "change_job", change)
            raise EvaluationRefused("unavailable")

        monkeypatch.setattr(speaking.store, "change_job", lost)
        async with speaking.working():
            await speaking.until(lambda: speaking.job["state"] == "finished", minutes=5)

    play(scenario)


def test_a_job_whose_instance_is_gone_ends_at_the_time_limit():
    async def scenario():
        speaking = Speaking()
        await speaking.begin()
        assert await speaking.speech.work()
        other = speaking.instance()
        assert not await other.work()
        await asyncio.sleep(evaluation_speech.JOB_TIME.total_seconds())
        assert await other.work()
        assert (speaking.job["state"], speaking.job["reason"]) == ("failed", "time_limit")
        assert len(speaking.asked) == 1
        assert speaking.nothing_left()

    play(scenario)


@pytest.mark.parametrize("queued", [True, False], ids=["queued_it", "did_not_queue_it"])
@pytest.mark.parametrize(
    ("meanwhile", "audited"),
    [
        ("recover", ["start", "finish failed", "finish finished"]),
        ("cancel", ["start", "cancel", "finish finished"]),
        ("work", ["start", "finish finished"]),
    ],
)
def test_a_saved_version_wins_over_what_another_instance_does_meanwhile(meanwhile, audited, queued):
    async def scenario():
        speaking = Speaking()
        await speaking.begin()
        first, second = speaking.speech, speaking.instance()
        saver, other = (first, second) if queued else (second, first)
        for _ in range(3):
            assert await saver.work()
        save, saving = speaking.evaluation.save, asyncio.Event()

        async def slow(*arguments):
            saving.set()
            await asyncio.sleep(5)
            await save(*arguments)

        speaking.evaluation.save = slow
        saved = asyncio.create_task(saver.work())
        await saving.wait()
        await getattr(other, meanwhile)(*((EDITOR, 1) if meanwhile == "cancel" else ()))
        await other.work()
        await saved
        await speaking.cleaned()
        job = speaking.job
        assert (job["state"], job["reason"], job["settled"]) == ("finished", None, True)
        assert job["cancelledBy"] == (EDITOR.key if meanwhile == "cancel" else None)
        assert (len(speaking.versions()), len(speaking.blobs.blobs)) == (2, 3)
        records = speaking.audit.documents.values()
        assert [f"{one['action']} {one.get('state', '')}".strip() for one in records] == audited

    play(scenario)


@pytest.mark.parametrize(
    ("answers", "turns", "asked"), [([], ["One.", "Two.", "Three."], 2), ([WRONG], ["One."], 1)]
)
def test_a_canceled_job_asks_for_no_other_part_and_no_second_try(
    monkeypatch, answers, turns, asked
):
    monkeypatch.setattr(evaluation_speech, "REQUEST_CHARACTERS", 1)
    monkeypatch.setitem(DATASET["cases"][0], "turns", turns)

    async def scenario():
        speaking = Speaking()
        speaking.answers = list(answers)
        await speaking.begin()
        async with speaking.working():
            await speaking.until(lambda: len(speaking.asked) == asked)
            await speaking.speech.cancel(EDITOR, 1)
            await asyncio.sleep(10)
        assert (len(speaking.asked), speaking.job["reason"]) == (asked, None)
        assert speaking.nothing_left()

    play(scenario)


@pytest.mark.parametrize(("parts", "result"), [(3, "finished"), (2, "failed")])
def test_a_case_ends_as_soon_as_its_parts_are_too_long(monkeypatch, parts, result):
    monkeypatch.setattr(evaluation_speech, "REQUEST_CHARACTERS", 1)
    monkeypatch.setattr(evaluation_speech, "CLIP_BYTES", 4800 * parts)
    monkeypatch.setitem(DATASET["cases"][0], "turns", ["One.", "Two.", "Three."])

    async def scenario():
        speaking = Speaking()
        await speaking.begin(1)
        async with speaking.working():
            await speaking.over()
        reason = "too_long" if result == "failed" else None
        assert (speaking.job["state"], speaking.job["reason"]) == (result, reason)
        assert len(speaking.asked) == 3
        assert speaking.nothing_left() == (result == "failed")

    play(scenario)


def test_clips_stay_until_it_is_certain_that_no_version_uses_them():
    async def scenario():
        speaking = Speaking()
        await speaking.begin()
        async with speaking.working():
            await speaking.until(lambda: len(speaking.asked) == 2)
            speaking.control.failing = True
            assert not (await speaking.speech.cancel(EDITOR, 1)).settled
            await asyncio.sleep(10)
            assert speaking.blobs.blobs
            speaking.control.failing = False
            assert await speaking.over() == ("cancelled", None)
        assert len(speaking.blobs.blobs) <= 1, "only the clean-up finds a clip nobody could check"

    play(scenario)


def test_a_start_is_refused_with_a_reason():
    async def scenario():
        speaking = Speaking()
        for actor in (TESTER, NOBODY):
            start = speaking.speech.start(actor, (DATASET_ID, 1), CHOICE, total=1)
            await refused(start, "forbidden")
            await refused(speaking.speech.cancel(actor, 1), "forbidden")

        async def start(channels, choice=CHOICE, more=0):
            speaking.control.documents.clear()
            await speaking.add(channels=channels)
            total = len(channels) + more
            await speaking.speech.start(EDITOR, (DATASET_ID, 1), choice, total=total)

        speaking.status = {}
        await refused(start(("text",)), "unavailable", (("speech", "no_model"),))
        speaking.status = {"audio": {"deployment": "made-up"}}
        await refused(start(("text",), more=1), "conflict")
        await refused(start(("audio",)), "invalid", (("cases", "no_cases"),))
        await refused(start(("text",) * 101), "invalid", (("cases", "too_many"),))
        secret = CHOICE.model_copy(update={"accent": "secret"})
        await refused(start(("text",), secret), "invalid", (("accent", "secret"),))
        await start(("text",))
        await refused(start(("text",)), "conflict", (("job", "open"),))
        assert speaking.job["total"] == 1 and not speaking.asked

    play(scenario)


@pytest.mark.parametrize("always", [None, BUSY])
def test_a_waiting_run_goes_before_the_next_case(always):
    async def scenario():
        speaking = Speaking()
        speaking.always = always
        await speaking.begin()
        async with speaking.working():
            await speaking.until(lambda: speaking.asked)
            await speaking.service.start(EDITOR, [(DATASET_ID, 1)])
            asked = len(speaking.asked)
            assert await speaking.ended(2) == ("finished", None)
            assert len(speaking.asked) <= asked + 1, "at most the case after the run"
            assert speaking.job["state"] == "active"

    play(scenario)


def test_without_a_job_the_storage_is_asked_once_and_runs_still_work(monkeypatch):
    async def scenario():
        speaking = Speaking()
        speaking.status = {}
        look = AsyncMock(side_effect=speaking.store.unsettled_jobs)
        monkeypatch.setattr(speaking.store, "unsettled_jobs", look)
        async with speaking.working():
            await asyncio.sleep(60)
            await speaking.started()
            assert await speaking.ended() == ("finished", None)
            assert (look.await_count, speaking.asked) == (1, [])
            # Another instance starts a job, and this one learns of it from the page.
            speaking.status = {"audio": {"deployment": "made-up"}}
            await speaking.instance().start(EDITOR, (DATASET_ID, 1), CHOICE, total=1)
            await asyncio.sleep(60)
            assert not speaking.asked
            await speaking.speech.last(TESTER, DATASET_ID)
            await speaking.until(lambda: speaking.asked)

    play(scenario)


def test_no_text_or_name_is_logged_or_audited(caplog):
    caplog.set_level("INFO")

    async def scenario():
        for answers in ([WRONG], [WRONG, WRONG], [SpeechFailed(PRIVATE)]):
            speaking = Speaking()
            speaking.answers = answers
            await speaking.begin()
            async with speaking.working():
                await speaking.over()
            records = [
                record
                for record in speaking.audit.documents.values()
                if record["recordType"] == "evaluation-speech-audit-v1"
            ]
            assert [record["action"] for record in records] == ["start", "finish"]
            written = json.dumps(records) + caplog.text
            case = DATASET["cases"][0]
            private = [PRIVATE, EDITOR.name, DATASET["name"], "Scottish", case["name"]]
            for text in [*private, *case["turns"], case["expectedOutcome"]]:
                assert text not in written

    play(scenario)
    assert '"difference": "fewer_words"' in caplog.text


@pytest.mark.parametrize(
    ("status", "content", "expected"),
    [
        (200, b"\1\0" * 5, b"\1\0" * 5),
        (200, b"\1", ("unusable_answer", None)),
        (
            502,
            b'{"error": {"code": "unusable_answer", "difference": "number"}}',
            ("unusable_answer", "number"),
        ),
        (
            502,
            b'{"error": {"code": "unusable_answer", "difference": "made up"}}',
            ("unusable_answer", None),
        ),
        (503, b'{"error": {"code": "capacity_unavailable"}}', ("capacity_unavailable", None)),
        (404, b"[]", ("upstream_unavailable", None)),
        (401, b'{"error": {"code": "invalid_permit"}}', ("refused", None)),
    ],
)
def test_the_client_sends_a_permit_for_speech_and_reads_the_answer(status, content, expected):
    signed = Mock(return_value="made-up-permit")

    def handle(request):
        assert request.url == "https://runtime.example/v1/evaluation/speech"
        assert request.headers["X-Speech-Permit"] == "made-up-permit"
        assert signed.call_args.args == (request.content,)
        assert signed.call_args.kwargs["purpose"] == "speech"
        assert json.loads(request.content) == {"text": "Grüße"}
        return httpx.Response(status, content=content)

    client = SpeechClient(
        origin="runtime.example",
        audience="made-up-audience",
        credential=SimpleNamespace(
            get_token=AsyncMock(return_value=SimpleNamespace(token="synthetic-workload-token"))
        ),
        permits=SimpleNamespace(sign=signed),
        transport=httpx.MockTransport(handle),
    )
    call = client.speak({"text": "Grüße"}, conversation_id="speech-1")
    if isinstance(expected, bytes):
        assert asyncio.run(call) == expected
        return
    with pytest.raises(SpeechFailed) as failed:
        asyncio.run(call)
    assert (failed.value.code, failed.value.difference) == expected
