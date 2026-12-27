"""The result of the Quality page where people publish: one answer for all places."""

import asyncio
from dataclasses import replace

import pytest

from management_app.services.quality_result import (
    QualityResult,
    TestedDraft,
    dataset_result,
    live_result,
    result_of,
)
from tests.contract.test_drafts import draft_access
from tests.evaluation_double import JUDGE
from tests.integration.test_evaluation_runs import (
    DATASET_ID,
    EDITOR,
    NOBODY,
    PRIVATE,
    TESTER,
    play,
    refused,
)
from tests.integration.test_judging import PASS
from tests.integration.test_quality_runs import COLLEAGUE, Board
from tests.integration.test_test_copies import lab, rename
from tests.unit.test_security import security, signing_key

__all__ = ["draft_access", "lab", "security", "signing_key"]
FAIL = PASS | {"outcome": "fail", "reason": PRIVATE}
STATES = (
    "none",
    "going_on",
    "damaged",
    "cancelled",
    "stopped",
    "scoring",
    "outdated",
    "passed",
    "failed",
    "no_verdict",
)
# What the reader says where it isn't the name of the situation.
SAID = {"cancelled": "none", "stopped": "none"}


class Gate(Board):
    """A case and a caller with one judge that counts for the gate."""

    async def prepared(self, *, draft=True, gate=True):
        judge = await self.add_judge(1, JUDGE | {"gate": gate})
        await self.add()
        await self.add_caller(judges=[judge])
        if draft:
            self.lab.save(self.cookies[0], rename("My draft"))

    async def scored(self, *, replies=()):
        await self.started()
        number = max(run.number for run in await self.service.runs(EDITOR))
        self.replies = list(replies)
        async with self.working(), self.scoring():
            await self.until(lambda: self.run(number).get("judgedAt"), minutes=24 * 60)

    async def reaches(self, state, *, draft=True):
        """Bring the draft of the first editor, or the live version, into this situation."""
        await self.prepared(draft=draft, gate=state != "no_verdict")
        if state == "none":
            return
        if state in {"damaged", "outdated", "passed", "failed", "no_verdict"}:
            await self.scored(replies=[FAIL] if state == "failed" else [])
            if state == "damaged":
                del self.control.documents[f"{self.run()['judges'][0]['id']}-v1"]
            if state == "outdated":
                self.lab.save(self.cookies[0], rename("Changed later"))
            return
        await self.started()
        if state == "cancelled":
            await self.mine.cancel(EDITOR, 1)
        if state == "stopped" and draft:
            await asyncio.sleep(24 * 3600 - 599)
        elif state == "stopped":
            self.live = {"id": "made-up-next-revision", "revisionNumber": 5}
        if state in {"stopped", "scoring"}:
            async with self.working():
                await self.ended()
            self.live = {"id": "made-up-revision", "revisionNumber": 4}

    async def tested(self):
        """The draft of the first editor, as the publish check knows it."""
        digest = self.lab.digest(self.cookies[0])
        view, fingerprint = await self.lab.choices.draft(digest)
        assert fingerprint == self.lab.choices.fingerprint(view)
        return TestedDraft(EDITOR.key, view.created, fingerprint)

    async def result(self, *, draft=True) -> QualityResult:
        if draft:
            return await result_of(self.service, await self.tested())
        return (await live_result(self.service, EDITOR))[1]


@pytest.mark.parametrize("draft", [True, False])
@pytest.mark.parametrize("state", STATES)
def test_the_reader_gives_each_state_of_the_page(lab, state, draft):
    if state == "outdated" and not draft:
        pytest.skip("A version never changes.")

    async def scenario():
        gate = Gate(lab)
        await gate.reaches(state, draft=draft)
        result = await gate.result(draft=draft)
        assert result.state == SAID.get(state, state)
        assert result.share == {"passed": (2, 2), "failed": (1, 2)}.get(state)
        reason = "copy_expired" if draft else "revision_changed"
        assert result.stopped == (reason if state == "stopped" else None)

    play(scenario)


def test_a_draft_that_is_changed_back_has_its_result_again(lab):
    async def scenario():
        gate = Gate(lab)
        await gate.reaches("outdated")
        lab.save(gate.cookies[0], rename("My draft"))
        assert (await gate.result()).state == "passed"
        # The same content of another person was never tested.
        other = replace(await gate.tested(), account=COLLEAGUE.key)
        assert (await result_of(gate.service, other)).state == "none"

    play(scenario)


def test_the_last_result_of_a_dataset_is_the_newest_that_the_reader_may_see(lab):
    async def scenario():
        gate = Gate(lab)

        async def seen(actor):
            found = await dataset_result(gate.service, actor, DATASET_ID)
            return found and (found.state, found.share, found.draft, found.revision_number)

        await gate.prepared(draft=False)
        assert await seen(EDITOR) is None
        await gate.scored(replies=[FAIL])
        live = ("scored", (0, 1), False, 4)
        lab.save(gate.cookies[0], rename("My draft"))
        await gate.scored()
        # A newer run that didn't finish has no result.
        await gate.started()
        await gate.mine.cancel(EDITOR, 3)
        assert await seen(EDITOR) == ("scored", (1, 1), True, 2)
        assert [await seen(actor) for actor in (COLLEAGUE, TESTER)] == [live, live]
        await refused(seen(NOBODY), "forbidden")
        await refused(live_result(gate.service, NOBODY), "forbidden")

        await gate.started()
        async with gate.working():
            await gate.until(lambda: gate.run(4)["endedAt"])
        assert await seen(EDITOR) == ("scoring", None, True, 2)
        del gate.control.documents[f"{gate.run(4)['judges'][0]['id']}-v1"]
        assert (await seen(EDITOR))[:2] == ("damaged", None)

    play(scenario)
