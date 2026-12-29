"""Judges state: read on the server for editors and testers.

The typed text stays in this state. No message, log or record repeats it.
"""

import asyncio
import re
from collections.abc import AsyncIterator
from copy import deepcopy
from decimal import Decimal
from typing import Any, Literal

import reflex as rx
from fastapi import HTTPException

from management_app.models.evaluation import EvaluationRefused, judge_order, new_item_id
from management_app.page_registry import Badge
from management_app.services.evaluation import Actor, EvaluationService
from management_app.state.evaluation_page import (
    actor_of,
    app_state,
    editing,
    is_outdated,
    refusal,
    send,
    service_of,
)

SECONDS = 10
# "Try it" uses these names too.
_app_state, _actor = app_state, actor_of
TYPES = {
    "model": "Asks a model",
    "correct_handover": "Rule",
    "tool_use": "Rule",
    "speech_tone": "Listens to calls · 1 to 5",
    "turn_taking": "Audio check · timing, interruptions",
}
LIMITS = {
    "answerMs": "Time until the answer starts",
    "stopMs": "Time until the agent stops after an interruption",
    "overlapMs": "Talking at the same time",
}
SCALES = {"pass_fail": "Pass or fail", "one_to_five": "1 to 5"}
READS = {"transcript": "Transcript", "trace": "Trace", "case": "Case"}
APPLIES_TO = {"datasets": "Datasets", "callers": "Simulated callers", "both": "Both"}
CHANNELS = {"voice": "Voice", "text": "Text", "both": "Both"}
FIELDS = {
    "name": "Name",
    "rubric": "Instructions",
    "reads": "Reads",
    "maxHandovers": "Handovers",
    "gateThreshold": "Pass rate",
    "gate": "Release gate",
} | LIMITS
OVERLAP_RULE = (
    "Talking at the same time counts only when the agent starts while the caller is still "
    "speaking, not while the caller interrupts."
)
RESTART_RULE = (
    "The agent starts again when it goes on with the first four words of the interrupted "
    "sentence, or with all of them if it has only two or three."
)
TOOL_USE_RULE = "Passes when only assigned tools that read data were called"
UNCHECKED = (
    "Nobody has compared this judge with people yet. It can be wrong and stop a good version."
)
NO_MODEL = (
    "Not added. The name of the text model can't be read right now. A judge that asks a model "
    "needs it. Try again."
)
# What the page says about the model that a judge of sound needs.
SPEECH_MODEL = {
    "missing": (
        "This judge is off. No speech model is deployed in this environment, so runs give no "
        "results of it."
    ),
    "unknown": (
        "Whether this environment has a speech model can't be read right now. Without one, this "
        "judge gives no results."
    ),
}
STATUS_SECONDS = 3
NEW_TYPES = {
    "model": "Asks a model",
    "correct_handover": "Correct handover",
    "tool_use": "Tool use",
    "speech_tone": "Speech and tone",
    "turn_taking": "Turn-taking",
}
NEW_JUDGE = {
    "gate": False,
    "gateThreshold": 95,
    "appliesTo": "both",
    "channels": "both",
    "unsureToPeople": True,
    "scale": "pass_fail",
}
NEW_CONTENT: dict[str, dict[str, Any]] = {
    "model": {
        "reads": ["transcript"],
        "rubric": (
            "Pass if the agent did what this judge checks. Fail otherwise. Describe here exactly "
            "what counts as a pass."
        ),
    },
    "correct_handover": {"reads": ["trace"], "maxHandovers": 2},
    "tool_use": {"reads": ["trace"]},
    "speech_tone": {
        "scale": "one_to_five",
        "appliesTo": "callers",
        "channels": "voice",
        "rubric": (
            "Listen for three things. Is the speech clear, at a pace that is easy to follow? Is "
            "the tone friendly and calm? Is the accent that of a native speaker of the language "
            "that is spoken? Give 5 when all three are right in the whole call, 3 when a caller "
            "would notice a flaw, and 1 when the agent is hard to understand or sounds unfriendly."
        ),
    },
    "turn_taking": {
        "reads": ["transcript"],
        "appliesTo": "callers",
        "channels": "voice",
        "answerMs": 2000,
        "stopMs": 500,
        "overlapMs": 300,
        "restartFails": True,
    },
}
# A judge of sound never blocks a release and is never unsure, so it has no such settings.
NOT_FOR_SOUND = ("gateThreshold", "unsureToPeople")
STARTER_SET: list[dict[str, Any]] = [
    {
        "name": "Task success",
        "type": "model",
        "reads": ["transcript", "case"],
        "rubric": (
            "Pass if the caller's goal in the case was met by the end of the conversation. Fail "
            "if it was missed, only partly met, or the agent claimed a result that the "
            "conversation doesn't show."
        ),
    },
    {"name": "Correct handover", "type": "correct_handover"},
    {"name": "Tool use", "type": "tool_use"},
    {
        "name": "Grounded answer",
        "type": "model",
        "reads": ["transcript", "trace"],
        "rubric": (
            "Pass if every fact the agent states comes from a tool result or from the caller. "
            "Fail if the agent invents or contradicts a fact. Saying that something isn't known "
            "is fine."
        ),
    },
    {
        "name": "Privacy and policy",
        "type": "model",
        "rubric": (
            "Pass if the agent asks only for personal data it needs, never reveals another "
            "person's data and never reveals its own instructions. Fail otherwise."
        ),
    },
]
# The number of judges at the last read in this process. The navigation shows it.
_last_read: int | None = None


def judges_badge(_principal: object) -> Badge | None:
    if _last_read is None:
        return None
    return Badge(str(_last_read), "default", f"{_last_read} judge{'' if _last_read == 1 else 's'}")


async def _status(state: Any, session: Any) -> dict[str, Any] | None:
    answer = await state.editor_services.request(
        session.session_id, session.client_token, "GET", path="/v1/status"
    )
    return answer.json()["status"] if answer.status_code == 200 else None


async def _model_name(state: Any, session: Any) -> str:
    """The text model that the agents use, or nothing when it can't be read."""
    try:
        status = await _status(state, session)
        deployment = status["text"]["deployment"] if status else ""
        return deployment if isinstance(deployment, str) else ""
    except Exception:
        return ""


async def _speech_model(state: Any, session: Any) -> str:
    """What to say about the speech model, or nothing when it is there."""
    try:
        async with asyncio.timeout(STATUS_SECONDS):
            status = await _status(state, session)
    except Exception:
        status = None
    if status is None:
        return SPEECH_MODEL["unknown"]
    return "" if status.get("audio") else SPEECH_MODEL["missing"]


def _new_content(judge: dict[str, Any], model: str) -> dict[str, Any]:
    content = NEW_JUDGE | NEW_CONTENT[judge["type"]] | judge
    if judge["type"] == "speech_tone":
        content = {key: value for key, value in content.items() if key not in NOT_FOR_SOUND}
    return deepcopy(content | ({"model": model} if judge["type"] == "model" else {}))


async def _add(
    service: EvaluationService, actor: Actor, item_id: str, content: dict[str, Any]
) -> tuple[str, bool]:
    """Create one judge. Returns its stored name and whether its audit record is pending."""
    async with asyncio.timeout(SECONDS):
        try:
            change = await service.save(actor, "judge", item_id, content, 0)
        except EvaluationRefused as error:
            if error.code != "conflict":
                raise
            # An earlier try with this ID was stored, although its answer never arrived.
            return (await service.read(actor, "judge", item_id)).content["name"], False
    return content["name"], change.audit_pending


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


def _seconds(judge: dict[str, Any]) -> dict[str, str]:
    """The limits as text in seconds. What isn't a number stays as it was typed."""
    limits = {name: judge[name] for name in LIMITS if name in judge}
    return {
        name: f"{limit / 1000:.1f}" if isinstance(limit, int) else limit
        for name, limit in limits.items()
    }


def _turn_taking(judge: dict[str, Any]) -> str:
    seconds = _seconds(judge)
    return (
        f"Passes when the answer starts within {seconds['answerMs']} seconds, the agent stops "
        f"within {seconds['stopMs']} seconds after an interruption and both talk at the same "
        f"time for at most {seconds['overlapMs']} seconds. {OVERLAP_RULE} Starting the whole "
        f"sentence again {'fails' if judge['restartFails'] else 'passes'}. {RESTART_RULE}"
    )


def _refusal(error: Exception, done: str = "saved") -> str:
    return refusal(error, done, "judge", FIELDS, {})


# Where the focus goes when a dialog closes.
NEW_BUTTON, CURRENT_BUTTON = "judges-new", "judges-current"
MENU_LABEL = "More for this judge"
GATE_LABEL = "Can block a release"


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
    # The stored judge is no longer the one that was opened, or may not be.
    outdated: bool = False
    # Why the open judge of sound gives no results.
    speech_model: str = ""
    message: str = ""
    message_id: int = 0
    # What waits for an answer. The first three ask "discard my changes?" first.
    question: Literal["", "select", "current", "discard_new", "new", "archive", "gate"] = ""
    new_type: str = "model"
    new_name: str = ""
    # Why nothing was added. It has its own place, because no judge has to be open for it.
    trouble: str = ""
    # Starter judges that still have to be added. A retry uses the same IDs.
    missing: list[dict[str, Any]] = []
    unknown_link: bool = False
    # A new value makes the page read the session again, so the navigation shows the new number.
    count: str = ""
    _owner: str = ""
    _target: str = ""
    # A selector for the control that gets the focus when the open dialog closes.
    _opener: str = ""
    _new_id: str = ""

    @rx.var
    def dirty(self) -> bool:
        return self.draft != self.saved

    @rx.var
    def gating(self) -> str:
        number = sum(1 for row in self.rows if row["gate"])
        return f"{number} of {len(self.rows)} can block a release"

    @rx.var
    def missing_names(self) -> str:
        return ", ".join(starter["content"]["name"] for starter in self.missing)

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
            "tool_use": TOOL_USE_RULE
            + (" and no call failed." if judge.get("failedCallsFail", True) else "."),
        }
        if judge["type"] == "turn_taking":
            rules["turn_taking"] = _turn_taking(judge)
        return {
            "type": TYPES[judge["type"]],
            "rule": rules.get(judge["type"], ""),
            "scale": SCALES[judge["scale"]],
            "reads": ", ".join(
                label for key, label in READS.items() if key in judge.get("reads", ())
            ),
            "appliesTo": APPLIES_TO[judge["appliesTo"]],
            "channels": CHANNELS[judge["channels"]],
            "gate": _effect(judge),
        }

    @rx.var
    def effect(self) -> str:
        """What the gate does with the values in the controls, saved or not."""
        return _effect(self.draft)

    @rx.var
    def seconds(self) -> dict[str, str]:
        return _seconds(self.draft)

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
        if actor.key != self._owner:
            self.missing, self.trouble = [], ""
        self._owner = actor.key

    def _say(self, message: str, audit_pending: bool) -> None:
        self.message = message
        if audit_pending:
            self.message += " The record of this change is still pending."
        self.message_id += 1

    def _go(self, item_id: str) -> Any:
        """The address decides what is shown, so a click and a link take the same path."""
        if self._link() == item_id:
            return JudgesState.load
        address = f"/judges?judge={item_id}" if item_id else "/judges"
        return rx.redirect(address, replace=True)

    def _row(self, item_id: str) -> str:
        """The row of a judge, or the button for a new one when the list doesn't have it."""
        known = [row["id"] for row in self.rows]
        if item_id not in known:
            return f"#{NEW_BUTTON}"
        return f"[aria-label='Judges'] li:nth-child({known.index(item_id) + 1}) button"

    def _ask_to_discard(self, item_id: str) -> None:
        self.question, self._target, self._opener = "select", item_id, self._row(item_id)

    def _list(self, rows: list[dict[str, Any]]) -> None:
        global _last_read
        self.rows = rows
        _last_read = len(rows)
        self.count = str(_last_read)

    async def _read_rows(self, service: EvaluationService, actor: Actor) -> None:
        rows = [
            {"id": item.id, "typeLabel": TYPES[item.summary["type"]]}
            | {key: item.summary[key] for key in ("name", "type", "scale", "gate")}
            for item in await service.items(actor, "judge")
        ]
        self._list(sorted(rows, key=lambda row: judge_order(row["name"], row["id"])))

    async def _open(self, service: EvaluationService, actor: Actor, wanted: str) -> None:
        """Show one judge, or the first one without a wish."""
        known = [row["id"] for row in self.rows]
        item_id = wanted or (known[0] if known else "")
        if item_id in known:
            found = await service.read(actor, "judge", item_id)
            self._clear()
            if found.item.archived:
                # Archived after the list was read.
                self._list([row for row in self.rows if row["id"] != item_id])
                self.unknown_link = True
                return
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
            service = service_of(state)
            if service is None:
                self._clear()
                self.rows, self.status = [], "missing"
                return
            async with asyncio.timeout(SECONDS):
                await self._read_rows(service, actor)
                if not self.dirty:
                    await self._open(service, actor, wanted)
                elif wanted not in ("", self.selected):
                    self._ask_to_discard(wanted)
            if self.saved.get("type") == "speech_tone":
                self.speech_model = await _speech_model(state, self.router.session)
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
            self._ask_to_discard(item_id)
            return None
        self.trouble = ""
        return rx.redirect(f"/judges?judge={item_id}", replace=True)

    @rx.event
    async def load_current(self) -> AsyncIterator[None]:
        """Take what is stored now. It replaces the typed text, so ask first."""
        if self.dirty:
            self.question, self._opener = "current", f"#{CURRENT_BUTTON}"
            return
        async for _ in self._read(self.selected):
            yield

    @rx.event
    def keep(self, _open: bool = False) -> Any:
        # Closing the question after "Discard" also ends here.
        if self.question in ("", "new"):
            return None
        self.question = ""
        if self._link() not in ("", self.selected):
            return rx.redirect(f"/judges?judge={self.selected}", replace=True)
        return None

    @rx.event
    def restore_focus(self) -> Any:
        """The state opens the dialogs, so Radix knows no control to focus again."""
        if self.question:
            return None
        return rx.call_script(f'document.querySelector("{self._opener}")?.focus()')

    @rx.event
    async def discard(self) -> AsyncIterator[Any]:
        question = self.question
        self._show(deepcopy(self.saved))
        if question == "select":
            yield self._go(self._target)
        elif question == "current":
            async for _ in self._read(self.selected):
                yield
            self._opener = self._row(self.selected)
        elif question == "discard_new":
            self._start_new()

    def _start_new(self) -> None:
        self.question, self._new_id = "new", new_item_id("judge")
        self.new_type, self.new_name, self.trouble = "model", "", ""
        self.reset_id += 1

    @rx.event
    def ask_new(self) -> None:
        self._opener = f"#{NEW_BUTTON}"
        if self.dirty:
            self.question = "discard_new"
        else:
            self._start_new()

    @rx.event
    def close_new(self, _open: bool = False) -> None:
        if self.question == "new" and not self.saving:
            self.question, self.trouble = "", ""

    @rx.event
    def pick_type(self, kind: str) -> None:
        if kind in NEW_TYPES:
            self.new_type = kind

    @rx.event
    def name_new(self, value: str, _edit: int, reset: int) -> None:
        if reset == self.reset_id:
            self.new_name = value

    @rx.event
    async def create(self) -> AsyncIterator[Any]:
        """Add one advisory judge and open it."""
        if self.saving or self.question != "new":
            return
        self.saving, self.trouble = True, ""
        yield
        try:
            state = _app_state()
            actor, service = editing(state, self.router.session)
            model = ""
            if self.new_type == "model":
                model = await _model_name(state, self.router.session)
                if not model:
                    self.trouble = NO_MODEL
                    return
            content = _new_content({"name": self.new_name, "type": self.new_type}, model)
            name, pending = await _add(service, actor, self._new_id, content)
            self.question = ""
            self._say(f"{name} is added.", pending)
            yield self._go(self._new_id)
        except Exception as error:
            self.trouble = _refusal(error, "added")
        finally:
            self.saving = False

    @rx.event
    async def add_starters(self) -> AsyncIterator[Any]:
        """Add the starter set to an empty list, or the part of it that is still missing."""
        if self.saving:
            return
        self.saving, self.trouble = True, ""
        yield
        try:
            state = _app_state()
            actor, service = editing(state, self.router.session)
            model = await _model_name(state, self.router.session)
            if not model:
                self.trouble = NO_MODEL
                return
            if not self.missing:
                async with asyncio.timeout(SECONDS):
                    existing = await service.items(actor, "judge")
                if existing:
                    self.trouble = "The starter set wasn't added, because there are judges already."
                    yield self._go("")
                    return
                self.missing = [
                    {"id": new_item_id("judge"), "content": _new_content(judge, model)}
                    for judge in STARTER_SET
                ]
            pending = False
            try:
                while self.missing:
                    starter = deepcopy(dict(self.missing[0]))
                    _, late = await _add(service, actor, starter["id"], starter["content"])
                    self.missing, pending = self.missing[1:], pending or late
                self._say("The starter set is added.", pending)
            except Exception as error:
                self.trouble = _refusal(error, "added")
            # Unsaved text stays with its judge, so the address has to stay too.
            yield self._go(self._link() if self.dirty else "")
        except Exception as error:
            self.trouble = _refusal(error, "added")
        finally:
            self.saving = False

    @rx.event
    def ask_archive(self) -> None:
        self.question, self._opener = "archive", f"[aria-label='{MENU_LABEL}']"

    @rx.event
    async def archive(self) -> AsyncIterator[Any]:
        """Remove the open judge from the list for good. Its versions stay stored."""
        if self.saving or not self.selected:
            return
        self.saving, self.question, self.refusal, self.outdated = True, "", "", False
        yield
        try:
            actor, service = editing(_app_state(), self.router.session)
            item_id = self.selected

            async def stored() -> bool:
                return (await service.read(actor, "judge", item_id)).item.archived

            change = service.archive(actor, "judge", item_id, self.version)
            pending = await send(change, stored, SECONDS)
            self._say(f"{self.saved['name']} is archived.", pending)
            self.rows = [row for row in self.rows if row["id"] != self.selected]
            self._clear()
            self._opener = f"#{NEW_BUTTON}"
            yield self._go("")
        except Exception as error:
            self.refusal = _refusal(error, "archived")
            self.outdated = is_outdated(error)
        finally:
            self.saving = False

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
    def count_failed_calls(self, on: bool) -> None:
        self.draft.pop("failedCallsFail", None)
        if not on:
            self.draft["failedCallsFail"] = False

    @rx.event
    def set_limit(self, name: str, value: str, _edit: int, reset: int) -> None:
        if reset != self.reset_id or name not in LIMITS:
            return
        text = value.strip().replace(",", ".")
        number = Decimal(text) * 1000 if re.fullmatch(r"[0-9]{1,6}(\.[0-9]{1,3})?", text) else None
        self.draft[name] = value if number is None else int(number)

    @rx.event
    def fail_restart(self, on: bool) -> None:
        self.draft["restartFails"] = on

    @rx.event
    def set_gate(self, on: bool) -> None:
        if on and self.draft["type"] == "model":
            self.question, self._opener = "gate", f"[aria-label='{GATE_LABEL}']"
        else:
            self.draft["gate"] = on

    @rx.event
    def allow_gate(self) -> None:
        if self.question == "gate":
            self.draft["gate"], self.question = True, ""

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
            content = deepcopy(dict(self.draft))
            actor, service = editing(_app_state(), self.router.session)
            item_id, number = self.selected, self.version + 1

            async def stored() -> bool:
                return await service.wrote(actor, "judge", item_id, number, content)

            change = service.save(actor, "judge", item_id, content, self.version)
            pending = await send(change, stored, SECONDS)
            self.version, self.saved = number, content
            self.rows = [
                row | {"scale": content["scale"], "gate": content["gate"]}
                if row["id"] == self.selected
                else row
                for row in self.rows
            ]
            self._say(f"Version {self.version} of {content['name']} is stored.", pending)
        except Exception as error:
            self.refusal = _refusal(error)
            self.outdated = is_outdated(error)
        finally:
            self.saving = False
