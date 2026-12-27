"""The dialog that saves a test session or a recorded conversation as a test case.

The case is added to the latest version of the chosen dataset, so a change by someone else is
kept. If an answer is lost, the version that the save would have written tells whether it
arrived. The turns reach this state only when the dialog opens, and never a log.
"""

from asyncio import timeout
from typing import Any, Final

import reflex as rx
from fastapi import HTTPException

from management_app.models.evaluation import EvaluationRefused, RefusalCode, dump
from management_app.services.evaluation import Actor, EvaluationService
from management_app.state.case_form import (
    CASE_FIELDS,
    REFUSALS,
    UNCLEAR,
    CaseForm,
    Document,
    explain,
    spellings,
)
from management_app.state.conversations import ConversationsState

# Always the same ID, so that two first saves meet in one dataset.
TEST_LAB_SAVES: Final = "dataset-7e57ab5a4e5c4a5e8d3f0b6c9a2e1d58"
NEW_DATASET: Final[Document] = {
    "name": "Test Lab saves",
    "source": "chats",
    "intendedUse": "exploratory",
    "madeUp": True,
    "cases": [],
}
SECONDS = 10
ATTEMPTS = 3
# In the order of the dialog; a refusal moves the focus to the first one with a problem.
FIELDS = ("turns", "name", "scenario", "agent", "outcome", "dataset", "confirmed")
NOT_CONFIRMED = "Confirm this before you save."
NAME_TAKEN = "This dataset already has a case with this name. Use another one."
NOT_SAVED = "Nothing was saved. Try again."
EDITORS_ONLY = "You need the editor role to save test cases. Ask an administrator for access."
CHANGED = "Nothing was saved, because others are changing this dataset right now. Try again."
# Refusals that another dataset solves.
_DATASET_REFUSALS: dict[RefusalCode, str] = {
    "not_found": REFUSALS["not_found"],
    "archived": REFUSALS["archived"],
    "limit_reached": "There is no room for a new dataset. Choose another one.",
}


class _Save:
    """Adds one case to a dataset. `sent` is the save whose answer is still missing."""

    def __init__(
        self,
        service: EvaluationService,
        actor: Actor,
        dataset_id: str,
        case: Document,
        sent: tuple[int, Document] | None,
    ) -> None:
        self.service, self.actor, self.dataset_id = service, actor, dataset_id
        self.case, self.sent = case, sent
        self.name, self.position = "", 0

    async def run(self) -> None:
        for attempt in range(1, ATTEMPTS + 1):
            try:
                return await self._add()
            except EvaluationRefused as error:
                # Someone may just have created "Test Lab saves" in the last free place.
                full = error.code == "limit_reached" and self.dataset_id == TEST_LAB_SAVES
                if attempt == ATTEMPTS or not (full or error.code == "conflict"):
                    raise

    async def _add(self) -> None:
        version, content = await self._latest()
        self.name, self.position = content["name"], len(content["cases"])
        if self.sent is not None and self.sent[0] <= version:
            if await self.service.wrote(self.actor, "dataset", self.dataset_id, *self.sent):
                return
            self.sent = None
        if self.case["name"].casefold() in (case["name"].casefold() for case in content["cases"]):
            raise EvaluationRefused("invalid", ((f"cases.{self.position}.name", "taken"),))
        cases = [*content["cases"], self.case]
        content = dump(self.service.checked("dataset", content | {"cases": cases}))
        earlier, self.sent = self.sent, (version + 1, content)
        try:
            await self.service.save(self.actor, "dataset", self.dataset_id, content, version)
        except EvaluationRefused as error:
            if error.code != "unavailable":
                self.sent = earlier
            raise

    async def _latest(self) -> tuple[int, Document]:
        try:
            found = await self.service.read(self.actor, "dataset", self.dataset_id)
        except EvaluationRefused as error:
            if error.code == "not_found" and self.dataset_id == TEST_LAB_SAVES:
                return 0, NEW_DATASET
            raise
        if found.item.archived:
            self.sent = None
            raise EvaluationRefused("archived")
        return found.info.version, found.content


class SaveCaseState(CaseForm, rx.State):
    # Whether this page offers its button.
    offered: bool = False
    # Where the open dialog got its case from: "session", "conversation" or nothing.
    source: str = ""
    # Shown, but never saved.
    last_agent: str = ""
    flow: dict[str, str] = {}
    datasets: list[dict[str, str]] = []
    loading: bool = False
    read_failed: bool = False
    confirmed: bool = False
    saving: bool = False
    notice: str = ""
    # The case and dataset of the last save, for the message and its link on the page.
    saved_case: str = ""
    saved_in: str = ""
    saved_name: str = ""
    # Late answers for an earlier dialog change nothing.
    _opened: int = 0
    _sent: tuple[int, Document] | None = None

    def _editor(self, *, mutation: bool = False) -> tuple[Actor, EvaluationService]:
        actor, service = self._actor(mutation=mutation), self._evaluation()
        if service is None or not actor.editor:
            raise EvaluationRefused("forbidden")
        return actor, service

    def _close(self) -> None:
        self._opened += 1
        self.source, self.last_agent, self.flow = "", "", {}
        self.form, self.edits, self.problems, self.notice = {}, {}, {}, ""
        self.datasets, self.agents, self._known_scenarios = [], [], {}
        self.loading = self.read_failed = self.confirmed = self.saving = self.unclear = False
        self._sent = None

    @rx.event
    def offer(self) -> None:
        """Start the page: show the button to an editor, and forget an earlier dialog."""
        self._close()
        self.saved_case = self.saved_in = self.saved_name = ""
        try:
            self._editor()
            self.offered = True
        except Exception:
            self.offered = False

    # The exact types let the event guard refuse a malformed event before Reflex logs its text.
    @rx.event
    def open_session(self, turns: list[str], agent: str) -> Any:
        """Open the dialog with the caller's turns of a test session."""
        return self._open("session", agent, turns=turns)

    @rx.event
    async def open_conversation(self) -> Any:
        """Open the dialog with what the panel shows about the selected conversation."""
        page = await self.get_state(ConversationsState)
        shown = page.timeline
        if page.panel != "shown":
            return None
        flow = {"agents": shown.agents, "tools": shown.called, "outcome": shown.outcome}
        return self._open("conversation", shown.last_agent, flow=flow)

    def _open(
        self, source: str, agent: str, *, turns: list[str] | None = None, flow: Any = None
    ) -> Any:
        if self.source:
            return None
        self._close()
        self.saved_case = self.saved_in = self.saved_name = ""
        try:
            self._editor()
        except Exception:
            self.offered, self.notice = False, EDITORS_ONLY
            return None
        self.source, self.last_agent, self.flow = source, agent, flow or {}
        lines = "\n".join(" ".join(turn.splitlines()) for turn in turns or [])
        self.form = dict.fromkeys(CASE_FIELDS.values(), "") | {
            "channel": "text",
            "turns": lines,
            "dataset": TEST_LAB_SAVES,
        }
        # Only text cases are saved from here.
        self.edits = dict.fromkeys(self.form.keys() - {"channel"}, 0)
        self.loading = True
        return SaveCaseState.read

    @rx.event(background=True)
    async def read(self) -> None:
        """Read the datasets, scenarios and agents to choose from."""
        async with self:
            if not self.source:
                return
            opened = self._opened
            self.loading, self.read_failed = True, False
        datasets, scenarios, agents = [], {}, None
        try:
            actor, service = self._editor()
            async with timeout(SECONDS):
                datasets = await service.items(actor, "dataset")
                versions = {item.id: item.version for item in datasets if item.cases}
                scenarios = await service.scenarios(actor, versions) if versions else {}
                agents = await self._agent_choices(set())
        except Exception:
            agents = None
        async with self:
            if opened != self._opened:
                return
            self.loading, self.read_failed = False, agents is None
            self.datasets = [
                {"id": item.id, "name": item.summary["name"]}
                for item in datasets
                if item.id != TEST_LAB_SAVES
            ]
            self._known_scenarios = spellings(scenarios)
            if agents is not None:
                self.agents = agents[0]

    @rx.event
    def confirm(self, confirmed: bool) -> None:
        if self.source and not self.unclear:
            self.confirmed = confirmed

    @rx.event
    def close(self) -> None:
        self._close()

    @rx.event(background=True)
    async def save(self) -> Any:
        async with self:
            if not self.source or self.saving:
                return None
            self.problems, self.notice = {}, ""
            case, opened = self._case(), self._opened
            case["name"] = case["name"].strip()
            dataset_id = self.form["dataset"]
            save: _Save | None = None
            try:
                actor, service = self._editor(mutation=True)
                save = _Save(service, actor, dataset_id, case, self._sent)
                # Every field is checked before anything is read or sent.
                service.checked("dataset", NEW_DATASET | {"cases": [case]})
                refused: Exception | None = None if self.confirmed else EvaluationRefused("invalid")
            except Exception as error:
                refused = error
            if refused is not None or save is None:
                return self._show_refusal(refused, 0)
            # Locks the form until the answer is here, whatever ends this event.
            self.saving = self.unclear = True
        failed: Exception | None = None
        try:
            async with timeout(SECONDS):
                await save.run()
        except Exception as error:
            failed = error
        async with self:
            if failed is None:
                self.saved_case = case["name"]
                self.saved_in, self.saved_name = dataset_id, save.name
            if opened != self._opened:
                return None
            if failed is None:
                return self._close()
            self._sent, self.saving = save.sent, False
            self.unclear = save.sent is not None
            return self._show_refusal(failed, save.position)

    def _show_refusal(self, error: Exception | None, position: int) -> Any:
        """Say why nothing was saved, and move the focus to the first field with a problem."""
        code = error.code if isinstance(error, EvaluationRefused) else "unavailable"
        if self.unclear:
            self.notice = UNCLEAR
        elif code == "forbidden" or isinstance(error, HTTPException):
            self.notice = f"Nothing was saved. {EDITORS_ONLY}"
        elif code in _DATASET_REFUSALS:
            self.problems = {"dataset": f"Nothing was saved. {_DATASET_REFUSALS[code]}"}
        elif isinstance(error, EvaluationRefused) and code == "invalid":
            self._explain(error, position)
        elif code == "conflict":
            self.notice = CHANGED
        elif code == "audit_pending":
            self.notice = f"Nothing was saved. {REFUSALS[code]}"
        else:
            self.notice = NOT_SAVED
        first = next((name for name in FIELDS if name in self.problems), "")
        return rx.set_focus(f"save-case-{first}") if first else None

    def _explain(self, error: EvaluationRefused, position: int) -> None:
        prefix = f"cases.{position}."
        if error.problems == ((f"{prefix}name", "taken"),):
            self.problems = {"name": NAME_TAKEN}
            return
        self.problems, self.notice = explain(error.problems, CASE_FIELDS, prefix)
        if ("cases", "too_long") in error.problems:
            self.problems |= {"dataset": f"{self.notice} Choose another one."}
            self.notice = ""
        if not self.confirmed:
            self.problems |= {"confirmed": NOT_CONFIRMED}
