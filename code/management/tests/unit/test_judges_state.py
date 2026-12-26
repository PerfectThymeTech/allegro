"""The Judges page state: who may read and change judges, and what survives a refusal."""

import asyncio
from copy import deepcopy

import pytest
import reflex as rx
from reflex.istate.data import ReflexURL, RouterData, SessionData

from management_app.adapters.evaluation_store import EvaluationStore
from management_app.page_registry import V2
from management_app.services.evaluation import Actor, EvaluationService
from management_app.state import judges
from management_app.state.judges import JudgesState, judges_badge
from tests.evaluation_double import (
    HANDOVER_JUDGE,
    JUDGE,
    JUDGE_ID,
    PRIVATE,
    TOOL_USE_JUDGE,
    AuditDouble,
    ControlDouble,
)
from tests.integration.test_live_composition import reflex_environment  # noqa: F401  (fixture)
from tests.unit.test_overview_state import EDITOR, TESTER, composed, connect

HANDOVER_ID, TOOL_USE_ID = f"judge-{2:032x}", f"judge-{3:032x}"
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
        monkeypatch.setattr(judges, "_app_state", lambda: self.app)
        monkeypatch.setattr(judges, "_last_read", None)
        for item_id, content in contents.items():
            self.store(item_id, content)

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
def test_a_failed_save_keeps_the_text(library, hanging, monkeypatch):
    monkeypatch.setattr(judges, "SECONDS", 0.05)
    page = library.page(EDITOR, link=JUDGE_ID)
    typed(page)
    library.control.failing, library.control.hanging = not hanging, hanging
    run(page.save())
    assert page.dirty and not page.saving and "Try again" in page.refusal
    assert PRIVATE not in page.refusal
    run(page.load())
    assert page.status == "failed" and page.draft["rubric"] == TEXT
    library.control.failing = library.control.hanging = False
    run(page.load())
    run(page.save())
    assert library.version(JUDGE_ID) == 2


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
    ("item_id", "change"),
    [
        (JUDGE_ID, {"gate": True}),
        (HANDOVER_ID, {"gate": True, "gateThreshold": 79}),
        (HANDOVER_ID, {"gate": True, "gateThreshold": 101}),
    ],
)
def test_the_server_refuses_a_gate_that_is_not_allowed(library, item_id, change):
    page = library.page(EDITOR, link=item_id)
    page.draft.update(change)
    run(page.save())
    assert library.version(item_id) == 1 and page.refusal and page.dirty and not page.message
