"""One case on the own draft or the live version, which never counts for the Quality result."""

from dataclasses import replace

import pytest

from management_app.models.evaluation import EvaluationRefused
from management_app.models.evaluation_runs import DatasetRef
from management_app.services.quality_result import dataset_result, live_result
from management_app.services.single_runs import DatasetCase, SingleRuns
from tests.contract.test_drafts import draft_access
from tests.evaluation_double import DATASET, JUDGE
from tests.integration.test_evaluation_runs import (
    DATASET_ID,
    EDITOR,
    PRIVATE,
    TESTER,
    play,
    refused,
)
from tests.integration.test_judging import PASS, UNUSABLE
from tests.integration.test_quality_runs import COLLEAGUE, UNREADABLE, Board
from tests.integration.test_test_copies import lab, rename
from tests.unit.test_security import security, signing_key

__all__ = ["draft_access", "lab", "security", "signing_key"]
GATE = JUDGE | {"gate": True, "appliesTo": "both"}
FAIL = PASS | {"outcome": "fail", "reason": f"{PRIVATE} reason"}
BUSY = (("run", "open"),)


def single(board, person=0, place=0, version=1):
    case = DatasetCase(DatasetRef(id=DATASET_ID, version=version), place)
    digest = board.lab.digest(board.cookies[person])
    return SingleRuns(board.service, board.lab.choices, digest, case)


async def prepared(lab, *, judge=GATE, channels=("text", "text")):
    board = Board(lab)
    await board.add_judge(1, judge)
    await board.add(channels=channels)
    lab.save(board.cookies[0], rename("My draft"))
    return board


async def begun(board, kind="draft"):
    shown = await single(board).overview(EDITOR)
    return await single(board).start(EDITOR, getattr(shown, kind))


async def scored(board, number):
    await board.until(lambda: board.run(number).get("judgedAt"))


@pytest.mark.parametrize("kind", ["draft", "live"])
def test_a_single_run_never_changes_what_the_other_pages_show(lab, kind):
    async def scenario():
        board = await prepared(lab)
        await board.add_caller(judges=[f"judge-{1:032x}"])
        async with board.working(), board.scoring():
            await board.callers.start(EDITOR, 1, 1)
            await scored(board, 1)
            await board.started()
            await scored(board, 2)

            async def pages():
                return (
                    await board.mine.overview(EDITOR),
                    await board.callers.overview(EDITOR),
                    await dataset_result(board.service, EDITOR, DATASET_ID),
                    await live_result(board.service, EDITOR),
                )

            before = await pages()
            assert before[0].latest.summary.verdict == "passed"
            board.replies = [FAIL]
            await begun(board, kind)
            assert await pages() == before
            await scored(board, 3)
            assert await pages() == before
        latest = (await single(board).overview(EDITOR)).latest
        assert latest.summary.verdict == "failed"

    play(scenario)


def test_a_single_run_waits_for_its_turn_and_blocks_no_quality_run(lab):
    async def scenario():
        board = await prepared(lab)
        await begun(board)
        assert (await board.started()).number == 2
        shown = await single(board).overview(EDITOR)
        assert (shown.open_run, shown.going_on.state, shown.latest) == (True, "waiting", None)

    play(scenario)


def test_one_case_runs_on_the_chosen_content_and_its_copy_is_deleted(lab):
    async def scenario():
        board = await prepared(lab)
        run = await single(board, place=1).start(
            EDITOR, (await single(board).overview(EDITOR)).draft
        )
        [copied] = lab.stored()
        assert run.revision_id == copied
        assert [item["case"] for item in board.run()["items"]] == [1]
        async with board.working(), board.scoring():
            await scored(board, 1)
            assert not lab.stored()
            await begun(board, "live")
            await scored(board, 2)
        tested = [sent.revision and sent.revision["id"] for sent in board.runtime.requests]
        assert set(tested) == {copied, None}  # The runtime uses the live version without an ID.
        # Each case has its own result.
        latest = [(await single(board, place=place).overview(EDITOR)).latest for place in (0, 1)]
        assert [found.run.number for found in latest] == [2, 1]
        conversation = await single(board).conversation(EDITOR, 1, 0)
        assert conversation.caller == DATASET["cases"][0]["name"] and conversation.messages
        lab.save(board.cookies[0], rename("Changed later"))
        assert (await single(board, place=1).overview(EDITOR)).outdated

    play(scenario)


def test_a_quality_run_stored_with_the_old_mark_stays_one(lab):
    async def scenario():
        board = await prepared(lab)
        await board.started()
        stored = board.records.documents["runs", "run-1"]
        stored["quality"] = stored.pop("purpose") == "quality"
        assert (await board.mine.overview(EDITOR)).going_on.number == 1
        async with board.working(), board.scoring():
            await scored(board, 1)
        assert (await board.mine.overview(EDITOR)).latest.summary.verdict == "passed"

    play(scenario)


def test_a_second_single_run_is_refused_and_leaves_no_copy(lab, monkeypatch):
    async def scenario():
        board = await prepared(lab)
        target = (await single(board).overview(EDITOR)).draft
        look = board.store.open_single_run

        async def just_before_another_start(starter):
            monkeypatch.setattr(board.store, "open_single_run", look)
            await begun(board, "live")

        monkeypatch.setattr(board.store, "open_single_run", just_before_another_start)
        await refused(single(board).start(EDITOR, target), "conflict", BUSY)
        assert lab.audit.records and not lab.stored()
        await refused(single(board, place=1).start(EDITOR, target), "conflict", BUSY)
        # The limit is for each person.
        live = (await single(board, 1).overview(COLLEAGUE)).live
        assert (await single(board, 1).start(COLLEAGUE, live)).number == 2

    play(scenario)


@pytest.mark.parametrize(
    ("change", "kind", "code", "cause"),
    [
        ("new dataset version", "draft", "conflict", "dataset"),
        ("archived dataset", "live", "conflict", "dataset"),
        ("changed draft", "draft", "conflict", "target"),
        ("new live version", "live", "conflict", "target"),
        ("voice case", "draft", "invalid", "case"),
        ("no such case", "draft", "invalid", "case"),
        ("draft with problems", "draft", "invalid", "draft"),
    ],
)
def test_a_start_is_refused_when_something_changed_or_cannot_run(lab, change, kind, code, cause):
    def incomplete(graph):
        graph["communities"][0]["routingDescription"] = ""

    async def scenario():
        board = await prepared(lab, channels=("text", "voice"))
        if change == "draft with problems":
            lab.save(board.cookies[0], incomplete)
        target = getattr(await single(board).overview(EDITOR), kind)
        if change == "new dataset version":
            await board.add(number=2)
        if change == "archived dataset":
            board.control.documents[DATASET_ID]["archived"] = True
        if change == "changed draft":
            lab.save(board.cookies[0], rename("Changed"))
        if change == "new live version":
            board.live = {"id": "made-up-next-revision", "revisionNumber": 5}
        place = {"voice case": 1, "no such case": 2}.get(change, 0)
        with pytest.raises(EvaluationRefused, match=f"^{code}$") as error:
            await single(board, place=place).start(EDITOR, target)
        assert [name for name, _ in error.value.problems] == [cause]
        assert not lab.stored() and not board.records.documents

    play(scenario)


def test_only_the_editor_who_started_it_knows_a_single_run(lab):
    async def scenario():
        board = await prepared(lab)
        shown = await single(board).overview(EDITOR)
        other = await single(board, 1).overview(COLLEAGUE)
        assert other.draft is None
        for wanted in (shown.draft, replace(shown.live, id="made-up-other-version")):
            await refused(
                single(board, 1).start(COLLEAGUE, wanted), "conflict", (("target", "changed"),)
            )
        await refused(single(board).overview(TESTER), "forbidden")
        await refused(single(board).start(TESTER, shown.live), "forbidden")
        await begun(board)
        await board.started()
        assert not (await single(board, 1).overview(COLLEAGUE)).open_run
        # Number 9 doesn't exist, and 2 is a Quality run.
        for number in (1, 2, 9):
            await refused(single(board, 1).cancel(COLLEAGUE, number), "not_found")
            await refused(single(board, 1).conversation(COLLEAGUE, number, 0), "not_found")
            await refused(single(board).cancel(TESTER, number), "forbidden")
        await refused(single(board).cancel(EDITOR, 2), "not_found")
        await refused(single(board).conversation(EDITOR, 2, 0), "not_found")
        await refused(board.mine.conversation(EDITOR, 1, 0), "not_found")
        assert (await single(board).cancel(EDITOR, 1)).number == 1

    play(scenario)


@pytest.mark.parametrize(
    ("way", "verdict", "standing"),
    [
        ("passed", "passed", "passed"),
        ("failed", "failed", "failed"),
        ("no judge decides", "no_verdict", "no_verdict"),
        ("failed conversation", "failed", "error"),
        ("judge without a result", "failed", "error"),
        ("missing score", "failed", "error"),
        ("stopped", "stopped", "cancelled"),
        ("cancelled", "cancelled", "cancelled"),
    ],
)
def test_only_a_judge_that_decides_makes_a_case_pass_or_fail(lab, way, verdict, standing):
    async def scenario():
        judge = GATE | {"gate": False} if way == "no judge decides" else GATE
        board = await prepared(lab, judge=judge)
        await begun(board, "live")
        board.replies = {"failed": [FAIL], "judge without a result": [UNUSABLE] * 20}.get(way, [])
        if way == "failed conversation":
            board.runtime.answer = lambda sent: UNREADABLE if sent.conversation else None
        if way == "stopped":
            board.live = {"id": "made-up-next-revision", "revisionNumber": 5}
        if way == "cancelled":
            await single(board).cancel(EDITOR, 1)
        async with board.working(), board.scoring():
            await board.ended()
            if way not in {"stopped", "cancelled"}:
                await scored(board, 1)
        if way == "missing score":
            for key, document in list(board.records.documents.items()):
                if document["recordType"] == "evaluation-result-v1":
                    del board.records.documents[key]
        summary = (await single(board).overview(EDITOR)).latest.summary
        assert (summary.verdict, summary.conversations[0].standing) == (verdict, standing)

    play(scenario)


def test_no_text_of_a_single_run_is_logged_or_audited(lab, caplog):
    caplog.set_level("INFO")

    async def scenario():
        board = await prepared(lab)
        board.failures, board.replies = 1, [FAIL]
        await begun(board)
        async with board.working(), board.scoring():
            await scored(board, 1)
        told = caplog.text + repr(board.audit.documents) + repr(lab.audit.records)
        assert "evaluation.copy" in told
        for text in (PRIVATE, "My draft", *DATASET["cases"][0]["turns"]):
            assert text not in told

    play(scenario)
