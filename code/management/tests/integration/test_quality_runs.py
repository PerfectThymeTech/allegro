"""A run of everything on a frozen draft or the live version: its copy, its reader, its limits."""

import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from azure.cosmos.exceptions import CosmosHttpResponseError
from fastapi import FastAPI

from management_app.api import runtime_test_revision
from management_app.models.answer_limits import SUGGESTED
from management_app.models.capabilities import ApprovedCapabilities
from management_app.models.evaluation import EvaluationRefused, parse
from management_app.observability import Telemetry
from management_app.services.caller_runs import CallerRuns
from management_app.services.capability_gateway import CapabilityGateway, GatewayError
from management_app.services.capability_policy import CapabilityPolicy
from management_app.services.evaluation import Actor, EvaluationService
from management_app.services.quality_runs import QualityRuns
from management_app.state.quality import QualityState, banner_of
from tests.contract.test_drafts import command, draft_access, publish
from tests.evaluation_double import DATASET, JUDGE, JUDGE_ID, TOOL_USE_JUDGE
from tests.integration.test_answer_limits import LIMITS, RECORD
from tests.integration.test_caller_tries import ENDS, recorded
from tests.integration.test_evaluation_runs import (
    DATASET_ID,
    EDITOR,
    FULL,
    NOBODY,
    OTHER_ID,
    PRIVATE,
    TESTER,
    play,
    problem,
    refused,
    says,
)
from tests.integration.test_judging import PASS, Bench
from tests.integration.test_test_copies import lab, rename
from tests.integration.test_voice_calls import long, slowly, with_recordings
from tests.unit.test_permission_ordering import attempt
from tests.unit.test_security import security, signing_key
from tests.voice_double import Voices

__all__ = ["draft_access", "lab", "security", "signing_key"]
COLLEAGUE = Actor(key="made-up-second-id", name="Made-up Colleague", editor=True, tester=True)
FAIL = PASS | {"outcome": "fail", "reason": f"{PRIVATE} reason"}
UNREADABLE = problem(503, "configuration_unavailable")


class Board(Bench):
    """The runs of the page on a host with drafts, in which two editors are signed in."""

    def __init__(self, lab):
        self.lab, self.failures = lab, 0
        super().__init__()
        self.runtime.origins = {"quality_run", "simulated_caller"}
        self.cookies = lab.signed_in(0), lab.signed_in(1)
        self.mine, self.theirs = (
            QualityRuns(self.service, lab.choices, lab.digest(cookie)) for cookie in self.cookies
        )
        self.callers = CallerRuns(self.service)

    def clock(self):
        return datetime.fromtimestamp(self.lab.env.clock(), UTC) + timedelta(
            seconds=asyncio.get_running_loop().time()
        )

    async def discard(self, identifier):
        if self.failures:
            self.failures -= 1
            raise RuntimeError(PRIVATE)
        await self.lab.choices.discard(identifier)

    async def filled(self, *, draft=True):
        """A case, a caller and their judge, and a draft of the first editor."""
        judges = [
            await self.add_judge(digit, judge | {"appliesTo": "both"})
            for digit, judge in ((1, JUDGE), (2, TOOL_USE_JUDGE))
        ]
        await self.add()
        await self.add_caller(judges=judges)
        if draft:
            self.lab.save(self.cookies[0], rename("My draft"))

    async def started(self, service=None, actor=EDITOR, **choice):
        service = service or self.mine
        shown = await service.overview(actor)
        return await service.start(
            actor, shown.target, shown.parts.estimate.conversations, **choice
        )

    async def scored(self, number, *replies, **who):
        """Start a run and wait until its judges have given these answers."""
        self.replies = [*replies]
        assert (await self.started(**who)).number == number
        await self.until(lambda: self.run(number).get("judgedAt"))

    async def with_cases(self, channels=("text", "text")):
        """Cases with a judge that can block, and nothing else."""
        await self.add_judge(1, JUDGE | {"gate": True})
        await self.add(channels=channels)


def test_a_run_keeps_its_copy_while_the_draft_and_live_change(lab):
    async def scenario():
        board, read = Board(lab), []
        await board.filled()
        board.voices = Voices([("gave_up", "")])
        await board.add_caller(digit=6, channel="voice")
        await board.started()
        [identifier] = lab.stored()
        assert lab.audit.records[-1].revision_id == identifier

        def seen():
            if len(board.runtime.requests) == 1:
                lab.save(board.cookies[0], rename("Changed later"))
                view = lab.client.get("/draft/v1", headers=board.cookies[0]).json()
                discard = command(view, action="discard", target="all", confirm="all")
                lab.client.put("/draft/v1", headers=board.cookies[0], json=discard)
                board.live = {"id": "made-up-next-revision", "revisionNumber": 5}
            read.append(lab.stored())

        board.runtime.seen = seen
        board.caller_replies = [says("", "goal_reached")]
        async with board.working(), board.scoring():
            assert await board.ended() == ("finished", None)
            assert not lab.stored() and await lab.content.content(identifier) is None
            await board.judged()
        fingerprint = board.run()["draft"]["fingerprint"]
        assert {tuple(sent.revision.values()) for sent in board.runtime.requests} == {
            (identifier, fingerprint)
        }
        # Both sides of the call, which came after the draft and the live version had changed.
        permits = [json.loads(session.start["permit"]) for session in board.voices.sessions]
        assert [permit["revision"] for permit in permits] == [
            {"id": identifier, "fingerprint": fingerprint}
        ] * 2
        assert read == [[identifier]] * len(board.runtime.requests)
        # The judges still know the agents and tools of the copy, and nothing read a revision.
        agents = [body["agents"] for body, _ in board.asked if body["kind"] == "tool_use"]
        assert len(agents) == 2 and board.revisions == []
        assert all("My draft" in {agent["name"] for agent in named} for named in agents)

    play(scenario)


def test_a_caller_turn_reads_the_run_copy_and_uses_the_live_tool_rule(
    lab, capability_graph, validator, monkeypatch
):
    def grant(graph):
        given = graph["agents"][3]["capabilityAssignments"][0] | {"agentId": "agent-beta"}
        graph["agents"][4]["capabilityAssignments"] = [given]

    async def scenario(telemetry):
        board = Board(lab)
        lab.save(board.cookies[0], rename("Confirmed draft"))
        lab.save(board.cookies[0], grant)
        await board.add_caller()
        await board.started()
        lab.save(board.cookies[0], rename("Changed after start"))
        board.caller_replies = [says("Synthetic caller turn"), says("", "goal_reached")]
        calls, reads = [], []

        async def execute(selected, **_):
            calls.append(selected.tool_id)
            return {"name": "Synthetic public result"}

        gateway = CapabilityGateway(
            repository=lab.store,
            policy=CapabilityPolicy(
                reviewed=ApprovedCapabilities.from_reviewed(capability_graph),
                destinations={"fixture-public-endpoint": "https://public.example.invalid/rpc"},
                detector=validator.detector,
            ),
            transport=SimpleNamespace(execute=execute),
            telemetry=telemetry,
            read_pinned=lab.content.pinned,
        )
        app = FastAPI()
        app.include_router(
            runtime_test_revision.create_router(
                revisions=lab.content,
                identity=SimpleNamespace(require_runtime=AsyncMock()),
                telemetry=telemetry,
            )
        )
        turn = board.runtime.handle
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://fixture"
        ) as client:

            async def handle(request):
                body = json.loads(request.content)
                if body.get("text") == "Synthetic caller turn":
                    named = json.loads(body["permit"])["revision"]
                    response = await client.get(f"/v2/runtime/test-revisions/{named['id']}")
                    content = response.raise_for_status().json()
                    assert content["policyHash"] == named["fingerprint"]
                    reads.append(content["agents"][3]["name"])
                    for agent in ("agent-alpha", "agent-beta"):
                        use = attempt(
                            pinnedRevisionId=content["id"],
                            agentId=agent,
                            requestId=f"fixture-{agent}",
                        )
                        if agent == "agent-alpha":
                            await gateway.execute(use, actor_id="runtime-fixture")
                        else:
                            with pytest.raises(GatewayError, match="^capability_not_allowed$"):
                                await gateway.execute(use, actor_id="runtime-fixture")
                return await turn(request)

            monkeypatch.setattr(board.runtime, "handle", handle)
            async with board.working():
                assert await board.ended() == ("finished", None)
        assert board.item()[0] == "finished"
        assert reads == ["Confirmed draft"] and calls == ["tool-public"]

    telemetry = Telemetry("management", "local")
    try:
        play(lambda: scenario(telemetry))
    finally:
        telemetry.close()


def test_the_copy_has_the_content_of_its_run_for_a_day_and_test_lab_refuses_it(lab):
    async def scenario():
        board = Board(lab)
        await board.filled()
        await board.started()
        [identifier] = lab.stored()
        content = await lab.content.content(identifier)
        assert content["policyHash"] == board.run()["draft"]["fingerprint"]
        assert content["agents"][3]["name"] == "My draft"
        assert await lab.copies.mine(lab.digest(board.cookies[0]), identifier) is None
        named = {"kind": "published", "revisionId": identifier}
        assert lab.ticket(board.cookies[0], named).status_code == 422
        lab.env.advance(86399)
        assert await lab.content.content(identifier)
        lab.env.advance(1)
        assert await lab.content.content(identifier) is None

    play(scenario)


@pytest.mark.parametrize(
    ("way", "end"),
    [
        ("finish", ("finished", None)),
        ("deletion fails once", ("finished", None)),
        ("restart", ("finished", None)),
        ("cancel", ("cancelled", None)),
        ("unreadable copy", ("stopped", "no_item_started")),
        ("little time left", ("stopped", "copy_expired")),
    ],
)
def test_the_copy_is_gone_after_every_end(lab, way, end):
    async def scenario():
        board = Board(lab)
        await board.filled()
        await board.started()
        board.failures = way == "deletion fails once"
        if way == "unreadable copy":
            board.runtime.answer = lambda sent: UNREADABLE
        if way == "little time left":
            await asyncio.sleep(24 * 3600 - 599)
        if way == "restart":
            async with board.working():
                await board.until(lambda: board.runtime.requests)
        async with board.working():
            if way == "cancel":
                await board.until(lambda: board.runtime.requests)
                await board.mine.cancel(EDITOR, 1)
            assert await board.ended() == end
        assert not lab.stored()

    play(scenario)


def test_a_running_conversation_that_loses_the_copy_is_an_error(lab):
    async def scenario():
        board = Board(lab)
        await board.filled()
        await board.started()
        board.runtime.answer = lambda sent: UNREADABLE if sent.conversation else None
        async with board.working():
            assert await board.ended() == ("finished", None)
        assert [item["state"] for item in board.run()["items"]] == ["failed", "failed"]

    play(scenario)


def test_a_new_live_version_stops_a_run_on_the_live_version(lab):
    async def scenario():
        board = Board(lab)
        await board.filled(draft=False)
        run = await board.started()
        assert (run.revision_id, run.revision_number) == ("made-up-revision", 4)
        board.live = {"id": "made-up-next-revision", "revisionNumber": 5}
        async with board.working():
            assert await board.ended() == ("stopped", "revision_changed")
        assert (await board.mine.overview(EDITOR)).latest is None

    play(scenario)


def test_a_refused_start_stores_nothing(lab):
    def incomplete(graph):
        graph["communities"][0]["routingDescription"] = ""

    async def scenario():
        board = Board(lab)
        await board.filled()
        target = (await board.mine.overview(EDITOR)).target
        # The colleague has no draft, and no parameter could name this one.
        assert (await board.theirs.overview(COLLEAGUE)).target.kind == "live"
        for service, actor, wanted, total, code in (
            (board.theirs, COLLEAGUE, target, 2, "conflict"),
            (board.mine, EDITOR, replace(target, id="made-up-other-draft"), 2, "conflict"),
            (board.mine, EDITOR, replace(target, number=9), 2, "conflict"),
            (board.mine, EDITOR, target, 3, "conflict"),
            (board.mine, TESTER, target, 2, "forbidden"),
            (board.mine, NOBODY, target, 2, "forbidden"),
        ):
            await refused(service.start(actor, wanted, total), code)
        await refused(board.mine.overview(NOBODY), "forbidden")
        lab.audit.available = False
        await refused(board.mine.start(EDITOR, target, 2), "unavailable")
        lab.audit.available = True
        lab.save(board.cookies[0], incomplete)
        await refused(board.mine.start(EDITOR, target, 2), "conflict")
        target = (await board.mine.overview(EDITOR)).target
        with pytest.raises(EvaluationRefused, match="^invalid$") as error:
            await board.mine.start(EDITOR, target, 2)
        [(field, sentence)] = error.value.problems
        assert field == "draft" and lab.stored() == [] and sentence.endswith(".")
        assert lab.audit.records[-1].reason_code == "test_content_rejected"
        assert not [document for document in board.records.documents if "run-1" in document]

    play(scenario)


@pytest.mark.parametrize("change", ["draft changed", "draft gone", "live"])
def test_a_target_that_isnt_the_one_of_now_starts_nothing(lab, change):
    async def scenario():
        board = Board(lab)
        await board.filled()
        shown = await board.mine.overview(EDITOR)
        if change == "live":
            board.live = {"id": "made-up-next-revision", "revisionNumber": 5}
        elif change == "draft changed":
            lab.save(board.cookies[0], rename("Changed before confirming"))
        else:
            view = lab.client.get("/draft/v1", headers=board.cookies[0]).json()
            discard = command(view, action="discard", target="all", confirm="all")
            lab.client.put("/draft/v1", headers=board.cookies[0], json=discard)
        target = shown.live if change == "live" else shown.draft
        await refused(board.mine.start(EDITOR, target, 2), "conflict")
        assert not lab.stored() and not lab.audit.records
        assert not [document for document in board.records.documents if "run-1" in document]

    play(scenario)


def test_a_draft_replaced_during_the_busy_check_cannot_start(lab, monkeypatch):
    async def scenario():
        board = Board(lab)
        await board.filled()
        target = (await board.mine.overview(EDITOR)).target
        check_busy = board.store.open_long_run

        async def replace_draft():
            view = lab.client.get("/draft/v1", headers=board.cookies[0]).json()
            discard = command(view, action="discard", target="all", confirm="all")
            assert (
                lab.client.put("/draft/v1", headers=board.cookies[0], json=discard).status_code
                == 200
            )
            lab.save(board.cookies[0], rename("Replacement draft"))
            return await check_busy()

        monkeypatch.setattr(board.store, "open_long_run", replace_draft)
        await refused(board.mine.start(EDITOR, target, 2), "conflict")
        assert not lab.stored() and not lab.audit.records

    play(scenario)


def test_polling_does_not_replace_an_open_confirmation(lab, monkeypatch):
    async def scenario():
        board = Board(lab)
        await board.filled()
        state = QualityState(_reflex_internal_init=True)
        state._seen = await board.mine.overview(EDITOR)
        state.act_on_run("start")

        lab.save(board.cookies[0], rename("Changed while confirming"))
        await board.add(OTHER_ID)
        state._seen = await board.mine.overview(EDITOR)
        assert state.start["total"].startswith("2 conversations")

        class Background:
            async def __aenter__(self):
                pass

            async def __aexit__(self, *_):
                pass

            def __getattr__(self, name):
                return getattr(state, name)

            def __setattr__(self, name, value):
                setattr(state, name, value)

        monkeypatch.setattr(
            QualityState, "_service", staticmethod(lambda *_args, **_kw: (EDITOR, board.mine))
        )
        await QualityState.start_run.fn(Background())
        assert not lab.stored() and not lab.audit.records
        assert state.asks_to_start and "has changed" in state.run_refused
        assert state.start["total"].startswith("3 conversations")

    play(scenario)


def test_only_its_owner_knows_a_run_on_a_draft(lab):
    async def scenario():
        board = Board(lab)
        await board.filled()
        await board.started()
        busy = await board.theirs.overview(COLLEAGUE)
        assert (busy.going_on, busy.busy, busy.latest) == (None, "quality", None)
        assert (await board.callers.overview(COLLEAGUE)).quality_goes_on
        assert (await board.mine.overview(EDITOR)).going_on.number == 1
        async with board.working():
            assert await board.ended() == ("finished", None)
        assert (await board.mine.overview(EDITOR)).latest.run.number == 1
        assert (await board.theirs.overview(COLLEAGUE)).latest is None
        former = replace(EDITOR, editor=False, tester=True)
        for actor in (COLLEAGUE, TESTER, former):
            for read in (
                board.service.run(actor, 1),
                board.service.answers(actor, 1, 0),
                board.theirs.conversation(actor, 1, 1),
                board.callers.conversation(actor, 1, 1),
            ):
                await refused(read, "not_found")
            assert await board.service.runs(actor) == []
        for change in (
            board.service.cancel(COLLEAGUE, 1),
            board.theirs.cancel(COLLEAGUE, 1),
            board.callers.cancel(COLLEAGUE, 1),
            board.judging.attempt(COLLEAGUE, 1, 0, JUDGE),
            # The page of simulated callers has no Quality run, not even for its owner.
            board.callers.cancel(EDITOR, 1),
            board.callers.conversation(EDITOR, 1, 1),
        ):
            await refused(change, "not_found")
        assert await board.judging.conversations(COLLEAGUE) == []
        assert [run.number for run in await board.service.runs(EDITOR)] == [1]
        assert (await board.mine.conversation(EDITOR, 1, 1)).messages
        assert await board.service.answers(EDITOR, 1, 0)
        assert (await board.judging.attempt(EDITOR, 1, 0, JUDGE))[0].outcome == "pass"

    play(scenario)


def test_one_long_run_at_a_time_over_both_pages(lab):
    async def scenario():
        board = Board(lab)
        await board.filled()
        lab.save(board.cookies[1], rename("Their draft"))
        # Both have read the page and start at once.
        both = await asyncio.gather(
            board.started(), board.started(board.theirs, COLLEAGUE), return_exceptions=True
        )
        assert sorted(getattr(answer, "code", "") for answer in both) == ["", "conflict"]
        assert len(lab.stored()) == 1
        await refused(board.callers.start(EDITOR, 1, 1), "conflict")
        # Runs of datasets have their own limit.
        await board.service.start(EDITOR, [(DATASET_ID, 1)])
        await board.service.cancel(EDITOR, 1)
        await board.callers.start(EDITOR, 1, 1)
        await refused(board.started(), "conflict")
        assert (await board.mine.overview(EDITOR)).busy == "callers"
        await refused(board.mine.cancel(EDITOR, 3), "not_found")
        await board.callers.cancel(EDITOR, 3)
        await board.started()
        shown = await board.callers.overview(EDITOR)
        assert (shown.latest.run.number, shown.going_on, shown.quality_goes_on) == (3, None, True)

    play(scenario)


def test_what_runs_and_the_limit(lab):
    async def scenario():
        board = Board(lab)
        await refused(board.started(), "invalid", (("run", "empty"),))
        exploratory = DATASET | {"intendedUse": "exploratory"}
        for digit, changes in ((3, {"archived": True}), (4, {"channels": ("audio",)})):
            await board.add(f"dataset-{digit:032x}", **changes)
        content = (await board.datasets.version(f"dataset-{4:032x}", 1)).content
        other = content.model_copy(update={"intended_use": exploratory["intendedUse"]})
        await board.store_item(f"dataset-{5:032x}", "dataset", other, 1, 1, False)
        await board.add(channels=("text",) * 198)
        await board.add_caller(judges=[await board.add_judge(1)])
        await board.add_caller(digit=6, channel="voice")
        shown = await board.mine.overview(EDITOR)
        assert [ref.id for ref in shown.parts.datasets] == [DATASET_ID]
        assert shown.parts.cases == 198
        assert shown.parts.datasets_left_out == [DATASET["name"]]
        assert (len(shown.parts.callers), len(shown.parts.voices)) == (1, 1)
        await board.add(OTHER_ID)
        await refused(board.mine.start(EDITOR, shown.target, 200), "conflict")
        assert (await board.mine.overview(EDITOR)).parts.estimate.conversations == 201
        await refused(board.started(), "limit_reached")
        await board.add(OTHER_ID, number=2, archived=True)
        assert (await board.started()).counts.waiting == 200

    play(scenario)


def test_the_numbers_before_the_start_match_the_calls_of_the_run(lab):
    async def scenario():
        board = Board(lab)
        await board.with_cases(("text",))
        reads = f"judge-{1:032x}"
        traces = await board.add_judge(
            2, TOOL_USE_JUDGE | {"appliesTo": "both", "channels": "both"}
        )
        writes = await board.add_judge(3, JUDGE | {"gate": True, "channels": "text"})
        await board.add_caller(judges=[reads])
        voices = {
            "Anna": [traces],
            "Ben": [traces, reads],
            "Carl": [writes],
            "Dora": [await board.add_judge(4, JUDGE | {"gate": True}, archived=True)],
        }
        for digit, (name, judges) in enumerate(voices.items(), 6):
            await board.add_caller(
                digit=digit, name=name, judges=judges, channel="voice", minutes=digit
            )
        await board.add_caller(digit=20, channel="both")
        parts = (await board.mine.overview(EDITOR)).parts
        assert [caller.entry.name for caller in parts.voices] == [*voices]
        # Of 6, 7, 8 and 9 minutes: each call goes where one ends first, so 6 + 8 and 7 + 9.
        minutes = [parts.call_seconds(at_once) // 60 for at_once in (1, 2)]
        assert (minutes, parts.callers_left_out) == ([30, 16], 1)
        alone = replace(parts, voices=parts.voices[:1])
        assert [alone.call_seconds(at_once) for at_once in (1, 2)] == [360, 360]
        assert parts.unjudged == ["Anna", "Carl", "Dora"]
        # The case and the text caller share three places, the calls go one by one.
        texts = await board.service.estimate(EDITOR, [(DATASET_ID, 1)], conversations=1)
        assert parts.estimate.seconds == texts.seconds + 30 * 60

        async with board.working(), board.scoring():
            run = await board.started(at_once=2)
            assert len(run.items) == parts.estimate.conversations == 6
            assert board.run()["callsAtOnce"] == 2
            await board.judged()
        channels = [item.get("channel") for item in board.run()["items"]]
        assert channels == [None] * 2 + ["voice"] * 4
        summary = (await board.mine.overview(EDITOR)).latest.summary
        assert [talk.standing for talk in summary.conversations] == [
            "passed",
            "passed",
            "no_verdict",
            "passed",
            "no_verdict",
            "no_verdict",
        ]

    play(scenario)


def test_a_run_with_calls_keeps_the_limits_of_its_start(lab, validator):
    async def scenario():
        board = Board(lab)
        await board.add_caller(channel="voice")
        limits = EvaluationService(board.datasets, validator.detector, clock=board.clock)
        await board.started()
        assert board.run()["limits"] == SUGGESTED.model_dump(mode="json", by_alias=True)
        await limits.save_limits(EDITOR, LIMITS, 0)
        assert board.run()["limits"]["version"] == 0
        await board.mine.cancel(EDITOR, 1)
        await board.started()
        await limits.save_limits(EDITOR, LIMITS | {"blocks": False}, 1)
        assert board.run(2)["limits"] == LIMITS | {"version": 1}

    play(scenario)


def test_a_run_with_calls_doesnt_start_without_its_limits(lab, monkeypatch):
    async def scenario():
        board = Board(lab)
        await board.filled()
        read = board.control.read_item

        async def broken(**about):
            if about["item"] == RECORD:
                raise CosmosHttpResponseError(status_code=503, message=PRIVATE)
            return await read(**about)

        monkeypatch.setattr(board.control, "read_item", broken)
        # A run without calls has no use for them.
        await board.started()
        assert "limits" not in board.run()
        await board.mine.cancel(EDITOR, 1)
        await board.add_caller(digit=6, channel="voice")
        await refused(board.started(), "unavailable")
        assert not [document for document in board.records.documents if "run-2" in document]

    play(scenario)


@pytest.mark.parametrize("count", [20, 21])
def test_only_voice_callers_can_start_and_at_most_20_of_them(lab, count):
    async def scenario():
        board = Board(lab)
        lab.save(board.cookies[0], rename("My draft"))
        for digit in range(30, 30 + count):
            await board.add_caller(digit=digit, channel="voice")
        if count == 20:
            assert (await board.started()).counts.waiting == 20
            return
        await refused(board.started(), "limit_reached")
        assert not lab.stored() and (await board.mine.overview(EDITOR)).busy is None

    play(scenario)


def test_cancel_ends_a_call_within_two_seconds_while_the_storage_is_slow(lab):
    async def scenario():
        board = Board(lab)
        board.voices = Voices([("go_on", "Tell me")], [long])
        await board.add_caller(channel="voice")
        async with board.working():
            await board.started()
            await board.until(lambda: len(board.voices.sessions) == 2)
            await board.until(lambda: board.voices.allegro.played > 200)
            for name in ("run", "change"):
                setattr(board.store, name, slowly(getattr(board.store, name)))
            begun = asyncio.get_running_loop().time()
            await board.mine.cancel(EDITOR, 1)
            assert all(session.closed_at - begun < 2 for session in board.voices.sessions)
            assert await board.ended() == ("cancelled", None)

    play(scenario)


def test_quality_runs_the_text_cases_of_a_mixed_dataset_at_their_original_positions(lab):
    async def scenario():
        board = Board(lab)
        await board.add(channels=("voice", "text", "audio", "both"))
        await refused(
            board.service.start(EDITOR, [(DATASET_ID, 1)]),
            "invalid",
            ((f"{DATASET_ID}-v1", "voice_only"),),
        )
        run = await board.started()
        assert run.counts.waiting == 2
        assert [item["case"] for item in board.run()["items"]] == [1, 3]

    play(scenario)


def test_the_dialog_names_excluded_datasets_but_a_missing_version_refuses_the_run(lab):
    async def scenario():
        board = Board(lab)
        await board.add(channels=("text",))
        await board.add(OTHER_ID, channels=())
        excluded = (await board.datasets.version(OTHER_ID, 1)).content
        await board.store_item(
            OTHER_ID, "dataset", excluded.model_copy(update={"name": "Empty set"}), 0, 2, False
        )
        await board.add(f"dataset-{4:032x}", channels=("voice", "audio"))
        state = QualityState(_reflex_internal_init=True)
        state._seen = await board.mine.overview(EDITOR)
        assert state._seen.parts.cases == 1
        assert "Empty set" in state.start["left_out"]
        assert DATASET["name"] in state.start["left_out"]

        del board.control.documents[f"{OTHER_ID}-v2"]
        state._seen = await board.mine.overview(EDITOR)
        assert "Can't be read: Empty set." in state.start["off"]
        await refused(board.mine.start(EDITOR, state._seen.target, 1), "unavailable")
        assert not board.records.documents

    play(scenario)


def test_a_run_and_a_result_are_shown_while_a_dataset_is_missing(lab):
    async def scenario():
        board = Board(lab)
        await board.filled()
        await board.started()
        await board.mine.cancel(EDITOR, 1)
        await board.started()
        await board.add(number=2)
        del board.control.documents[f"{DATASET_ID}-v2"]
        state = QualityState(_reflex_internal_init=True)
        state._seen = await board.mine.overview(EDITOR)
        assert state.banner["title"] == "Run 2 on Draft R2 is going on" and not state.off
        await board.mine.cancel(EDITOR, 2)
        state._seen = await board.mine.overview(EDITOR)
        assert "cancelled" in state.banner["detail"] and DATASET["name"] in state.off

    play(scenario)


def test_a_changed_draft_is_outdated_until_it_is_changed_back(lab):
    async def scenario():
        board = Board(lab)
        await board.filled()
        await board.started()
        await board.mine.cancel(EDITOR, 1)
        seen = []
        for name in ("My draft", "Other", "My draft"):
            lab.save(board.cookies[0], rename(name))
            shown = await board.mine.overview(EDITOR)
            seen.append((shown.latest.run.number, shown.outdated))
        assert seen == [(1, False), (1, True), (1, False)]

    play(scenario)


def test_the_banner_of_each_situation(lab):
    async def scenario():
        board = Board(lab)
        await board.filled()
        before = await board.mine.overview(EDITOR)
        await board.started()
        state = QualityState(_reflex_internal_init=True)
        state._seen = await board.mine.overview(EDITOR)
        assert state.banner["title"] == "Run 1 on Draft R2 is going on"
        async with board.working(), board.scoring():
            await board.judged()
        seen = await board.mine.overview(EDITOR)

        def ends(verdict, reason=None, **changes):
            run = seen.latest.run.model_copy(update={"reason": reason})
            summary = replace(seen.latest.summary, verdict=verdict)
            return replace(seen, latest=replace(seen.latest, run=run, summary=summary), **changes)

        damaged = replace(seen, latest=replace(seen.latest, summary=None))
        for shown, state, title, detail in (
            (before, "none", "Draft R2 is not run", "Run all"),
            (ends("cancelled"), "none", "Draft R2 is not run", "cancelled"),
            (ends("stopped", "copy_expired"), "none", "Draft R2 is not run", "copy"),
            (ends("scoring", outdated=True), "scoring", "Draft R2: Scor", ""),
            (ends("passed", outdated=True), "outdated", "out of date", "passed the gate"),
            (ends("no_verdict"), "no_verdict", "Draft R2 has no verdict", ""),
            (ends("passed"), "passed", "Draft R2 passes the gate", ""),
            (ends("failed"), "failed", "Draft R2 fails the gate", ""),
            (damaged, "damaged", "can't be read", "Run all again"),
        ):
            banner = banner_of(shown)
            assert banner["state"] == state, banner
            assert title in banner["title"] and detail in banner["detail"], banner

    play(scenario)


@pytest.mark.parametrize("end", ["discard", "publish"])
def test_a_result_ends_with_its_draft(lab, end):
    async def scenario():
        board = Board(lab)
        await board.filled()
        await board.started()
        await board.mine.cancel(EDITOR, 1)
        assert (await board.mine.overview(EDITOR)).latest.run.number == 1
        if end == "publish":
            review = lab.client.get("/draft/v1/review", headers=board.cookies[0]).json()
            assert publish(lab.client, board.cookies[0], review).status_code == 200
        else:
            view = lab.client.get("/draft/v1", headers=board.cookies[0]).json()
            discard = command(view, action="discard", target="all", confirm="all")
            lab.client.put("/draft/v1", headers=board.cookies[0], json=discard)
        shown = await board.mine.overview(EDITOR)
        assert (shown.target.kind, shown.latest) == ("live", None)
        lab.env.advance(60)
        lab.save(board.cookies[0], rename("My next draft"))
        shown = await board.mine.overview(EDITOR)
        assert (shown.target.kind, shown.latest) == ("draft", None)

    play(scenario)


def test_the_dialog_names_the_tools_that_only_the_draft_allows(lab):
    def grant(graph):
        given = graph["agents"][3]["capabilityAssignments"][0] | {"agentId": "agent-beta"}
        graph["agents"][4]["capabilityAssignments"] = [given]

    async def scenario():
        board = Board(lab)
        await board.filled()
        assert (await board.mine.overview(EDITOR)).limited == []
        lab.save(board.cookies[0], grant)
        state = QualityState(_reflex_internal_init=True)
        state._seen = await board.mine.overview(EDITOR)
        assert "Public lookup can't run" in state.start["limited"]

    play(scenario)


def test_every_failed_conversation_can_be_shown(lab):
    async def scenario():
        board = Board(lab)
        await board.filled()
        await board.started()
        async with board.working(), board.scoring():
            await board.judged()
        seen = await board.mine.overview(EDITOR)
        failed = replace(seen.latest.summary.conversations[0], standing="failed")
        summary = replace(seen.latest.summary, verdict="failed", conversations=[failed] * 5)
        state = QualityState(_reflex_internal_init=True)
        state._seen = replace(seen, latest=replace(seen.latest, summary=summary))
        assert (len(state.failures), state.failed_others) == (3, "Show all 5")
        state.show_all()
        assert (len(state.failures), state.failed_others) == (5, "")

    play(scenario)


def test_failures_of_a_draft_are_compared_with_the_newest_finished_live_run(lab, monkeypatch):
    async def scenario():
        board = Board(lab)
        await board.with_cases()
        lab.save(board.cookies[0], rename("My draft"))
        compared = []

        async def look():
            shown = await board.mine.overview(EDITOR)
            compared.append((shown.comparison.state, shown.comparison.labels))
            return shown.latest

        async with board.working(), board.scoring():
            await board.scored(1, FAIL, FAIL)
            mine = await look()
            await board.scored(2, FAIL, FAIL, service=board.theirs, actor=COLLEAGUE)
            live = board.records.documents["run-2", f"run-2-item-0-{JUDGE_ID}"]
            live["outcome"] = "pass"
            # A later run that was cancelled doesn't count.
            await board.started(board.theirs, COLLEAGUE)
            await board.theirs.cancel(COLLEAGUE, 3)
            await board.ended(3)
        assert await look() == mine
        kept = json.dumps(board.records.documents["runs", "run-2"])
        del board.run(2)["judgedAt"], board.run(2)["figures"]
        assert await look() == mine
        board.records.documents["runs", "run-2"] = json.loads(kept)
        # The draft's own scores still come in.
        judged = {name: board.run(1).pop(name) for name in ("judgedAt", "figures")}
        second = board.records.documents.pop(("run-1", f"run-1-item-1-{JUDGE_ID}"))
        assert (await look()).summary.verdict == "scoring"
        board.run(1).update(judged)
        board.records.documents["run-1", f"run-1-item-1-{JUDGE_ID}"] = second
        results, clock = board.store.results, asyncio.get_running_loop().time

        async def slow(number, *position):
            await asyncio.sleep(3600 if number == 2 else 0)
            return await results(number, *position)

        with monkeypatch.context() as patch:
            patch.setattr(board.store, "results", slow)
            before = clock()
            assert await look() == mine and clock() - before < 10
        live["score"] = 5
        assert await look() == mine
        labels = {0: "new", 1: "also_live"}
        nothing = "missing", {}
        assert compared == [
            nothing,
            ("ready", labels),
            ("scoring", {}),
            ("ready", {0: "new"}),
            nothing,
            nothing,
        ]

    play(scenario)


def test_the_lines_have_the_last_eight_runs_that_the_person_may_read(lab, monkeypatch):
    async def scenario():
        board = Board(lab)
        await board.with_cases()
        lab.save(board.cookies[0], rename("My draft"))
        on_live = QualityRuns(board.service, lab.choices, lab.digest(board.cookies[0]), "live")
        async with board.working(), board.scoring():
            await board.scored(1, PASS, FAIL)
            await board.scored(2, PASS, PASS, service=on_live)
        assert board.run(2)["figures"] == {"passRate": 100, "responseMs": None, "voiceTurns": 0}

        def add(number, like, rate, response=None, **fields):
            turns = 20 if response else 3
            kept = {"passRate": rate, "responseMs": response, "voiceTurns": turns}
            run = board.run(like) | {"id": f"run-{number}", "number": number, "figures": kept}
            board.records.documents["runs", f"run-{number}"] = run | fields

        own, live = 1, 2
        for number in range(3, 10):
            add(number, live, 10 * number, 100 * number)
        add(10, own, 1, 1, startedBy=COLLEAGUE.key)
        add(11, live, 2, 2, state="cancelled")
        add(12, live, 3, 3, purpose="single")
        add(13, live, 0)
        del board.run(13)["figures"]
        add(14, own, 50)
        add(15, own, 60, 1400)
        add(16, live, 99, 1500)

        results, read = board.store.results, []

        async def seen(number, *position):
            read.append(number)
            return await results(number, *position)

        monkeypatch.setattr(board.store, "results", seen)
        monkeypatch.setattr(board.store, "messages", AsyncMock(side_effect=AssertionError))
        monkeypatch.setattr(board.store, "answers", AsyncMock(side_effect=AssertionError))
        shown = await board.mine.overview(EDITOR)
        assert shown.latest.run.number == 15 and shown.latest.figures.response_ms == 1400
        assert shown.comparison.live.latest.figures.pass_rate == 99
        assert shown.trend.pass_rates == [40, 50, 60, 70, 80, 90, 50, 60]
        assert shown.trend.response_times == [300, 400, 500, 600, 700, 800, 900, 1400]
        published = (await on_live.overview(EDITOR)).trend
        assert published.pass_rates == [30, 40, 50, 60, 70, 80, 90, 99]
        assert published.response_times == [300, 400, 500, 600, 700, 800, 900, 1500]
        assert set(read) == {15, 16}

        with monkeypatch.context() as patch:
            patch.setattr(board.store, "trend", lambda *_: asyncio.sleep(3600))
            clock = asyncio.get_running_loop().time
            before = clock()
            slow = await board.mine.overview(EDITOR)
            assert slow.trend is None and slow.latest == shown.latest and clock() - before < 10
            # What the page has already isn't read again.
            assert (await board.mine.overview(EDITOR, shown)).trend is shown.trend
        assert (await board.mine.overview(EDITOR, slow)).trend == shown.trend

    play(scenario)


def test_the_times_are_compared_with_a_run_of_a_published_version_only(lab, monkeypatch):
    async def scenario():
        board = Board(lab)
        await board.with_cases()
        lab.save(board.cookies[0], rename("My draft"))
        on_live = QualityRuns(board.service, lab.choices, lab.digest(board.cookies[0]), "live")
        async with board.working(), board.scoring():
            await board.scored(1, PASS, FAIL)
            await board.scored(2, PASS, PASS, service=on_live)

        def add(number, like, most, **fields):
            group = {"count": 12, "halfMs": 1000, "mostMs": most, "slowest": 0, "slowestMs": most}
            answers = {"handover": group, "direct": {"count": 0}, "untimed": 0, "estimated": 0}
            kept = {"passRate": 50, "responseMs": 900, "voiceTurns": 20, "answers": answers}
            run = board.run(like) | {"id": f"run-{number}", "number": number, "figures": kept}
            board.records.documents["runs", f"run-{number}"] = run | fields

        async def compared(service, known=None):
            shown = await service.overview(EDITOR, known)
            found = shown.earlier
            most = found.answers.handover.most_ms if found and found.answers else None
            return shown, found and (found.run, most)

        own, live = 1, 2
        # No run has times yet. A draft's page has the live run anyway, without a further read.
        assert (await compared(board.mine))[1] == (2, None)
        assert (await compared(on_live))[1] is None
        add(3, live, 3000)
        assert (await compared(on_live))[1] == (2, None)
        add(4, live, 4000)
        add(5, live, 5000, state="cancelled")
        add(6, live, 6000, purpose="single")
        add(7, live, 7000, revisionId="made-up-other-version")
        add(8, own, 8000, startedBy=COLLEAGUE.key)
        # Not even one that looks like a run on the live version.
        add(9, own, 9000, startedBy=COLLEAGUE.key, revisionId=board.run(live)["revisionId"])
        add(10, own, 10000)
        add(11, live, 11000)
        shown, found = await compared(on_live)
        assert (shown.latest.run.number, found) == (11, (4, 4000))
        draft, found = await compared(board.mine)
        assert (draft.latest.run.number, found) == (10, (11, 11000))

        with monkeypatch.context() as patch:
            patch.setattr(board.store, "earlier_revision_run", AsyncMock(side_effect=OSError))
            broken, found = await compared(on_live)
            assert found is None and broken.latest == shown.latest
            # What the page has already isn't read again.
            assert (await compared(on_live, shown))[1] == (4, 4000)
        assert (await compared(on_live, broken))[1] == (4, 4000)

        # A draft's page that is open sees when a newer run on the live version has finished.
        add(12, live, 12000, state="cancelled")
        add(13, own, 13000, startedBy=COLLEAGUE.key, revisionId=board.run(live)["revisionId"])
        with monkeypatch.context() as patch:
            patch.setattr(board.store, "results", AsyncMock(side_effect=OSError))
            # The run that the page has already isn't read again.
            assert (await compared(board.mine, draft))[1] == (11, 11000)
            add(14, live, 14000)
            assert (await compared(board.mine, draft))[1] is None
            patch.setattr(board.store, "finished_revision_number", AsyncMock(side_effect=OSError))
            assert (await compared(board.mine, draft))[1] == (11, 11000)
        assert (await compared(board.mine, draft))[1] == (14, 14000)

    play(scenario)


def test_an_editor_with_a_draft_runs_the_live_version_to_compare_with(lab):
    async def scenario():
        board = Board(lab)
        await board.with_cases()
        lab.save(board.cookies[0], rename("My draft"))
        on_live = QualityRuns(board.service, lab.choices, lab.digest(board.cookies[0]), "live")
        async with board.working(), board.scoring():
            await board.scored(1, PASS, PASS, service=on_live)
            assert lab.stored() == [] and board.run(1).get("draft") is None
            shown = await on_live.overview(EDITOR)
            assert (shown.target, shown.latest.run.number) == (shown.live, 1)
            assert (shown.draft.kind, shown.comparison) == ("draft", None)
            await board.scored(2, FAIL, FAIL)
        mine = await board.mine.overview(EDITOR)
        assert (mine.target, mine.live) == (mine.draft, shown.live)
        assert mine.comparison.labels == {0: "new", 1: "new"}
        # The wish of somebody who can't have a draft changes nothing.
        for wish in ("draft", "live"):
            service = QualityRuns(board.service, lab.choices, lab.digest(board.cookies[0]), wish)
            tested = await service.overview(TESTER)
            assert (tested.target, tested.draft) == (shown.live, None)

    play(scenario)


def test_the_live_run_is_read_once_until_another_version_is_live(lab, monkeypatch, caplog):
    caplog.set_level("INFO")

    async def scenario():
        board = Board(lab)
        await board.with_cases()
        async with board.working(), board.scoring():
            await board.scored(1, PASS, FAIL)
            shown = await board.mine.overview(EDITOR)
            assert (shown.target.kind, shown.comparison) == ("live", None)
            lab.save(board.cookies[0], rename("My draft"))
            assert (await board.mine.overview(EDITOR)).comparison is None  # It isn't run yet.
            await board.scored(2, FAIL, FAIL)
        results, read = board.store.results, []

        async def spied(number, *position):
            read.append(number)
            return await results(number, *position)

        monkeypatch.setattr(board.store, "results", spied)
        first = await board.mine.overview(EDITOR)
        assert PRIVATE not in repr(first) and 1 in read
        assert all(found.reason is None for found in first.comparison.live.results)
        read.clear()
        again = await board.mine.overview(EDITOR, first)
        assert again == first and read == []
        board.live = {"id": "made-up-next-revision", "revisionNumber": 5}
        later = await board.mine.overview(EDITOR, again)
        assert (later.comparison.state, later.latest) == ("missing", first.latest)
        for text in (
            PRIVATE,
            *DATASET["cases"][0]["turns"],
            DATASET["cases"][0]["expectedOutcome"],
        ):
            assert text not in caplog.text

    play(scenario)


def test_the_conversation_of_a_case_has_its_turns_between_the_answers(lab):
    async def scenario():
        board = Board(lab)
        await board.filled()
        await board.started()
        async with board.working():
            await board.ended()
        case = DATASET["cases"][0]
        shown = await board.mine.conversation(EDITOR, 1, 0)
        assert (shown.caller, shown.dataset) == (case["name"], DATASET["name"])
        said = [message.text for message in shown.messages if message.speaker == "caller"]
        assert said == case["turns"] and shown.messages[0].speaker == "agent"
        assert (await board.mine.overview(EDITOR)).latest.cases == {0: case["name"]}

    play(scenario)


def test_a_conversation_says_what_the_tested_version_expected_and_where_it_comes_from(lab):
    async def scenario():
        board = Board(lab)
        await board.filled()
        await board.started()
        async with board.working():
            await board.ended()
        tested = board.run(1)
        changed = DATASET["cases"][0] | {"channel": "text", "expectedOutcome": "Something else."}
        content = parse("dataset", DATASET | {"cases": [changed]})
        await board.store_item(DATASET_ID, "dataset", content, 1, 2, False)
        case = await board.mine.conversation(EDITOR, 1, 0)
        assert (case.expected, case.expected_agent) == (
            DATASET["cases"][0]["expectedOutcome"],
            DATASET["cases"][0].get("expectedAgent"),
        )
        assert (case.dataset_id, case.caller_id) == (DATASET_ID, None)
        called = await board.mine.conversation(EDITOR, 1, 1)
        assert called.caller_id == tested["items"][1]["simulatedCaller"]["id"]
        assert (called.expected, called.dataset_id) == (None, None)

    play(scenario)


def test_no_text_is_logged_or_audited(lab, caplog):
    caplog.set_level("INFO")

    async def scenario():
        board = Board(lab)
        await board.filled()
        board.failures = 1
        await board.started()
        board.runtime.answer = lambda sent: FULL if len(board.runtime.requests) == 1 else None
        async with board.working(), board.scoring():
            await board.judged()
        audit = repr(board.audit.documents) + repr(lab.audit.records)
        assert "evaluation.copy" in caplog.text
        for text in (PRIVATE, "My draft", *DATASET["cases"][0]["turns"], EDITOR.name):
            assert text not in caplog.text
        for text in (PRIVATE, "My draft", *DATASET["cases"][0]["turns"]):
            assert text not in audit

    play(scenario)


def test_the_calls_of_a_run_on_a_draft_are_recorded_and_stay_closed_to_others(lab):
    async def scenario():
        board = with_recordings(Board(lab))
        await board.filled()
        assert await board.mine.recordable(EDITOR)
        await refused(board.mine.recordable(TESTER), "forbidden")
        # Without a voice caller there is nothing to record, whoever asks for it.
        await board.started(record=True)
        assert "recordings" not in board.run()
        await board.mine.cancel(EDITOR, 1)
        await board.add_caller(digit=6, channel="voice")
        board.voices = Voices([("gave_up", "")])
        board.voices.recording = recorded
        await board.started(record=True)
        run = board.run(2)["recordings"]
        board.caller_replies = [says("", "goal_reached")]
        async with board.working():
            await board.until(lambda: board.run(2)["state"] == "finished")
        found = [item.get("recording") for item in board.run(2)["items"]]
        assert found == [None, None, f"r_{run}_{ENDS}"]
        assert (await board.mine.conversation(EDITOR, 2, 2)).recording == found[2]
        for service, actor in ((board.theirs, COLLEAGUE), (board.theirs, TESTER)):
            await refused(service.conversation(actor, 2, 2), "not_found")
        shown = await board.mine.overview(EDITOR)
        # Only who started the run gets its ID, to delete the recordings.
        assert shown.deletable == run
        assert run not in repr(replace(shown, latest=None, deletable=None))
        assert not hasattr(shown.latest.run, "recordings")
        for actor in (COLLEAGUE, TESTER):
            assert run not in repr(await board.theirs.overview(actor))
        # The others see a run of the live version, but not the ID for deleting it.
        await board.started(board.theirs, record=True)
        board.caller_replies = [says("", "goal_reached")]
        async with board.working():
            await board.until(lambda: board.run(3)["state"] == "finished")
        for actor, found in (
            (EDITOR, board.run(3)["recordings"]),
            (COLLEAGUE, None),
            (TESTER, None),
        ):
            shown = await board.theirs.overview(actor)
            assert (shown.latest.run.number, shown.deletable) == (3, found)

    play(scenario)
