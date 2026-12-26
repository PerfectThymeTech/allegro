"""Judges state: read on the server for editors and testers.

The typed text stays in this state. No message, log or record repeats it.
"""

import asyncio
from collections.abc import AsyncIterator
from copy import deepcopy
from typing import Any, Literal

import reflex as rx
from fastapi import FastAPI, HTTPException, Request
from reflex_base.registry import RegistrationContext

from management_app.models.evaluation import EvaluationRefused
from management_app.page_registry import Badge
from management_app.services.evaluation import Actor, EvaluationService, actor_for

SECONDS = 10
TYPES = {"model": "Asks a model", "correct_handover": "Rule", "tool_use": "Rule"}
SCALES = {"pass_fail": "Pass or fail", "one_to_five": "1 to 5"}
READS = {"transcript": "Transcript", "trace": "Trace", "case": "Case"}
APPLIES_TO = {"datasets": "Datasets", "callers": "Simulated callers", "both": "Both"}
CHANNELS = {"voice": "Voice", "text": "Text", "both": "Both"}
FIELDS = {
    "rubric": "Instructions",
    "reads": "Reads",
    "maxHandovers": "Handovers",
    "gateThreshold": "Pass rate",
    "gate": "Release gate",
}
UNCHECKED = "Not checked against people yet, so this judge can't block a release."
PROBLEMS = {
    "too_short": "can't be empty.",
    "missing": "can't be empty.",
    "too_long": "is too long.",
    "out_of_range": "is out of range.",
}

# The number of judges at the last read in this process. The navigation shows it.
_last_read: int | None = None


def judges_badge(_principal: object) -> Badge | None:
    if _last_read is None:
        return None
    return Badge(str(_last_read), "default", f"{_last_read} judge{'' if _last_read == 1 else 's'}")


def _app_state() -> Any:
    api = RegistrationContext.ensure_context().app.api_transformer
    if not isinstance(api, FastAPI):
        raise RuntimeError("judges_unavailable")
    return api.state


def _actor(state: Any, session: Any, *, mutation: bool) -> Actor:
    """The signed-in user, checked again on every event."""
    guard, test_role = state.overview_services.guard, state.overview_services.test_role
    headers = guard.request_headers(session.session_id, session.client_token, mutation=mutation)
    request = Request(
        {
            "type": "http",
            "headers": [
                (name.lower().encode("ascii"), value.encode("ascii"))
                for name, value in headers.items()
            ],
        }
    )
    identity = guard.identity
    principal = identity.browser_session(request, mutation=mutation).principal
    actor = actor_for(principal, identity.policy.manager_role, test_role)
    if not (actor.editor or actor.tester):
        raise EvaluationRefused("forbidden")
    return actor


def _service(state: Any) -> EvaluationService | None:
    return getattr(state, "evaluation", None)


def _read_failure(error: Exception) -> str:
    if isinstance(error, EvaluationRefused) and error.code == "forbidden":
        return "Only editors and testers can see judges."
    if isinstance(error, HTTPException) and error.status_code == 401:
        return "Your session has ended. Sign in again to see the judges."
    return "The judges can't be read right now. Try again."


def _effect(judge: dict[str, Any]) -> str:
    if not judge.get("gate"):
        return "Advisory. It never blocks a release."
    return f"A release is blocked when fewer than {judge['gateThreshold']}% of conversations pass."


def _refusal(error: Exception) -> str:
    """Why a change wasn't stored. Names a field and its problem, never the typed text."""
    if isinstance(error, HTTPException) and error.status_code == 401:
        return "Your session has ended. Sign in again to save. Your changes are still here."
    if isinstance(error, EvaluationRefused):
        if error.code == "invalid" and error.problems:
            path, problem = error.problems[0]
            field = next((FIELDS[part] for part in path.split(".") if part in FIELDS), "A value")
            if problem == "secret":
                return f"Not saved. {field}: this looks like a secret. Remove it."
            return f"Not saved. {field} {PROBLEMS.get(problem, 'is not valid.')}"
        known = {
            "forbidden": "Not saved. Only editors can change judges.",
            "conflict": "Not saved. This judge changed in the meantime. Your text is still here.",
            "archived": "Not saved. This judge was archived. Your text is still here.",
            "not_found": "Not saved. This judge doesn't exist any more. Your text is still here.",
        }
        if error.code in known:
            return known[error.code]
    return "Not saved. The judges can't be reached right now. Try again."


class JudgesState(rx.State):
    status: str = "loading"
    error: str = ""
    can_edit: bool = False
    rows: list[dict[str, Any]] = []
    selected: str = ""
    version: int = 0
    saved: dict[str, Any] = {}
    draft: dict[str, Any] = {}
    # Rises when the controls must take the server value instead of what was typed.
    reset_id: int = 0
    saving: bool = False
    refusal: str = ""
    # The stored judge is no longer the one that was opened.
    outdated: bool = False
    message: str = ""
    message_id: int = 0
    # What waits for "discard my changes?": another judge, or the current version of this one.
    question: Literal["", "select", "current"] = ""
    unknown_link: bool = False
    # A new value makes the page read the session again, so the navigation shows the new number.
    count: str = ""
    _owner: str = ""
    _target: str = ""

    @rx.var
    def dirty(self) -> bool:
        return self.draft != self.saved

    @rx.var
    def gating(self) -> str:
        number = sum(1 for row in self.rows if row["gate"])
        return f"{number} of {len(self.rows)} can block a release"

    @rx.var
    def texts(self) -> dict[str, str]:
        """The selected judge in words."""
        judge = self.saved
        if not judge:
            return {}
        handovers = judge.get("maxHandovers", 0)
        rules = {
            "correct_handover": (
                f"Passes with at most {handovers} handover{'' if handovers == 1 else 's'}."
            ),
            "tool_use": "Passes when only assigned tools were called and no call failed.",
        }
        return {
            "type": TYPES[judge["type"]],
            "rule": rules.get(judge["type"], ""),
            "scale": SCALES[judge["scale"]],
            "reads": ", ".join(label for key, label in READS.items() if key in judge["reads"]),
            "appliesTo": APPLIES_TO[judge["appliesTo"]],
            "channels": CHANNELS[judge["channels"]],
            "gate": _effect(judge),
        }

    @rx.var
    def effect(self) -> str:
        """What the gate does with the values in the controls, saved or not."""
        return _effect(self.draft)

    def _link(self) -> str:
        return str(self.router.url.query_parameters.get("judge", ""))

    def _show(self, content: dict[str, Any]) -> None:
        """Take the stored judge into the controls and forget what was typed."""
        self.saved, self.draft = content, deepcopy(content)
        self.reset_id += 1
        self.refusal, self.outdated, self.question = "", False, ""

    def _clear(self) -> None:
        self.selected, self.version, self.unknown_link = "", 0, False
        self._show({})

    def _forget_other_editor(self, actor: Actor) -> None:
        # Someone else can sign in in the same tab, or an editor can lose the role.
        if self.dirty and (actor.key != self._owner or not actor.editor):
            self._clear()
        self._owner = actor.key

    async def _read_rows(self, service: EvaluationService, actor: Actor) -> None:
        global _last_read
        rows = [
            {"id": item.id, "typeLabel": TYPES[item.summary["type"]]}
            | {key: item.summary[key] for key in ("name", "type", "scale", "gate")}
            for item in await service.items(actor, "judge")
        ]
        self.rows = sorted(rows, key=lambda row: (row["name"].casefold(), row["id"]))
        _last_read = len(rows)
        self.count = str(_last_read)

    async def _open(self, service: EvaluationService, actor: Actor, wanted: str) -> None:
        """Show one judge, or the first one without a wish."""
        known = [row["id"] for row in self.rows]
        item_id = wanted or (known[0] if known else "")
        if item_id in known:
            found = await service.read(actor, "judge", item_id)
            self._clear()
            self.selected, self.version = item_id, found.info.version
            self._show(found.content)
        else:
            self._clear()
            self.unknown_link = bool(wanted)

    async def _read(self, wanted: str) -> AsyncIterator[None]:
        self.status, self.error = "loading", ""
        yield
        try:
            state = _app_state()
            actor = _actor(state, self.router.session, mutation=False)
            self._forget_other_editor(actor)
            self.can_edit = actor.editor
            service = _service(state)
            if service is None:
                self._clear()
                self.rows, self.status = [], "missing"
                return
            async with asyncio.timeout(SECONDS):
                await self._read_rows(service, actor)
                if not self.dirty:
                    await self._open(service, actor, wanted)
                elif wanted not in ("", self.selected):
                    self.question, self._target = "select", wanted
            self.status = "ready"
        except Exception as error:
            forbidden = isinstance(error, EvaluationRefused) and error.code == "forbidden"
            if forbidden or not self.dirty:
                self._clear()
                if not isinstance(error, TimeoutError):
                    self.rows = []
            self.status, self.error = "failed", _read_failure(error)

    @rx.event
    async def load(self) -> AsyncIterator[None]:
        """Read the list and the judge in the address, or the first one without a link."""
        async for _ in self._read(self._link()):
            yield

    @rx.event
    def select(self, item_id: str) -> Any:
        if self.dirty and item_id != self.selected:
            self.question, self._target = "select", item_id
            return None
        # The address decides what is shown, so a click and a link take the same path.
        return rx.redirect(f"/judges?judge={item_id}", replace=True)

    @rx.event
    async def load_current(self) -> AsyncIterator[None]:
        """Take what is stored now. It replaces the typed text, so ask first."""
        if self.dirty:
            self.question = "current"
            return
        async for _ in self._read(self.selected):
            yield

    @rx.event
    def keep(self, _open: bool = False) -> Any:
        # Closing the question after "Discard" also ends here.
        if self.question == "":
            return None
        self.question = ""
        if self._link() not in ("", self.selected):
            return rx.redirect(f"/judges?judge={self.selected}", replace=True)
        return None

    @rx.event
    async def discard(self) -> AsyncIterator[Any]:
        question = self.question
        self._show(deepcopy(self.saved))
        if question == "select":
            if self._link() == self._target:
                yield JudgesState.load
            else:
                yield rx.redirect(f"/judges?judge={self._target}", replace=True)
        elif question == "current":
            async for _ in self._read(self.selected):
                yield

    @rx.event
    def leave(self) -> None:
        """The editor agreed to lose the changes by opening another page."""
        self._show(deepcopy(self.saved))

    @rx.event
    def write(self, value: str, _edit: int, reset: int) -> None:
        if reset == self.reset_id:
            self.draft["rubric"] = value

    @rx.event
    def count_handovers(self, value: int, _edit: int, reset: int) -> None:
        if reset == self.reset_id:
            self.draft["maxHandovers"] = value

    @rx.event
    def set_gate(self, on: bool) -> None:
        self.draft["gate"] = on

    @rx.event
    def set_threshold(self, value: int, _edit: int, reset: int) -> None:
        if reset == self.reset_id:
            self.draft["gateThreshold"] = value

    @rx.event
    def choose(self, field: Literal["scale", "appliesTo", "channels"], value: str) -> None:
        if field in ("scale", "appliesTo", "channels"):
            self.draft[field] = value

    @rx.event
    def read_from(self, source: str, on: bool) -> None:
        chosen = {*self.draft["reads"], source} if on else {*self.draft["reads"]} - {source}
        self.draft["reads"] = [key for key in READS if key in chosen]

    @rx.event
    async def save(self) -> AsyncIterator[None]:
        """Store the next version, or keep the typed text and say why not."""
        if self.saving or not self.dirty:
            return
        self.saving, self.refusal, self.outdated = True, "", False
        yield
        try:
            state, content = _app_state(), deepcopy(dict(self.draft))
            actor = _actor(state, self.router.session, mutation=True)
            service = _service(state)
            if service is None:
                raise EvaluationRefused("unavailable")
            # The service stores any valid judge, so this rule is checked here.
            if content["gate"] and content["type"] == "model":
                self.refusal = f"Not saved. {UNCHECKED}"
                return
            async with asyncio.timeout(SECONDS):
                change = await service.save(actor, "judge", self.selected, content, self.version)
            self.version, self.saved = change.item.version, content
            self.rows = [
                row | {"scale": content["scale"], "gate": content["gate"]}
                if row["id"] == self.selected
                else row
                for row in self.rows
            ]
            self.message = f"Version {self.version} of {content['name']} is stored."
            if change.audit_pending:
                self.message += " The record of this change is still pending."
            self.message_id += 1
        except Exception as error:
            self.refusal = _refusal(error)
            self.outdated = isinstance(error, EvaluationRefused) and error.code in {
                "conflict",
                "archived",
                "not_found",
            }
        finally:
            self.saving = False
