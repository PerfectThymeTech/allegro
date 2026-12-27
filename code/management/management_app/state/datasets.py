"""Datasets page state: made-up test cases, read and changed through the evaluation service.

The person and their roles come from the session on every event, so a role that ends stops
working at once. Names and case text never reach a log.

A save starts from the version that was open. If its answer is lost, only the version it would
have created can tell whether it arrived, so the next try sends exactly the same content.
"""

import copy
from collections.abc import AsyncIterator
from typing import Any

import reflex as rx
from fastapi import FastAPI, HTTPException, Request
from reflex_base.registry import RegistrationContext

from management_app.models.evaluation import (
    EvaluationRefused,
    Problem,
    RefusalCode,
    dump,
    new_item_id,
    parse,
)
from management_app.observability import Telemetry
from management_app.services.evaluation import Actor, EvaluationService, FullVersion, actor_for
from management_app.state.datasets_audio import SENDING, UNUSABLE, DatasetsAudio, clip_length
from management_app.state.datasets_coverage import DatasetsCoverage
from management_app.state.datasets_import import DatasetsImport
from management_app.state.overview import OverviewServices

Document = dict[str, Any]
ALL = "all"
SOURCES = {"synthetic": "Synthetic", "simulated_callers": "Simulated callers", "chats": "Chats"}
USES = {"quality_gate": "Quality gate", "judges": "Judges", "exploratory": "Exploratory"}
CHANNELS = {"voice": "Voice", "text": "Text", "both": "Voice and text"}
NO_ACCESS = "You can't read datasets any more. Sign in again, or ask an administrator for access."
LIST_FAILED = "Datasets can't be read right now."
UNCLEAR = (
    "It's unclear whether this was saved. Try again: the same change is never saved twice. "
    "Until then the text can't be changed."
)
REFUSALS: dict[RefusalCode, str] = {
    "forbidden": "You can't change datasets any more. Ask an administrator for access.",
    "not_found": "This dataset doesn't exist any more. Choose another one.",
    "archived": "This dataset was archived in the meantime. Choose another one.",
    "limit_reached": "There is no room for another dataset. Ask an administrator to make room.",
    "audit_pending": "An earlier change to this dataset is still being recorded. "
    "Try again in a moment.",
}
CASE_FIELDS = {
    "name": "name",
    "scenario": "scenario",
    "channel": "channel",
    "turns": "turns",
    "expectedOutcome": "outcome",
    "expectedAgent": "agent",
}
DATASET_FIELDS = {"name": "name", "source": "source", "intendedUse": "use"}
LIMITS = {
    "name": "128 characters",
    "scenario": "200 characters",
    "turns": "50 turns of 4,096 bytes each",
    "outcome": "1,000 characters",
}

# The number that the navigation shows: the last one this app instance read.
_last_count: int | None = None


def dataset_count() -> int | None:
    return _last_count


def _counted(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def _reason(field: str, code: str, turn: str = "") -> str:
    if turn:
        return f"Turn {int(turn) + 1}: {_reason(field, code)}"
    if code in ("missing", "too_short"):
        return "Fill this in."
    if code == "too_long" and field in LIMITS:
        return f"Use at most {LIMITS[field]}."
    if field == "clip":
        return UNUSABLE
    if code == "secret":
        return "This looks like a password or key. Use made-up text."
    return "This value isn't allowed."


class DatasetsState(DatasetsAudio, DatasetsCoverage, DatasetsImport, rx.State):
    available: bool = True
    loading: bool = True
    error: str = ""
    source: str = ALL
    rows: list[Document] = []
    total: str = ""
    count: int = -1
    unknown_link: bool = False
    selected: str = ""
    details: Document = {}
    detail_loading: bool = False
    detail_error: str = ""
    read_only: bool = True
    agents: list[str] = []
    can_create: bool = False
    # The number of the older version that is open, or 0 for the latest one.
    older: int = 0
    versions: list[Document] = []
    versions_loading: bool = False
    versions_error: str = ""
    # The open dialog: "dataset", "case", "import", "remove" or "versions".
    dialog: str = ""
    form: dict[str, str] = {}
    edits: dict[str, int] = {}
    problems: dict[str, str] = {}
    saving: bool = False
    unclear: bool = False
    # Why nothing was saved; shown in the open dialog, or on the page without one.
    notice: str = ""
    result: str = ""
    result_id: int = 0
    # The element that gets the focus when the dialog closes.
    focus_id: str = ""
    _items: list[Document] = []
    _content: Document = {}
    # The version to read; None for the latest one.
    _version: int | None = None
    # What the open dialog changes, and what an unclear save sent.
    _dataset_id: str = ""
    _starts_from: int = 0
    _base: Document = {}
    _position: int = 0
    _sent: Document | None = None

    def _app(self) -> Any:
        api = RegistrationContext.ensure_context().app.api_transformer
        if not isinstance(api, FastAPI):
            raise RuntimeError("datasets_unavailable")
        return api.state

    def _services(self) -> OverviewServices:
        services = getattr(self._app(), "overview_services", None)
        if not isinstance(services, OverviewServices):
            raise RuntimeError("datasets_unavailable")
        return services

    def _actor(self, *, mutation: bool = False) -> Actor:
        services, session = self._services(), self.router.session
        identity = services.guard.identity
        headers = services.guard.request_headers(
            session.session_id, session.client_token, mutation=mutation
        )
        request = Request(
            {
                "type": "http",
                "headers": [
                    (name.lower().encode("ascii"), value.encode("ascii"))
                    for name, value in headers.items()
                ],
            }
        )
        principal = identity.browser_session(request, mutation=mutation).principal
        actor = actor_for(principal, identity.policy.manager_role, services.test_role)
        if not (actor.editor or actor.tester):
            raise EvaluationRefused("forbidden")
        return actor

    def _evaluation(self) -> EvaluationService | None:
        service = getattr(self._app(), "evaluation", None)
        return service if isinstance(service, EvaluationService) else None

    def _clear(self) -> None:
        self.rows, self.total, self._items = [], "", []
        self.selected, self.details, self._content, self.detail_error = "", {}, {}, ""
        self.agents, self.read_only = [], True
        self.versions, self.versions_error, self.versions_loading = [], "", False
        self._want_latest()
        self.unknown_link = self.loading = self.detail_loading = self.can_create = False
        self.notice = self.result = ""
        self._clear_coverage()
        self._close()

    def _close(self) -> None:
        self.dialog, self.form, self.edits, self.problems = "", {}, {}, {}
        self._dataset_id, self._starts_from, self._base = "", 0, {}
        self._sent, self.unclear = None, False
        self.import_dataset = ""
        self._drop_import()
        self._drop_clip()

    def _want_latest(self) -> None:
        self.older, self._version = 0, None

    def _refused(self, error: Exception) -> bool:
        """Clear the page if the person may not read any more."""
        refused = isinstance(error, HTTPException) or (
            isinstance(error, EvaluationRefused) and error.code == "forbidden"
        )
        if refused:
            self._clear()
            self.error = NO_ACCESS
        return refused

    @rx.event
    async def load(self) -> AsyncIterator[Any]:
        self._clear()
        self.available, self.error, self.source, self.loading = True, "", ALL, True
        yield
        try:
            await self._read_list()
        except Exception as error:
            if not self._refused(error):
                self.error = LIST_FAILED
        finally:
            self.loading = False
        if self.error or not self.available:
            return
        linked = self.router.url.query_parameters.get("dataset", "")
        self.unknown_link = linked != "" and not self._listed(linked)
        self.selected = "" if self.unknown_link else linked
        if not self.unknown_link:
            self._keep_or_move_selection()
        yield DatasetsState.load_coverage
        yield DatasetsState.load_details

    async def _read_list(self) -> None:
        global _last_count
        actor, service = self._actor(), self._evaluation()
        if service is None:
            self.available = False
            return
        found = await service.items(actor, "dataset")
        self.error = ""
        self._items = [
            {
                "id": item.id,
                "name": item.summary["name"],
                "source": item.summary["source"],
                "sourceLabel": SOURCES[item.summary["source"]],
                "cases": item.cases,
                "version": item.version,
                "use": USES[item.summary["intendedUse"]],
                "changedAt": item.changed_at.isoformat(),
            }
            for item in found
        ]
        _last_count = self.count = len(found)
        self.can_create, self.audio_available = actor.editor, service.has_audio
        self._show_rows()
        self._expect_coverage(found)

    def _show_rows(self) -> None:
        self.rows = [row for row in self._items if self.source in (ALL, row["source"])]
        cases = sum(row["cases"] for row in self.rows)
        self.total = f"{_counted(len(self.rows), 'dataset')} · {_counted(cases, 'case')}"

    def _listed(self, item_id: str) -> bool:
        return any(row["id"] == item_id for row in self.rows)

    def _keep_or_move_selection(self) -> None:
        if not self._listed(self.selected):
            self.selected = self.rows[0]["id"] if self.rows else ""
        if self.selected:
            self.unknown_link = False

    @rx.event
    def choose_source(self, source: str) -> Any:
        if source != ALL and source not in SOURCES:
            return None
        self.source = source
        self._show_rows()
        before = self.selected
        self._keep_or_move_selection()
        return None if self.selected == before else self._open_selected()

    @rx.event
    def select(self, item_id: str) -> Any:
        if not self._listed(item_id):
            return None
        self.selected = item_id
        return self._open_selected()

    def _open_selected(self) -> Any:
        self.unknown_link, self.notice = False, ""
        self._want_latest()
        self.versions = []
        if self.dialog == "versions":
            self._close()
        self._expect_details()
        return DatasetsState.load_details

    def _expect_details(self) -> None:
        """Hide the earlier answer, or its error, while the next one is read."""
        self.details, self.detail_error = {}, ""
        self.detail_loading = self.selected != ""

    # One client's events run in order, and this reads the current selection when it starts.
    @rx.event
    async def load_details(self) -> AsyncIterator[None]:
        self._expect_details()
        yield
        await self._read_details()

    async def _read_details(self) -> None:
        self.details, self._content, self.detail_error = {}, {}, ""
        self.agents = []
        try:
            actor, service = self._actor(), self._evaluation()
            if self.selected and service is not None:
                found = await service.read(actor, "dataset", self.selected, self._version)
                expected = {
                    case["expectedAgent"]
                    for case in found.content["cases"]
                    if case["expectedAgent"]
                }
                missing = await self._read_agents(expected) or set()
                self._show(actor, found, missing)
        except Exception as error:
            if not self._refused(error):
                self.detail_error = "This dataset can't be read right now."
        finally:
            self.detail_loading = False

    async def _read_agents(self, expected: set[str]) -> set[str] | None:
        """The expected agents that aren't in the live revision; None if it can't be read."""
        session = self.router.session
        try:
            choices, missing = await self._services().dataset_agents(
                session.session_id, session.client_token, expected
            )
        except RuntimeError, TimeoutError:
            telemetry = getattr(self._app(), "telemetry", None)
            if isinstance(telemetry, Telemetry):
                telemetry.event("configuration", "failure")
            return None
        self.agents = choices
        return missing

    def _show(self, actor: Actor, found: FullVersion, missing: set[str]) -> None:
        content = self._content = found.content
        version = found.info.version
        self.older = version if version < found.item.version else 0
        self.read_only = not actor.editor or self.older > 0
        audio = sum("clip" in case for case in content["cases"])
        note = f"Audio cases: {audio} of {len(content['cases'])}. Test runs leave them out."
        self.details = {
            "name": content["name"],
            "source": SOURCES[content["source"]],
            "use": USES[content["intendedUse"]],
            "version": version,
            "audioNote": note if audio else "",
            "cases": [
                {key: value for key, value in case.items() if key != "clip"}
                | {
                    "clipId": (case.get("clip") or {"id": ""})["id"],
                    "clipLength": clip_length(case.get("clip")),
                    "key": str(index),
                    "channel": CHANNELS[case["channel"]],
                    "turnCount": _counted(len(case["turns"]), "turn"),
                    "expectedAgent": case["expectedAgent"] or "",
                    "agentMissing": case["expectedAgent"] in missing,
                }
                for index, case in enumerate(content["cases"])
            ],
        }

    @rx.event
    def open_versions(self) -> Any:
        if not self.details:
            return None
        self._open("versions", self.selected, 0, "dataset-versions")
        self.versions, self.versions_error, self.versions_loading = [], "", True
        return DatasetsState.load_versions

    @rx.event
    async def load_versions(self) -> AsyncIterator[None]:
        if self.dialog != "versions":
            return
        self.versions, self.versions_error, self.versions_loading = [], "", True
        yield
        try:
            actor, service = self._actor(), self._evaluation()
            if service is None:
                raise RuntimeError("datasets_unavailable")
            self.versions = [
                {
                    "version": found.version,
                    "createdAt": found.created_at.isoformat(),
                    "author": found.author,
                    "cases": found.cases,
                }
                for found in await service.versions(actor, "dataset", self._dataset_id)
            ]
        except Exception as error:
            if not self._refused(error):
                self.versions_error = "The versions can't be read right now."
        finally:
            self.versions_loading = False

    @rx.event
    async def open_version(self, version: str) -> AsyncIterator[None]:
        listed = [row["version"] for row in self.versions]
        if self.dialog != "versions" or version not in map(str, listed):
            return
        self._version = int(version)
        # Known before the read, so that the way back is there even if it fails.
        self.older = self._version if self._version != listed[0] else 0
        self._expect_details()
        yield
        await self._read_details()
        # Closed last, because the focus moves to a button that needs the answer.
        self._close()
        self.focus_id = "dataset-latest" if self.older else "dataset-versions"

    @rx.event
    async def show_latest(self) -> AsyncIterator[Any]:
        if not self.older:
            return
        self._want_latest()
        self._expect_details()
        yield
        await self._read_details()
        if self.details:
            yield rx.set_focus("dataset-versions")

    @rx.event
    def open_dataset_form(self) -> None:
        if self.can_create:
            self._open("dataset", new_item_id("dataset"), 0, "new-dataset")
            self.form = {"name": "", "source": "synthetic", "use": "quality_gate"}
            self.edits = dict.fromkeys(self.form, 0)

    @rx.event
    def open_case_form(self) -> None:
        if self._changeable():
            self._open("case", self.selected, self.details["version"], "add-case")
            self.form = dict.fromkeys(CASE_FIELDS.values(), "") | {"channel": "text"}
            self.edits = dict.fromkeys(self.form, 0)

    @rx.event
    def open_removal(self, position: int) -> None:
        if self._changeable() and 0 <= position < len(self._content["cases"]):
            opener = f"remove-case-{position}"
            self._open("remove", self.selected, self.details["version"], opener)
            self._position = position
            self.form = {"name": self._content["cases"][position]["name"]}

    def _changeable(self) -> bool:
        return not self.read_only and bool(self.details)

    def _open(self, dialog: str, dataset_id: str, starts_from: int, opener: str) -> None:
        self._close()
        self.dialog, self.notice, self.focus_id = dialog, "", opener
        self._dataset_id, self._starts_from = dataset_id, starts_from
        self._base = self._content

    @rx.event
    def fill_in(self, field: str, value: str, edit_id: int = 0, reset_id: int = 0) -> None:
        if self.unclear or field not in self.edits:
            return
        if field == "agent" and value not in ("", *self.agents):
            return
        self.form = self.form | {field: value}
        self.edits = self.edits | {field: edit_id}

    @rx.event
    async def close_dialog(self) -> Any:
        unclear, dataset_id = self.unclear, self._dataset_id
        self._close()
        self.notice = ""
        if not unclear:
            return None
        await self._show_latest(dataset_id)
        return DatasetsState.load_coverage

    def _draft(self) -> Document:
        """The content that the open dialog would save."""
        if self.dialog == "import":
            return copy.deepcopy(self._import_content)
        form = self.form
        if self.dialog == "dataset":
            chosen: Document = {key: form[field] for key, field in DATASET_FIELDS.items()}
            return chosen | {"madeUp": True, "cases": []}
        # A copy, because the service accepts plain values and not the state's proxies.
        base = copy.deepcopy(self._base)
        cases = base["cases"]
        if self.dialog == "remove":
            del cases[self._position]
        else:
            case: Document = {key: form[field] for key, field in CASE_FIELDS.items()}
            case["scenario"] = self._known_scenario(case["scenario"])
            turns = [line.strip() for line in form["turns"].split("\n") if line.strip()]
            if self._clip is not None:
                case |= {"clip": dict(self._clip), "channel": "voice"}
            cases.append(case | {"turns": turns, "expectedAgent": form["agent"] or None})
        return base

    @rx.event
    async def save(self, result: int = 0) -> AsyncIterator[Any]:
        """Save what the open dialog shows; an import also needs the number of its result."""
        if self.dialog in ("", "versions"):
            return
        if self.dialog == "import" and (not self._import_content or result != self.import_result):
            return
        if self.clip_sending:
            self.problems = self.problems | {"clip": SENDING}
            return
        self.saving, self.notice, self.problems = True, "", {}
        yield
        try:
            actor, service = self._actor(mutation=True), self._evaluation()
            if service is None:
                raise RuntimeError("datasets_unavailable")
            await self._save(actor, service)
        except Exception as error:
            if not self._refused(error):
                self.notice = UNCLEAR if self.unclear else "Nothing was saved. Try again."
        finally:
            self.saving = False
        yield DatasetsState.load_coverage

    async def _save(self, actor: Actor, service: EvaluationService) -> None:
        repeated = self._sent is not None
        sent = copy.deepcopy(self._sent) or self._draft()
        # Unclear until the answer is here, whatever ends this event.
        self._sent, self.unclear = sent, True
        dataset_id, starts_from = self._dataset_id, self._starts_from
        audit_pending = False
        problems: tuple[Problem, ...] = ()
        code: RefusalCode | None = None
        try:
            change = await service.save(actor, "dataset", dataset_id, sent, starts_from)
            audit_pending = change.audit_pending
        except EvaluationRefused as error:
            code, problems = error.code, error.problems
        if code == "unavailable" or (code is not None and repeated):
            code = await self._outcome(actor, service, sent, code)
        if code == "unavailable":
            self.notice = UNCLEAR
            return
        self._sent, self.unclear = None, False
        if self.dialog == "remove" and code in (None, "conflict"):
            self.focus_id = "dataset-cases"
        if code is None:
            self._close()
            self.result_id += 1
            self.result = f"Version {starts_from + 1} is saved." + (
                " Its audit record is still to be written." if audit_pending else ""
            )
            await self._show_latest(dataset_id)
        elif code == "conflict":
            await self._continue_from_latest(dataset_id)
        elif code == "invalid":
            self._explain(problems)
        else:
            self.notice = "Nothing was saved. " + REFUSALS[code]
            if code == "forbidden":
                self.read_only, self.can_create = True, False

    async def _outcome(
        self, actor: Actor, service: EvaluationService, sent: Document, refused: RefusalCode
    ) -> RefusalCode | None:
        """What became of an unclear save; None if it arrived."""
        try:
            found = await service.read(actor, "dataset", self._dataset_id, self._starts_from + 1)
        except EvaluationRefused as error:
            return refused if error.code == "not_found" else "unavailable"
        return None if found.content == dump(parse("dataset", sent)) else "conflict"

    async def _continue_from_latest(self, dataset_id: str) -> None:
        removal = self.dialog == "remove"
        await self._show_latest(dataset_id)
        if removal:
            self._close()
            self.notice = (
                "Nothing was removed, because someone else changed this dataset in the meantime. "
                "Check the latest version and try again."
            )
        elif self.dialog == "import":
            self.notice = "Nothing was saved, because someone else changed this dataset."
            await self._check_import()
        elif self.dialog:
            latest, target = "", "the latest version"
            if self.details and self.selected == dataset_id:
                self._starts_from, self._base = self.details["version"], self._content
                cases = _counted(len(self._content["cases"]), "case")
                latest, target = f"Version {self._starts_from} now has {cases}. ", "this version"
            self.notice = (
                "Nothing was saved, because someone else changed this dataset in the meantime. "
                f"{latest}Your text is kept. Save again to add it to {target}."
            )

    async def _show_latest(self, dataset_id: str) -> None:
        """Read the list and the details again after a change by this person or someone else."""
        try:
            await self._read_list()
            if any(row["id"] == dataset_id for row in self._items):
                if not self._listed(dataset_id):
                    self.source = ALL
                    self._show_rows()
                self.selected = dataset_id
            self._keep_or_move_selection()
        except Exception as error:
            if self._refused(error):
                return
            self.error = LIST_FAILED
        self._want_latest()
        await self._read_details()

    def _explain(self, problems: tuple[Problem, ...]) -> None:
        """Put each reason at its field; other cases of the dataset have no field here."""
        fields, prefix = DATASET_FIELDS, ""
        if self.dialog != "dataset":
            fields, prefix = CASE_FIELDS | {"clip": "clip"}, f"cases.{len(self._base['cases'])}."
        for path, code in problems:
            key, _, rest = path.removeprefix(prefix).partition(".")
            if self.dialog in ("dataset", "case") and path.startswith(prefix) and key in fields:
                field = fields[key]
                self.problems = {field: _reason(field, code, rest)} | self.problems
            elif (path, code) == ("cases", "too_long"):
                self.notice = "Nothing was saved. A dataset holds at most 200 cases and 1 MB."
            else:
                self.notice = "Nothing was saved. Another case has a value that isn't allowed."

    def _case_reason(self, path: str, code: str) -> str:
        """What the case form says about this path of a case."""
        key, _, turn = path.partition(".")
        return _reason(CASE_FIELDS[key], code, turn)

    def _refusal(self, code: RefusalCode) -> str:
        return REFUSALS[code]
