"""The limits for the time to the answer in made-up storage."""

import asyncio
import json

import pytest

from management_app.models.answer_limits import SUGGESTED
from management_app.models.evaluation import KINDS, EvaluationRefused
from management_app.services.evaluation import Actor
from tests.evaluation_double import JUDGE, JUDGE_ID
from tests.integration.test_evaluation import EDITOR, NOBODY, TESTER, evaluation

__all__ = ["evaluation"]
RECORD = "answer-limits"
LIMITS = {
    "handoverHalfMs": 5000,
    "handoverMostMs": 7000,
    "directHalfMs": 2000,
    "directMostMs": 2000,
    "blocks": True,
}
OTHER = Actor("made-up-other-id", "Other Editor", editor=True, tester=False)


def test_the_suggested_limits_apply_until_an_editor_saves_others(evaluation):
    async def scenario():
        service, control = evaluation.service, evaluation.control
        await evaluation.judge()
        before = [
            (await service.items(EDITOR, kind), await service.counts(EDITOR)) for kind in KINDS
        ]
        assert await service.limits(TESTER) == SUGGESTED
        assert RECORD not in control.documents
        saved = await service.save_limits(EDITOR, LIMITS, 0)
        assert not saved.audit_pending and saved.limits.version == 1
        for reader in (EDITOR, TESTER):
            assert await service.limits(reader) == saved.limits
        assert saved.limits.model_dump(mode="json", by_alias=True) == LIMITS | {"version": 1}
        advice = await service.save_limits(OTHER, LIMITS | {"blocks": False}, 1)
        assert (advice.limits.version, advice.limits.blocks) == (2, False)
        # Lists and counts know nothing of this record.
        after = [
            (await service.items(EDITOR, kind), await service.counts(EDITOR)) for kind in KINDS
        ]
        assert after == before

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("changes", "problems"),
    [
        ({"directHalfMs": 400}, (("directHalfMs", "out_of_range"),)),
        ({"handoverMostMs": 60_100}, (("handoverMostMs", "out_of_range"),)),
        ({"directHalfMs": 1950}, (("directHalfMs", "out_of_range"),)),
        ({"handoverHalfMs": "5000"}, (("handoverHalfMs", "invalid"),)),
        ({"blocks": 1}, (("blocks", "invalid"),)),
        ({"made-up": 1}, (("", "unknown"),)),
        (
            {"handoverMostMs": 4900, "directMostMs": 1900},
            (("handoverMostMs", "too_low"), ("directMostMs", "too_low")),
        ),
    ],
)
def test_a_value_outside_the_rules_is_refused_at_its_field(evaluation, changes, problems):
    save = evaluation.service.save_limits(EDITOR, LIMITS | changes, 0)
    asyncio.run(evaluation.refused("invalid", save, problems))


def test_a_missing_field_and_other_content_are_refused(evaluation):
    async def scenario():
        rest = {name: value for name, value in LIMITS.items() if name != "blocks"}
        save = evaluation.service.save_limits
        await evaluation.refused("invalid", save(EDITOR, rest, 0), (("blocks", "missing"),))
        await evaluation.refused("invalid", save(EDITOR, "made-up", 0), (("", "invalid"),))

    asyncio.run(scenario())


def test_only_editors_save_and_nobody_without_a_role_reads(evaluation):
    async def scenario():
        service = evaluation.service
        await evaluation.refused("forbidden", service.save_limits(TESTER, LIMITS, 0))
        await evaluation.refused("forbidden", service.save_limits(NOBODY, LIMITS, 0))
        await evaluation.refused("forbidden", service.limits(NOBODY))
        assert evaluation.control.calls == evaluation.audit.calls == []

    asyncio.run(scenario())


def test_of_two_editors_only_the_first_one_saves(evaluation):
    async def scenario():
        service = evaluation.service
        await evaluation.refused("conflict", service.save_limits(EDITOR, LIMITS, 1))
        results = await asyncio.gather(
            service.save_limits(EDITOR, LIMITS, 0),
            service.save_limits(OTHER, LIMITS | {"blocks": False}, 0),
            return_exceptions=True,
        )
        assert results[0].limits.version == 1
        assert isinstance(results[1], EvaluationRefused) and results[1].code == "conflict"
        await evaluation.refused("conflict", service.save_limits(OTHER, LIMITS, 0))

    asyncio.run(scenario())


def test_a_change_from_another_process_is_never_overwritten(evaluation):
    async def scenario():
        service, control = evaluation.service, evaluation.control
        await service.save_limits(EDITOR, LIMITS, 0)
        read = control.read_item

        async def moved_on(**about):
            found = await read(**about)
            control.documents[RECORD]["_etag"] = "newer"
            return found

        control.read_item = moved_on
        with pytest.raises(EvaluationRefused, match=r"^conflict$"):
            await service.save_limits(EDITOR, LIMITS, 1)
        assert control.documents[RECORD]["version"] == 1

    asyncio.run(scenario())


def test_each_change_has_one_audit_record_with_numbers_and_references_only(evaluation):
    async def scenario():
        service, audit = evaluation.service, evaluation.audit
        audit.failing = True
        assert (await service.save_limits(EDITOR, LIMITS, 0)).audit_pending
        await evaluation.refused("audit_pending", service.save_limits(EDITOR, LIMITS, 1))
        audit.failing = False
        await service.save_limits(EDITOR, LIMITS | {"blocks": False}, 1)
        records = list(audit.documents.values())
        assert [(record["id"], record["blocks"]) for record in records] == [
            (f"{RECORD}-v1", True),
            (f"{RECORD}-v2", False),
        ]
        for record in records:
            assert record["action"] == "limits" and record["actorId"] == EDITOR.key
            assert EDITOR.name not in json.dumps(record)
            assert {name: record[name] for name in LIMITS if name != "blocks"} == {
                name: value for name, value in LIMITS.items() if name != "blocks"
            }

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "damage",
    [
        {"directMostMs": 1900},
        {"version": 0},
        {"recordType": "evaluation-item-v1"},
        {"changedBy": None},
        {"made-up": 1},
    ],
)
def test_a_damaged_record_and_a_store_that_fails_are_unavailable(evaluation, damage):
    async def scenario():
        service, control = evaluation.service, evaluation.control
        await service.save_limits(EDITOR, LIMITS, 0)
        control.documents[RECORD] |= damage
        await evaluation.refused("unavailable", service.limits(TESTER))
        await evaluation.refused("unavailable", service.save_limits(EDITOR, LIMITS, 1))
        control.failing = True
        await evaluation.refused("unavailable", service.limits(EDITOR))

    asyncio.run(scenario())


def test_the_limits_leave_judges_as_they_are(evaluation):
    async def scenario():
        await evaluation.service.save_limits(EDITOR, LIMITS, 0)
        change = await evaluation.service.save(EDITOR, "judge", JUDGE_ID, JUDGE, 0)
        assert [item.id for item in await evaluation.service.items(EDITOR, "judge")] == [
            change.item.id
        ]

    asyncio.run(scenario())
