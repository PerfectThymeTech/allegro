"""The Judges page state: who may read and change judges, and what survives a refusal."""

import asyncio
import re
from copy import deepcopy
from types import SimpleNamespace

import httpx
import pytest
import reflex as rx
from reflex.istate.data import ReflexURL, RouterData, SessionData

from management_app.adapters.evaluation_store import EvaluationStore
from management_app.models.evaluation import EvaluationRefused
from management_app.models.judging import Finding
from management_app.page_registry import V2
from management_app.services import evaluation
from management_app.services.evaluation import Actor, EvaluationService
from management_app.services.judging import Choice
from management_app.state import judges
from management_app.state.judge_try import JudgeTryState
from management_app.state.judges import JudgesState, judges_badge
from tests.evaluation_double import (
    HANDOVER_JUDGE,
    JUDGE,
    JUDGE_ID,
    PRIVATE,
    SPEECH_JUDGE,
    TOOL_USE_JUDGE,
    TURN_TAKING_JUDGE,
    AuditDouble,
    ControlDouble,
)
from tests.integration.test_live_composition import reflex_environment  # noqa: F401  (fixture)
from tests.unit.test_overview_state import EDITOR, TESTER, composed, connect

HANDOVER_ID, TOOL_USE_ID = f"judge-{2:032x}", f"judge-{3:032x}"
TURNS_ID = f"judge-{4:032x}"
SOMEONE = Actor("made-up-key", "Made-up Editor", editor=True, tester=False)


class Library:
    """The page's state, connected to a signed-in session and made-up storage."""

    def __init__(self, monkeypatch, validator, contents) -> None:
        self.app = composed(monkeypatch, V2)
        self.control, self.audit = ControlDouble(), AuditDouble()
        self.service = EvaluationService(
            EvaluationStore(self.control, self.audit), validator.detector
        )
        self.app.evaluation = self.service
        self.status = {"status": {"text": {"deployment": "made-up-deployment"}}}
        self.app.editor_services = SimpleNamespace(request=self.answer_status)
        monkeypatch.setattr(judges, "_app_state", lambda: self.app)
        monkeypatch.setattr(judges, "_last_read", None)
        for item_id, content in contents.items():
            self.store(item_id, content)

    async def answer_status(self, _sid, _token, method, *, path) -> httpx.Response:
        assert (method, path) == ("GET", "/v1/status")
        return httpx.Response(200, json=self.status)

    def judges(self) -> list[dict]:
        """The stored judges that aren't archived, in the order in which they were added."""
        items = [row for row in self.control.documents.values() if row.get("archived") is False]
        return [self.control.documents[f"{row['id']}-v1"]["content"] for row in items]

    def store(self, item_id, content, version=0) -> None:
        asyncio.run(self.service.save(SOMEONE, "judge", item_id, deepcopy(content), version))

    def page(self, *roles, link="") -> JudgesState:
        root = rx.State(_reflex_internal_init=True)
        state = root.get_substate(JudgesState.get_full_name().split("."))
        self.sid, self.token = connect(self.app, *roles)
        self.visit(state, link)
        return state

    def visit(self, state, link="") -> None:
        query = f"?judge={link}" if link else ""
        root = state.parent_state
        root.router = RouterData(
            session=SessionData(session_id=self.sid, client_token=self.token),
            url=ReflexURL(f"https://console.example.invalid/judges{query}"),
        )
        self.events = run(state.load())

    def follow(self, state, handler) -> None:
        """Run a handler and open the address it asks for, as the browser does."""
        for event in run(handler):
            wanted = re.search(r"judges\?judge=([\w-]+)", str(event))
            self.visit(state, wanted[1] if wanted else "")

    def version(self, item_id) -> int:
        return self.control.documents[item_id]["latestVersion"]


def run(handler) -> list:
    async def collect():
        return [event async for event in handler if event is not None]

    return asyncio.run(collect())


@pytest.fixture
def library(monkeypatch, validator):
    contents = {JUDGE_ID: JUDGE | {"gate": False}, HANDOVER_ID: HANDOVER_JUDGE}
    return Library(monkeypatch, validator, contents | {TOOL_USE_ID: TOOL_USE_JUDGE})


@pytest.mark.parametrize("role", [EDITOR, TESTER])
def test_editors_and_testers_read_the_judges_and_the_first_one_is_selected(library, role):
    page = library.page(role)
    assert page.status == "ready" and page.can_edit is (role == EDITOR)
    assert [row["name"] for row in page.rows] == ["Correct handover", "Task success", "Tool use"]
    assert (page.selected, page.version) == (HANDOVER_ID, 1)
    assert page.saved["maxHandovers"] == 1


@pytest.mark.parametrize("roles", [(), ("Caller.Runtime",)])
def test_someone_with_neither_role_gets_no_judge_data(library, roles):
    library.control.calls.clear()
    page = library.page(*roles)
    assert page.status == "failed" and page.error
    assert page.rows == [] and page.saved == {} and page.selected == ""
    assert library.control.calls == [] and judges_badge(None) is None


def test_without_the_evaluation_setting_nothing_is_read(library):
    del library.app.evaluation
    library.control.calls.clear()
    assert library.page(TESTER).status == "missing"
    assert library.control.calls == [] and judges_badge(None) is None
    assert library.page().status == "failed"


def test_a_link_selects_its_judge_and_an_unknown_one_selects_none(library):
    page = library.page(TESTER, link=TOOL_USE_ID)
    assert page.selected == TOOL_USE_ID and page.saved["type"] == "tool_use"
    asyncio.run(library.service.archive(SOMEONE, "judge", TOOL_USE_ID, 1))
    for link in (TOOL_USE_ID, "judge-unknown", "<script>"):
        library.visit(page, link)
        assert page.status == "ready" and len(page.rows) == 2
        assert page.selected == "" and page.saved == {} and page.unknown_link


@pytest.mark.parametrize("link", ["", HANDOVER_ID])
def test_a_judge_archived_between_the_two_reads_does_not_open(library, link, monkeypatch):
    items = library.service.items

    async def archived_right_after(*arguments):
        found = await items(*arguments)
        await library.service.archive(SOMEONE, "judge", HANDOVER_ID, 1)
        return found

    monkeypatch.setattr(library.service, "items", archived_right_after)
    page = library.page(EDITOR, link=link)
    assert page.status == "ready" and page.unknown_link
    assert (page.selected, page.saved, page.draft) == ("", {}, {})
    assert [row["id"] for row in page.rows] == [JUDGE_ID, TOOL_USE_ID]
    assert (page.count, judges_badge(None).text) == ("2", "2")


def test_a_failed_read_can_be_retried_and_names_no_details(library):
    library.control.failing = True
    page = library.page(TESTER)
    assert page.status == "failed" and page.error and PRIVATE not in page.error
    library.control.failing = False
    run(page.load())
    assert page.status == "ready" and page.error == "" and page.selected == HANDOVER_ID


def test_the_count_is_empty_until_the_first_read_and_then_follows_the_list(library):
    assert judges_badge(None) is None
    page = library.page(TESTER)
    assert (judges_badge(None).text, judges_badge(None).accessible_text) == ("3", "3 judges")
    for number in (HANDOVER_ID, TOOL_USE_ID):
        asyncio.run(library.service.archive(SOMEONE, "judge", number, 1))
    run(page.load())
    assert (judges_badge(None).text, judges_badge(None).accessible_text) == ("1", "1 judge")


TEXT = "Pass when the caller got a new card."


def typed(page, text=TEXT) -> None:
    page.write(text, 1, page.reset_id)


def test_a_save_stores_exactly_the_next_version_and_names_it(library):
    page = library.page(EDITOR, link=JUDGE_ID)
    assert not page.dirty and run(page.save()) == [] and library.version(JUDGE_ID) == 1
    typed(page)
    assert page.dirty
    run(page.save())
    assert library.version(JUDGE_ID) == 2 and (page.version, page.dirty) == (2, False)
    assert page.message == "Version 2 of Task success is stored."
    stored = library.control.documents[f"{JUDGE_ID}-v2"]["content"]
    assert stored == JUDGE | {"gate": False, "rubric": TEXT}
    run(page.save())
    assert library.version(JUDGE_ID) == 2


def test_a_tester_cannot_save_by_calling_the_server(library):
    page = library.page(TESTER, link=JUDGE_ID)
    typed(page)
    run(page.save())
    assert library.version(JUDGE_ID) == 1 and "Only editors" in page.refusal and not page.message


def test_a_conflict_stores_nothing_and_keeps_the_text_until_the_editor_decides(library):
    page = library.page(EDITOR, link=JUDGE_ID)
    typed(page)
    library.store(JUDGE_ID, JUDGE | {"gate": False, "channels": "text"}, 1)
    run(page.save())
    assert library.version(JUDGE_ID) == 2 and page.outdated and page.refusal
    assert page.draft["rubric"] == TEXT and page.dirty

    run(page.load_current())
    assert page.question == "current" and page.draft["rubric"] == TEXT
    page.keep()
    assert page.question == "" and page.draft["rubric"] == TEXT
    run(page.load_current())
    run(page.discard())
    assert (page.version, page.dirty, page.outdated) == (2, False, False)
    assert page.draft["channels"] == "text" and page.draft["rubric"] == JUDGE["rubric"]


def test_a_judge_archived_meanwhile_keeps_the_text_and_leads_back_to_the_list(library):
    page = library.page(EDITOR, link=JUDGE_ID)
    typed(page)
    asyncio.run(library.service.archive(SOMEONE, "judge", JUDGE_ID, 1))
    run(page.save())
    assert "archived" in page.refusal and page.outdated and page.draft["rubric"] == TEXT
    run(page.load_current())
    run(page.discard())
    assert page.selected == "" and page.unknown_link and len(page.rows) == 2


def test_a_suspected_secret_is_refused_without_repeating_or_logging_it(library, caplog):
    page = library.page(EDITOR, link=JUDGE_ID)
    suspicious = "password" + "=" + "made-up-value-1234567890"
    typed(page, f"Pass with {suspicious}")
    with caplog.at_level("DEBUG"):
        run(page.save())
    assert library.version(JUDGE_ID) == 1 and page.draft["rubric"].endswith(suspicious)
    assert "Instructions" in page.refusal and "secret" in page.refusal
    assert suspicious not in page.refusal + page.message + caplog.text


@pytest.mark.parametrize("hanging", [False, True])
def test_a_save_that_cannot_be_confirmed_keeps_the_text(library, hanging, monkeypatch):
    monkeypatch.setattr(judges, "SECONDS", 0.05)
    page = library.page(EDITOR, link=JUDGE_ID)
    typed(page)
    library.control.failing, library.control.hanging = not hanging, hanging
    run(page.save())
    assert page.dirty and not page.saving and page.outdated and not page.message
    assert page.refusal.startswith("It couldn't be confirmed that this judge was saved.")
    assert PRIVATE not in page.refusal
    run(page.load())
    assert page.status == "failed" and page.draft["rubric"] == TEXT
    library.control.failing = library.control.hanging = False
    run(page.load())
    run(page.save())
    assert library.version(JUDGE_ID) == 2


def lose_the_answer(library, monkeypatch, how) -> list:
    """End the next change without an answer. Returns the changes that were sent."""
    commit, sent = library.service._store.commit, []

    async def send(*arguments):
        sent.append(arguments)
        if how != "never stored":
            await commit(*arguments)
        if how != "audit hangs":
            raise EvaluationRefused("unavailable")
        library.audit.hanging = True
        return True

    monkeypatch.setattr(judges, "SECONDS", 0.05)
    monkeypatch.setattr(library.service._store, "commit", send)
    return sent


@pytest.mark.parametrize("how", ["audit hangs", "answer lost"])
def test_a_stored_save_without_an_answer_is_reported_as_saved(library, how, monkeypatch):
    page = library.page(EDITOR, link=HANDOVER_ID)
    page.set_gate(True)
    sent = lose_the_answer(library, monkeypatch, how)
    run(page.save())
    assert len(sent) == 1 and library.version(HANDOVER_ID) == 2
    assert (page.version, page.dirty, page.refusal, page.outdated) == (2, False, "", False)
    assert page.message == (
        "Version 2 of Correct handover is stored. The record of this change is still pending."
    )
    assert next(row for row in page.rows if row["id"] == HANDOVER_ID)["gate"]


def test_a_save_that_was_not_stored_is_not_sent_again(library, monkeypatch):
    page = library.page(EDITOR, link=JUDGE_ID)
    typed(page)
    sent = lose_the_answer(library, monkeypatch, "never stored")
    run(page.save())
    assert len(sent) == 1 and library.version(JUDGE_ID) == 1
    assert "couldn't be confirmed" in page.refusal and page.outdated and not page.message
    assert page.draft["rubric"] == TEXT and page.version == 1
    run(page.load_current())
    assert page.question == "current" and page.draft["rubric"] == TEXT
    run(page.discard())
    assert (page.version, page.dirty, page.refusal) == (1, False, "") and len(sent) == 1


def test_saving_again_after_an_unclear_save_finds_the_stored_version(library, monkeypatch):
    page = library.page(EDITOR, link=JUDGE_ID)
    typed(page)
    with monkeypatch.context() as lost:
        lose_the_answer(library, lost, "answer lost")
        lost.setattr(library.service, "wrote", _no_answer)
        run(page.save())
    assert "couldn't be confirmed" in page.refusal
    run(page.save())
    assert (page.version, page.dirty, page.refusal) == (2, False, "")
    assert library.version(JUDGE_ID) == 2


def test_another_editors_version_does_not_confirm_a_save(library, monkeypatch):
    page = library.page(EDITOR, link=JUDGE_ID)
    typed(page)
    library.store(JUDGE_ID, JUDGE | {"gate": False, "channels": "text"}, 1)
    monkeypatch.setattr(library.service, "save", _no_answer)
    run(page.save())
    assert "couldn't be confirmed" in page.refusal and page.draft["rubric"] == TEXT and page.dirty


def test_the_same_change_by_someone_else_is_not_the_editors_own(library):
    page = library.page(EDITOR, link=JUDGE_ID)
    typed(page)
    library.store(JUDGE_ID, dict(page.draft), 1)
    run(page.save())
    assert "changed in the meantime" in page.refusal and page.outdated and page.dirty
    assert not page.message and page.draft["rubric"] == TEXT
    assert SOMEONE.key not in str(page.dict())


async def _no_answer(*_arguments):
    raise TimeoutError


@pytest.mark.parametrize("how", ["audit hangs", "answer lost", "never stored"])
def test_an_archive_without_an_answer_is_looked_up(library, how, monkeypatch):
    page = library.page(EDITOR, link=JUDGE_ID)
    page.ask_archive()
    sent = lose_the_answer(library, monkeypatch, how)
    library.follow(page, page.archive())
    stored = how != "never stored"
    assert len(sent) == 1 and library.control.documents[JUDGE_ID]["archived"] is stored
    assert (JUDGE_ID in [row["id"] for row in page.rows]) is not stored
    if stored:
        assert page.message.startswith("Task success is archived.") and page.refusal == ""
        assert page.selected == HANDOVER_ID and judges_badge(None).text == "2"
    else:
        assert page.refusal.startswith("It couldn't be confirmed that this judge was archived.")
        assert page.outdated and page.selected == JUDGE_ID and not page.message


def test_a_change_whose_record_is_pending_says_so(library):
    page = library.page(EDITOR, link=JUDGE_ID)
    typed(page)
    library.audit.failing = True
    run(page.save())
    assert library.version(JUDGE_ID) == 1 and page.dirty and "Try again" in page.refusal

    fresh = library.page(EDITOR, link=TOOL_USE_ID)
    library.audit.failing = False
    fresh.choose("channels", "both")
    library.service._store.record = _record_only_before_the_change(library)
    run(fresh.save())
    assert library.version(TOOL_USE_ID) == 2 and not fresh.dirty
    assert fresh.message.endswith("The record of this change is still pending.")


def _record_only_before_the_change(library):
    record = library.service._store.record

    async def check(item):
        library.audit.failing = item.latest_version == 2
        await record(item)

    return check


def test_unsaved_text_is_only_discarded_after_a_question(library):
    page = library.page(EDITOR, link=JUDGE_ID)
    typed(page)
    assert page.select(TOOL_USE_ID) is None
    assert page.question == "select" and page.selected == JUDGE_ID
    page.keep()
    library.visit(page, TOOL_USE_ID)
    assert page.question == "select" and page.selected == JUDGE_ID and page.dirty
    assert page.draft["rubric"] == TEXT
    run(page.discard())
    assert not page.dirty and page.question == ""
    library.visit(page, TOOL_USE_ID)
    assert page.selected == TOOL_USE_ID and page.draft["type"] == "tool_use"


def test_someone_else_in_the_same_tab_does_not_get_the_typed_text(library):
    page = library.page(EDITOR, link=JUDGE_ID)
    typed(page)
    library.visit(page, JUDGE_ID)
    assert page.draft["rubric"] == TEXT
    page._owner = "someone-else"
    library.visit(page, JUDGE_ID)
    assert not page.dirty and page.draft["rubric"] == JUDGE["rubric"]


def test_a_rule_saves_its_gate_and_threshold_as_a_new_version(library):
    page = library.page(EDITOR, link=HANDOVER_ID)
    page.set_gate(True)
    page.set_threshold(90, 1, page.reset_id)
    run(page.save())
    stored = library.control.documents[f"{HANDOVER_ID}-v2"]["content"]
    assert (stored["gate"], stored["gateThreshold"]) == (True, 90)
    assert next(row for row in page.rows if row["id"] == HANDOVER_ID)["gate"]
    assert page.texts["gate"] == "A release is blocked when fewer than 90% of conversations pass."


@pytest.mark.parametrize(
    ("item_id", "change", "reason"),
    [
        (HANDOVER_ID, {"gate": True, "gateThreshold": 79}, "Pass rate is out of range."),
        (HANDOVER_ID, {"gate": True, "gateThreshold": 101}, "Pass rate is out of range."),
    ],
)
def test_the_server_refuses_a_gate_that_is_not_allowed(library, item_id, change, reason):
    page = library.page(EDITOR, link=item_id)
    page.draft.update(change)
    run(page.save())
    assert library.version(item_id) == 1 and page.dirty and not page.message
    assert page.refusal == f"Not saved. {reason}"


NO_MODEL: dict = {"status": None}
STARTERS = ["Task success", "Correct handover", "Tool use", "Grounded answer", "Privacy and policy"]


@pytest.fixture
def empty(monkeypatch, validator):
    return Library(monkeypatch, validator, {})


def add(library, page, kind="model", name="Made-up politeness") -> None:
    page.ask_new()
    page.pick_type(kind)
    page.name_new(name, 1, page.reset_id)
    library.follow(page, page.create())


def test_a_new_judge_is_advisory_and_selected(library):
    page = library.page(EDITOR)
    add(library, page)
    assert page.question == "" and len(library.judges()) == 4
    stored = library.judges()[-1]
    assert (stored["name"], stored["model"]) == ("Made-up politeness", "made-up-deployment")
    assert (stored["gate"], stored["gateThreshold"], stored["unsureToPeople"]) == (False, 95, True)
    assert page.saved == stored and page.version == 1 and not page.dirty
    assert judges_badge(None).text == "4"
    add(library, page, "correct_handover", "Made-up handover")
    assert library.judges()[-1]["maxHandovers"] == 2 and not library.judges()[-1]["gate"]


@pytest.mark.parametrize("stored", [False, True])
def test_a_retry_after_an_unclear_answer_adds_no_second_judge(library, stored, monkeypatch):
    page = library.page(EDITOR)
    commit = library.service._store.commit

    async def lost_answer(*arguments):
        if stored:
            await commit(*arguments)
        raise TimeoutError

    monkeypatch.setattr(library.service._store, "commit", lost_answer)
    add(library, page)
    assert page.question == "new" and page.trouble and page.new_name == "Made-up politeness"
    monkeypatch.setattr(library.service._store, "commit", commit)
    library.follow(page, page.create())
    assert len(library.judges()) == 4 and page.saved["name"] == "Made-up politeness"
    assert page.question == ""


@pytest.mark.parametrize(
    "status",
    [NO_MODEL, {"status": {"text": {"deployment": None}}}, {"status": {"text": {"deployment": 7}}}],
)
def test_without_a_model_name_only_a_rule_can_be_added(empty, status):
    empty.status = status
    page = empty.page(EDITOR)
    empty.follow(page, page.add_starters())
    assert empty.judges() == [] and "model" in page.trouble
    add(empty, page)
    assert empty.judges() == [] and "model" in page.trouble and page.question == "new"
    page.pick_type("tool_use")
    empty.follow(page, page.create())
    assert [judge["name"] for judge in empty.judges()] == ["Made-up politeness"]


def test_a_new_judge_of_sound_has_fixed_settings_and_needs_no_text_model(empty):
    empty.status = NO_MODEL
    page = empty.page(EDITOR)
    add(empty, page, "speech_tone", "Speech and tone")
    (stored,) = empty.judges()
    assert stored == SPEECH_JUDGE | {"rubric": stored["rubric"]}
    for part in ("clear", "friendly", "accent"):
        assert part in stored["rubric"]
    assert page.texts["gate"] == "Advisory. It never blocks a release."
    page.set_gate(True)
    run(page.save())
    assert page.refusal.startswith("Not saved.") and empty.judges() == [stored]


@pytest.mark.parametrize(
    ("status", "notice"),
    [
        ({"status": {"text": {}, "audio": {"deployment": "made-up-audio"}}}, ""),
        ({"status": {"text": {}}}, "This judge is off."),
        (NO_MODEL, "can't be read right now"),
        ({}, "can't be read right now"),
    ],
)
def test_the_page_says_whether_a_judge_of_sound_has_its_model(empty, status, notice):
    empty.store(JUDGE_ID, SPEECH_JUDGE)
    empty.status = status
    page = empty.page(TESTER)
    assert page.status == "ready" and page.selected == JUDGE_ID
    assert notice in page.speech_model and bool(notice) == bool(page.speech_model)


def test_the_starter_set_adds_five_advisory_judges(empty):
    page = empty.page(EDITOR)
    empty.follow(page, page.add_starters())
    assert [judge["name"] for judge in empty.judges()] == STARTERS
    assert not any(judge["gate"] for judge in empty.judges())
    assert len(page.rows) == 5 and page.selected and page.missing == []
    empty.follow(page, page.add_starters())
    assert len(empty.judges()) == 5


def starter_set_that_stops_after_two(empty, monkeypatch) -> JudgesState:
    page = empty.page(EDITOR)
    commit, answers = empty.service._store.commit, []

    async def stops_after_two(*arguments):
        answers.append(1)
        if len(answers) == 3:
            raise TimeoutError
        return await commit(*arguments)

    monkeypatch.setattr(empty.service._store, "commit", stops_after_two)
    empty.follow(page, page.add_starters())
    return page


def test_a_starter_set_that_stops_halfway_continues_with_the_missing_ones(empty, monkeypatch):
    page = starter_set_that_stops_after_two(empty, monkeypatch)
    assert [judge["name"] for judge in empty.judges()] == STARTERS[:2] and len(page.rows) == 2
    assert page.missing_names == ", ".join(STARTERS[2:]) and page.trouble
    empty.follow(page, page.add_starters())
    assert [judge["name"] for judge in empty.judges()] == STARTERS and page.missing == []


def test_adding_the_missing_ones_keeps_the_typed_text_of_the_open_judge(empty, monkeypatch):
    page = starter_set_that_stops_after_two(empty, monkeypatch)
    opened = next(row["id"] for row in page.rows if row["name"] == "Task success")
    empty.visit(page, opened)
    typed(page)
    events = run(page.add_starters())
    assert [judge["name"] for judge in empty.judges()] == STARTERS and page.missing == []
    # The address stays, so it still names the judge that is open.
    assert "redirect" not in str(events)
    empty.visit(page, opened)
    assert len(page.rows) == 5 and page.question == ""
    assert (page.selected, page.draft["rubric"], page.dirty) == (opened, TEXT, True)


def test_the_starter_set_is_not_added_to_judges_that_someone_else_added(empty):
    page = empty.page(EDITOR)
    empty.store(TOOL_USE_ID, TOOL_USE_JUDGE)
    empty.follow(page, page.add_starters())
    assert len(empty.judges()) == 1 and len(page.rows) == 1


def test_new_judge_asks_first_when_there_is_unsaved_text(library):
    page = library.page(EDITOR, link=JUDGE_ID)
    typed(page)
    page.ask_new()
    assert page.question == "discard_new" and page.draft["rubric"] == TEXT
    page.keep()
    assert page.question == "" and page.draft["rubric"] == TEXT
    page.ask_new()
    run(page.discard())
    assert page.question == "new" and not page.dirty


def test_an_archived_judge_leaves_the_list_and_the_count(library):
    page = library.page(EDITOR, link=JUDGE_ID)
    page.ask_archive()
    assert page.question == "archive" and library.version(JUDGE_ID) == 1
    library.follow(page, page.archive())
    assert JUDGE_ID not in [row["id"] for row in page.rows] and judges_badge(None).text == "2"
    assert page.selected == HANDOVER_ID and page.message == "Task success is archived."


def test_a_judge_that_changed_meanwhile_is_not_archived(library):
    page = library.page(EDITOR, link=JUDGE_ID)
    library.store(JUDGE_ID, JUDGE | {"gate": False, "channels": "text"}, 1)
    page.ask_archive()
    library.follow(page, page.archive())
    assert library.control.documents[JUDGE_ID]["archived"] is False
    assert page.outdated and "changed" in page.refusal


def test_a_tester_cannot_add_or_archive_by_calling_the_server(library):
    page = library.page(TESTER, link=JUDGE_ID)
    add(library, page, "tool_use")
    assert "Only editors" in page.trouble
    library.follow(page, page.archive())
    library.follow(page, page.add_starters())
    assert len(library.judges()) == 3
    assert "Only editors" in page.refusal and "Only editors" in page.trouble


def test_the_limit_of_50_judges_is_named(library, monkeypatch):
    monkeypatch.setitem(evaluation.ITEM_LIMITS, "judge", 3)
    page = library.page(EDITOR)
    add(library, page, "tool_use")
    assert len(library.judges()) == 3 and "Archive one first" in page.trouble


def test_an_editor_decides_whether_failed_calls_count(library):
    page = library.page(EDITOR, link=TOOL_USE_ID)
    page.count_failed_calls(False)
    assert page.dirty
    library.follow(page, page.save())
    assert library.control.documents[f"{TOOL_USE_ID}-v2"]["content"]["failedCallsFail"] is False
    assert "no call failed" not in page.texts["rule"]
    page.count_failed_calls(True)
    library.follow(page, page.save())
    assert library.control.documents[f"{TOOL_USE_ID}-v3"]["content"] == TOOL_USE_JUDGE
    assert "no call failed" in page.texts["rule"]


def test_an_editor_changes_the_limits_of_turn_taking(library):
    page = library.page(EDITOR)
    add(library, page, "turn_taking", "Turn-taking")
    assert library.judges()[-1] == TURN_TAKING_JUDGE | {"unsureToPeople": True}
    assert page.seconds == {"answerMs": "2.0", "stopMs": "0.5", "overlapMs": "0.3"}
    for text, stored in (("9.3", 9300), ("5,4", 5400), (" 3 ", 3000)):
        page.set_limit("answerMs", text, 1, page.reset_id)
        assert page.draft["answerMs"] == stored
    page.set_limit("answerMs", "1.0", 1, page.reset_id - 1)
    page.set_limit("gateThreshold", "1.0", 1, page.reset_id)
    page.fail_restart(False)
    library.follow(page, page.save())
    assert (
        page.version == 2
        and page.saved == library.control.documents[f"{page.selected}-v2"]["content"]
    )
    assert page.saved == TURN_TAKING_JUDGE | {
        "unsureToPeople": True,
        "answerMs": 3000,
        "restartFails": False,
    }


@pytest.mark.parametrize(
    ("name", "text", "reason"),
    [
        ("answerMs", "30.1", "Time until the answer starts is out of range."),
        ("stopMs", "0", "Time until the agent stops after an interruption is out of range."),
        ("overlapMs", "0.25", "Talking at the same time is not valid."),
        ("answerMs", "200x", "Time until the answer starts is not valid."),
        ("answerMs", "+200", "Time until the answer starts is not valid."),
        ("answerMs", "", "Time until the answer starts is not valid."),
    ],
)
def test_a_refused_limit_is_named_and_keeps_its_text(library, name, text, reason):
    library.store(TURNS_ID, TURN_TAKING_JUDGE)
    page = library.page(EDITOR, link=TURNS_ID)
    page.set_limit(name, text, 1, page.reset_id)
    run(page.save())
    assert library.version(TURNS_ID) == 1 and page.dirty
    assert page.refusal == f"Not saved. {reason}"


@pytest.mark.parametrize(("fails", "word"), [(True, "fails"), (False, "passes")])
def test_a_tester_reads_the_limits_of_turn_taking_in_words(library, fails, word):
    library.store(TURNS_ID, TURN_TAKING_JUDGE | {"restartFails": fails})
    texts = library.page(TESTER, link=TURNS_ID).texts
    assert texts["type"] == "Audio check · timing, interruptions"
    assert texts["rule"] == (
        "Passes when the answer starts within 2.0 seconds, the agent stops within 0.5 seconds "
        "after an interruption and both talk at the same time for at most 0.3 seconds. "
        f"{judges.OVERLAP_RULE} Starting the whole sentence again {word}. {judges.RESTART_RULE}"
    )


class TryCard:
    """The card behind the lock that Reflex gives a background event."""

    def __init__(self, library, *roles, link="") -> None:
        page = library.page(*roles, link=link)
        self.__dict__["state"] = page.get_substate([JudgeTryState.get_name()])

    def __getattr__(self, name):
        return getattr(self.state, name)

    def __setattr__(self, name, value):
        setattr(self.state, name, value)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None


@pytest.fixture
def trying(library):
    """The library with one conversation, and a judge that answers when the test says so."""
    library.asked = []

    async def conversations(_actor):
        return [Choice(2, 0, "Made-up lost card")]

    async def attempt(actor, run, item, judge):
        answer = asyncio.get_running_loop().create_future()
        library.asked.append((actor.editor, run, item, judge, answer))
        return await answer, 3.2

    library.app.judging = SimpleNamespace(conversations=conversations, attempt=attempt)
    return library


def test_an_answer_for_another_judge_or_text_is_not_shown(trying):
    card = TryCard(trying, EDITOR, link=JUDGE_ID)

    async def scenario():
        await JudgeTryState.read_conversations.fn(card)
        assert card.conversation == "2-0"
        typed(card.parent_state)
        first = asyncio.create_task(JudgeTryState.try_judge.fn(card))
        await asyncio.sleep(0)
        await JudgeTryState.try_judge.fn(card)
        assert card.shown == {"state": "judging"} and len(trying.asked) == 1, "one try at a time"
        assert trying.asked[0][3]["rubric"] == TEXT

        typed(card.parent_state, "Another made-up text.")
        assert card.shown == {}
        second = asyncio.create_task(JudgeTryState.try_judge.fn(card))
        await asyncio.sleep(0)
        for (*_, answer), reason in zip(trying.asked, ("Old.", "New."), strict=True):
            answer.set_result(Finding(outcome="score", score=4, turn=2, reason=reason))
            await asyncio.sleep(0.01)
        await asyncio.gather(first, second)
        assert (card.shown["result"], card.shown["reason"]) == ("4 of 5", "Turn 2: New.")
        card.choose_conversation("1-0")
        assert card.shown == {}

    asyncio.run(scenario())


def test_a_refused_try_says_why(trying):
    refusal = [EvaluationRefused("invalid", (("rubric", "too_short"),))]

    async def attempt(*_arguments):
        raise refusal[0]

    trying.app.judging.attempt = attempt
    card = TryCard(trying, EDITOR, link=JUDGE_ID)
    tester = TryCard(trying, TESTER, link=JUDGE_ID)

    async def scenario():
        await JudgeTryState.read_conversations.fn(card)
        await JudgeTryState.try_judge.fn(card)
        assert card.shown["reason"] == "Not judged. Instructions can't be empty."
        refusal[0] = EvaluationRefused("limit_reached")
        await JudgeTryState.try_judge.fn(card)
        assert "10 times a minute" in card.shown["reason"]
        tester.conversation = "2-0"
        await JudgeTryState.try_judge.fn(tester)
        assert "Only editors" in tester.shown["reason"]

    asyncio.run(scenario())
