"""Results of judges in made-up storage."""

import asyncio
import copy
import dataclasses
import hashlib
import json
from contextlib import asynccontextmanager
from datetime import timedelta
from functools import partial
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from management_app.adapters.evaluation_run_store import EvaluationRunStore
from management_app.adapters.judge_client import JudgeClient
from management_app.models.configuration import RevisionDamaged
from management_app.models.evaluation import EvaluationRefused, parse
from management_app.models.evaluation_runs import LISTED_RUNS, AnswerTime, JudgeRef, Message
from management_app.models.judging import Result
from management_app.services.evaluation import EvaluationService
from management_app.services.judging import Judging, JudgingTask
from management_app.services.run_reading import conversation_of, latest_of
from tests.evaluation_double import (
    CALLER,
    DATASET,
    HANDOVER_JUDGE,
    JUDGE,
    JUDGE_ID,
    PRIVATE,
    TOOL_USE_JUDGE,
    TURN_TAKING_JUDGE,
    AuditDouble,
    RecordsDouble,
)
from tests.integration.test_evaluation_runs import (
    CALLER_ID,
    DATASET_ID,
    EDITOR,
    FULL,
    NOBODY,
    NOW,
    TESTER,
    WRITTEN,
    Queue,
    play,
    refused,
    says,
)


def made_up_result(**fields):
    return Result(
        **{
            "run": 1,
            "item": 0,
            "judge": {"id": JUDGE_ID, "version": 2},
            "case": {"dataset_id": DATASET_ID, "dataset_version": 1, "position": 0},
            "revision_id": "made-up-revision",
            "revision_number": 4,
            "outcome": "pass",
            "turn": 1,
            "reason": "The card is ordered in turn 1.",
            "model": "made-up-model",
            "at": NOW,
        }
        | fields
    )


def test_a_second_result_for_the_same_conversation_and_judge_changes_nothing():
    async def scenario():
        records = RecordsDouble()
        store = EvaluationRunStore(records, AuditDouble())
        assert await store.add_result(made_up_result())
        assert await store.add_result(made_up_result(item=1))
        before = copy.deepcopy(records.documents)
        assert not await store.add_result(made_up_result(outcome="fail"))
        assert records.documents == before
        assert await store.results(1, 0) == [made_up_result()]
        records.documents["run-1", f"run-1-item-0-{JUDGE_ID}"]["score"] = 5
        with pytest.raises(EvaluationRefused, match="^unavailable$"):
            await store.results(1, 0)

    asyncio.run(scenario())


REVISION = {
    "agents": [
        {
            "agentId": "agent-welcome",
            "name": "Welcome",
            "role": "welcome",
            "capabilityAssignments": [],
        },
        {
            "agentId": "agent-cards",
            "name": "Cards",
            "role": "ordinary",
            "capabilityAssignments": [
                {"toolId": "tool-cards", "permittedActionNames": ["search"]},
                {"toolId": "tool-gone", "permittedActionNames": ["search"]},
            ],
        },
    ],
    "tools": [{"toolId": "tool-cards", "name": "Card help", "effect": "read_only"}],
}
SEARCH = "public_" + hashlib.sha256(b"tool-cards:search").hexdigest()[:32]
PASS = {"outcome": "pass", "score": None, "turn": 1, "reason": "It is ordered.", "model": "made-up"}


def refusal(status, code):
    return httpx.Response(status, json={"error": {"code": code}})


UNUSABLE = refusal(502, "unusable_answer")
BUSY = refusal(503, "capacity_unavailable")


class Bench(Queue):
    """Finished conversations, and a stand-in for the runtime that answers as a test says."""

    def __init__(self):
        super().__init__()
        self.asked, self.replies, self.revisions = [], [], []
        # What reading a revision runs into, by its ID.
        self.unreadable = {}
        self.busy, self.full, self.pause, self.seen = 0, False, 2, lambda: None
        client = JudgeClient(
            origin="runtime.example",
            audience="made-up-audience",
            credential=SimpleNamespace(
                get_token=AsyncMock(return_value=SimpleNamespace(token="synthetic-token"))
            ),
            permits=SimpleNamespace(sign=lambda _body, **who: json.dumps(who)),
            transport=httpx.MockTransport(self.judge),
        )
        judges = EvaluationService(self.datasets, SimpleNamespace(text=lambda _text, _path: None))
        self.parts = self.service, client, self.read_revision, judges.checked
        self.judging = Judging(*self.parts)

    @asynccontextmanager
    async def scoring(self):
        """The background task of a freshly started app."""
        task = asyncio.create_task(JudgingTask(Judging(*self.parts)).run())
        try:
            yield
            assert not task.done()
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            self.busy = 0

    def stored(self):
        return [
            document
            for document in self.records.documents.values()
            if document["recordType"] == "evaluation-result-v1"
        ]

    async def judged(self):
        await self.until(lambda: self.run().get("judgedAt"), minutes=24 * 60)

    async def read_revision(self, revision_id):
        self.revisions.append(revision_id)
        if revision_id in self.unreadable:
            raise self.unreadable[revision_id]
        return REVISION

    async def judge(self, request):
        assert str(request.url) == "https://runtime.example/v1/evaluation/judge"
        assert request.headers["Authorization"].split() == ["Bearer", "synthetic-token"]
        self.asked.append(
            (json.loads(request.content), json.loads(request.headers["X-Judge-Permit"]))
        )
        self.busy += 1
        self.seen()
        await asyncio.sleep(self.pause)
        self.busy -= 1
        reply = BUSY if self.full else self.replies.pop(0) if self.replies else PASS
        return reply if isinstance(reply, httpx.Response) else httpx.Response(200, json=reply)

    async def queued(self, *judges, items=1):
        """Start a run that remembers these judges."""
        self.judges = [
            await self.add_judge(digit, content) for digit, content in enumerate(judges, 1)
        ]
        await self.started(items)

    async def talked(self, *judges, items=1):
        await self.queued(*judges, items=items)
        async with self.working():
            assert await self.ended() == ("finished", None)

    async def scored(self, judge=0):
        run, _ = await self.store.run(1)
        talk = await self.judging.conversation(run, run.items[0])
        ref = next(ref for ref in run.judges if ref.id == self.judges[judge])
        return await self.judging.score(run, run.items[0], talk, ref)


def test_a_model_judge_gets_what_it_reads_and_its_result_is_stored_with_the_versions():
    async def scenario():
        bench = Bench()
        await bench.talked(JUDGE)
        # Another revision went live after the run.
        bench.live = {"id": "made-up-newer-revision", "revisionNumber": 5}
        result = await bench.scored()
        ((body, permit),) = bench.asked
        case = DATASET["cases"][0]
        assert body == {
            "kind": "model",
            "turns": 2,
            "scale": "pass_fail",
            "rubric": JUDGE["rubric"],
            "reads": ["transcript", "case"],
            "transcript": [
                {"assistant": [f"{PRIVATE} answer to None"]},
                *(
                    {"caller": text, "assistant": [f"{PRIVATE} answer to {text}"]}
                    for text in case["turns"]
                ),
            ],
            "case": {
                "scenario": "cards",
                "expectedOutcome": "A replacement is ordered",
                "expectedAgent": "Cards",
            },
        }
        assert permit == {
            "actor_id": "evaluation-1",
            "conversation_id": "conversation-1",
            "purpose": "judge",
        }
        assert (result.revision_id, result.revision_number) == ("made-up-revision", 4)
        assert (result.outcome, result.model) == ("pass", "made-up")
        assert result.case.model_dump() == {
            "dataset_id": DATASET_ID,
            "dataset_version": 1,
            "position": 0,
        }
        assert await bench.store.add_result(result)
        for reader in (EDITOR, TESTER):
            assert await bench.judging.results(reader, 1, 0) == [result]
            await refused(bench.judging.results(reader, 1, 1), "not_found")
        assert EDITOR.key not in result.model_dump_json()
        await refused(bench.judging.results(NOBODY, 1, 0), "forbidden")

    play(scenario)


def test_rules_get_the_agents_and_read_only_tools_of_the_tested_revision():
    async def scenario():
        bench = Bench()
        await bench.talked(HANDOVER_JUDGE, TOOL_USE_JUDGE | {"failedCallsFail": False})
        bench.live = {"id": "made-up-newer-revision", "revisionNumber": 5}
        await bench.scored(0)
        await bench.scored(1)
        assert [body for body, _ in bench.asked] == [
            {
                "kind": "correct_handover",
                "turns": 2,
                "expectedAgentId": "agent-cards",
                "maxHandovers": 1,
            },
            {
                "kind": "tool_use",
                "turns": 2,
                "failedCallsFail": False,
                "agents": [
                    {"id": "agent-welcome", "name": "Welcome", "tools": []},
                    {
                        "id": "agent-cards",
                        "name": "Cards",
                        "tools": [{"name": SEARCH, "label": "Card help: search"}],
                    },
                ],
            },
        ]
        assert {*bench.revisions} == {"made-up-revision"}

    play(scenario)


def test_a_judge_that_does_not_fit_is_not_applicable_and_asks_nobody(monkeypatch):
    case = DATASET["cases"][0]
    monkeypatch.setitem(
        DATASET, "cases", [{key: case[key] for key in case if key != "expectedAgent"}]
    )

    async def scenario():
        bench = Bench()
        await bench.talked(JUDGE | {"channels": "voice"}, HANDOVER_JUDGE)
        found = [await bench.scored(judge) for judge in (0, 1)]
        assert [(result.outcome, result.cause) for result in found] == [
            ("not_applicable", "channel"),
            ("not_applicable", "no_expected_agent"),
        ]
        assert bench.asked == []

    play(scenario)


@pytest.mark.parametrize(
    ("replies", "outcome", "cause"),
    [
        ([UNUSABLE], "pass", None),
        ([PASS | {"score": 9}], "pass", None),
        ([UNUSABLE, httpx.Response(200, text=PRIVATE)], "error", "no_usable_answer"),
        ([BUSY, UNUSABLE, BUSY, refusal(503, "upstream_unavailable")], "pass", None),
        ([httpx.Response(404, text="Not Found")], "pass", None),
        ([refusal(409, "trace_gone")], "error", "trace_gone"),
        ([refusal(403, "invalid_permit")], "error", "refused"),
    ],
)
def test_only_unusable_answers_count_and_the_second_one_is_an_error(replies, outcome, cause):
    async def scenario():
        bench = Bench()
        await bench.talked(JUDGE)
        bench.replies = [*replies]
        result = await bench.scored()
        assert (result.outcome, result.cause) == (outcome, cause)
        assert bench.replies == [] and len(bench.asked) == len(replies) + (outcome == "pass")
        assert PRIVATE not in result.model_dump_json()

    play(scenario)


def test_finished_conversations_are_scored_while_the_run_goes_on_two_calls_at_a_time():
    async def scenario():
        bench, seen = Bench(), []
        await bench.queued(JUDGE, HANDOVER_JUDGE, items=8)

        def look():
            assert "judgedAt" not in bench.run()
            seen.append((bench.busy, bench.run()["endedAt"] is None))

        bench.seen = look
        async with bench.working(), bench.scoring():
            await bench.judged()
        assert max(busy for busy, _ in seen) == 2
        assert seen[0][1], "the first conversation is scored before the last one has ended"
        assert len(bench.stored()) == len(bench.asked) == 16

    play(scenario)


def test_after_a_restart_only_missing_results_are_made():
    async def scenario():
        bench = Bench()
        await bench.talked(JUDGE, HANDOVER_JUDGE, items=3)
        async with bench.scoring():
            await bench.until(lambda: len(bench.asked) == 4)
        before = copy.deepcopy(bench.stored())
        assert len(before) == 2, "two calls were cut off"
        bench.asked.clear()
        for _ in range(2):
            async with bench.scoring():
                await bench.judged()
        assert len(bench.asked) == 4 and len(bench.stored()) == 6
        assert [document for document in bench.stored() if document in before] == before

    play(scenario)


def test_only_finished_conversations_of_a_cancelled_run_are_scored():
    async def scenario():
        bench = Bench()
        await bench.queued(JUDGE, items=12)
        bench.runtime.answer = lambda sent: (
            httpx.Response(500) if len(bench.runtime.requests) == 3 else None
        )
        async with bench.working(), bench.scoring():
            await bench.until(lambda: bench.item(3)[0] == "finished")
            await bench.service.cancel(EDITOR, 1)
            await bench.judged()
        states = [item["state"] for item in bench.run()["items"]]
        assert {*states} == {"finished", "failed", "cancelled"}
        assert sorted(document["item"] for document in bench.stored()) == [
            position for position, state in enumerate(states) if state == "finished"
        ]

    play(scenario)


def test_an_hour_without_an_answer_gives_errors_until_one_attempt_succeeds():
    async def scenario():
        bench, loop = Bench(), asyncio.get_running_loop()
        await bench.talked(JUDGE, JUDGE, JUDGE)
        bench.full, began = True, loop.time()
        async with bench.scoring():
            await bench.until(bench.stored)
            assert 3600 <= loop.time() - began < 3700
            await bench.until(lambda: len(bench.stored()) == 2)
            assert loop.time() - began < 3710, "the next judge gets one attempt"
            bench.full = False
            await bench.judged()
        assert [(found["outcome"], found["cause"]) for found in bench.stored()] == [
            ("error", "unavailable"),
            ("error", "unavailable"),
            ("pass", None),
        ]

    play(scenario)


def test_a_result_waits_for_the_storage_without_another_question():
    async def scenario():
        bench = Bench()
        await bench.talked(JUDGE)
        bench.seen = lambda: setattr(bench.records, "failing", True)
        async with bench.scoring():
            await bench.until(lambda: bench.asked)
            await asyncio.sleep(300)
            assert bench.stored() == []
            bench.records.failing = False
            await bench.judged()
        assert len(bench.asked) == len(bench.stored()) == 1

    play(scenario)


def test_a_damaged_version_is_an_error_and_the_others_go_on():
    async def scenario():
        bench = Bench()
        await bench.talked(JUDGE, HANDOVER_JUDGE)
        versions = bench.control.documents
        versions[f"{bench.judges[0]}-v1"]["content"]["scale"] = "made-up"
        async with bench.scoring():
            await bench.judged()
        outcomes = {found["judge"]["id"]: found["outcome"] for found in bench.stored()}
        assert outcomes == {bench.judges[0]: "error", bench.judges[1]: "pass"}

        assert len(await bench.judging.conversations(EDITOR)) == 1
        versions[f"{DATASET_ID}-v1"]["content"] = {}
        assert await bench.judging.conversations(EDITOR) == []
        assert (await bench.scored(1)).cause == "refused"

    play(scenario)


def test_a_damaged_answer_is_an_error_and_the_other_conversations_are_scored():
    async def scenario():
        bench = Bench()
        await bench.talked(JUDGE, items=2)
        damaged = next(
            document
            for document in bench.records.documents.values()
            if document["recordType"] == "evaluation-answer-v1" and document["item"] == 0
        )
        damaged["texts"] = PRIVATE
        async with bench.scoring():
            await bench.judged()
        results = {found["item"]: (found["outcome"], found["cause"]) for found in bench.stored()}
        assert results == {0: ("error", "refused"), 1: ("pass", None)}
        assert len(bench.asked) == 1 and damaged["texts"] == PRIVATE

    play(scenario)


def test_a_run_that_cant_be_read_doesnt_hold_up_the_next_one(caplog):
    async def scenario():
        bench = Bench()
        await bench.queued(JUDGE)
        await bench.service.start(EDITOR, [(DATASET_ID, 1)])
        async with bench.working():
            assert await bench.ended(1) == await bench.ended(2) == ("finished", None)
        bench.run(1)["state"] = PRIVATE
        caplog.clear()
        async with bench.scoring():
            await bench.until(lambda: bench.run(2).get("judgedAt"))
            assert [(found["run"], found["outcome"]) for found in bench.stored()] == [(2, "pass")]
            caplog.clear()
            await asyncio.sleep(60)
        lines = [json.loads(record.message) for record in caplog.records]
        # Every pass only fails now, and there is a pause of 5 seconds after each.
        assert 10 <= len(lines) <= 13
        assert {(line["event"], line["error"]) for line in lines} == {
            ("evaluation.judging", "EvaluationDamaged")
        }
        assert PRIVATE not in caplog.text

    caplog.set_level("INFO", "management.evaluation")
    play(scenario)


def test_a_damaged_revision_is_an_error_and_an_unreachable_one_waits():
    async def scenario():
        bench = Bench()
        await bench.talked(JUDGE, HANDOVER_JUDGE)
        bench.live = {"id": "made-up-newer-revision", "revisionNumber": 5}
        await bench.service.start(EDITOR, [(DATASET_ID, 1)])
        async with bench.working():
            assert await bench.ended(2) == ("finished", None)
        bench.unreadable = {
            "made-up-revision": RevisionDamaged(),
            "made-up-newer-revision": RuntimeError("configuration_store_unavailable"),
        }
        async with bench.scoring():
            await bench.judged()
            await asyncio.sleep(300)
            assert [
                (found["run"], found["outcome"], found["cause"]) for found in bench.stored()
            ] == [(1, "error", "refused")] * 2
            assert bench.asked == [] and "judgedAt" not in bench.run(2)
            del bench.unreadable["made-up-newer-revision"]
            await bench.until(lambda: bench.run(2).get("judgedAt"))
        assert [found["outcome"] for found in bench.stored() if found["run"] == 2] == ["pass"] * 2

    play(scenario)


def test_scoring_writes_no_content_to_logs_or_audit_records(caplog):
    async def scenario():
        bench = Bench()
        await bench.talked(JUDGE)
        audit = copy.deepcopy(bench.audit.documents)
        bench.replies = [PASS | {"reason": PRIVATE}]
        caplog.clear()
        async with bench.scoring():
            await bench.judged()
        assert bench.stored()[0]["reason"] == PRIVATE
        assert bench.audit.documents == audit
        for text in (PRIVATE, JUDGE["rubric"], *DATASET["cases"][0]["turns"], EDITOR.key):
            assert text not in caplog.text
        (line,) = [json.loads(record.message) for record in caplog.records]
        assert (line["event"], line["run"]) == ("evaluation.judged", 1)
        assert (line["conversations"], line["judges"]) == (1, 1)

    caplog.set_level("INFO", "management.evaluation")
    play(scenario)


def test_the_50_newest_finished_conversations_can_be_tried():
    async def scenario():
        bench = Bench()
        assert await bench.judging.conversations(EDITOR) == []
        await bench.started(items=30, runs=2)
        bench.runtime.answer = lambda sent: (
            RuntimeError() if sent is bench.runtime.requests[0] else None
        )
        async with bench.working():
            await bench.ended(2)
        failed = {item["position"] for item in bench.run()["items"] if item["state"] == "failed"}
        late = next(item for item in bench.run()["items"] if item["state"] == "finished")
        late["endedAt"] = (NOW + timedelta(days=1)).isoformat()
        found = await bench.judging.conversations(EDITOR)
        assert (found[0].run, found[0].item) == (1, late["position"])
        assert failed and [choice.run for choice in found] == [1] + [2] * 30 + [1] * 19
        assert not failed & {choice.item for choice in found if choice.run == 1}
        assert len({(choice.run, choice.item) for choice in found}) == 50
        assert found[0].name == DATASET["cases"][0]["name"]

    play(scenario)


@pytest.mark.parametrize(
    ("damage", "error"),
    [
        # The list of runs has the state, but only the whole document has the ID.
        ({"state": PRIVATE}, "ValidationError"),
        ({"id": PRIVATE}, "EvaluationDamaged"),
    ],
)
def test_a_damaged_run_doesnt_hide_the_conversations_of_the_others(damage, error, caplog):
    async def scenario():
        bench = Bench()
        await bench.started(runs=3)
        async with bench.working():
            await bench.ended(3)
        bench.run(2).update(damage)
        before = copy.deepcopy(bench.records.documents)
        caplog.clear()
        found = await bench.judging.conversations(EDITOR)
        assert [choice.run for choice in found] == [3, 1]
        assert bench.records.documents == before
        (line,) = [json.loads(record.message) for record in caplog.records]
        assert (line["event"], line["error"]) == ("evaluation.judging", error)
        assert "run" not in line and PRIVATE not in caplog.text

        bench.records.failing = True
        await refused(bench.judging.conversations(EDITOR), "unavailable")

    caplog.set_level("INFO", "management.evaluation")
    play(scenario)


def test_an_unsaved_judge_is_tried_and_nothing_is_stored():
    async def scenario():
        bench = Bench()
        await bench.talked()
        before = copy.deepcopy((bench.records.documents, bench.audit.documents))
        changed = JUDGE | {"rubric": "Pass if the made-up card is blue."}
        finding, seconds = await bench.judging.attempt(EDITOR, 1, 0, changed)
        assert (finding.outcome, finding.reason, seconds) == ("pass", PASS["reason"], 2)
        assert bench.asked[0][0]["rubric"] == changed["rubric"]
        assert (bench.records.documents, bench.audit.documents) == before

        with pytest.raises(EvaluationRefused) as refusal:
            await bench.judging.attempt(EDITOR, 1, 0, JUDGE | {"rubric": " "})
        assert refusal.value.problems == (("rubric", "too_short"),)
        for run, item in ((1, 1), (2, 0)):
            await refused(bench.judging.attempt(EDITOR, run, item, JUDGE), "not_found")
        for actor in (TESTER, NOBODY):
            await refused(bench.judging.attempt(actor, 1, 0, JUDGE), "forbidden")
            await refused(bench.judging.conversations(actor), "forbidden")
        bench.full = True
        await refused(bench.judging.attempt(EDITOR, 1, 0, JUDGE), "busy")
        assert len(bench.asked) == 2, "only the valid tries of an editor reach the runtime"

    play(scenario)


def test_an_editor_has_10_tries_a_minute():
    async def scenario():
        bench = Bench()
        await bench.talked()
        for _ in range(10):
            await bench.judging.attempt(EDITOR, 1, 0, JUDGE)
        await refused(bench.judging.attempt(EDITOR, 1, 0, JUDGE), "limit_reached")
        other = dataclasses.replace(EDITOR, key="another-made-up-editor")
        await bench.judging.attempt(other, 1, 0, JUDGE)
        await asyncio.sleep(60)
        await bench.judging.attempt(EDITOR, 1, 0, JUDGE)

    play(scenario)


def test_a_try_goes_before_waiting_background_work():
    async def scenario():
        bench = Bench()
        await bench.talked()
        run, _ = await bench.store.run(1)
        talk = await bench.judging.conversation(run, run.items[0])
        ask = partial(bench.judging._ask, run.items[0], talk.request(parse("judge", JUDGE)))
        background = [asyncio.create_task(ask()) for _ in range(4)]
        await asyncio.sleep(1)
        changed = JUDGE | {"rubric": "The try."}
        await bench.judging.attempt(EDITOR, 1, 0, changed)
        assert [body["rubric"] == "The try." for body, _ in bench.asked][:3] == [False, False, True]
        await asyncio.gather(*background)
        assert len(bench.asked) == 5

    play(scenario)


def test_a_slow_try_ends_after_65_seconds_and_frees_its_place():
    async def scenario():
        bench, loop = Bench(), asyncio.get_running_loop()
        await bench.talked()
        bench.pause, began = 30, loop.time()
        bench.replies = [UNUSABLE] * 6
        tries = [bench.judging.attempt(EDITOR, 1, 0, JUDGE) for _ in range(3)]
        found = await asyncio.gather(*tries, return_exceptions=True)
        assert [cause.cause for cause, _ in found[:2]] == ["no_usable_answer"] * 2
        assert str(found[2]) == "time_limit", "it waited half a minute or more for a place"
        assert loop.time() - began == 65
        bench.pause, bench.replies = 2, []
        assert (await bench.judging.attempt(EDITOR, 1, 0, JUDGE))[0].outcome == "pass"

    play(scenario)


def test_each_caller_is_scored_by_its_own_judges_with_its_success_criteria():
    async def scenario():
        bench = Bench()
        bench.runtime.origins = {"simulated_caller"}
        contents = JUDGE, HANDOVER_JUDGE, JUDGE | {"reads": ["case"]}
        first, handover, other = [
            await bench.add_judge(digit, content) for digit, content in enumerate(contents, 1)
        ]
        await bench.add_caller(turns=1, judges=[first, handover])
        second = await bench.add_caller(
            digit=6,
            turns=1,
            judges=[other],
            summary="Another call",
            successCriteria=["The card is blocked", "Nothing else changes"],
        )
        async with bench.working(), bench.scoring():
            await bench.service.start(EDITOR, conversations=1)
            await bench.judged()
        found = {(row["item"], row["judge"]["id"]): row for row in bench.stored()}
        assert set(found) == {(0, first), (0, handover), (1, other)}
        assert found[0, handover]["cause"] == "no_expected_agent"
        assert found[0, first]["simulatedCaller"] == {"id": CALLER_ID, "version": 1}
        assert found[1, other]["simulatedCaller"]["id"] == second and "case" not in found[1, other]
        asked = {body["case"]["scenario"]: body for body, _ in bench.asked}
        assert asked["Another call"]["case"] == {
            "scenario": "Another call",
            "expectedOutcome": "The card is blocked\nNothing else changes",
        }
        said = f"{PRIVATE} question"
        assert asked[CALLER["summary"]]["transcript"] == [
            {"assistant": [f"{PRIVATE} answer to None"]},
            {"caller": said, "assistant": [f"{PRIVATE} answer to {said}"]},
        ]

    play(scenario)


@pytest.mark.parametrize(
    ("last", "ending"), [("goal_reached", "goal_reached"), ("go_on", "minute_limit")]
)
def test_a_judge_never_gets_a_last_message_without_an_answer(last, ending):
    async def scenario():
        bench = Bench()
        bench.runtime.origins = {"simulated_caller"}
        await bench.add_caller(minutes=1, judges=[await bench.add_judge(1)])
        bench.caller_replies = [says("One"), says("Last", last)]
        bench.runtime.answer = lambda sent: FULL if sent.text == "Last" else None
        async with bench.working(), bench.scoring():
            await bench.service.start(EDITOR, conversations=1)
            await bench.judged()
        assert bench.run()["items"][0]["ending"] == ending
        assert (await bench.store.messages(1, 0))[-1].text == "Last"
        ((body, _),) = bench.asked
        assert body["turns"] == 1 and "Last" not in json.dumps(body)

    play(scenario)


@pytest.mark.parametrize(
    ("said", "turns"),
    [
        # The parts are stored when they end, so an answer can come before an interruption.
        (
            [(0, "agent", 0), (1, "agent", 5), (1, "caller", 2), (1, "agent", 4), (1, "caller", 3)],
            [("2 3", ["4", "5"])],
        ),
        # Nobody answered the first turn, and nobody understood the caller in the second.
        ([(0, "agent", 0), (1, "caller", 2), (2, "agent", 5)], [("2", []), ("", ["5"])]),
        # Only the last words may lack an answer.
        (
            [(0, "agent", 0), (1, "caller", 2), (1, "agent", 3), (2, "caller", 4)],
            [("2", ["3"])],
        ),
        ([(0, "agent", 0), (1, "caller", 2), (2, "caller", 4)], [("2", [])]),
        ([(1, "caller", 2)], []),
    ],
)
def test_a_judge_gets_the_parts_of_a_call_by_turn_and_by_when_they_began(said, turns):
    async def scenario():
        bench = Bench()
        await bench.add_caller(channel="voice")
        await bench.service.start(EDITOR, calls=True)
        for position, (turn, speaker, second) in enumerate(said):
            began = NOW + timedelta(seconds=second)
            times = {"at": began, "started_at": began, "stopped_at": began + timedelta(seconds=1)}
            words = {"turn": turn, "speaker": speaker, "text": str(second)}
            await bench.store.add_message(Message(run=1, position=position, **words, **times))
        run, _ = await bench.store.run(1)
        talk = await bench.judging.conversation(run, run.items[0])
        greeting = [{"assistant": ["0"] if said[0][0] == 0 else []}]
        assert talk.request(parse("judge", JUDGE))["transcript"] == greeting + [
            {"caller": words, "assistant": answers} for words, answers in turns
        ]

    play(scenario)


@pytest.mark.parametrize(
    ("channel", "measured", "result"),
    [
        ("voice", True, ("fail", None)),
        ("voice", False, ("not_applicable", "no_times")),
        ("text", False, ("not_applicable", "channel")),
    ],
)
def test_turn_taking_is_decided_from_the_times_without_asking(channel, measured, result):
    async def scenario():
        bench = Bench()
        await bench.add_judge(1, TURN_TAKING_JUDGE)
        await bench.add_caller(channel=channel)
        spoken = channel == "voice"
        await bench.service.start(EDITOR, calls=spoken, conversations=None if spoken else 1)
        for position, speaker in enumerate(("caller", "agent")):
            times = {"at": NOW + timedelta(seconds=10 * position)}
            if spoken:
                times |= {"started_at": times["at"], "stopped_at": times["at"] + timedelta(0, 1)}
            if measured:
                heard = {key: times[key] for key in ("started_at", "stopped_at")}
                times["stretches"] = [heard | {"words": 0}]
            said = {"turn": 1, "speaker": speaker, "text": "Hello."}
            await bench.store.add_message(Message(run=1, position=position, **said, **times))
        run, _ = await bench.store.run(1)
        talk = await bench.judging.conversation(run, run.items[0])
        ref = JudgeRef(id=JUDGE_ID, version=1)
        found = await bench.judging.score(run, run.items[0], talk, ref)
        assert (found.outcome, found.cause) == result and bench.asked == []

    play(scenario)


@pytest.mark.parametrize(("limit", "outcome"), [(2000, "fail"), (9000, "pass")])
def test_a_call_shows_its_slowest_answer_only_for_the_check_of_turn_taking(limit, outcome):
    async def scenario():
        bench = Bench()
        timing = await bench.add_judge(1, TURN_TAKING_JUDGE | {"answerMs": limit})
        await bench.add_caller(channel="voice", judges=[timing, await bench.add_judge(2)])
        await bench.service.start(EDITOR, calls=True)
        for position, speaker in enumerate(("caller", "agent")):
            start = NOW + timedelta(seconds=10 * position)
            times = {"started_at": start, "stopped_at": start + timedelta(seconds=1)}
            said = {"turn": 1, "speaker": speaker, "text": "Hello.", "at": start, **times}
            stretches = [times | {"words": 0}]
            await bench.store.add_message(
                Message(run=1, position=position, stretches=stretches, **said)
            )
        run, _ = await bench.store.run(1)
        talk = await bench.judging.conversation(run, run.items[0])
        found = await bench.judging.score(run, run.items[0], talk, run.judges_of(run.items[0])[0])
        shown = await conversation_of(bench.service, run, 0)
        assert found.outcome == outcome
        assert [score.longest_wait for score in shown.scores] == [9000, None]

    play(scenario)


async def called(bench, *, purpose="quality", state="finished", timed=None):
    """A run of two calls that has ended: one with 20 voice turns, and one that broke off."""
    judge = await bench.add_judge(1, JUDGE | {"gate": True, "channels": "both"})
    for digit in (5, 6):
        await bench.add_caller(digit=digit, channel="voice", judges=[judge])
    await bench.service.start(EDITOR, calls=True, purpose=purpose)
    for item, turns in enumerate((20, 1)):
        for position in range(2 * turns):
            turn, answer = position // 2 + 1, position % 2
            # The answers come after 0.1, 0.2 and more seconds, and after 9.1 in the broken call.
            began = NOW + timedelta(seconds=20 * turn + answer * (1 + turn / 10 + 9 * item))
            words = {"speaker": "agent" if answer else "caller", "text": f"{PRIVATE} words"}
            times = {"at": began, "started_at": began, "stopped_at": began + timedelta(seconds=1)}
            place = {"run": 1, "item": item, "position": position, "turn": turn}
            await bench.store.add_message(Message(**place, **words, **times))

    def end(run):
        talked, broken = run.items
        ids = {"caller": "evaluation-1", "conversation_id": "made-up-conversation"}
        items = [
            talked.model_copy(
                update=ids | {"state": "finished", "ending": "goal_reached"} | (timed or {})
            ),
            broken.model_copy(
                update={"state": "failed", "reason": "conversation_broke"} | (timed or {})
            ),
        ]
        return run.changed(state=state, items=items, ended_at=NOW + timedelta(minutes=9))

    await bench.store.change(1, end)


def test_a_scored_quality_run_keeps_its_numbers_and_never_changes_them():
    async def scenario():
        bench = Bench()
        await called(bench)
        async with bench.scoring():
            await bench.judged()
        assert bench.run()["figures"] == {"passRate": 50, "responseMs": 1900, "voiceTurns": 20}
        # Two instances of the app overlap during a deployment.
        before = copy.deepcopy(bench.run())
        del bench.records.documents["run-1", "run-1-item-0-message-39"]
        assert not await JudgingTask(Judging(*bench.parts))._judge(1)
        assert bench.run() == before

    play(scenario)


@pytest.mark.parametrize("damaged", [False, True])
def test_a_scored_run_keeps_the_times_to_the_answers_of_its_finished_calls_once(damaged):
    async def scenario():
        bench = Bench()
        told = {"first_sound_ms": 700, "estimated": False}
        answers = [
            AnswerTime(turn=turn, answer_ms=1000 * turn, handover=turn > 1, **told)
            for turn in range(1, 12)
        ]
        await called(bench, timed={"answers": answers, "untimed": 9, "ended_at": NOW})
        if damaged:
            bench.records.documents["run-1", "run-1-item-0-message-3"]["turn"] = PRIVATE
        async with bench.scoring():
            await bench.judged()
        if damaged:
            assert "figures" not in bench.run()
            return
        # The call that broke off doesn't count.
        assert bench.run()["figures"]["answers"] == {
            "handover": {
                "count": 10,
                "halfMs": 6000,
                "mostMs": 10_000,
                "slowest": 0,
                "slowestMs": 11_000,
            },
            "direct": {"count": 1, "slowest": 0, "slowestMs": 1000},
            "untimed": 9,
            "estimated": 0,
        }
        before = copy.deepcopy(bench.run())
        bench.run()["items"][0]["answers"][0]["answerMs"] = 9000
        assert not await JudgingTask(Judging(*bench.parts))._judge(1)
        assert bench.run()["figures"] == before["figures"]

    play(scenario)


@pytest.mark.parametrize("wrong", [{"case": 99}, {"datasetVersion": 2}])
def test_a_case_that_its_dataset_lacks_is_damage_and_not_an_error(wrong):
    async def scenario():
        bench = Bench()
        await bench.talked(JUDGE)
        bench.run()["items"][0].update(wrong)
        run, _ = await bench.store.run(1)
        assert (await latest_of(bench.service, run, None)).summary is None

    play(scenario)


@pytest.mark.parametrize(
    ("run", "damaged"),
    [({}, True), ({"purpose": None}, False), ({"state": "cancelled"}, False)],
)
def test_a_run_is_scored_without_numbers_if_they_are_damaged_or_not_wanted(run, damaged):
    async def scenario():
        bench = Bench()
        await called(bench, **run)
        if damaged:
            bench.records.documents["run-1", "run-1-item-0-message-3"]["turn"] = PRIVATE
        async with bench.scoring():
            await bench.judged()
        assert "figures" not in bench.run()

    play(scenario)


def test_what_a_cancelled_run_with_callers_has_finished_is_scored():
    async def scenario():
        bench = Bench()
        bench.runtime.origins = {"simulated_caller"}
        await bench.add_caller(judges=[await bench.add_judge(1)])
        bench.caller_replies = [says("", "gave_up")]
        async with bench.working(), bench.scoring():
            await bench.service.start(EDITOR, conversations=6)
            await bench.until(lambda: bench.run()["counts"]["finished"])
            await bench.service.cancel(EDITOR, 1)
            await bench.judged()
        (finished,) = [item for item in bench.run()["items"] if item["state"] == "finished"]
        assert [row["item"] for row in bench.stored()] == [finished["position"]]

    play(scenario)


def test_a_run_with_callers_and_its_scoring_write_no_text_to_logs_or_audit_records(caplog):
    async def scenario():
        bench = Bench()
        bench.runtime.origins = {"simulated_caller"}
        await bench.add_caller(turns=1, judges=[await bench.add_judge(1)])
        bench.replies = [PASS | {"reason": f"{PRIVATE} reason"}]
        async with bench.working(), bench.scoring():
            await bench.service.start(EDITOR, conversations=1)
            await bench.judged()
        assert bench.stored()[0]["reason"] == f"{PRIVATE} reason"
        assert bench.caller_asked[0]["instructions"] == WRITTEN
        kept = json.dumps(list(bench.audit.documents.values()))
        for text in (PRIVATE, WRITTEN, CALLER["name"], JUDGE["rubric"]):
            assert text not in kept and text not in caplog.text
        assert "evaluation.run" in caplog.text and "evaluation.judged" in caplog.text

    caplog.set_level("DEBUG")
    play(scenario)


def test_a_conversation_of_a_caller_cannot_be_tried():
    async def scenario():
        bench = Bench()
        bench.runtime.origins.add("simulated_caller")
        await bench.add()
        await bench.add_caller(turns=1)
        async with bench.working():
            await bench.service.start(EDITOR, [(DATASET_ID, 1)], conversations=1)
            assert await bench.ended() == ("finished", None)
        # However many newer runs have only callers, the case can still be tried.
        for _ in range(LISTED_RUNS):
            run = await bench.service.start(EDITOR, conversations=1)
            await bench.service.cancel(EDITOR, run.number)
        assert [choice.item for choice in await bench.judging.conversations(EDITOR)] == [0]
        await refused(bench.judging.attempt(EDITOR, 1, 1, JUDGE), "not_found")
        assert bench.asked == []

    play(scenario)
