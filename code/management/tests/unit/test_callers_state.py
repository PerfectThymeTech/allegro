"""The Simulated callers page state: who may read and change callers, and what a refusal keeps."""

import asyncio
import re
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
import reflex as rx
from reflex.istate.data import ReflexURL, RouterData, SessionData

from management_app.adapters.evaluation_store import EvaluationStore
from management_app.models.answer_limits import SUGGESTED
from management_app.models.evaluation import EvaluationRefused
from management_app.models.evaluation_runs import (
    CallerItem,
    CallerTry,
    Counts,
    Message,
    Run,
    RunCaller,
    TryItem,
)
from management_app.page_registry import V2
from management_app.services.answer_times import LimitResult
from management_app.services.caller_runs import Overview
from management_app.services.caller_tries import Conversation, _result
from management_app.services.evaluation import Actor, EvaluationService
from management_app.services.evaluation_runs import PlannedCaller, deletable, details
from management_app.services.formatted_text import to_tree
from management_app.services.run_reading import CallerConversation, Latest
from management_app.services.run_summary import (
    ConversationSummary,
    JudgeSummary,
    RunSummary,
    summarize,
)
from management_app.state import callers
from management_app.state.caller_runs import (
    DENIED,
    FAILED_READ,
    NO_CALLERS,
    REFUSED_START,
    TOO_MANY,
    CallerRunsState,
    _failures,
)
from management_app.state.caller_try import (
    CALLING,
    FAILED_START,
    ONE_CHANNEL,
    REFUSED_END,
    SAVE_FIRST,
    STILL_READING,
    CallerTryState,
    shown_messages,
)
from management_app.state.callers import CallersState, callers_badge
from management_app.state.run_view import _heading, recorded_rows
from tests.evaluation_double import (
    CALLER,
    HANDOVER_JUDGE,
    JUDGE,
    JUDGE_ID,
    PRIVATE,
    TOOL_USE_JUDGE,
    AuditDouble,
    ControlDouble,
)
from tests.integration.test_caller_tries import CALLER_ID, Tries, says
from tests.integration.test_evaluation_runs import play, refused
from tests.integration.test_live_composition import reflex_environment  # noqa: F401  (fixture)
from tests.unit.test_backend_connection import sse
from tests.unit.test_overview_state import EDITOR, TESTER, composed, connect

CARD_ID, HOTEL_ID = f"caller-{1:032x}", f"caller-{2:032x}"
GATE_ID, DATASET_JUDGE_ID = f"judge-{2:032x}", f"judge-{3:032x}"
HOTEL = CALLER | {"name": "Booked hotel", "channel": "text", "judges": [GATE_ID]}
SOMEONE = Actor("made-up-key", "Made-up Editor", editor=True, tester=False)


class Library:
    """The page's state, connected to a signed-in session and made-up storage."""

    def __init__(self, monkeypatch, validator) -> None:
        self.app = composed(monkeypatch, V2)
        self.control, self.audit = ControlDouble(), AuditDouble()
        self.service = EvaluationService(
            EvaluationStore(self.control, self.audit), validator.detector
        )
        self.app.evaluation = self.service
        monkeypatch.setattr(callers, "_app_state", lambda: self.app)
        monkeypatch.setattr(callers, "_last_read", None)
        self.store(JUDGE_ID, JUDGE)
        self.store(GATE_ID, HANDOVER_JUDGE | {"gate": True})
        self.store(DATASET_JUDGE_ID, TOOL_USE_JUDGE)
        self.store(CARD_ID, CALLER)
        self.store(HOTEL_ID, HOTEL)

    def store(self, item_id, content, version=0) -> None:
        kind = item_id.partition("-")[0]
        asyncio.run(self.service.save(SOMEONE, kind, item_id, deepcopy(content), version))

    def archive(self, item_id, version=1) -> None:
        kind = item_id.partition("-")[0]
        asyncio.run(self.service.archive(SOMEONE, kind, item_id, version))

    def page(self, *roles, link="") -> CallersState:
        root = rx.State(_reflex_internal_init=True)
        state = root.get_substate(CallersState.get_full_name().split("."))
        self.sid, self.token = connect(self.app, *roles)
        self.visit(state, link)
        return state

    def visit(self, state, link="") -> None:
        query = f"?caller={link}" if link else ""
        state.parent_state.router = RouterData(
            session=SessionData(session_id=self.sid, client_token=self.token),
            url=ReflexURL(f"https://console.example.invalid/callers{query}"),
        )
        run(state.load())

    def follow(self, state, events) -> None:
        """Open the address that a handler asks for, as the browser does."""
        for event in events:
            wanted = re.search(r"callers(?:\?caller=([\w-]+))?", str(event))
            if wanted:
                self.visit(state, wanted[1] or "")

    def version(self, item_id) -> int:
        return self.control.documents[item_id]["latestVersion"]

    def stored(self, item_id, version) -> dict:
        return self.control.documents[f"{item_id}-v{version}"]["content"]


def run(handler) -> list:
    async def collect():
        return [event async for event in handler if event is not None]

    return asyncio.run(collect())


@pytest.fixture
def library(monkeypatch, validator):
    return Library(monkeypatch, validator)


@pytest.mark.parametrize("role", [EDITOR, TESTER])
def test_editors_and_testers_read_the_callers_and_the_first_one_is_selected(library, role):
    page = library.page(role)
    assert page.status == "ready" and page.can_edit is (role == EDITOR)
    assert [(row["name"], row["channel"]) for row in page.rows] == [
        ("Booked hotel", "Text"),
        ("Made-up lost card", "Voice"),
    ]
    assert (page.selected, page.version) == (HOTEL_ID, 1) and page.saved == HOTEL
    assert [(j["name"], j["gate"]) for j in page.scoring if j["chosen"]] == [
        ("Correct handover", True)
    ]


@pytest.mark.parametrize("roles", [(), ("Caller.Runtime",)])
def test_someone_with_neither_role_gets_no_data(library, roles):
    library.control.calls.clear()
    page = library.page(*roles)
    assert page.status == "failed" and page.error
    assert (page.rows, page.judges, page.saved, page.selected) == ([], [], {}, "")
    assert library.control.calls == [] and callers_badge(None) is None


def test_without_the_evaluation_setting_nothing_is_read(library):
    del library.app.evaluation
    library.control.calls.clear()
    assert library.page(TESTER).status == "missing"
    assert library.control.calls == [] and callers_badge(None) is None


def test_the_last_selection_wins_and_an_archived_caller_is_named_as_such(library):
    page = library.page(TESTER, link=CARD_ID)
    assert page.selected == CARD_ID and page.saved == CALLER
    library.follow(page, [page.select(CARD_ID), page.select(HOTEL_ID)])
    assert page.selected == HOTEL_ID and page.saved == HOTEL
    library.archive(CARD_ID)
    for link in (CARD_ID, "<script>"):
        library.visit(page, link)
        assert page.status == "ready" and [row["id"] for row in page.rows] == [HOTEL_ID]
        assert page.selected == "" and page.saved == {} and page.unknown_link


def test_a_failed_read_can_be_retried_and_names_no_details(library):
    library.control.failing = True
    page = library.page(TESTER)
    assert page.status == "failed" and page.error and PRIVATE not in page.error
    library.control.failing = False
    run(page.load())
    assert page.status == "ready" and page.error == "" and page.selected == HOTEL_ID


def test_the_count_is_empty_until_the_first_read_and_then_follows_the_list(library):
    assert callers_badge(None) is None
    page = library.page(TESTER)
    assert callers_badge(None).accessible_text == "2 simulated callers"
    library.archive(CARD_ID)
    run(page.load())
    assert (callers_badge(None).text, page.count) == ("1", "1")


def test_an_archived_judge_keeps_its_name(library):
    library.archive(GATE_ID)
    judge = library.page(TESTER, link=HOTEL_ID).scoring[0]
    assert (judge["name"], judge["problem"]) == ("Correct handover", "Archived")


class Background:
    """What a background event sees of the page: values that change only under its lock."""

    def __init__(self, page) -> None:
        self.router, self.live, self.locked = page.router, page.live, False
        self.offered, self.languages_note = page.offered, page.languages_note

    async def __aenter__(self):
        self.locked = True

    async def __aexit__(self, *_):
        self.locked = False


def test_the_live_revision_is_read_outside_the_lock_and_its_failure_is_only_a_text(
    library, monkeypatch
):
    page = Background(library.page(TESTER))
    services = library.app.overview_services
    read = CallersState.read_live.fn
    asyncio.run(read(page))
    assert re.fullmatch(r"Live on revision R\d+|Nothing is live yet", page.live)

    async def failing(*_):
        assert not page.locked and page.live == callers.READING_LIVE
        raise TimeoutError

    monkeypatch.setattr(type(services), "live_revision", failing)
    asyncio.run(read(page))
    assert page.live == "Live revision can't be read"


@pytest.mark.parametrize(
    ("answer", "text"),
    [
        ({"return_value": None}, "Nothing is live yet"),
        ({"side_effect": RuntimeError}, "Live revision can't be read"),
    ],
)
def test_nothing_published_and_a_failed_read_are_told_apart(library, answer, text):
    services = library.app.overview_services
    read_active = AsyncMock(**answer)
    library.app.overview_services = type(services)(services.guard, services.test_role, read_active)
    page = Background(library.page(TESTER))
    asyncio.run(CallersState.read_live.fn(page))
    assert page.live == text
    read_active.assert_awaited_once()


def test_without_the_setting_the_live_revision_is_not_read(library):
    services = library.app.overview_services
    read_active = AsyncMock(return_value=None)
    library.app.overview_services = type(services)(services.guard, services.test_role, read_active)
    del library.app.evaluation
    page = library.page(TESTER)
    asyncio.run(CallersState.read_live.fn(Background(page)))
    assert page.status == "missing"
    read_active.assert_not_awaited()


TEXT = f"Ask for a new card twice. {PRIVATE}"


def typed(page, text=TEXT) -> None:
    page.write("instructions", text, 1, page.reset_id)


def test_a_save_stores_the_next_version_and_names_it(library):
    page = library.page(EDITOR, link=CARD_ID)
    typed(page)
    page.write("name", "Lost card abroad ", 2, page.reset_id)
    page.limit("minutes", 3, 1, page.reset_id)
    assert page.dirty and page.problems == {}
    run(page.save())
    assert page.message == "Version 2 of Lost card abroad is stored." and not page.dirty
    changes = {"name": "Lost card abroad", "instructions": TEXT}
    limits = CALLER["limits"] | {"minutes": 3}
    assert library.version(CARD_ID) == 2 and library.stored(CARD_ID, 1) == CALLER
    assert library.stored(CARD_ID, 2) == CALLER | changes | {"limits": limits}
    assert "Lost card abroad" in [row["name"] for row in page.rows]


def test_a_value_that_is_missing_or_too_long_is_named_and_not_saved(library):
    page = library.page(EDITOR, link=CARD_ID)
    typed(page, "é" * 2049)
    page.describe("mood", page.reset_id, " ")
    page.add_criterion()
    page.score_with(JUDGE_ID, False)
    assert set(page.problems) == {
        "instructions",
        "mood",
        f"successCriteria.{len(CALLER['successCriteria'])}",
        "judges",
    }
    run(page.save())
    assert page.dirty and library.version(CARD_ID) == 1


def test_criteria_and_judges_can_be_added_and_taken_back(library):
    page = library.page(EDITOR, link=CARD_ID)
    number = len(CALLER["successCriteria"])
    page.add_criterion()
    page.write_criterion(number, page.criteria_id, "It says goodbye.")
    before = page.criteria_id
    page.remove_criterion(0)
    page.write_criterion(0, before, "Typed for the removed one")
    assert page.draft["successCriteria"][-1] == "It says goodbye."
    assert "Typed for the removed one" not in page.draft["successCriteria"]
    page.score_with(GATE_ID, True)
    page.score_with(JUDGE_ID, False)
    page.score_with(JUDGE_ID, True)
    page.score_with(GATE_ID, False)
    assert page.draft["judges"] == CALLER["judges"]


def test_a_testers_save_is_refused_on_the_server(library):
    page = library.page(TESTER, link=CARD_ID)
    typed(page)
    run(page.save())
    assert page.refusal == "Not saved. Only editors can change simulated callers."
    assert library.version(CARD_ID) == 1


def test_a_conflict_stores_nothing_and_keeps_the_text(library):
    page = library.page(EDITOR, link=CARD_ID)
    typed(page)
    library.store(CARD_ID, CALLER | {"summary": "Someone else's words"}, 1)
    run(page.save())
    assert "changed in the meantime" in page.refusal and page.outdated
    assert library.version(CARD_ID) == 2 and page.draft["instructions"] == TEXT
    run(page.load_current())
    assert page.question == "current" and page.draft["instructions"] == TEXT
    run(page.discard())
    assert (page.version, page.dirty) == (2, False)
    assert page.draft["summary"] == "Someone else's words"


def test_saving_an_archived_caller_is_refused_and_keeps_the_text(library):
    page = library.page(EDITOR, link=CARD_ID)
    typed(page)
    library.archive(CARD_ID)
    run(page.save())
    assert "archived" in page.refusal and page.outdated and page.draft["instructions"] == TEXT


def lose_the_answer(library, monkeypatch, *, stored: bool) -> list:
    """End the next change without an answer. Returns the changes that were sent."""
    commit, sent = library.service._store.commit, []

    async def send(*arguments):
        sent.append(arguments)
        if stored:
            await commit(*arguments)
        raise EvaluationRefused("unavailable")

    monkeypatch.setattr(library.service._store, "commit", send)
    return sent


@pytest.mark.parametrize("stored", [True, False])
def test_a_lost_answer_is_looked_up_and_the_change_is_sent_once(library, monkeypatch, stored):
    page = library.page(EDITOR, link=CARD_ID)
    typed(page)
    page.write("summary", "  Spaces around it ", 2, page.reset_id)
    sent = lose_the_answer(library, monkeypatch, stored=stored)
    run(page.save())
    assert len(sent) == 1 and page.dirty is not stored
    assert page.draft["instructions"] == TEXT
    if stored:
        assert page.message.endswith("is stored. The record of this change is still pending.")
        assert (page.version, page.refusal) == (2, "")
    else:
        assert "couldn't be confirmed" in page.refusal and page.outdated and not page.message


def test_a_suspected_secret_is_refused_without_repeating_or_logging_it(library, caplog):
    page = library.page(EDITOR, link=CARD_ID)
    suspicious = "password" + "=" + "made-up-value-1234567890"
    typed(page, f"Say {suspicious}")
    with caplog.at_level("DEBUG"):
        run(page.save())
    assert library.version(CARD_ID) == 1 and page.draft["instructions"].endswith(suspicious)
    assert "Instructions" in page.refusal and "secret" in page.refusal
    assert suspicious not in page.refusal + page.message + caplog.text


def problem(page, item_id) -> tuple[str, str]:
    return next((j["name"], j["problem"]) for j in page.scoring if j["id"] == item_id)


def test_a_judge_that_stops_fitting_is_marked_and_has_to_be_removed(library):
    library.store(JUDGE_ID, JUDGE | {"channels": "voice"}, 1)
    page = library.page(EDITOR, link=CARD_ID)
    assert DATASET_JUDGE_ID not in [judge["id"] for judge in page.scoring]
    page.score_with(GATE_ID, True)
    page.pick_channel("text")
    assert problem(page, JUDGE_ID) == ("Task success", "Doesn't fit")
    run(page.save())
    assert "judges" in page.problems and library.version(CARD_ID) == 1
    page.score_with(JUDGE_ID, False)
    run(page.save())
    assert library.stored(CARD_ID, 2)["judges"] == [GATE_ID]


def test_a_judge_archived_while_the_page_is_open_is_marked_by_name(library):
    page = library.page(EDITOR, link=CARD_ID)
    typed(page)
    page.score_with(GATE_ID, True)
    library.archive(JUDGE_ID)
    run(page.save())
    assert page.refusal == "Not saved. A chosen judge was archived. Remove it under Scored by."
    assert problem(page, JUDGE_ID) == ("Task success", "Archived")
    page.score_with(JUDGE_ID, False)
    run(page.save())
    assert library.version(CARD_ID) == 2


def test_unsaved_text_is_only_discarded_after_a_question(library):
    page = library.page(EDITOR, link=CARD_ID)
    typed(page)
    assert page.select(HOTEL_ID) is None
    assert page.question == "select" and page.selected == CARD_ID
    page.keep()
    library.visit(page, HOTEL_ID)
    assert page.question == "select" and page.draft["instructions"] == TEXT
    library.follow(page, run(page.discard()))
    library.visit(page, HOTEL_ID)
    assert page.selected == HOTEL_ID and not page.dirty


def test_someone_else_in_the_same_tab_does_not_get_the_typed_text(library):
    page = library.page(EDITOR, link=CARD_ID)
    typed(page)
    page._owner = "someone-else"
    library.visit(page, CARD_ID)
    assert not page.dirty and page.draft == CALLER


def new_caller(page) -> None:
    for name in ("name", "summary", "instructions"):
        page.write(name, f"Made-up {name}", 1, page.reset_id)
    page.write_criterion(0, page.criteria_id, "It works.")


def test_a_new_caller_starts_with_the_fitting_gates_and_is_stored_by_its_first_save(library):
    voice_gate = f"judge-{9:032x}"
    library.store(voice_gate, HANDOVER_JUDGE | {"gate": True, "channels": "voice"})
    page = library.page(EDITOR, link="new")
    assert page.draft["judges"] == [GATE_ID] and page.version == 0 and not page.dirty
    new_caller(page)
    assert page.problems == {} and page.selected not in library.control.documents
    library.follow(page, run(page.save()))
    assert page.message == "Version 1 of Made-up name is stored."
    assert (page.version, page.dirty, page.count) == (1, False, "3")
    assert library.stored(page.selected, 1)["limits"] == {"minutes": 5, "turns": 20}


def test_a_new_caller_has_no_judge_when_none_can_block_a_release(library):
    library.archive(GATE_ID)
    page = library.page(EDITOR, link="new")
    assert page.draft["judges"] == [] and "judges" in page.problems


def test_a_second_try_after_a_lost_answer_adds_no_second_caller(library, monkeypatch):
    page = library.page(EDITOR, link="new")
    new_caller(page)
    with monkeypatch.context() as patch:
        lose_the_answer(library, patch, stored=False)
        run(page.save())
    item_id = page.selected
    assert page.outdated and page.dirty and len(page.rows) == 2
    library.follow(page, run(page.save()))
    assert page.selected == item_id and len(page.rows) == 3


def test_a_new_caller_only_replaces_unsaved_text_after_a_question(library):
    page = library.page(EDITOR, link=CARD_ID)
    typed(page)
    assert page.select("new") is None and page.question == "select"
    library.follow(page, run(page.discard()))
    assert page.version == 0 and page.selected not in (CARD_ID, "")


def test_a_tester_cannot_open_a_new_caller(library):
    page = library.page(TESTER, link="new")
    assert page.unknown_link and not page.selected


def test_an_archived_caller_leaves_the_list_and_the_count(library):
    page = library.page(EDITOR, link=CARD_ID)
    typed(page)
    page.ask_archive()
    library.follow(page, run(page.archive()))
    assert page.message == "Made-up lost card is archived." and page.count == "1"
    assert [row["id"] for row in page.rows] == [HOTEL_ID] and not page.dirty
    assert library.control.documents[CARD_ID]["archived"] and library.stored(CARD_ID, 1) == CALLER


def talk(number=1, result="running") -> Conversation:
    began = datetime.now(UTC)
    message = Message(
        run=number, position=0, turn=0, speaker="agent", agent_name="Desk", text=PRIVATE, at=began
    )
    ended = None if result == "running" else began + timedelta(seconds=65)
    return Conversation(number, 1, 7, began, "Made-up Editor", ended, result, [message])


class Panel:
    """What a background event of a panel sees: its state, without the lock."""

    def __init__(self, page, state=CallerTryState) -> None:
        self.__dict__["state"] = page.get_substate([state.get_name()])

    def __getattr__(self, name):
        return getattr(self.state, name)

    def __setattr__(self, name, value):
        setattr(self.state, name, value)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None


def test_a_late_answer_never_shows_with_another_caller(library):
    answers = {}

    async def last(_actor, caller_id):
        answers[caller_id] = asyncio.get_running_loop().create_future()
        return await answers[caller_id]

    library.app.caller_tries = SimpleNamespace(last=last)
    page = library.page(TESTER, link=HOTEL_ID)
    panel = Panel(page)

    async def scenario():
        first = asyncio.create_task(CallerTryState.open_panel.fn(panel, page.selected))
        await asyncio.sleep(0)
        async for _ in page._read(CARD_ID):
            pass
        assert page.selected == CARD_ID and panel.panel["state"] == "loading"
        await CallerTryState.act.fn(panel, "start")
        assert panel.panel["refused"] == STILL_READING
        # The event of a caller that is no longer selected changes nothing.
        await CallerTryState.open_panel.fn(panel, HOTEL_ID)
        assert panel.panel["refused"] == STILL_READING
        second = asyncio.create_task(CallerTryState.open_panel.fn(panel, page.selected))
        await asyncio.sleep(0)
        answers[CARD_ID].set_result(None)
        await second
        answers[HOTEL_ID].set_result(talk())
        await first
        assert panel.panel["state"] == "none" and panel.messages == []
        assert panel.panel["refused"] == ""

    asyncio.run(scenario())


def test_only_what_an_agent_writes_is_formatted():
    said = talk().messages[0].model_copy(update={"text": "**Bold**"})
    asked = said.model_copy(update={"speaker": "caller"})
    written, spoken = shown_messages([said, asked]), shown_messages([said], spoken=True)
    assert [row["tree"] for row in (*written, *spoken)] == [to_tree("**Bold**"), None, None]


def test_the_button_says_why_it_is_off_and_starts_the_saved_version_only(library):
    started = []

    async def start(_actor, caller_id, version, *, record):
        started.append((caller_id, version))
        raise EvaluationRefused("busy")

    async def last(_actor, _caller_id):
        return talk(result="goal_reached")

    library.app.caller_tries = SimpleNamespace(start=start, last=last)
    page = library.page(EDITOR, link=HOTEL_ID)
    panel = Panel(page)
    act = CallerTryState.act.fn
    asyncio.run(CallerTryState.open_panel.fn(panel, page.selected))
    assert (panel.panel["sentence"], panel.panel["length"]) == (
        "The caller reached its goal.",
        "1:05",
    )

    page.draft = page.draft | {"summary": "Another summary"}
    assert panel.off == SAVE_FIRST
    asyncio.run(act(panel, "start"))
    assert panel.panel["refused"] == SAVE_FIRST
    page.draft = page.draft | {"channel": "both"}
    assert panel.off == ONE_CHANNEL
    asyncio.run(act(panel, "start"))
    assert panel.panel["refused"] == ONE_CHANNEL
    assert started == []

    page.draft = page.saved
    assert panel.off == panel.panel["refused"] == "" and panel.action_label == "Try one call"
    asyncio.run(act(panel, "start"))
    assert started == [(HOTEL_ID, 1)] and not panel.busy
    assert panel.panel["refused"].startswith("All test slots are in use.")
    assert panel.panel["state"] == "ended" and panel.action_label == "Try again"


@pytest.mark.parametrize("roles", [EDITOR, TESTER])
def test_a_voice_caller_can_be_called_and_only_an_editor_starts_and_ends(library, roles):
    calls, answer = [], asyncio.Event()

    async def start(_actor, caller_id, _version, *, record):
        calls.append(caller_id)
        await answer.wait()

    async def end(_actor, number):
        calls.append(number)

    async def last(_actor, _caller_id):
        return replace(talk(), spoken=True) if calls or roles == TESTER else None

    library.app.caller_tries = SimpleNamespace(start=start, end=end, last=last)
    panel = Panel(library.page(roles, link=CARD_ID))
    act = CallerTryState.act.fn

    async def scenario():
        await CallerTryState.open_panel.fn(panel, CARD_ID)
        assert panel.spoken
        if roles == TESTER:
            # The page has no button for a tester, and the server refuses both.
            await act(panel, "end")
            assert calls == [] and panel.panel["refused"] == REFUSED_END["forbidden"]
            assert panel.messages[0]["text"] == PRIVATE
            assert panel.panel["sound"] == "/v1/console/caller-calls/1/audio"
            return
        assert (panel.panel["state"], panel.off) == ("none", "")
        starting = asyncio.create_task(act(panel, "start"))
        await asyncio.sleep(0.01)
        assert panel.panel["state"] == "starting" and panel.busy
        answer.set()
        await starting
        assert (panel.panel["state"], panel.panel["sentence"]) == ("running", CALLING)
        assert (panel.action, panel.action_label) == ("end", "End call")
        # A screen reader doesn't talk over the call.
        for listening, announce in ((True, "off"), (False, "polite")):
            CallerTryState.listen.fn(panel, listening)
            assert panel.panel["announce"] == announce
        await act(panel, "end")
        assert calls == [CARD_ID, 1]

    asyncio.run(scenario())


def test_a_start_that_fails_before_the_greeting_says_so_and_keeps_the_last_conversation(library):
    library.store(CALLER_ID, HOTEL)
    panel = Panel(library.page(EDITOR, link=CALLER_ID))

    async def scenario():
        tries = Tries()
        tries.caller_replies = [says("", "gave_up")]
        await tries.add_caller()
        async with tries.working():
            library.app.caller_tries = tries.tries
            await tries.start()
            before = await tries.over()
            # The runtime accepts the conversation, and then its answer breaks off.
            tries.runtime.answer = lambda _: sse(("conversation", {"conversationId": "made-up"}))
            await CallerTryState.open_panel.fn(panel, CALLER_ID)
            # A second editor who starts at the same time joins the same conversation.
            await asyncio.gather(
                CallerTryState.act.fn(panel, "start"), refused(tries.start(), "unavailable")
            )
            assert tries.runtime.texts == [None, None]
            assert panel.panel["refused"] == FAILED_START and panel.action_label == "Try again"
            assert panel.panel["result"] == "gave_up" and await tries.last() == before

    play(scenario)


def test_after_a_handover_the_page_names_the_agent_that_answers_next(library):
    library.store(CALLER_ID, HOTEL)
    panel = Panel(library.page(EDITOR, link=CALLER_ID))

    async def scenario():
        tries = Tries()
        tries.runtime.answer = lambda _: sse(
            ("conversation", {"conversationId": "made-up"}),
            ("text.completed", {"messageId": "made-up-1", "text": "Welcome."}),
            ("agent.changed", {"agentId": "agent-cards", "communityId": None}),
        )
        await tries.add_caller()
        async with tries.working():
            library.app.caller_tries = tries.tries
            await CallerTryState.open_panel.fn(panel, CALLER_ID)
            await CallerTryState.act.fn(panel, "start")
            assert [message["name"] for message in panel.messages] == ["Welcome"]
            assert (panel.panel["state"], panel.panel["agent"]) == ("running", "Cards")
            # Another instance doesn't know the next agent, so it names the last speaker.
            tries.tries._held.clear()
            await CallerTryState.read_again.fn(panel)
            assert (panel.panel["state"], panel.panel["agent"]) == ("running", "Welcome")

    play(scenario)


def test_the_choice_to_record_is_off_after_each_start_and_each_change_of_the_caller(library):
    voice = library.app.caller_tries = SimpleNamespace()
    library.store(CALLER_ID, HOTEL | {"channel": "voice"})
    starts, found, possible = [], [None], [True]

    async def start(_actor, _caller_id, _version, *, record):
        starts.append(record)
        found[0] = replace(talk(), spoken=True, recorded=record)

    async def last(_actor, _caller_id):
        return found[0]

    async def recordable(_actor):
        return possible[0]

    voice.start, voice.last, voice.recordable = start, last, recordable
    page = library.page(EDITOR, link=CALLER_ID)
    panel = Panel(page)

    asyncio.run(CallerTryState.open_panel.fn(panel, CALLER_ID))
    assert panel.offers_recording and not panel.record and panel.only_text
    CallerTryState.choose_recording.fn(panel, True)
    assert not panel.only_text
    asyncio.run(CallerTryState.act.fn(panel, "start"))
    # The running call is recorded, and the choice for the next one is off.
    assert starts == [True] and not panel.record and not panel.only_text
    assert not panel.offers_recording
    recording = f"r_{'a' * 32}_{'b' * 32}"
    ended = talk(result="goal_reached")
    found[0] = replace(ended, spoken=True, recorded=True, recording=recording)
    asyncio.run(CallerTryState.read_again.fn(panel))
    assert panel.panel["recording"] == recording and panel.offers_recording
    asyncio.run(CallerTryState.act.fn(panel, "start"))
    assert starts == [True, False] and panel.only_text

    found[0] = None
    asyncio.run(CallerTryState.open_panel.fn(panel, CALLER_ID))
    CallerTryState.choose_recording.fn(panel, True)
    library.visit(page, CARD_ID)
    asyncio.run(CallerTryState.open_panel.fn(panel, CARD_ID))
    assert not panel.record

    # It isn't offered when nothing can be recorded, and a choice from before doesn't count.
    possible[0] = False
    asyncio.run(CallerTryState.open_panel.fn(panel, CARD_ID))
    CallerTryState.choose_recording.fn(panel, True)
    assert not panel.offers_recording
    asyncio.run(CallerTryState.act.fn(panel, "start"))
    assert starts[-1] is False


def test_someone_who_loses_the_role_no_longer_sees_the_messages(library):
    answers = [talk(), EvaluationRefused("forbidden")]

    async def last(_actor, _caller_id):
        if isinstance(answer := answers.pop(0), Exception):
            raise answer
        return answer

    library.app.caller_tries = SimpleNamespace(last=last)
    panel = Panel(library.page(TESTER, link=HOTEL_ID))
    asyncio.run(CallerTryState.open_panel.fn(panel, HOTEL_ID))
    assert panel.action == "end" and panel.messages[0]["text"] == PRIVATE
    asyncio.run(CallerTryState.read_again.fn(panel))
    assert panel.messages == [] and PRIVATE not in str(panel.panel)


def test_only_an_editor_gets_the_name_of_who_started_the_conversation(library):
    async def last(_actor, _caller_id):
        return talk(result="goal_reached")

    def names(panel) -> tuple[str, bool]:
        return panel.panel["by"], "Made-up Editor" in str(panel._talk)

    library.app.caller_tries = SimpleNamespace(last=last)
    for roles, shown in (
        ((TESTER,), ("", False)),
        ((EDITOR, TESTER), ("Made-up Editor", True)),
        ((EDITOR,), ("Made-up Editor", True)),
    ):
        page = library.page(*roles, link=HOTEL_ID)
        panel = Panel(page)
        asyncio.run(CallerTryState.open_panel.fn(panel, page.selected))
        assert names(panel) == shown, roles

    library.sid, library.token = connect(library.app, TESTER)
    library.visit(page, HOTEL_ID)
    asyncio.run(CallerTryState.read_again.fn(panel))
    assert panel.panel["state"] == "ended" and names(panel) == ("", False)


def test_without_the_evaluation_setting_there_is_no_panel(library):
    del library.app.evaluation
    page = library.page(EDITOR, link=HOTEL_ID)
    panel = Panel(page)
    asyncio.run(CallerTryState.open_panel.fn(panel, page.selected))
    assert (page.status, page.selected) == ("missing", "")
    assert panel.panel["state"] == "loading"


def overview(callers=1) -> Overview:
    entries = [
        RunCaller(id=f"caller-{number:032x}", version=1, name="Made up", judges=[])
        for number in range(callers)
    ]
    return Overview([PlannedCaller(entry, 60) for entry in entries], 0, None, False, None)


def test_an_older_answer_never_replaces_a_newer_one(library):
    answers = []

    async def read(_actor, _known):
        answers.append(asyncio.get_running_loop().create_future())
        return await answers[-1]

    library.app.caller_runs = SimpleNamespace(overview=read)
    cards = Panel(library.page(TESTER), CallerRunsState)

    async def scenario():
        reads = []
        for _ in range(2):
            reads.append(asyncio.create_task(CallerRunsState.read_runs.fn(cards)))
            await asyncio.sleep(0)
        answers[1].set_result(overview(callers=2))
        await reads[1]
        answers[0].set_result(overview(callers=1))
        await reads[0]
        assert cards.run_card["total"].startswith("2 text callers")

    asyncio.run(scenario())


@pytest.mark.parametrize(("callers", "off"), [(0, NO_CALLERS), (100, ""), (101, TOO_MANY)])
def test_a_run_that_cannot_start_says_why_and_sends_nothing(library, callers, off):
    service = SimpleNamespace(
        overview=AsyncMock(return_value=overview(callers)), start=AsyncMock(return_value=None)
    )
    library.app.caller_runs = service
    cards = Panel(library.page(EDITOR), CallerRunsState)
    cards.conversations = 2
    asyncio.run(CallerRunsState.read_runs.fn(cards))
    assert cards.run_card["off"] == off
    asyncio.run(CallerRunsState.act_on_run.fn(cards, "start"))
    assert service.start.await_count == (0 if off else 1)


@pytest.mark.parametrize("code", ["conflict", "limit_reached", "unavailable"])
def test_a_refused_start_says_what_to_do_next(library, code):
    library.app.caller_runs = SimpleNamespace(
        overview=AsyncMock(return_value=overview()),
        start=AsyncMock(side_effect=EvaluationRefused(code)),
    )
    cards = Panel(library.page(EDITOR), CallerRunsState)
    asyncio.run(CallerRunsState.read_runs.fn(cards))
    asyncio.run(CallerRunsState.act_on_run.fn(cards, "start"))
    assert cards.run_card["refused"] == REFUSED_START[code] and not cards.run_busy


def test_a_testers_start_is_refused_on_the_server(library):
    service = SimpleNamespace(overview=AsyncMock(return_value=overview()), start=AsyncMock())
    library.app.caller_runs = service
    cards = Panel(library.page(TESTER), CallerRunsState)
    asyncio.run(CallerRunsState.read_runs.fn(cards))
    asyncio.run(CallerRunsState.act_on_run.fn(cards, "start"))
    assert cards.run_card["refused"] == REFUSED_START["forbidden"]
    service.start.assert_not_awaited()


def test_a_failed_read_keeps_the_cards_and_a_lost_role_clears_them(library):
    read = AsyncMock(
        side_effect=[overview(), RuntimeError(PRIVATE), EvaluationRefused("forbidden")]
    )
    library.app.caller_runs = SimpleNamespace(overview=read)
    cards = Panel(library.page(TESTER), CallerRunsState)
    seen = []
    for _ in range(3):
        asyncio.run(CallerRunsState.read_runs.fn(cards))
        seen.append((cards.run_card["state"], cards.run_card["unread"]))
    assert seen == [("ready", ""), ("ready", FAILED_READ), ("loading", DENIED)]


@pytest.mark.parametrize(("then", "cancelled"), [(7, [7]), (8, [])])
def test_the_question_cancels_only_the_run_it_was_asked_for(library, then, cancelled):
    def going_on(number):
        return replace(overview(), going_on=SimpleNamespace(number=number))

    service = SimpleNamespace(
        overview=AsyncMock(side_effect=[going_on(7), going_on(then), overview()]),
        cancel=AsyncMock(),
    )
    library.app.caller_runs = service
    cards = Panel(library.page(EDITOR), CallerRunsState)
    asyncio.run(CallerRunsState.read_runs.fn(cards))
    asyncio.run(CallerRunsState.act_on_run.fn(cards, "cancel"))
    asyncio.run(CallerRunsState.read_runs.fn(cards))
    assert cards.asks_to_cancel
    asyncio.run(CallerRunsState.cancel_run.fn(cards))
    assert not cards.asks_to_cancel
    assert [call.args[1] for call in service.cancel.await_args_list] == cancelled


def test_failed_conversations_of_different_callers_come_first():
    callers = [CARD_ID, CARD_ID, CARD_ID, HOTEL_ID]
    summary = RunSummary(
        verdict="failed",
        scored=True,
        conversations=[
            ConversationSummary(position, caller, "failed", "Judge", "Made-up reason")
            for position, caller in enumerate(callers)
        ],
        judges=[],
        callers={},
    )
    shown = _failures(SimpleNamespace(callers=[], run=SimpleNamespace(items=[])), summary)
    assert [row["position"] for row in shown] == ["0", "3", "1"]


@pytest.mark.parametrize(
    ("standings", "share", "said", "card"),
    [
        (["passed", "no_verdict"], (1, 1), "Run 3: 1 of 1 passed", "1 of 1 passed"),
        (["no_verdict", "cancelled"], (0, 0), "Run 3: no verdict", ""),
        # It broke, and no judge that can block applies to it.
        (["error"], (0, 0), "Run 3: no verdict", ""),
        (["cancelled"], (0, 0), "Run 3: cancelled", ""),
    ],
)
def test_a_result_counts_only_conversations_with_a_verdict(library, standings, share, said, card):
    found = [
        ConversationSummary(place, CARD_ID, standing, advised_by="Adviser")
        for place, standing in enumerate(standings * 4)
    ]
    summary = RunSummary("no_verdict", True, found, [], {CARD_ID: share}, called=share)
    run = SimpleNamespace(number=3, revision_number=7, ended_at=None, reason=None, items=[])
    cards = Panel(library.page(TESTER), CallerRunsState)
    cards._seen = replace(overview(), latest=SimpleNamespace(run=run, callers=[], summary=summary))
    cards.rows = [{"id": CARD_ID}]
    assert cards.caller_results == {CARD_ID: said}
    assert cards.latest_run["passed"] == card
    assert cards.latest_run["others"] == f"{len(found) - 3} more conversation" + (
        "s failed." if len(found) > 4 else " failed."
    )


def test_without_the_evaluation_setting_no_run_is_read(library):
    del library.app.evaluation
    library.app.caller_runs = SimpleNamespace(overview=AsyncMock())
    cards = Panel(library.page(EDITOR), CallerRunsState)
    asyncio.run(CallerRunsState.read_runs.fn(cards))
    library.app.caller_runs.overview.assert_not_awaited()
    assert cards.run_card["state"] == "loading"


@pytest.mark.parametrize(
    ("reason", "sentence"),
    [
        (
            "caller_silent",
            "The simulated caller's voice stayed silent. This isn't a fault of Allegro.",
        ),
        ("caller_failed", "It ended with an error. Nothing is repeated by itself."),
    ],
)
def test_a_failed_call_says_when_its_caller_stayed_silent(library, reason, sentence):
    now, group = datetime.now(UTC), "a" * 32
    fields = {
        "simulated_caller": {"id": CARD_ID, "version": 1},
        "channel": "voice",
        "state": "failed",
        "reason": reason,
        "recording": f"r_{group}_{'b' * 32}",
    }
    run = {
        "number": 1,
        "revision_id": "made-up-revision",
        "revision_number": 7,
        "started_at": now,
        "started_by": "starter",
        "started_by_name": "Made-up Editor",
        "ended_at": now,
        "state": "finished",
        "recordings": group,
        "counts": Counts(**dict.fromkeys(Counts.model_fields, 0) | {"failed": 1}),
    }
    tried = TryItem(**fields, started_at=now, caller="made-up")
    result = _result(CallerTry(**run, id="try-1", active_at=now, items=[tried]))

    async def last(_actor, _caller_id):
        return replace(talk(result=result), spoken=True)

    library.app.caller_tries = SimpleNamespace(last=last)
    panel = Panel(library.page(EDITOR, link=CARD_ID))
    asyncio.run(CallerTryState.open_panel.fn(panel, CARD_ID))
    assert (panel.panel["label"], panel.panel["sentence"]) == ("Error", sentence)
    assert panel.action_label == "Try again"

    callers = [RunCaller(id=CARD_ID, version=1, name="Lost card", judges=[])]
    item = CallerItem(position=0, **fields)
    stored = Run(**run, id="run-1", datasets=[], purpose="quality", callers=callers, items=[item])
    (row,) = recorded_rows(Latest(details(stored), callers, None))
    assert (row["judge"], row["reason"]) == ("Error", sentence)
    assert _heading(CallerConversation("Lost card", None, reason, [], []))["sentence"] == sentence
    (counted,) = summarize(stored, [], {}).conversations
    assert counted.standing == "error"


@pytest.mark.parametrize("kind", ["call", "run"])
def test_only_who_started_it_gets_the_recordings_to_delete_and_only_after_the_end(kind):
    now, group = datetime.now(UTC), "a" * 32

    def stored(*, ended=True, recorded=True, chosen=True, age=timedelta(minutes=1)):
        fields = {
            "simulated_caller": {"id": CARD_ID, "version": 1},
            "channel": "voice",
            "state": "finished" if ended else "running",
            "ending": "goal_reached" if ended else None,
            "recording": f"r_{group}_{'b' * 32}" if recorded else None,
        }
        run = {
            "number": 1,
            "revision_id": "made-up-revision",
            "revision_number": 7,
            "started_at": now - age,
            "started_by": "starter",
            "started_by_name": "Made-up Editor",
            "ended_at": now if ended else None,
            "state": "finished" if ended else "active",
            "recordings": group if chosen else None,
        }
        counts = Counts(**dict.fromkeys(Counts.model_fields, 0) | {fields["state"]: 1})
        if kind == "call":
            item = TryItem(**fields, started_at=now, caller="made-up")
            return CallerTry(**run, id="try-1", active_at=now, counts=counts, items=[item])
        item = CallerItem(position=0, **fields)
        callers = [RunCaller(id=CARD_ID, version=1, name="Lost card", judges=[])]
        more = {"datasets": [], "purpose": "quality", "callers": callers}
        return Run(**run, **more, id="run-1", counts=counts, items=[item])

    starter = Actor("starter", "Made-up Editor", True, False)
    for how, reader, found in (
        ({}, starter, group),
        ({}, Actor("another", "Made-up Editor", True, True), None),
        ({"ended": False}, starter, None),
        ({"recorded": False}, starter, None),
        ({"recorded": False, "chosen": False}, starter, None),
        ({"age": timedelta(days=30, seconds=-60)}, starter, group),
        ({"age": timedelta(days=30)}, starter, None),
    ):
        assert deletable(stored(**how), reader) == found, how


def test_the_panel_offers_to_delete_only_what_the_service_names(library):
    found = [None]

    async def last(_actor, _caller_id):
        return found[0]

    library.app.caller_tries = SimpleNamespace(last=last)
    panel = Panel(library.page(EDITOR, link=CARD_ID))
    ended = replace(talk(result="goal_reached"), spoken=True, recorded=True)
    for named in ("a" * 32, None):
        found[0] = replace(ended, deletable=named)
        asyncio.run(CallerTryState.open_panel.fn(panel, CARD_ID))
        assert panel.panel["deletable"] == (named or "")


class Catalog:
    """The runtime status with the languages of the voices, or an answer without them."""

    def __init__(self, page, answer) -> None:
        self.page, self.answer = page, answer

    async def request(self, _sid, _token, method, *, path):
        assert (method, path, self.page.locked) == ("GET", "/v1/status", False)
        if isinstance(self.answer, Exception):
            raise self.answer
        voices = [{"voice": f"made-up-{one}", "language": one} for one in self.answer]
        return httpx.Response(200, json={"status": {"supportedVoices": voices}})


def read_languages(library, page, answer) -> None:
    seen = Background(page)
    library.app.editor_services = Catalog(seen, answer)
    asyncio.run(CallersState.read_languages.fn(seen))
    page.offered, page.languages_note = seen.offered, seen.languages_note


def test_an_editor_picks_a_language_of_the_catalog_and_can_leave_it_to_the_workflow(library):
    page = library.page(EDITOR, link=CARD_ID)
    read_languages(library, page, ["English", "German", "German"])
    assert (page.languages, page.languages_note) == (["English", "German"], "")
    page.pick_language("Klingon")
    assert not page.dirty
    page.pick_language("German")
    assert page.dirty and page.problems == {}
    run(page.save())
    assert library.stored(CARD_ID, 2) == CALLER | {
        "persona": CALLER["persona"] | {"language": "German"}
    }
    page.pick_language("")
    run(page.save())
    assert library.stored(CARD_ID, 3) == CALLER


def test_a_stored_language_stays_without_the_catalog_and_the_form_says_so(library):
    german = CALLER | {"persona": CALLER["persona"] | {"language": "German"}}
    library.store(CARD_ID, german, 1)
    page = library.page(EDITOR, link=CARD_ID)
    read_languages(library, page, TimeoutError(PRIVATE))
    assert page.languages == ["German"] and "can't be read" in page.languages_note
    assert PRIVATE not in page.languages_note
    page.write("summary", "Changed", 1, page.reset_id)
    run(page.save())
    assert library.stored(CARD_ID, 2 + 1)["persona"]["language"] == "German"


def test_a_run_that_missed_a_limit_names_it(library):
    late = LimitResult("direct", 50, 2500, 2600, 0)
    judge = JudgeSummary("judge", 1, "Judge", True, 90, 1, 0, 1)
    blocks = SUGGESTED.model_copy(update={"blocks": True})
    summary = RunSummary("failed", True, [], [judge], {}, limits=[late], applied=blocks)
    run = SimpleNamespace(number=3, revision_number=7, ended_at=None, reason=None, items=[])
    cards = Panel(library.page(TESTER), CallerRunsState)
    cards._seen = replace(overview(), latest=SimpleNamespace(run=run, callers=[], summary=summary))
    assert cards.latest_run["sentence"] == (
        "The answers miss a limit that blocks a release: half without a handover."
    )
