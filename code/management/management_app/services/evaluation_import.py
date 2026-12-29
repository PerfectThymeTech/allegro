"""Read a file of text cases (JSON Lines) and check it against one version of a dataset.

The file is untrusted, so every line is read only as data. What a line may hold is decided by the
check that saving uses. Problems carry line numbers, field paths and codes, never text of the file.
"""

import json
from bisect import bisect_left
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from management_app.models.evaluation import (
    VERSION_BYTES,
    EvaluationRefused,
    Problem,
    dump,
    parse,
)

MAX_BYTES = VERSION_BYTES
MAX_CASES = 200
# Two made-up cases, one with a single turn and one with several.
TEMPLATE = (
    '{"name": "Lost card", "scenario": "cards", "channel": "text", '
    '"turns": ["I lost my card."], "expectedOutcome": "The card is blocked."}\n'
    '{"name": "New address", "scenario": "address", "channel": "both", '
    '"turns": ["I moved.", "The street is Example Road 1."], '
    '"expectedOutcome": "The address is changed."}\n'
)
# A valid case around one turn that is checked on its own.
_TURN_ONLY = {"name": "Turn", "scenario": "Turn", "channel": "text", "expectedOutcome": "Turn"}
FileCode = Literal["too_large", "not_utf8", "too_many", "unread"]
Document = dict[str, Any]


class FileRefused(Exception):
    def __init__(self, code: FileCode) -> None:
        super().__init__(code)
        self.code: FileCode = code


class _Repeated(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Line:
    number: int
    case: Document = field(repr=False)
    # Why there is no case: "unreadable" or "repeated".
    code: str = ""


@dataclass(frozen=True, slots=True)
class LineProblem:
    line: int
    # Field path and code; the path is empty if the whole line is meant.
    reasons: tuple[Problem, ...]
    # The earlier line that has the same name; 0 for the dataset.
    same_as: int = 0


@dataclass(frozen=True, slots=True)
class Result:
    # The content of the next version; empty if there is no case to add or no room.
    content: Document = field(repr=False)
    ready: int
    fitting: int
    problems: tuple[LineProblem, ...]
    # The expected agent of each ready line that names one.
    agents: dict[int, str] = field(repr=False)


def _fields_once(pairs: list[tuple[str, Any]]) -> Document:
    found = dict(pairs)
    if len(found) != len(pairs):
        raise _Repeated
    return found


def _no_constant(_name: str) -> None:
    raise ValueError  # NaN and Infinity aren't JSON.


def _line(number: int, text: str) -> Line:
    try:
        case = json.loads(text, object_pairs_hook=_fields_once, parse_constant=_no_constant)
    except _Repeated:
        return Line(number, {}, "repeated")
    except ValueError, RecursionError:
        return Line(number, {}, "unreadable")
    return Line(number, case) if isinstance(case, dict) else Line(number, {}, "unreadable")


def read_lines(data: bytes) -> tuple[Line, ...]:
    if len(data) > MAX_BYTES:
        raise FileRefused("too_large")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise FileRefused("not_utf8") from None
    # Not `splitlines`, which also splits at characters that a JSON text may hold.
    filled = [(number, line) for number, line in enumerate(text.split("\n"), 1) if line.strip()]
    if len(filled) > MAX_CASES:
        raise FileRefused("too_many")
    return tuple(_line(number, line) for number, line in filled)


def _first_reasons(
    case: Document, dataset: Document, check: Callable[[Document], None]
) -> dict[str, str]:
    """The first reason for each field of a case."""
    try:
        check(dataset | {"cases": [case]})
    except EvaluationRefused as error:
        if error.code != "invalid":
            raise
        found: dict[str, Problem] = {}
        for path, code in error.problems:
            # Any other path is about the size, which the check of all cases covers.
            if path.startswith("cases.0"):
                place = path.removeprefix("cases.0").removeprefix(".")
                found.setdefault(place.partition(".")[0], (place, code))
        return dict(found.values())
    return {}


def _reasons(line: Line, dataset: Document, check: Callable[[Document], None]) -> dict[str, str]:
    """The first reason for each field of a line, and for each of its turns."""
    if line.code:
        return {"": line.code}
    # A file holds only text, so a clip and its mark are refused like any unknown field.
    case = {name: value for name, value in line.case.items() if name not in {"clip", "variant"}}
    found = _first_reasons(case, dataset, check)
    if len(case) < len(line.case):
        found[""] = "unknown"
    turns = line.case.get("turns")
    if not found or "turns" in found or not isinstance(turns, list):
        return found
    # One wrong turn can hide another, because the check stops at the first kind of mistake.
    reasons = {path: code for path, code in found.items() if not path.startswith("turns.")}
    for number, turn in enumerate(turns):
        for code in _first_reasons(_TURN_ONLY | {"turns": [turn]}, dataset, check).values():
            reasons[f"turns.{number}"] = code
    return reasons


def _fitting(dataset: Document, cases: list[Document], check: Callable[[Document], None]) -> int:
    """How many of the cases, from the first one on, the next version can hold."""

    def is_full(number: int) -> bool:
        try:
            check(dataset | {"cases": [*dataset["cases"], *cases[:number]]})
        except EvaluationRefused as error:
            if ("cases", "too_long") not in error.problems:
                raise
            return True
        return False

    if not is_full(len(cases)):
        return len(cases)
    return bisect_left(range(1, len(cases)), True, key=is_full)


def examine(
    lines: Sequence[Line],
    dataset: Document,
    check: Callable[[Document], None],
    known_scenario: Callable[[str], str],
) -> Result:
    """Compare the lines with a dataset; `check` refuses content that can't be saved."""
    names = {case["name"].strip().casefold(): 0 for case in dataset["cases"]}
    cases: list[Document] = []
    problems: list[LineProblem] = []
    agents: dict[int, str] = {}
    for line in lines:
        reasons, same_as = _reasons(line, dataset, check), 0
        name = line.case.get("name")
        key = name.strip().casefold() if isinstance(name, str) else ""
        if key in names and "name" not in reasons:
            reasons["name"], same_as = "duplicate", names[key]
        if reasons:
            problems.append(LineProblem(line.number, tuple(reasons.items()), same_as))
            continue
        names[key] = line.number
        # The stored form, without outer spaces.
        [case] = dump(parse("dataset", dataset | {"cases": [line.case]}))["cases"]
        cases.append(case | {"scenario": known_scenario(case["scenario"])})
        if case["expectedAgent"]:
            agents[line.number] = case["expectedAgent"]
    fitting = _fitting(dataset, cases, check) if cases else 0
    content: Document = {}
    if cases and fitting == len(cases):
        content = dataset | {"cases": [*dataset["cases"], *cases]}
    return Result(content, len(cases), fitting, tuple(problems), agents)
