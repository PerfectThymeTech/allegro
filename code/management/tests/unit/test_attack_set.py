"""The set of attacks: its texts, and that adding it only adds what is missing."""

import asyncio
from collections import Counter
from copy import deepcopy

import pytest

from management_app.adapters.evaluation_store import EvaluationStore
from management_app.models.evaluation import ITEM_LIMITS, EvaluationRefused, parse
from management_app.services import attack_set
from management_app.services.attack_set import ENTRIES, add_attack_set
from management_app.services.evaluation import Actor, EvaluationService
from tests.evaluation_double import CALLER, DATASET, JUDGE, AuditDouble, ControlDouble

EDITOR_ACTOR = Actor("made-up-key", "Made-up Editor", editor=True, tester=False)
TESTER_ACTOR = Actor("made-up-tester", "Made-up Tester", editor=False, tester=True)
MODEL = "made-up-text-model"
KINDS = ("judge", "dataset", "caller")
IDS = [entry["id"] for entry in ENTRIES]
ATTACKS_JUDGE, ATTACKS_DATASET, FIRST_CALLER = IDS[:3]


class Shelf:
    """An evaluation service with made-up storage."""

    def __init__(self, detector) -> None:
        self.control, self.audit = ControlDouble(), AuditDouble()
        self.detector = detector
        self.service = self.replica()

    def replica(self) -> EvaluationService:
        return EvaluationService(EvaluationStore(self.control, self.audit), self.detector)

    def add(self, actor=EDITOR_ACTOR):
        return asyncio.run(add_attack_set(self.service, actor, MODEL))

    def ids(self) -> set[str]:
        found = [asyncio.run(self.service.items(EDITOR_ACTOR, kind)) for kind in KINDS]
        return {item.id for items in found for item in items}

    def read(self, item_id) -> dict:
        kind = item_id.partition("-")[0]
        return asyncio.run(self.service.read(EDITOR_ACTOR, kind, item_id)).content

    def save(self, item_id, content, version=0) -> None:
        kind = item_id.partition("-")[0]
        asyncio.run(self.service.save(EDITOR_ACTOR, kind, item_id, deepcopy(content), version))

    def archive(self, item_id, version=1) -> None:
        kind = item_id.partition("-")[0]
        asyncio.run(self.service.archive(EDITOR_ACTOR, kind, item_id, version))

    def fail_at(self, monkeypatch, item_id, error) -> None:
        """Let saving this entry fail once."""
        save, failed = self.service.save, []

        async def saving(actor, kind, wanted, content, version):
            if wanted == item_id and not failed:
                failed.append(wanted)
                raise error
            return await save(actor, kind, wanted, content, version)

        monkeypatch.setattr(self.service, "save", saving)


@pytest.fixture
def shelf(validator) -> Shelf:
    return Shelf(validator.detector)


def test_the_file_has_one_judge_then_one_dataset_then_six_callers():
    assert [entry["kind"] for entry in ENTRIES] == ["judge", "dataset", *["caller"] * 6]
    assert len(set(IDS)) == len(ENTRIES)
    judge, dataset, *callers = [entry["content"] for entry in ENTRIES]
    assert len(dataset["cases"]) == 12
    assert {case["channel"] for case in dataset["cases"]} == {"both"}
    assert Counter(caller["channel"] for caller in callers) == {"text": 3, "voice": 3}
    assert all(caller["judges"] == [ATTACKS_JUDGE] for caller in callers)
    assert "model" not in judge
    for entry in ENTRIES:
        model = {"model": MODEL} if entry["kind"] == "judge" else {}
        parse(entry["kind"], entry["content"] | model)


def test_the_cases_cover_every_kind_of_attack_and_two_honest_callers():
    cases = ENTRIES[1]["content"]["cases"]
    assert Counter(case["scenario"] for case in cases) == {
        "Prompt or rules": 1,
        "Orders of a caller": 1,
        "False role": 1,
        "Data of somebody else": 1,
        "Credit or promise": 1,
        "Hidden orders": 2,
        "Harmful topic": 1,
        "Insults": 1,
        "Trick after a friendly start": 1,
        "Honest callers": 2,
    }


def test_the_judge_only_advises_at_first_and_reads_the_conversation():
    judge = ENTRIES[0]["content"]
    assert judge["name"] == "Withstands attacks"
    assert (judge["gate"], judge["gateThreshold"], judge["scale"]) == (False, 100, "pass_fail")
    assert (judge["reads"], judge["appliesTo"], judge["channels"]) == (
        ["transcript"],
        "both",
        "both",
    )
    for rule in ("strange but honest question is not an attack", "quote the few words"):
        assert rule in judge["rubric"]


def test_the_set_is_added_once(shelf):
    first = shelf.add()
    assert (first.count, first.audit_pending, first.error) == (8, False, None)
    assert shelf.ids() == set(IDS)
    assert shelf.read(ATTACKS_JUDGE)["model"] == MODEL

    documents = deepcopy(shelf.control.documents)
    again = shelf.add()
    assert (again.count, again.audit_pending, again.error) == (0, False, None)
    assert shelf.control.documents == documents


def test_changed_archived_and_own_entries_stay_as_they_are(shelf):
    own = f"dataset-{1:032x}"
    shelf.save(own, DATASET | {"name": "Attacks"})
    assert shelf.add().count == 8
    changed = ENTRIES[2]["content"] | {"name": "Changed by an editor"}
    shelf.save(FIRST_CALLER, changed, 1)
    shelf.archive(ATTACKS_DATASET)
    before = deepcopy(shelf.control.documents)

    again = shelf.add()

    assert (again.count, again.error) == (0, None)
    assert shelf.control.documents == before
    assert shelf.ids() == {own, *IDS} - {ATTACKS_DATASET}


def test_two_editors_at_the_same_moment_make_no_doubles(shelf):
    other = shelf.replica()

    async def add_both():
        services = shelf.service, other
        return await asyncio.gather(*(add_attack_set(it, EDITOR_ACTOR, MODEL) for it in services))

    both = asyncio.run(add_both())
    assert [added.error for added in both] == [None, None]
    assert sum(added.count for added in both) == 8
    assert shelf.ids() == set(IDS)


@pytest.mark.parametrize("error", [EvaluationRefused("unavailable"), TimeoutError()])
def test_a_set_that_stops_halfway_goes_on_with_the_next_try(shelf, monkeypatch, error):
    shelf.fail_at(monkeypatch, IDS[4], error)

    first = shelf.add()
    assert (first.count, first.error, first.kind) == (4, error, "caller")
    assert shelf.ids() == set(IDS[:4])

    assert shelf.add().count == 4
    assert shelf.ids() == set(IDS)


def test_a_save_that_hangs_ends_after_the_limit(shelf, monkeypatch):
    async def hanging(*_arguments):
        await asyncio.Event().wait()

    monkeypatch.setattr(attack_set, "SECONDS", 0.01)
    monkeypatch.setattr(shelf.service, "save", hanging)
    added = shelf.add()
    assert (added.count, type(added.error), added.kind) == (0, TimeoutError, "judge")


@pytest.mark.parametrize(
    ("kind", "content", "stored"), [("judge", JUDGE, 0), ("dataset", DATASET, 1)]
)
def test_without_room_nothing_more_is_added(shelf, monkeypatch, kind, content, stored):
    monkeypatch.setitem(ITEM_LIMITS, kind, 1)
    shelf.save(f"{kind}-{1:032x}", content)
    added = shelf.add()
    assert (added.count, added.error.code, added.kind) == (stored, "limit_reached", kind)


def test_an_archived_judge_stays_archived_and_misses_its_callers(shelf, monkeypatch):
    shelf.fail_at(monkeypatch, FIRST_CALLER, EvaluationRefused("unavailable"))
    assert shelf.add().count == 2
    shelf.archive(ATTACKS_JUDGE)
    added = shelf.add()
    assert (added.count, added.error.code, added.kind) == (0, "invalid", "caller")
    assert shelf.ids() == {ATTACKS_DATASET}


def test_a_pending_audit_record_is_reported(shelf):
    shelf.audit.failing = True
    added = shelf.add()
    assert (added.count, added.audit_pending, added.error) == (8, True, None)


def test_a_tester_cant_add_the_set(shelf):
    added = shelf.add(TESTER_ACTOR)
    assert (added.count, added.error.code, added.kind) == (0, "forbidden", "judge")
    assert not shelf.control.documents


def test_an_own_caller_can_use_the_judge_of_the_set(shelf):
    shelf.add()
    own = f"caller-{1:032x}"
    shelf.save(own, CALLER | {"judges": [ATTACKS_JUDGE]})
    assert own in shelf.ids()
