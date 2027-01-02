"""The set of attacks: its texts, that adding it only adds what is missing, and what pages say."""

import asyncio
from collections import Counter
from copy import deepcopy
from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException

from management_app.adapters.evaluation_store import EvaluationStore
from management_app.models.evaluation import ITEM_LIMITS, EvaluationRefused, parse
from management_app.services import attack_set
from management_app.services.attack_set import ENTRIES, Added, add_attack_set
from management_app.services.evaluation import Actor, EvaluationService
from management_app.state import attack_set as button
from tests.evaluation_double import CALLER, DATASET, JUDGE, AuditDouble, ControlDouble
from tests.integration.test_live_composition import reflex_environment  # noqa: F401  (fixture)
from tests.unit.test_callers_state import CARD_ID, Library, run, typed
from tests.unit.test_datasets_state import Page
from tests.unit.test_overview_state import EDITOR, TESTER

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


HERE = "The attack set is already here. Nothing was added."
NOT_ADDED, INCOMPLETE = "The attack set wasn't added. ", "The attack set isn't complete. "
NO_STORAGE = "The storage can't be reached right now. Try again."


class Datasets(Page):
    """The Datasets page with the name of the text model that the agents use."""

    def __init__(self, monkeypatch, detector) -> None:
        super().__init__(monkeypatch, detector)
        self.model = {"status": {"text": {"deployment": MODEL}}}
        self.app.editor_services = SimpleNamespace(request=self.answer_status)
        monkeypatch.setattr(button, "app_state", lambda: self.app)

    async def answer_status(self, *_arguments, **_options) -> httpx.Response:
        return httpx.Response(200, json=self.model)

    def press(self):
        asyncio.run(self.run(self.state.add_attacks()))
        assert not self.state.attacks_adding
        return self.state.result, self.state.attacks_trouble


@pytest.fixture
def datasets(monkeypatch, validator) -> Datasets:
    page = Datasets(monkeypatch, validator.detector)
    asyncio.run(page.store("Attacks"))
    asyncio.run(page.open(EDITOR))
    return page


def test_datasets_says_how_many_came_and_opens_the_new_dataset(datasets):
    assert datasets.press() == ("8 entries of the attack set added.", "")
    page = datasets.state
    assert (page.selected, len(page.details["cases"])) == (ATTACKS_DATASET, 12)
    assert page.count == 2 and page.coverage["scenarios"]

    other = next(row["id"] for row in page.rows if row["id"] != ATTACKS_DATASET)
    asyncio.run(datasets.run(page.select(other)))
    assert datasets.press() == (HERE, "")
    assert page.selected == other and page.result_id == 2


def test_datasets_says_that_an_audit_record_is_pending(datasets):
    datasets.audit.failing = True
    message = "8 entries of the attack set added. Its audit record is still to be written."
    assert datasets.press() == (message, "")


@pytest.mark.parametrize(
    ("added", "message", "trouble"),
    [
        (Added(1, False), "1 entry of the attack set added.", ""),
        (
            Added(3, False, EvaluationRefused("unavailable"), "caller"),
            "3 entries of the attack set added.",
            INCOMPLETE + NO_STORAGE,
        ),
        (Added(0, False, TimeoutError(), "caller"), "", INCOMPLETE + NO_STORAGE),
        (Added(0, False, RuntimeError("private")), "", NOT_ADDED + NO_STORAGE),
        (
            Added(0, False, EvaluationRefused("limit_reached"), "judge"),
            "",
            f"{NOT_ADDED}There can be {ITEM_LIMITS['judge']} judges. Archive one first.",
        ),
        (
            Added(0, False, EvaluationRefused("limit_reached"), "dataset"),
            "",
            f"{INCOMPLETE}There can be {ITEM_LIMITS['dataset']} datasets. Archive one first.",
        ),
        (
            Added(0, False, EvaluationRefused("limit_reached"), "caller"),
            "",
            f"{INCOMPLETE}There can be {ITEM_LIMITS['caller']} simulated callers. "
            "Archive one first.",
        ),
        (
            Added(0, False, EvaluationRefused("invalid", (("judges.0", "not_found"),)), "caller"),
            "",
            f"{INCOMPLETE}Its judge was archived or changed, so its simulated callers can't be "
            "added.",
        ),
        (
            Added(0, False, EvaluationRefused("forbidden"), "judge"),
            "",
            NOT_ADDED + "Only editors can add it.",
        ),
    ],
)
def test_every_result_has_its_message(datasets, monkeypatch, added, message, trouble):
    async def adding(*_arguments):
        return added

    monkeypatch.setattr(button, "add_attack_set", adding)
    assert datasets.press() == (message, trouble)


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (HTTPException(401, "private"), "Your session has ended. Sign in again."),
        (EvaluationRefused("forbidden"), "Only editors can add it."),
        (EvaluationRefused("unavailable"), NO_STORAGE),
    ],
)
def test_nothing_starts_for_someone_who_may_not_change_anything(
    datasets, monkeypatch, error, reason
):
    def refusing(*_arguments):
        raise error

    monkeypatch.setattr(button, "editing", refusing)
    assert datasets.press() == ("", NOT_ADDED + reason)
    assert ATTACKS_JUDGE not in datasets.control.documents


def test_a_tester_who_calls_the_event_adds_nothing(datasets):
    asyncio.run(datasets.open(TESTER))
    assert not datasets.state.can_create
    assert datasets.press() == ("", NOT_ADDED + "Only editors can add it.")
    assert ATTACKS_JUDGE not in datasets.control.documents


def test_without_a_model_name_nothing_is_added_until_the_next_try(datasets):
    found, datasets.model = datasets.model, {"status": {}}
    trouble = "The name of the text model can't be read right now. Try again."
    assert datasets.press() == ("", NOT_ADDED + trouble)
    assert ATTACKS_JUDGE not in datasets.control.documents

    datasets.model = found
    assert datasets.press() == ("8 entries of the attack set added.", "")


def test_the_warning_ends_with_a_reload(datasets):
    datasets.model = {}
    assert datasets.press()[1]
    asyncio.run(datasets.run(datasets.state.load()))
    assert datasets.state.attacks_trouble == ""


def test_a_second_click_while_adding_does_nothing(datasets):
    async def twice():
        first = datasets.state.add_attacks()
        await anext(first)
        assert datasets.state.attacks_adding
        assert [event async for event in datasets.state.add_attacks()] == []
        assert ATTACKS_JUDGE not in datasets.control.documents
        await datasets.run(first)

    asyncio.run(twice())
    assert datasets.state.result == "8 entries of the attack set added."
    assert datasets.state.result_id == 1


class Callers(Library):
    """The Simulated callers page with the name of the text model that the agents use."""

    def __init__(self, monkeypatch, validator) -> None:
        super().__init__(monkeypatch, validator)
        self.model = {"status": {"text": {"deployment": MODEL}}}
        self.app.editor_services = SimpleNamespace(request=self.answer_status)
        monkeypatch.setattr(button, "app_state", lambda: self.app)

    async def answer_status(self, *_arguments, **_options) -> httpx.Response:
        return httpx.Response(200, json=self.model)


@pytest.fixture
def callers(monkeypatch, validator) -> Callers:
    return Callers(monkeypatch, validator)


def test_callers_says_how_many_came_and_reads_the_list_again(callers):
    page = callers.page(EDITOR, link=CARD_ID)
    opened = page.reset_id
    run(page.add_attacks())
    assert (page.message, page.attacks_trouble) == ("8 entries of the attack set added.", "")
    assert len(page.rows) == 8 and page.count == "8"
    assert "Withstands attacks" in [judge["name"] for judge in page.judges]
    # The open caller stays as it is, also for text that is still on its way.
    assert (page.status, page.selected, page.reset_id) == ("ready", CARD_ID, opened)

    run(page.add_attacks())
    assert (page.message, page.message_id, len(page.rows)) == (HERE, 2, 8)


def test_callers_keeps_what_an_editor_typed(callers):
    page = callers.page(EDITOR, link=CARD_ID)
    typed(page)
    callers.audit.failing = True
    run(page.add_attacks())
    assert page.message.startswith("8 entries of the attack set added. ")
    assert page.message.endswith("still pending.")
    assert page.dirty and page.question == "" and len(page.rows) == 8
    assert page.draft["instructions"] != page.saved["instructions"]


def test_an_empty_callers_page_opens_the_first_one(callers):
    for item_id in [row["id"] for row in callers.page(EDITOR).rows]:
        callers.archive(item_id)
    page = callers.page(EDITOR)
    assert page.rows == []
    run(page.add_attacks())
    assert len(page.rows) == 6 and page.selected == page.rows[0]["id"] and page.saved


def test_callers_keeps_its_list_when_the_storage_fails_and_a_reload_ends_the_warning(callers):
    page = callers.page(EDITOR, link=CARD_ID)
    callers.control.failing = True
    run(page.add_attacks())
    assert (page.status, len(page.rows), page.message) == ("ready", 2, "")
    assert page.attacks_trouble == NOT_ADDED + NO_STORAGE
    callers.control.failing = False
    run(page.load())
    assert page.attacks_trouble == ""
