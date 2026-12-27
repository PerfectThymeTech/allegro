"""Import of text cases on the Datasets page: the file's pieces, its check and what is shown.

The page sends a file in pieces over its connection. Each piece is decoded only for an editor with
the dialog open. The bytes are dropped after the check, and nothing from the file is logged.
"""

import asyncio
import base64
from collections.abc import AsyncIterator, Mapping
from functools import partial
from typing import TYPE_CHECKING, Any

import reflex as rx

from management_app.models.evaluation import EvaluationRefused, RefusalCode
from management_app.services.evaluation import Actor, EvaluationService
from management_app.services.evaluation_import import (
    MAX_BYTES,
    FileCode,
    FileRefused,
    Line,
    LineProblem,
    Result,
    examine,
    read_lines,
)

# In base64, a piece has to fit into one message of the connection (1,000,000 characters).
PIECE_BYTES = 240_000
PIECE_CHARACTERS = PIECE_BYTES // 3 * 4
FILES: dict[FileCode, str] = {
    "too_large": "This file is too large. A file can have at most 1 MB.",
    "not_utf8": "This file isn't UTF-8 text. Save it as UTF-8 and choose it again.",
    "too_many": "This file has too many cases. A file can have at most 200.",
    "unread": "This file couldn't be read. Choose it again.",
}
WHOLE_LINE = {
    "repeated": "A field appears twice.",
    "unknown": "This line has a field that the format doesn't have.",
}
LABELS = {
    "name": "Name",
    "scenario": "Scenario",
    "channel": "Channel",
    "turns": "Caller turns",
    "expectedOutcome": "Expected outcome",
    "expectedAgent": "Expected agent",
}


def _cases(number: int) -> str:
    return "1 case" if number == 1 else f"{number} cases"


class DatasetsImport(rx.State, mixin=True):
    import_dataset: str = ""
    import_checking: bool = False
    # Why the file or the dataset can't be used, and whether checking again can help.
    import_error: str = ""
    import_retry: bool = False
    import_status: str = ""
    import_ready: int = 0
    # The number of the result on the screen. Only the current one can be confirmed.
    import_result: int = 0
    import_problems: list[dict[str, str]] = []
    import_warnings: list[str] = []
    # The file that is arriving: its bytes so far, its number and the position of the next piece.
    _import_bytes: bytes = b""
    _import_next: tuple[int, int] | None = None
    _import_lines: tuple[Line, ...] | None = None
    _import_content: dict[str, Any] = {}

    if TYPE_CHECKING:

        def _actor(self, *, mutation: bool = False) -> Actor: ...
        def _evaluation(self) -> EvaluationService | None: ...
        def _refused(self, error: Exception) -> bool: ...
        def _refusal(self, code: RefusalCode) -> str: ...
        def _case_reason(self, path: str, code: str) -> str: ...
        def _known_scenario(self, typed: str) -> str: ...
        async def _read_agents(self, expected: set[str]) -> set[str] | None: ...
        def _open(self, dialog: str, dataset_id: str, starts_from: int, opener: str) -> None: ...

        can_create: bool
        read_only: bool
        selected: str
        dialog: str
        saving: bool
        unclear: bool
        notice: str
        _items: list[dict[str, Any]]
        _dataset_id: str
        _starts_from: int

    @rx.var
    def import_choices(self) -> list[dict[str, str]]:
        """Every dataset, also those that the filter of the page hides."""
        if self.dialog != "import":
            return []
        return [{"id": row["id"], "name": row["name"]} for row in self._items]

    @rx.var
    def import_label(self) -> str:
        if self.unclear:
            return "Try again"
        return f"Import {_cases(self.import_ready)}" if self.import_ready else "Import"

    @rx.event
    def open_import(self) -> None:
        if self.can_create and self._items:
            self._open("import", self.selected or self._items[0]["id"], 0, "import-cases")
            self.import_dataset = self._dataset_id

    def _drop_import(self) -> None:
        self._import_bytes, self._import_next, self._import_lines = b"", None, None
        self._drop_import_result()

    def _drop_import_result(self) -> None:
        self.import_result += 1
        self.import_checking = self.import_retry = False
        self.import_error = self.import_status = ""
        self.import_ready, self.import_problems, self.import_warnings = 0, [], []
        self._import_content = {}

    def _import_changeable(self) -> bool:
        return self.dialog == "import" and not self.saving and not self.unclear

    def _importer(self) -> Actor:
        """The person, who has to be an editor at every step."""
        actor = self._actor(mutation=True)
        if not actor.editor:
            self.read_only, self.can_create = True, False
            raise PermissionError
        return actor

    def _import_failed(self, error: Exception) -> None:
        if self._refused(error):
            return
        self._drop_import_result()
        if isinstance(error, FileRefused):
            self._drop_import()
            self.import_error = FILES[error.code]
        elif isinstance(error, PermissionError):
            self._drop_import()
            self.import_error = self._refusal("forbidden")
        elif isinstance(error, EvaluationRefused) and error.code in ("not_found", "archived"):
            self.import_error = self._refusal(error.code)
        else:
            self.import_error, self.import_retry = "This dataset can't be read right now.", True

    @rx.event
    def refuse_import_file(self, too_large: bool) -> None:
        """The browser can't send the chosen file."""
        if self._import_changeable():
            self.notice = ""
            self._import_failed(FileRefused("too_large" if too_large else "unread"))

    @rx.event
    async def receive_import(
        self, file: int, position: int, last: bool, piece: str
    ) -> AsyncIterator[None]:
        """Take the next piece of a file; the first one replaces an earlier file."""
        if not self._import_changeable():
            return
        if position != 0 and (file, position) != self._import_next:
            return
        try:
            self._importer()
            if self._evaluation() is None:
                raise FileRefused("unread")
            if position == 0:
                self._drop_import()
                self.notice = ""
            self._add_piece(piece)
            self._import_next, self.import_checking = (file, position + 1), True
            if not last:
                return
            yield
            data, self._import_bytes, self._import_next = self._import_bytes, b"", None
            self._import_lines = await asyncio.to_thread(read_lines, data)
        except Exception as error:
            self._import_failed(error)
            return
        await self._check_import()

    def _add_piece(self, piece: str) -> None:
        size = len(piece) // 4 * 3 - piece[-2:].count("=")
        if len(piece) > PIECE_CHARACTERS or len(self._import_bytes) + size > MAX_BYTES:
            raise FileRefused("too_large")
        try:
            self._import_bytes += base64.b64decode(piece, validate=True)
        except ValueError:
            raise FileRefused("unread") from None

    @rx.event
    async def choose_import_dataset(self, item_id: str) -> AsyncIterator[None]:
        if self._import_changeable() and any(row["id"] == item_id for row in self._items):
            self._dataset_id = self.import_dataset = item_id
            self.notice = ""
            if self._import_lines is not None:
                self._drop_import_result()
                self.import_checking = True
                yield
                await self._check_import()

    @rx.event
    async def check_import_again(self) -> AsyncIterator[None]:
        if self._import_changeable() and self._import_lines is not None:
            self._drop_import_result()
            self.import_checking = True
            yield
            await self._check_import()

    async def _check_import(self) -> None:
        """Compare the kept lines with the latest version of the chosen dataset."""
        self._drop_import_result()
        try:
            actor, service, dataset_id = self._importer(), self._evaluation(), self._dataset_id
            if service is None:
                raise RuntimeError("datasets_unavailable")
            found = await service.read(actor, "dataset", dataset_id)
            if found.item.archived:
                raise EvaluationRefused("archived")
            self._starts_from = found.item.version
            check = partial(
                service.check, actor, "dataset", dataset_id, expected_version=self._starts_from
            )
            result = await asyncio.to_thread(
                examine, self._import_lines or (), found.content, check, self._known_scenario
            )
            missing: set[str] | None = set()
            if result.agents:
                missing = await self._read_agents(set(result.agents.values()))
            self._show_import(result, missing)
        except Exception as error:
            self._import_failed(error)

    def _show_import(self, result: Result, missing: set[str] | None) -> None:
        if result.content:
            self._import_content, self.import_ready = result.content, result.ready
            self.import_status = (
                f"{_cases(result.ready)} {'is' if result.ready == 1 else 'are'} ready."
            )
        elif result.ready:
            self.import_error = (
                f"Only {result.fitting} of {_cases(result.ready)} still fit. "
                "A dataset holds at most 200 cases and 1 MB."
            )
        elif result.problems:
            self.import_status = "No case in this file is ready."
        else:
            self.import_status = "This file has no cases."
        self.import_problems = [
            {"line": f"Line {problem.line}", "text": self._import_problem(problem)}
            for problem in result.problems
        ]
        self.import_warnings = _warnings(result.agents, missing)

    def _import_problem(self, problem: LineProblem) -> str:
        texts = []
        for path, code in problem.reasons:
            key, _, turn = path.partition(".")
            if key not in LABELS:
                texts.append(WHOLE_LINE.get(code, "This line isn't a case in the expected format."))
            elif code == "duplicate":
                owner = f"line {problem.same_as}" if problem.same_as else "the dataset"
                texts.append(f"Name: {owner} already has this name.")
            else:
                reason = self._case_reason(path, code)
                texts.append(reason if turn else f"{LABELS[key]}: {reason}")
        return " ".join(texts)


def _warnings(agents: Mapping[int, str], missing: set[str] | None) -> list[str]:
    if missing is None:
        return ["The expected agents weren't checked, because the live revision can't be read."]
    return [
        f"Line {line}: the expected agent isn't in the live revision."
        for line, agent in agents.items()
        if agent in missing
    ]
