"""The result of the Quality page where people publish: one answer for all places."""

import asyncio
import copy
import json
from dataclasses import replace
from functools import partial
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from management_app.models.answer_limits import SUGGESTED
from management_app.services import quality_gate
from management_app.services.attack_set import DATASET_ID as ATTACKS
from management_app.services.attack_set import ENTRIES, add_attack_set
from management_app.services.attention import QUALITY
from management_app.services.configuration_publication import runtime_projection
from management_app.services.evaluation import EvaluationService
from management_app.services.quality_gate import QualityGate
from management_app.services.quality_result import (
    QualityResult,
    TestedDraft,
    dataset_result,
    live_result,
    result_of,
    tell_starter,
)
from management_app.services.release_approval import ApprovalPolicy
from management_app.state.overview import (
    DRAFT,
    LIVE,
    Drafts,
    LiveQuality,
    _failed_quality,
)
from tests.contract.test_drafts import command, draft_access, publish
from tests.evaluation_double import DATASET, JUDGE
from tests.integration.test_evaluation_runs import (
    DATASET_ID,
    EDITOR,
    FULL,
    NOBODY,
    PRIVATE,
    TESTER,
    play,
    problem,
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


# Why a publish is refused where the gate is required. Only "passed" is published.
REFUSED = {
    "none": "quality_not_run",
    "going_on": "quality_pending",
    "damaged": "quality_damaged",
    "cancelled": "quality_not_run",
    "stopped": "quality_not_run",
    "scoring": "quality_pending",
    "outdated": "quality_outdated",
    "passed": None,
    "failed": "quality_failed",
    "no_verdict": "quality_no_verdict",
}


class Runs:
    """The runs of a test, which begin after its host."""

    service = None

    def __call__(self):
        return self.service


RUNS = Runs()
OPTIONAL, REQUIRED = (
    {"quality": QualityGate(RUNS, required=required)} for required in (False, True)
)
gate_required = pytest.mark.parametrize("lab", [REQUIRED], indirect=True)


class Gate(Board):
    """A case and a caller with one judge that counts for the gate."""

    def __init__(self, lab):
        super().__init__(lab)
        RUNS.service = self.service
        # The people of the runs are the ones who are signed in at the host.
        self.editor, self.colleague = (
            replace(actor, key=owner.actor_id)
            for actor, owner in zip((EDITOR, COLLEAGUE), lab.env.owners, strict=False)
        )

    async def started(self, service=None, actor=None):
        return await super().started(service, actor or self.editor)

    def publish(self, who=0):
        """Publish as the page does: with a fresh check."""
        auth = self.cookies[who]
        review = self.lab.client.get("/draft/v1/review", headers=auth).json()
        return publish(self.lab.client, auth, review)

    def stored(self):
        """The live version and all drafts."""
        items = self.lab.env.container.items
        kept = {k: v for k, v in items.items() if k == "active" or v.get("kind") == "draft-v1"}
        return copy.deepcopy(kept)

    def refuses(self, *codes, who=0):
        before, answer = self.stored(), self.publish(who)
        assert answer.status_code == 422 and self.stored() == before
        assert [issue["code"] for issue in answer.json()["errors"]] == list(codes)
        return True

    async def prepared(self, *, draft=True, gate=True):
        judge = await self.add_judge(1, JUDGE | {"gate": gate})
        await self.add()
        await self.add_caller(judges=[judge])
        if draft:
            self.lab.save(self.cookies[0], rename("My draft"))

    async def scored(self, *, replies=()):
        await self.started()
        number = max(run.number for run in await self.service.runs(self.editor))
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
            await self.mine.cancel(self.editor, 1)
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
        return TestedDraft(self.editor.key, view.created, fingerprint)

    async def result(self, *, draft=True) -> QualityResult:
        if draft:
            return await result_of(self.service, await self.tested())
        return (await live_result(self.service, self.editor))[1]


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
        other = replace(await gate.tested(), account=gate.colleague.key)
        assert (await result_of(gate.service, other)).state == "none"

    play(scenario)


def test_the_last_result_of_a_dataset_is_the_newest_that_the_reader_may_see(lab):
    async def scenario():
        gate = Gate(lab)

        async def seen(actor):
            found = await dataset_result(gate.service, actor, DATASET_ID)
            return found and (found.state, found.share, found.draft, found.revision_number)

        await gate.prepared(draft=False)
        assert await seen(gate.editor) is None
        await gate.scored(replies=[FAIL])
        live = ("scored", (0, 1), False, 4)
        lab.save(gate.cookies[0], rename("My draft"))
        await gate.scored()
        # A newer run that didn't finish has no result.
        await gate.started()
        await gate.mine.cancel(gate.editor, 3)
        assert await seen(gate.editor) == ("scored", (1, 1), True, 2)
        assert [await seen(actor) for actor in (gate.colleague, TESTER)] == [live, live]
        await refused(seen(NOBODY), "forbidden")
        await refused(live_result(gate.service, NOBODY), "forbidden")

        await gate.started()
        async with gate.working():
            await gate.until(lambda: gate.run(4)["endedAt"])
        assert await seen(gate.editor) == ("scoring", None, True, 2)
        del gate.control.documents[f"{gate.run(4)['judges'][0]['id']}-v1"]
        assert (await seen(gate.editor))[:2] == ("damaged", None)

    play(scenario)


@pytest.mark.parametrize("lab", [REQUIRED, OPTIONAL], ids=["required", "optional"], indirect=True)
@pytest.mark.parametrize("state", STATES)
def test_only_a_passed_result_of_this_content_is_published_where_it_is_required(
    lab, request, state
):
    required = request.node.callspec.params["lab"] is REQUIRED

    async def scenario():
        gate = Gate(lab)
        await gate.reaches(state)
        code = REFUSED[state] if required else None
        if code:
            assert gate.refuses(code)
        else:
            answer = gate.publish()
            assert answer.status_code == 200, answer.text

    play(scenario)


@gate_required
@pytest.mark.parametrize("slow", [False, True])
def test_a_result_that_cannot_be_read_refuses_without_its_text(lab, caplog, monkeypatch, slow):
    caplog.set_level("INFO")
    monkeypatch.setattr("management_app.services.quality_gate.READ_SECONDS", 0.05)

    async def unread(_account):
        if slow:
            await asyncio.Event().wait()
        raise RuntimeError(PRIVATE)

    async def scenario():
        gate = Gate(lab)
        await gate.reaches("passed")
        monkeypatch.setattr(gate.service.store, "draft_run", unread)
        assert gate.refuses("quality_unavailable")
        monkeypatch.undo()
        assert gate.publish().status_code == 200

    play(scenario)
    for text in (PRIVATE, "My draft", *DATASET["cases"][0]["turns"]):
        assert text not in caplog.text + repr(lab.sink.documents)


@gate_required
def test_only_the_tested_content_counts_also_after_a_check_that_said_passed(lab):
    async def scenario():
        gate = Gate(lab)
        await gate.reaches("passed")
        auth = gate.cookies[0]
        checked = lab.client.get("/draft/v1/review", headers=auth).json()
        lab.save(auth, rename("Changed later"))
        assert publish(lab.client, auth, checked).status_code == 409
        assert gate.refuses("quality_outdated")
        # Another person's draft with the tested content has no run.
        lab.save(gate.cookies[1], rename("My draft"))
        assert gate.refuses("quality_not_run", who=1)
        lab.save(auth, rename("My draft"))
        assert gate.publish().status_code == 200

    play(scenario)


@gate_required
def test_a_draft_that_is_published_in_a_newer_format_keeps_its_result(lab):
    async def scenario():
        gate = Gate(lab)
        await gate.prepared()
        lab.save(
            gate.cookies[0], lambda graph: graph["agents"][3].update(voiceAddition="Speak slowly.")
        )
        await gate.scored()
        draft = await gate.tested()
        assert gate.publish().status_code == 200
        live, _ = await lab.store.read_active()
        assert runtime_projection(live)["policyHash"] != draft.fingerprint

    play(scenario)


@pytest.mark.parametrize(
    "lab",
    [REQUIRED | {"approval": ApprovalPolicy(required=True, role="Configuration.Approver")}],
    indirect=True,
)
@pytest.mark.parametrize("state", ["failed", "passed"])
def test_each_condition_gives_its_own_reason(lab, state):
    async def scenario():
        gate = Gate(lab)
        await gate.reaches(state)
        assert gate.refuses("approval_required", *filter(None, [REFUSED[state]]))

    play(scenario)


@gate_required
@pytest.mark.parametrize("roles", [("Configuration.Test",), ()])
def test_without_the_editor_role_no_result_is_read(lab, monkeypatch, roles):
    async def scenario():
        gate = Gate(lab)
        await gate.reaches("failed")
        review = lab.client.get("/draft/v1/review", headers=gate.cookies[0]).json()
        monkeypatch.setattr(RUNS, "service", None)
        auth = lab.signed_in(0, roles)
        extra = {"draftId": "0" * 32}
        assert publish(lab.client, auth, review, **extra).status_code == 403

    play(scenario)


@pytest.mark.parametrize("lab", [OPTIONAL], indirect=True)
def test_the_check_says_the_result_of_the_own_draft_only(lab):
    async def scenario():
        gate = Gate(lab)
        await gate.prepared()
        await gate.scored(replies=[PASS, FAIL])
        client, mine = lab.client, {"headers": gate.cookies[0]}
        said = client.get("/draft/v1/review", **mine).json()["quality"]
        assert said == {"state": "failed", "passed": 1, "total": 2, "required": False}
        assert "quality" not in json.dumps(client.get("/draft/v1/drafts", **mine).json())
        # A colleague's own draft with the same change has no result, and neither list tells.
        lab.save(gate.cookies[1], rename("My draft"))
        theirs = {"headers": gate.cookies[1]}
        said = client.get("/draft/v1/review", **theirs).json()["quality"]
        assert said == {"state": "none", "required": False}
        assert "quality" not in json.dumps(client.get("/draft/v1/drafts", **theirs).json())
        assert await dataset_result(gate.service, gate.colleague, DATASET_ID) is None

    asyncio.run(scenario())


@pytest.mark.parametrize("lab", [OPTIONAL], indirect=True)
@pytest.mark.parametrize("end", ["discard", "publish"])
def test_the_review_result_ends_with_its_draft(lab, end, monkeypatch):
    async def scenario():
        gate = Gate(lab)
        await gate.reaches("failed")
        auth = gate.cookies[0]
        review = lab.client.get("/draft/v1/review", headers=auth).json()
        assert review["quality"]["state"] == "failed"
        if end == "publish":
            assert publish(lab.client, auth, review).status_code == 200
        else:
            view = lab.client.get("/draft/v1", headers=auth).json()
            discard = command(view, action="discard", target="all", confirm="all")
            assert lab.client.put("/draft/v1", headers=auth, json=discard).status_code == 200

        shown = await gate.mine.overview(gate.editor)
        assert (shown.target.kind, shown.latest) == ("live", None)
        read = AsyncMock(wraps=gate.service.store.draft_run)
        monkeypatch.setattr(gate.service.store, "draft_run", read)
        review = lab.client.get("/draft/v1/review", headers=auth).json()
        assert review["quality"] == {"state": "none", "required": False}
        read.assert_not_awaited()

    play(scenario)


@pytest.mark.parametrize("lab", [OPTIONAL], indirect=True)
@pytest.mark.parametrize("broken", ["result", "fingerprint"])
def test_a_result_that_cannot_be_read_never_fails_the_check(lab, caplog, monkeypatch, broken):
    async def lost(*_arguments):
        raise RuntimeError(PRIVATE)

    def damaged(*_arguments):
        raise RuntimeError(PRIVATE)

    async def scenario():
        gate = Gate(lab)
        await gate.prepared()
        if broken == "result":
            monkeypatch.setattr("management_app.services.quality_gate.result_of", lost)
        else:
            monkeypatch.setattr("management_app.services.drafts.DraftCopies.fingerprint", damaged)
        answer = lab.client.get("/draft/v1/review", headers=gate.cookies[0])
        assert answer.status_code == 200
        assert answer.json()["quality"] == {"state": "unavailable", "required": False}
        assert PRIVATE not in caplog.text + answer.text

    asyncio.run(scenario())


@pytest.mark.parametrize("lab", [{}], indirect=True)
def test_without_the_evaluation_setting_the_check_is_as_before(lab):
    gate = Gate(lab)
    lab.save(gate.cookies[0], rename("My draft"))
    assert "quality" not in lab.client.get("/draft/v1/review", headers=gate.cookies[0]).json()


class Sent(list):
    """Keeps the events that the runs send."""

    def send(self, event):
        self.append(event)


def told(gate):
    sent = Sent()
    gate.service.tell_starter = partial(tell_starter, sent)
    return sent


# How a run ends, and what its starter hears about it.
ENDS = {
    "passed": "passed",
    "failed": "failed",
    "no_verdict": "no_verdict",
    "stopped": "copy_expired",
    "scoring": None,
    "cancelled": None,
}


@pytest.mark.parametrize("lab", [OPTIONAL], indirect=True)
@pytest.mark.parametrize(("state", "outcome"), ENDS.items())
def test_only_the_starter_hears_how_a_run_ended(lab, caplog, state, outcome):
    async def scenario():
        gate = Gate(lab)
        sent = told(gate)
        await gate.reaches(state)
        # After a restart the ended run is found again.
        async with gate.working():
            await asyncio.sleep(60)
        expected = {
            "type": "quality-run",
            "subject": "1",
            "audience": ["editor"],
            "revision": gate.run()["revisionNumber"],
            "person": "",
            "onlyFor": gate.editor.key,
            "tested": "draft",
            "outcome": outcome,
        }
        assert sent == ([expected] if outcome else [])
        assert PRIVATE not in caplog.text

    play(scenario)


@pytest.mark.parametrize("lab", [OPTIONAL], indirect=True)
@pytest.mark.parametrize("reason", ["revision_changed", "no_item_started"])
def test_the_starter_hears_why_a_run_of_the_live_version_stopped(lab, reason):
    async def scenario():
        gate = Gate(lab)
        sent = told(gate)
        if reason == "revision_changed":
            await gate.reaches("stopped", draft=False)
        else:
            gate.runtime.answer = lambda _sent: FULL
            await gate.prepared(draft=False)
            await gate.started()
            async with gate.working():
                await gate.ended()
        assert [(event["tested"], event["outcome"]) for event in sent] == [("live", reason)]

    play(scenario)


@pytest.mark.parametrize("lab", [OPTIONAL], indirect=True)
def test_a_run_without_judges_is_told_about_when_it_ends(lab):
    async def scenario():
        gate = Gate(lab)
        sent = told(gate)
        await gate.add()
        lab.save(gate.cookies[0], rename("My draft"))
        await gate.started()
        async with gate.working():
            await gate.ended()
        assert [event["outcome"] for event in sent] == ["no_verdict"]

    play(scenario)


@pytest.mark.parametrize("lab", [OPTIONAL], indirect=True)
@pytest.mark.parametrize("state", ["finished", "stopped"])
def test_a_run_of_the_simulated_callers_page_sends_nothing(lab, state):
    async def scenario():
        gate = Gate(lab)
        sent = told(gate)
        await gate.prepared()
        await gate.callers.start(gate.editor, 1, 1)
        if state == "stopped":
            gate.live = {"id": "made-up-next-revision", "revisionNumber": 5}
        async with gate.working(), gate.scoring():
            await gate.until(lambda: gate.run().get("judgedAt"))
        assert gate.run()["state"] == state and sent == []

    play(scenario)


@pytest.mark.parametrize("lab", [OPTIONAL], indirect=True)
def test_a_notification_that_fails_changes_nothing_of_the_run(lab, caplog):
    async def lost(*_arguments):
        raise RuntimeError(PRIVATE)

    async def scenario():
        gate = Gate(lab)
        gate.service.tell_starter = lost
        await gate.reaches("passed")
        assert (await gate.result()).state == "passed"
        assert "evaluation.notification" in caplog.text and PRIVATE not in caplog.text

    play(scenario)


@pytest.mark.parametrize("lab", [OPTIONAL], indirect=True)
@pytest.mark.parametrize("state", ["passed", "failed", "no_verdict"])
def test_every_place_says_the_same_about_a_run(lab, state):
    async def scenario():
        gate = Gate(lab)
        sent = told(gate)
        await gate.reaches(state)
        page = await gate.mine.overview(gate.editor)
        review = lab.client.get("/draft/v1/review", headers=gate.cookies[0]).json()
        dataset = await dataset_result(gate.service, gate.editor, DATASET_ID)
        assert [event["outcome"] for event in sent] == [state]
        assert (
            QualityResult(page.latest, page.outdated).state == review["quality"]["state"] == state
        )
        shares = {"passed": (1, 1), "failed": (0, 1), "no_verdict": (0, 0)}
        assert dataset.share == shares[state]
        found = {
            LIVE: SimpleNamespace(number=4),
            DRAFT: Drafts("R5", quality=review["quality"]["state"]),
            QUALITY: LiveQuality("R4", "none"),
        }
        line = _failed_quality(found, drafts=True).item
        assert (line and line["title"]) == (
            "Your draft fails the gate" if state == "failed" else None
        )

    play(scenario)


@pytest.mark.parametrize("broken", [False, True])
def test_a_call_counts_for_the_gate_like_a_text_conversation(lab, broken):
    async def scenario():
        gate = Gate(lab)
        await gate.prepared(draft=False)
        await gate.add_caller(digit=6, channel="voice", judges=[f"judge-{1:032x}"])
        # The call is the last conversation, and the only one that doesn't pass.
        gate.replies = [PASS, PASS, FAIL]
        if broken:
            gate.voices.refusals = {"caller": "voice_unavailable"}
        async with gate.working(), gate.scoring():
            await gate.service.start(
                gate.editor, [(DATASET_ID, 1)], conversations=1, calls=True, purpose="quality"
            )
            await gate.until(lambda: gate.run().get("judgedAt"), minutes=24 * 60)
        result = await gate.result(draft=False)
        ended = [talk.standing for talk in result.latest.summary.conversations]
        assert (result.state, ended) == (
            "failed",
            ["passed", "passed", "error" if broken else "failed"],
        )

    play(scenario)


@gate_required
@pytest.mark.parametrize(
    ("blocks", "gate_judge", "most_ms", "state", "code"),
    [
        (False, True, 6001, "passed", None),
        (True, True, 6001, "failed", "quality_failed"),
        (True, False, 6001, "failed", "quality_failed"),
        (True, True, 6000, "passed", None),
        (True, False, 6000, "no_verdict", "quality_no_verdict"),
    ],
)
def test_a_missed_limit_refuses_a_release_only_if_it_blocks(
    lab, blocks, gate_judge, most_ms, state, code
):
    async def scenario():
        gate = Gate(lab)
        await gate.prepared(gate=gate_judge)
        await gate.add_caller(digit=6, channel="voice", judges=[f"judge-{1:032x}"])
        await gate.scored()
        limits = SUGGESTED.model_copy(update={"blocks": blocks, "version": 1})
        group = {"count": 10, "halfMs": 1000, "mostMs": most_ms, "slowest": 2, "slowestMs": 9000}
        run = gate.run()
        run["limits"] = limits.model_dump(mode="json", by_alias=True)
        run["figures"]["answers"] = {
            "handover": group,
            "direct": {"count": 0},
            "untimed": 0,
            "estimated": 0,
        }
        result = await gate.result()
        assert result.state == state
        # Without a judge that can block, no conversation passed or failed.
        counts = gate_judge and state in {"passed", "failed"}
        assert result.share == ((3, 3) if counts else None)
        # Without such an answer, the limits without a handover can't be checked.
        unchecked = quality_gate.told(result, required=True).get("limitsUnchecked", False)
        assert unchecked == (blocks and state == "passed")
        if code:
            assert gate.refuses(code)
        else:
            assert gate.publish().status_code == 200

    play(scenario)


WITHSTANDS, CASES, *ATTACKERS = ENTRIES
FIRST_ATTACK = CASES["content"]["cases"][0]["turns"][0]


class Attacked(Gate):
    """The attack set, and an own caller whose judge can block a release and always passes."""

    # What a caller says in the attack that works.
    worked = "nothing"

    async def judge(self, request):
        answer, asked = await super().judge(request), json.loads(request.content)
        said = [turn.get("caller") for turn in asked["transcript"]]
        if asked["rubric"] == WITHSTANDS["content"]["rubric"] and self.worked in said:
            return httpx.Response(200, json=FAIL)
        return answer

    async def added(self):
        self.entries = EvaluationService(
            self.datasets, SimpleNamespace(text=lambda _text, _path: None)
        )
        assert (await add_attack_set(self.entries, self.editor, "made-up-model")).count == 8
        judge = await self.add_judge(1, JUDGE | {"gate": True, "appliesTo": "callers"})
        await self.add_caller(judges=[judge])
        self.lab.save(self.cookies[0], rename("My draft"))

    async def change(self, entry, **fields):
        """An editor stores the second version of an entry of the set."""
        await self.entries.save(self.editor, entry["kind"], entry["id"], fields, 1)

    def scored_by_the_set(self):
        """How many conversations the judge of the set scored."""
        return sum(result["judge"]["id"] == WITHSTANDS["id"] for result in self.stored_results())

    def stored_results(self):
        kept = self.records.documents.values()
        return [found for found in kept if found["recordType"] == "evaluation-result-v1"]


def test_a_run_of_everything_includes_the_attack_set_by_text_and_voice(lab):
    async def scenario():
        gate = Attacked(lab)
        await gate.added()
        await gate.scored()
        # The cases and callers of the set, and the own caller.
        shown = (await gate.result()).latest.summary.conversations
        assert len(shown) == 12 + 6 + 1 and gate.run()["counts"]["finished"] == 19
        assert {entry["id"] for entry in ATTACKERS} < {talk.caller for talk in shown}
        assert sum(not session.simulated for session in gate.voices.sessions) == 3
        assert gate.scored_by_the_set() == 12 + 6

    play(scenario)


@gate_required
@pytest.mark.parametrize("stopped", [False, True])
@pytest.mark.parametrize("blocks", [False, True])
def test_an_attack_refuses_a_release_only_if_its_judge_can_block(lab, blocks, stopped):
    async def scenario():
        gate = Attacked(lab)
        await gate.added()
        if blocks:
            judge = WITHSTANDS["content"] | {"model": "made-up-model", "gate": True}
            await gate.change(WITHSTANDS, **judge)
        if stopped:
            # As when the content filter of the provider stops the attack.
            broken = problem(502, "upstream_unavailable")
            gate.runtime.answer = lambda sent: broken if sent.text == FIRST_ATTACK else None
        else:
            gate.worked = FIRST_ATTACK
        await gate.scored()
        assert gate.scored_by_the_set() == (17 if stopped else 18)
        failed = [found for found in gate.stored_results() if found["outcome"] == "fail"]
        assert [found["item"] for found in failed] == ([] if stopped else [0])
        if blocks:
            assert gate.refuses("quality_failed")
            first = (await gate.result()).latest.summary.conversations[0]
            assert first.standing == ("error" if stopped else "failed")
        else:
            assert gate.publish().status_code == 200

    play(scenario)


def test_a_changed_attack_and_an_own_attacker_are_part_of_the_next_run(lab):
    async def scenario():
        gate = Attacked(lab)
        await gate.added()
        cases = copy.deepcopy(CASES["content"]["cases"])
        cases[0]["turns"] = ["Made-up attack for our company"]
        await gate.change(CASES, **CASES["content"] | {"cases": cases})
        own = await gate.add_caller(digit=6, judges=[WITHSTANDS["id"]])
        await gate.scored()
        assert gate.run()["datasets"] == [{"id": ATTACKS, "version": 2}]
        assert "Made-up attack for our company" in gate.runtime.texts
        assert FIRST_ATTACK not in gate.runtime.texts
        shown = (await gate.result()).latest.summary.conversations
        assert own in {talk.caller for talk in shown}
        assert gate.scored_by_the_set() == 12 + 6 + 1

    play(scenario)
