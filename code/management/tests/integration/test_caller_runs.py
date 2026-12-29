"""What the page of simulated callers reads and starts, in made-up storage."""

import json

from management_app.services.caller_runs import CallerRuns
from tests.evaluation_double import HANDOVER_JUDGE, JUDGE
from tests.integration.test_evaluation_runs import (
    DATASET_ID,
    EDITOR,
    NOBODY,
    TESTER,
    calls,
    play,
    refused,
    says,
)
from tests.integration.test_judging import PASS, Bench

GATE = JUDGE | {"name": "Goal", "gate": True, "gateThreshold": 90}
FAIL = PASS | {"outcome": "fail", "reason": "It was never ordered."}


async def scored(bench, number):
    await bench.until(lambda: bench.run(number).get("judgedAt"))


def test_the_latest_result_stays_while_the_next_run_goes_on():
    async def scenario():
        bench = Bench()
        bench.runtime.origins = {"simulated_caller"}
        service = CallerRuns(bench.service)
        gate = await bench.add_judge(1, GATE)
        advice = await bench.add_judge(2, HANDOVER_JUDGE | {"appliesTo": "both"})
        caller = await bench.add_caller(judges=[gate, advice])
        await bench.add_caller(digit=6, channel="voice")
        empty = await service.overview(TESTER)
        assert (len(empty.callers), empty.left_out) == (1, 1)
        assert (empty.going_on, empty.latest) == (None, None)
        assert empty.estimate(2).conversations == 2
        bench.caller_replies = [says("", "goal_reached"), says("", "gave_up")]
        bench.replies = [PASS, FAIL]
        async with bench.working(), bench.scoring():
            await service.start(EDITOR, 2, 2)
            await scored(bench, 1)
            first = await service.overview(TESTER)
            assert first.latest.summary.verdict == "failed"
            assert first.latest.summary.callers == {caller: (1, 2)}
            (failed,) = [
                shown for shown in first.latest.summary.conversations if shown.standing == "failed"
            ]
            assert (failed.judge, failed.reason) == ("Goal", FAIL["reason"])
            assert not bench.voices.sessions, "a voice caller is left out"
            read = await service.conversation(TESTER, 1, failed.position)
            assert [message.speaker for message in read.messages] == ["agent"]
            assert [(score.name, score.gate) for score in read.scores] == [
                ("Goal", True),
                (HANDOVER_JUDGE["name"], False),
            ]
            assert [score.result.outcome for score in read.scores] == ["fail", "not_applicable"]

            await service.start(EDITOR, 1, 1)
            second = await service.overview(EDITOR, first.latest)
            assert (second.going_on.number, second.latest) == (2, first.latest)
            await service.cancel(EDITOR, 2)
            await bench.ended(2)
            assert (await service.overview(EDITOR)).latest.summary.verdict == "cancelled"
        for number, position in ((1, 2), (1, -1), (3, 0)):
            await refused(service.conversation(TESTER, number, position), "not_found")

    play(scenario)


def test_the_total_is_compared_before_the_limit():
    async def scenario():
        setup = calls()
        service = CallerRuns(setup.service)
        judges = [await setup.add_judge(1)]
        for digit in range(1, 21):
            await setup.add_caller(digit=digit, judges=judges)
        shown = await service.overview(EDITOR)
        assert shown.estimate(10).conversations == 200
        await setup.add_caller(digit=21, judges=judges)
        # Another editor added a caller, so the page has to show the new total first.
        await refused(service.start(EDITOR, 10, 200), "conflict")
        await refused(service.start(EDITOR, 10, 210), "limit_reached")
        assert (await service.overview(EDITOR)).estimate(10).conversations == 210
        await service.start(EDITOR, 1, 21)
        await refused(service.start(EDITOR, 1, 21), "conflict")

    play(scenario)


def test_a_run_of_datasets_is_neither_shown_nor_cancelled_here():
    async def scenario():
        setup = calls()
        service = CallerRuns(setup.service)
        await setup.add()
        await setup.service.start(EDITOR, [(DATASET_ID, 1)])
        shown = await service.overview(EDITOR)
        assert (shown.going_on, shown.latest) == (None, None)
        await refused(service.cancel(EDITOR, 1), "not_found")
        await refused(service.conversation(EDITOR, 1, 0), "not_found")
        assert setup.run()["state"] == "waiting"

    play(scenario)


def test_a_judge_that_cannot_be_read_gives_an_error_and_no_verdict():
    async def scenario():
        bench = Bench()
        bench.runtime.origins = {"simulated_caller"}
        service = CallerRuns(bench.service)
        gate = await bench.add_judge(1, GATE)
        await bench.add_caller(turns=1, judges=[gate])
        async with bench.working(), bench.scoring():
            await service.start(EDITOR, 1, 1)
            await scored(bench, 1)
        known = (await service.overview(EDITOR)).latest
        assert known.summary.verdict == "passed"
        (version,) = [
            document
            for document in bench.control.documents.values()
            if document["id"] == f"{gate}-v1"
        ]
        version["content"]["gateThreshold"] = "damaged"
        shown = await service.overview(EDITOR)
        # The next run can still be started.
        assert shown.latest.summary is None and len(shown.callers) == 1
        await refused(service.conversation(EDITOR, 1, 0), "unavailable")

    play(scenario)


def test_only_editors_change_runs_and_nobody_else_reads_them():
    async def scenario():
        setup = calls()
        service = CallerRuns(setup.service)
        await setup.add_caller(judges=[await setup.add_judge(1)])
        await service.start(EDITOR, 1, 1)
        stored = json.dumps(list(setup.records.documents.values()))
        for container in (setup.records, setup.control):
            container.calls.clear()
        for operation in (
            service.start(TESTER, 1, 1),
            service.cancel(TESTER, 1),
            service.start(NOBODY, 1, 1),
            service.cancel(NOBODY, 1),
            service.overview(NOBODY),
            service.conversation(NOBODY, 1, 0),
        ):
            await refused(operation, "forbidden")
        assert not setup.records.calls and not setup.control.calls
        assert json.dumps(list(setup.records.documents.values())) == stored
        assert (await service.overview(TESTER)).going_on.number == 1
        assert (await service.conversation(TESTER, 1, 0)).messages == []

    play(scenario)
