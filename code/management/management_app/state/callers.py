"""Simulated callers state: read on the server for editors and testers.

The typed text stays in this state. No message, log or record repeats it.
"""

import asyncio
from collections.abc import AsyncIterator
from copy import deepcopy
from typing import Any, Literal

import reflex as rx
from fastapi import HTTPException

from management_app.models.evaluation import EvaluationRefused, dump, judge_fits, new_item_id, parse
from management_app.page_registry import Badge
from management_app.services.evaluation import Actor, EvaluationService
from management_app.state.attack_set import AttackSet
from management_app.state.evaluation_page import (
    PROBLEMS,
    actor_of,
    app_state,
    editing,
    is_outdated,
    refusal,
    send,
    service_of,
)

SECONDS = 10
_app_state, _actor = app_state, actor_of
CHANNELS = {"voice": "Voice", "text": "Text"}
UNKNOWN_JUDGE = "Unknown judge"
READING_LIVE = "Reading the live revision"
CATALOG_SECONDS = 3
NO_LANGUAGES = "The languages can't be read right now. Reload the page to choose one."
FIELDS = {
    "name": "Name",
    "summary": "Summary",
    "channel": "Channel",
    "instructions": "Instructions",
    "languageAccent": "Language and accent",
    "background": "Background",
    "mood": "Mood",
    "interruptions": "Interruptions",
    "language": "Expected language",
    "minutes": "Longest call",
    "turns": "Most turns",
    "successCriteria": "Success criteria",
    "judges": "Scored by",
}
TEXTS = ("name", "summary", "instructions")
TRAITS = ("languageAccent", "background", "mood", "interruptions")
LIMITS = ("minutes", "turns")
MOST_CRITERIA = 10
# The address of a caller that isn't stored yet, and what it starts with.
NEW = "new"
NEW_CALLER: dict[str, Any] = {
    "name": "",
    "summary": "",
    "channel": "text",
    "instructions": "",
    "persona": {
        "languageAccent": "English, neutral",
        "background": "Quiet",
        "mood": "Neutral",
        "interruptions": "None",
    },
    "limits": {"minutes": 5, "turns": 20},
    "successCriteria": [""],
}
# Where the focus goes when a dialog closes.
NEW_BUTTON, CURRENT_BUTTON = "callers-new", "callers-current"
MENU_LABEL = "More for this caller"
WRITTEN_NOTICE = "callers-written"

# The number of callers at the last read in this process. The navigation shows it.
_last_read: int | None = None


def callers_badge(_principal: object) -> Badge | None:
    if _last_read is None:
        return None
    return Badge(
        str(_last_read),
        "default",
        f"{_last_read} simulated caller{'' if _last_read == 1 else 's'}",
    )


def _read_failure(error: Exception) -> str:
    if isinstance(error, EvaluationRefused) and error.code == "forbidden":
        return "Only editors and testers can see simulated callers."
    if isinstance(error, HTTPException) and error.status_code == 401:
        return "Your session has ended. Sign in again to see the simulated callers."
    return "The simulated callers can't be read right now. Try again."


def _refusal(error: Exception, done: str = "saved") -> str:
    special = {
        "not_found": "A chosen judge was archived. Remove it under Scored by.",
        "not_allowed": "A chosen judge doesn't fit this caller. Remove it under Scored by.",
    }
    return refusal(error, done, "caller", FIELDS, special)


def _channel(value: str) -> str:
    # A caller stored before #140 can still have both.
    return CHANNELS.get(value, "Voice and text")


class CallersState(AttackSet, rx.State):
    status: str = "loading"
    error: str = ""
    can_edit: bool = False
    rows: list[dict[str, Any]] = []
    # Every judge that isn't archived.
    judges: list[dict[str, Any]] = []
    # Names of the caller's judges that aren't in that list.
    gone: dict[str, str] = {}
    selected: str = ""
    version: int = 0
    saved: dict[str, Any] = {}
    draft: dict[str, Any] = {}
    # Rises when the controls must take the server value instead of what was typed.
    reset_id: int = 0
    # The same for the criteria, also after one was removed.
    criteria_id: int = 0
    # The criterion that gets the focus when it appears.
    focused: int = -1
    saving: bool = False
    refusal: str = ""
    # The stored caller is no longer the one that was opened, or may not be.
    outdated: bool = False
    message: str = ""
    message_id: int = 0
    # What waits for an answer. The first two ask "discard my changes?" first.
    question: Literal["", "select", "current", "archive"] = ""
    live: str = READING_LIVE
    # The languages of the voices, read for the form, and what to say when that failed.
    offered: list[str] = []
    languages_note: str = ""
    unknown_link: bool = False
    # A new value makes the page read the session again, so the navigation shows the new number.
    count: str = ""
    # A model wrote what the form of the new caller started with.
    written: bool = False
    # Such a text from Test Lab, until the form takes it, and the key of its editor.
    _written: dict[str, Any] = {}
    _writer: str = ""
    _owner: str = ""
    _target: str = ""
    # A selector for the control that gets the focus when the open dialog closes.
    _opener: str = ""

    @rx.var
    def dirty(self) -> bool:
        return self.draft != self.saved

    @rx.var
    def waiting_for_form(self) -> bool:
        return bool(self._written)

    @rx.var
    def problems(self) -> dict[str, str]:
        """What is wrong with each field. Saving needs none."""
        if not self.draft:
            return {}
        found = {}
        try:
            parse("caller", deepcopy(dict(self.draft)))
        except EvaluationRefused as error:
            for path, problem in error.problems:
                found[path.removeprefix("persona.").removeprefix("limits.")] = (
                    f"This {PROBLEMS.get(problem, 'is not valid.')}"
                )
        if self.draft["channel"] not in CHANNELS:
            found["channel"] = "Choose Voice or Text."
        if not self.draft["judges"]:
            found["judges"] = "Choose at least one judge."
        elif any(judge["problem"] for judge in self._judges_of(self.draft)):
            found["judges"] = "Remove the marked judges."
        return found

    @rx.var
    def languages(self) -> list[str]:
        """The languages of the voices. The stored one can always be selected."""
        chosen = self.draft["persona"].get("language") if self.draft else None
        return list(dict.fromkeys([*self.offered, *([chosen] if chosen else [])]))

    @rx.var
    def total(self) -> str:
        return f"{len(self.rows)} simulated caller{'' if len(self.rows) == 1 else 's'}"

    @rx.var
    def channel(self) -> str:
        return _channel(self.saved["channel"]) if self.saved else ""

    @rx.var
    def scoring(self) -> list[dict[str, Any]]:
        """The chosen judges, each with what is wrong with it. An editor also gets the others."""
        return self._judges_of(self.draft if self.can_edit else self.saved)

    def _judges_of(self, caller: dict[str, Any]) -> list[dict[str, Any]]:
        if not caller:
            return []
        chosen, judges = list(caller["judges"]), []
        for judge in self.judges:
            fits, picked = judge_fits(judge, caller["channel"]), judge["id"] in chosen
            if picked or (fits and self.can_edit):
                shown = {key: judge[key] for key in ("id", "name", "gate")}
                judges.append(shown | {"chosen": picked, "problem": "" if fits else "Doesn't fit"})
        listed = {judge["id"] for judge in self.judges}
        for item_id in chosen:
            if item_id not in listed:
                name = self.gone.get(item_id, UNKNOWN_JUDGE)
                archived = {"id": item_id, "name": name, "gate": False}
                judges.append(archived | {"chosen": True, "problem": "Archived"})
        return judges

    def _link(self) -> str:
        return str(self.router.url.query_parameters.get("caller", ""))

    def _address(self) -> str:
        return NEW if self.selected and not self.version else self.selected

    def _show(self, content: dict[str, Any]) -> None:
        """Take the stored caller into the controls and forget what was typed."""
        self.saved, self.draft = content, deepcopy(content)
        self.reset_id += 1
        self.criteria_id += 1
        self.focused = -1
        self.refusal, self.outdated, self.question = "", False, ""
        self.written = False

    def _clear(self) -> None:
        self.selected, self.version, self.unknown_link = "", 0, False
        self._show({})

    def _forget_other_editor(self, actor: Actor) -> None:
        # Someone else can sign in in the same tab, or an editor can lose the role.
        if self.dirty and (actor.key != self._owner or not actor.editor):
            self._clear()
        if actor.key != self._writer or not actor.editor:
            self._written = {}
        self._owner = actor.key

    def _say(self, message: str, audit_pending: bool) -> None:
        self.message = message
        if audit_pending:
            self.message += " The record of this change is still pending."
        self.message_id += 1

    def take_written(self, content: dict[str, Any], key: str) -> Any:
        """Open the form for a new caller with a text that a model wrote. Nothing is stored."""
        self._written, self._writer = content, key
        return rx.redirect(f"/callers?caller={NEW}")

    def _go(self, item_id: str) -> Any:
        """The address decides what is shown, so a click and a link take the same path."""
        if self._link() == item_id:
            return CallersState.load
        address = f"/callers?caller={item_id}" if item_id else "/callers"
        return rx.redirect(address, replace=True)

    def _row(self, item_id: str) -> str:
        """The row of a caller, or the button for a new one when the list doesn't have it."""
        known = [row["id"] for row in self.rows]
        if item_id not in known:
            return f"#{NEW_BUTTON}"
        return f"[aria-label='Simulated callers'] li:nth-child({known.index(item_id) + 1}) button"

    def _ask_to_discard(self, item_id: str) -> None:
        self.question, self._target, self._opener = "select", item_id, self._row(item_id)

    def _list(self, rows: list[dict[str, Any]]) -> None:
        global _last_read
        self.rows = rows
        _last_read = len(rows)
        self.count = str(_last_read)

    async def _read_rows(self, service: EvaluationService, actor: Actor) -> None:
        rows = [
            {"id": item.id, "channel": _channel(item.summary["channel"])}
            | {key: item.summary[key] for key in ("name", "summary")}
            for item in await service.items(actor, "caller")
        ]
        self._list(sorted(rows, key=lambda row: (row["name"].casefold(), row["id"])))

    async def _read_judges(self, service: EvaluationService, actor: Actor) -> None:
        judges = [
            {"id": item.id}
            | {key: item.summary[key] for key in ("name", "gate", "appliesTo", "channels")}
            for item in await service.items(actor, "judge")
        ]
        self.judges = sorted(judges, key=lambda judge: (judge["name"].casefold(), judge["id"]))

    async def _name_gone(self, service: EvaluationService, actor: Actor, chosen: list[str]) -> None:
        """An archived judge isn't listed, but the editor must know what to remove."""
        known, names = {judge["id"] for judge in self.judges}, {}
        for item_id in chosen:
            if item_id not in known:
                try:
                    names[item_id] = (await service.read(actor, "judge", item_id)).content["name"]
                except EvaluationRefused:
                    names[item_id] = UNKNOWN_JUDGE
        self.gone = names

    async def _open(self, service: EvaluationService, actor: Actor, wanted: str) -> None:
        """Show one caller, a new one, or the first one without a wish."""
        if wanted == NEW and actor.editor:
            self._clear()
            content, self._written = NEW_CALLER | self._written, {}
            channel = content["channel"]
            gates = [j["id"] for j in self.judges if j["gate"] and judge_fits(j, channel)]
            self.selected = new_item_id("caller")
            self._show(deepcopy(NEW_CALLER) | {"judges": gates})
            if content != NEW_CALLER:
                self.draft = deepcopy(content) | {"judges": gates}
                self.written, self._opener = True, f"#{WRITTEN_NOTICE}"
            return
        known = [row["id"] for row in self.rows]
        item_id = wanted or (known[0] if known else "")
        if item_id not in known:
            self._clear()
            self.unknown_link = bool(wanted)
            return
        found = await service.read(actor, "caller", item_id)
        self._clear()
        if found.item.archived:
            # Archived after the list was read.
            self._list([row for row in self.rows if row["id"] != item_id])
            self.unknown_link = True
            return
        await self._name_gone(service, actor, found.content["judges"])
        self.selected, self.version = item_id, found.info.version
        self._show(found.content)

    async def _read(self, wanted: str, keep: bool = False) -> AsyncIterator[None]:
        self.status, self.error = "loading", ""
        if wanted != NEW:
            self._written = {}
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
                await self._read_judges(service, actor)
                if not (self.dirty or keep):
                    await self._open(service, actor, wanted)
                else:
                    await self._name_gone(service, actor, list(self.draft["judges"]))
                    if self._written or wanted not in ("", self._address()):
                        self._ask_to_discard(wanted)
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
        """Read the list and the caller in the address, or the first one without a link."""
        self.attacks_trouble = ""
        async for _ in self._read(self._link()):
            yield

    async def _show_attacks(self, message: str, audit_pending: bool, added: bool) -> None:
        self._say(message, audit_pending)
        # An open caller isn't opened again, because that would drop text that is on its way.
        async for _ in self._read(self._link(), keep=bool(self.selected)):
            pass

    # In the background, so that a slow answer can't hold up the list or a selection.
    @rx.event(background=True)
    async def read_live(self) -> None:
        async with self:
            self.live = READING_LIVE
            session = self.router.session
        try:
            state = _app_state()
            if service_of(state) is None:
                # The page is about to say that callers aren't set up here, without this step.
                return
            revision = await state.overview_services.live_revision(
                session.session_id, session.client_token
            )
            live = (
                f"Live on revision R{revision.number}" if revision.live else "Nothing is live yet"
            )
        except Exception:
            live = "Live revision can't be read"
        async with self:
            self.live = live

    @rx.event(background=True)
    async def read_languages(self) -> None:
        async with self:
            session = self.router.session
        offered, note = [], NO_LANGUAGES
        try:
            async with asyncio.timeout(CATALOG_SECONDS):
                answer = await _app_state().editor_services.request(
                    session.session_id, session.client_token, "GET", path="/v1/status"
                )
            if answer.status_code == 200:
                voices = answer.json()["status"]["supportedVoices"]
                offered, note = list(dict.fromkeys(voice["language"] for voice in voices)), ""
        except Exception:
            pass
        async with self:
            self.offered, self.languages_note = offered, note

    @rx.event
    def select(self, item_id: str) -> Any:
        if self.dirty and item_id != self._address():
            self._ask_to_discard(item_id)
            return None
        return rx.redirect(f"/callers?caller={item_id}", replace=True)

    @rx.event
    async def load_current(self) -> AsyncIterator[Any]:
        """Take what is stored now. It replaces the typed text, so ask first."""
        if self.dirty:
            self.question, self._opener = "current", f"#{CURRENT_BUTTON}"
            return
        if not self.version:
            # The first save may have been stored under this ID.
            yield self._go(self.selected)
            return
        async for _ in self._read(self.selected):
            yield

    @rx.event
    def keep(self, _open: bool = False) -> Any:
        # Closing the question after "Discard" also ends here.
        if not self.question:
            return None
        self.question, self._written = "", {}
        if self._link() not in ("", self._address()):
            return rx.redirect(f"/callers?caller={self._address()}", replace=True)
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
            async for event in self.load_current():
                yield event
            self._opener = self._row(self.selected)

    @rx.event
    def ask_archive(self) -> None:
        self.question, self._opener = "archive", f"[aria-label='{MENU_LABEL}']"

    @rx.event
    async def archive(self) -> AsyncIterator[Any]:
        """Remove the open caller from the list for good. Its versions stay stored."""
        if self.saving or not self.version:
            return
        self.saving, self.question, self.refusal, self.outdated = True, "", "", False
        yield
        try:
            actor, service = editing(_app_state(), self.router.session)
            item_id = self.selected

            async def stored() -> bool:
                return (await service.read(actor, "caller", item_id)).item.archived

            change = service.archive(actor, "caller", item_id, self.version)
            pending = await send(change, stored, SECONDS)
            self._say(f"{self.saved['name']} is archived.", pending)
            self._list([row for row in self.rows if row["id"] != item_id])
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
        """Forget unopened text and any changes the editor agreed to discard."""
        self._written, self._writer = {}, ""
        self._show(deepcopy(self.saved))

    @rx.event
    def write(self, name: str, value: str, _edit: int, reset: int) -> None:
        if reset == self.reset_id and name in TEXTS:
            self.draft[name] = value

    @rx.event
    def describe(self, trait: str, reset: int, value: str) -> None:
        if reset == self.reset_id and trait in TRAITS:
            self.draft["persona"][trait] = value

    @rx.event
    def limit(self, name: str, value: int, _edit: int, reset: int) -> None:
        if reset == self.reset_id and name in LIMITS:
            self.draft["limits"][name] = value

    @rx.event
    def pick_channel(self, channel: str) -> None:
        if channel in CHANNELS:
            self.draft["channel"] = channel

    @rx.event
    def pick_language(self, language: str) -> None:
        """Without a language the workflow decides, and the caller stores none."""
        if language and language not in self.languages:
            return
        persona = {key: value for key, value in self.draft["persona"].items() if key != "language"}
        self.draft["persona"] = persona | ({"language": language} if language else {})

    @rx.event
    def write_criterion(self, index: int, reset: int, value: str) -> None:
        if reset == self.criteria_id and 0 <= index < len(self.draft["successCriteria"]):
            self.draft["successCriteria"][index] = value

    @rx.event
    def add_criterion(self) -> None:
        if len(self.draft["successCriteria"]) < MOST_CRITERIA:
            self.focused = len(self.draft["successCriteria"])
            self.draft["successCriteria"].append("")

    @rx.event
    def remove_criterion(self, index: int) -> None:
        criteria = self.draft["successCriteria"]
        if 0 <= index < len(criteria) and len(criteria) > 1:
            criteria.pop(index)
            self.criteria_id += 1
            self.focused = min(index, len(criteria) - 1)

    @rx.event
    def score_with(self, item_id: str, on: bool) -> None:
        chosen = {*self.draft["judges"], item_id} if on else {*self.draft["judges"]} - {item_id}
        # The stored order stays, so that taking a change back leaves nothing unsaved.
        order = dict.fromkeys([*self.saved["judges"], *self.draft["judges"], item_id])
        self.draft["judges"] = [judge for judge in order if judge in chosen]

    @rx.event
    async def save(self) -> AsyncIterator[Any]:
        """Store the next version, or keep the typed text and say why not."""
        if self.saving or not self.dirty or self.problems:
            return
        self.saving, self.refusal, self.outdated = True, "", False
        yield
        try:
            # Short texts lose the spaces around them, and `wrote` compares exactly.
            content = dump(parse("caller", deepcopy(dict(self.draft))))
            actor, service = editing(_app_state(), self.router.session)
            item_id, number = self.selected, self.version + 1

            async def stored() -> bool:
                return await service.wrote(actor, "caller", item_id, number, content)

            change = service.save(actor, "caller", item_id, content, self.version)
            pending = await send(change, stored, SECONDS)
            self.version, self.saved, self.draft = number, content, deepcopy(content)
            self.written = False
            changed = {
                "name": content["name"],
                "summary": content["summary"],
                "channel": _channel(content["channel"]),
            }
            if number == 1:
                self._list([*self.rows, {"id": item_id} | changed])
                yield self._go(item_id)
            self.rows = [row | changed if row["id"] == item_id else row for row in self.rows]
            self._say(f"Version {number} of {content['name']} is stored.", pending)
        except Exception as error:
            self.refusal, self.outdated = _refusal(error), is_outdated(error)
            if isinstance(error, EvaluationRefused) and error.code == "invalid":
                await self._mark_judges()
        finally:
            self.saving = False

    async def _mark_judges(self) -> None:
        """A judge can change after the page read it. Read them again to mark the one to remove."""
        try:
            actor, service = editing(_app_state(), self.router.session)
            async with asyncio.timeout(SECONDS):
                await self._read_judges(service, actor)
                await self._name_gone(service, actor, list(self.draft["judges"]))
        except Exception:
            return  # The refusal already says what to do.
