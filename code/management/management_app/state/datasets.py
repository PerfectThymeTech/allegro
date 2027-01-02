"""Datasets page state: made-up test cases, read and changed through the evaluation service.

The person and their roles come from the session on every event, so a role that ends stops
working at once. Names and case text never reach a log.

A save starts from the version that was open. If its answer is lost, only the version it would
have created can tell whether it arrived, so the next try sends exactly the same content.
"""

import asyncio
import copy
from collections.abc import AsyncIterator
from typing import Any

import reflex as rx
from fastapi import HTTPException

from management_app.models.evaluation import (
    EvaluationRefused,
    Problem,
    RefusalCode,
    dump,
    new_item_id,
    parse,
)
from management_app.services.attack_set import DATASET_ID
from management_app.services.evaluation import Actor, EvaluationService, FullVersion
from management_app.services.quality_gate import READ_SECONDS
from management_app.services.quality_result import DatasetResult, dataset_result
from management_app.state.attack_set import AttackSet
from management_app.state.case_form import (
    CASE_FIELDS,
    CHANNELS,
    REFUSALS,
    UNCLEAR,
    CaseForm,
    Document,
    explain,
)
from management_app.state.datasets_audio import SENDING, DatasetsAudio, clip_length
from management_app.state.datasets_coverage import DatasetsCoverage
from management_app.state.datasets_import import DatasetsImport
from management_app.state.datasets_speech import SPEECH_DIALOGS, DatasetsSpeech

ALL = "all"
SOURCES = {"synthetic": "Synthetic", "simulated_callers": "Simulated callers", "chats": "Chats"}
USES = {"quality_gate": "Quality gate", "judges": "Judges", "exploratory": "Exploratory"}
NO_ACCESS = "You can't read datasets any more. Sign in again, or ask an administrator for access."
LIST_FAILED = "Datasets can't be read right now."
AUDIT_PENDING = " Its audit record is still to be written."
DATASET_FIELDS = {"name": "name", "source": "source", "intendedUse": "use"}

# The number that the navigation shows: the last one this app instance read.
_last_count: int | None = None


def dataset_count() -> int | None:
    return _last_count


def _counted(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def _last_result(found: DatasetResult | None, newest: int) -> str:
    if found is None:
        return "Not run"
    where = f"on {'Draft ' if found.draft else ''}R{found.revision_number}"
    if found.version < newest:
        where += f", version {found.version}"
    if found.state == "scoring":
        return f"Scores missing {where}"
    if found.share is None:
        return f"Can't be read {where}"
    if not found.share[1]:
        return f"No verdict {where}"
    return f"{found.share[0]} of {found.share[1]} passed {where}"


class DatasetsState(
    AttackSet, CaseForm, DatasetsAudio, DatasetsCoverage, DatasetsImport, DatasetsSpeech, rx.State
):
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
    can_create: bool = False
    # The number of the older version that is open, or 0 for the latest one.
    older: int = 0
    versions: list[Document] = []
    versions_loading: bool = False
    versions_error: str = ""
    # The open dialog: "dataset", "case", "import", "remove", "versions", "speech" or "variants".
    dialog: str = ""
    saving: bool = False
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

    def _clear(self) -> None:
        self.rows, self.total, self._items = [], "", []
        self.selected, self.details, self._content, self.detail_error = "", {}, {}, ""
        self.agents, self.read_only = [], True
        self.versions, self.versions_error, self.versions_loading = [], "", False
        self._want_latest()
        self.unknown_link = self.loading = self.detail_loading = self.can_create = False
        self.notice = self.result = self.speech_model = self.attacks_trouble = ""
        self.speech_job, self.speech_cancelling = {}, False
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
    async def load_details(self) -> AsyncIterator[Any]:
        self._expect_details()
        yield
        await self._read_details()
        yield DatasetsState.load_speech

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
                result = await self._read_result(actor, found.item.version)
                self._show(actor, found, missing, result)
        except Exception as error:
            if not self._refused(error):
                self.detail_error = "This dataset can't be read right now."
        finally:
            self.detail_loading = False

    async def _read_result(self, actor: Actor, newest: int) -> str:
        """The last Quality result; a failure of it never hides the dataset."""
        runs = getattr(self._app(), "evaluation_runs", None)
        if runs is None:
            return ""
        try:
            async with asyncio.timeout(READ_SECONDS):
                found = await dataset_result(runs, actor, self.selected)
        except Exception:
            found, failed = None, True
        else:
            failed = False
        self._actor()
        return "Can't be read right now" if failed else _last_result(found, newest)

    def _show(self, actor: Actor, found: FullVersion, missing: set[str], result: str) -> None:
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
            "lastResult": result,
            "audioNote": note if audio else "",
            "cases": [
                {key: value for key, value in case.items() if key not in {"clip", "variant"}}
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
            clip = {"clip": dict(self._clip), "channel": "voice"} if self._clip else {}
            cases.append(self._case() | clip)
        return base

    @rx.event
    async def save(self, result: int = 0) -> AsyncIterator[Any]:
        """Save what the open dialog shows; an import also needs the number of its result."""
        if self.dialog in ("", "versions", *SPEECH_DIALOGS):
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
        yield DatasetsState.load_speech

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
                AUDIT_PENDING if audit_pending else ""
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

    async def _show_attacks(self, message: str, audit_pending: bool, added: bool) -> Any:
        """Say what came and open the dataset of the set, or keep the open one."""
        self.result_id += 1
        self.result = message + (AUDIT_PENDING if audit_pending else "")
        await self._show_latest(DATASET_ID if added else self.selected)
        return [DatasetsState.load_coverage, DatasetsState.load_speech]

    def _explain(self, problems: tuple[Problem, ...]) -> None:
        """Put each reason at its field; other cases of the dataset have no field here."""
        if self.dialog == "dataset":
            self.problems, self.notice = explain(problems, DATASET_FIELDS)
            return
        fields = CASE_FIELDS | {"clip": "clip"} if self.dialog == "case" else {}
        prefix = f"cases.{len(self._base['cases'])}."
        self.problems, self.notice = explain(problems, fields, prefix)

    def _refusal(self, code: RefusalCode) -> str:
        return REFUSALS[code]
