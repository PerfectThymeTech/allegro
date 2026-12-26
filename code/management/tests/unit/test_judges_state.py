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
