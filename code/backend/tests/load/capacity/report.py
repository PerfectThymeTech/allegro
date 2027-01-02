"""Figures, verdict and table of the capacity measurement (feature 735)."""

import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

FORMAT = 1
SOUND_LIMIT_MS = 100
ADDED_LIMIT_MS = 500
# Callers and stand-ins that are later than this measure themselves and not the runtime.
OWN_LIMIT_MS = 20
HEADER = (
    "Calls (held)",
    "Processor",
    "Memory (MB)",
    "Sound in (ms)",
    "Sound out (ms)",
    "Added time (ms)",
    "Reads / writes / repeated per second",
    "Lost calls",
    "Result",
)


def shares(values: Iterable[float]) -> list[float | None] | None:
    """Half, 90 % and 99 % of the values; infinite ones never arrived and are shown as `None`."""
    ordered = sorted(values)
    if not ordered:
        return None
    found = [ordered[math.ceil(len(ordered) * share / 100) - 1] for share in (50, 90, 99)]
    return [round(value, 1) if math.isfinite(value) else None for value in found]


def added_ms(asked: float, answered: float, model: Iterable[tuple[float, float]]) -> float:
    """Time from request to answer in which no model was working on it."""
    working, until = 0.0, asked
    for start, end in sorted(model):
        start, end = max(start, until), min(end, answered)
        if end > start:
            working, until = working + end - start, end
    return (answered - asked - working) * 1000


def step(
    *,
    calls: int,
    held: int,
    handovers: int,
    seconds: float,
    processors: float,
    memory_mb: float,
    sound_in: Sequence[float],
    sound_out: Sequence[float],
    added: Sequence[float],
    unanswered: int,
    database: Mapping[str, int],
    lost: Mapping[str, int],
    own: Sequence[float],
) -> dict[str, Any]:
    """One step of the result. What never arrived counts as slower than every limit."""
    values = shares(sound_in), shares(sound_out), shares([*added, *[math.inf] * unanswered])
    own_share = shares(own)

    def late(found: list[float | None] | None, place: int, limit: float) -> bool:
        value = found[place] if found else None
        return value is None or value > limit

    checks = {
        "lost calls": bool(lost),
        "handovers": handovers < held,
        "sound in": late(values[0], 2, SOUND_LIMIT_MS),
        "sound out": late(values[1], 2, SOUND_LIMIT_MS),
        "added time": late(values[2], 1, ADDED_LIMIT_MS),
    }
    return {
        "calls": calls,
        "held": held,
        "handovers": handovers,
        "processors": round(processors, 2),
        "memory_mb": round(memory_mb),
        "sound_in_ms": values[0],
        "sound_out_ms": values[1],
        "added_ms": values[2],
        "answers": len(added),
        "unanswered": unanswered,
        "reads": round(database.get("reads", 0) / seconds, 1),
        "writes": round(database.get("writes", 0) / seconds, 1),
        "repeated_writes": round(database.get("repeated", 0) / seconds, 1),
        "lost": dict(sorted(lost.items())),
        "reliable": not late(own_share, 2, OWN_LIMIT_MS),
        "broken": [name for name, broken in checks.items() if broken],
    }


def cells(one: Mapping[str, Any]) -> list[str]:
    def times(found: list[float | None] | None) -> str:
        return " / ".join("none" if v is None else f"{v:,.0f}" for v in found or [None])

    mark = " \\*" if one["lost"] else ""
    lost = ", ".join(f"{number} {reason}" for reason, number in one["lost"].items())
    verdict = ", ".join(one["broken"]) or "carried"
    return [
        f"{one['calls']} ({one['held']})",
        f"{one['processors']:.2f}{mark}",
        f"{one['memory_mb']}{mark}",
        times(one["sound_in_ms"]) + mark,
        times(one["sound_out_ms"]) + mark,
        times(one["added_ms"]) + mark,
        f"{one['reads']} / {one['writes']} / {one['repeated_writes']}{mark}",
        lost or "0",
        verdict if one["reliable"] else "not reliable",
    ]


def rows(lines: Iterable[Sequence[str]]) -> str:
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)


def sentence(steps: Iterable[Mapping[str, Any]]) -> str:
    """The highest step that is carried together with every smaller one, and what broke first."""
    carried = 0
    for one in sorted(steps, key=lambda one: one["calls"]):
        if one["broken"] or not one["reliable"]:
            reason = ", ".join(one["broken"]) if one["reliable"] else "the measurement itself"
            return f"One copy carries {carried} calls; with {one['calls']}, {reason} broke first."
        carried = one["calls"]
    return f"One copy carries {carried} calls, and no step broke a limit."


def numbered(steps: Iterable[Mapping[str, Any]]) -> dict[tuple[int, int], list[str]]:
    """The cells of each step by its calls, and by how often a run had this number before."""
    seen: Counter[int] = Counter()
    found = {}
    for one in steps:
        found[one["calls"], seen[one["calls"]]] = cells(one)
        seen[one["calls"]] += 1
    return found


def compared(old: Mapping[str, Any], new: Mapping[str, Any]) -> list[str]:
    """The steps of both results with the old and the new value of each column."""
    before, after = numbered(old["steps"]), numbered(new["steps"])
    none = ["none"] * len(HEADER)
    lines = [
        [f"{one} → {two}" for one, two in zip(before.get(n, none), after.get(n, none), strict=True)]
        for n in sorted(before | after)
    ]
    table = [rows([HEADER, ["---"] * len(HEADER), *lines]), ""]
    if any(old[name] != new[name] for name in ("computer", "limits")):
        table += [
            "Warning: another computer or other limits, so the values can differ for that reason.",
            f"Earlier: {computer(old)}",
            "",
        ]
    return table


def computer(result: Mapping[str, Any]) -> str:
    """The computer and the limits of the runtime on it."""
    limits, here = result["limits"], result["computer"]
    share = "no limits" if limits is None else "{processors} processors, {memory_mb} MB"
    return (
        f"{here['processor']}, {here['processors']} processors, {here['memory_mb']} MB, "
        f"{here['system']}; runtime: {share.format(**limits or {})}"
    )


def render(result: Mapping[str, Any], old: Mapping[str, Any] | None = None) -> str:
    steps = result["steps"]
    lines = [rows([HEADER, ["---"] * len(HEADER), *map(cells, steps)]), ""]
    if old:
        lines = compared(old, result)
    if any(one["lost"] for one in [*steps, *(old or result)["steps"]]):
        lines += ["\\* Only from the calls that were left, so it can look too good.", ""]
    stand_ins = (
        f"- {name}: {one['seconds'] * 1000:,.0f} ms ({one['source']})"
        for name, one in result["stand_ins"].items()
    )
    return "\n".join(
        [
            *lines,
            sentence(steps),
            "",
            "Times are half / 90 % / 99 %.",
            f"Computer: {computer(result)}",
            f"Code: {result['commit']}, {result['time']}, {result['seconds']:g} seconds per step",
            "Stand-ins:",
            *stand_ins,
        ]
    )
