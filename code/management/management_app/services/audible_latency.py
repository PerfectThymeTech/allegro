"""How long callers wait for the first audio of an answer, as finished texts.

The runtime stores the waits; here they are judged against the target. The numbers of turns
decide what is shown and stay on the server.
"""

from collections.abc import Mapping
from typing import Any, Final, TypedDict

from management_app.targets import VOICE_ANSWER_TARGET_SECONDS

TARGET_MS: Final = 1000 * VOICE_ANSWER_TARGET_SECONDS
# With fewer turns, a percentile is little more than the slowest single answer.
MIN_TURNS: Final = 20
MIN_TURNS_P99: Final = 100


class Percentile(TypedDict):
    text: str
    percent: float
    above: bool


class Latency(TypedDict):
    """What the card shows. `marker` is the target on the scale of the bars."""

    value: str
    direction: str
    amount: str
    judgement: str
    explanation: str
    percentiles: list[Percentile]
    marker: float


def _tenths(ms: int) -> int:
    """Halves away from zero; only for display."""
    return (ms + 50) // 100


def _seconds(ms: int) -> str:
    return f"{_tenths(ms) / 10:.1f} s"


def _change(now: int, before: Mapping[str, Any] | None) -> dict[str, str]:
    if before is None or before["turns"] < MIN_TURNS:
        return {"amount": "No earlier data"}
    change = now - before["p95Ms"]
    if not _tenths(abs(change)):
        return {"amount": "No change"}
    slower = change > 0
    return {
        "direction": "up" if slower else "down",
        "amount": _seconds(abs(change)),
        "judgement": "worse" if slower else "better",
    }


def card(current: Mapping[str, Any], earlier: Mapping[str, Any]) -> Latency | None:
    """The card from the totals of a period and the one before, or None without their latency."""
    if "latency" not in current or "latency" not in earlier:
        return None
    shown = Latency(
        value="—",
        direction="",
        amount="",
        judgement="",
        explanation="",
        percentiles=[],
        marker=0,
    )
    waits = current["latency"]["audible"]
    if waits is None and not current["byChannel"].get("voice"):
        shown["explanation"] = "No voice calls in this period"
        return shown
    if waits is None or waits["turns"] < MIN_TURNS:
        shown["explanation"] = f"Needs at least {MIN_TURNS} voice turns"
        return shown
    values: dict[str, int | None] = {
        "p50": waits["p50Ms"],
        "p95": waits["p95Ms"],
        "p99": waits["p99Ms"] if waits["turns"] >= MIN_TURNS_P99 else None,
    }
    scale = max(TARGET_MS, *(ms for ms in values.values() if ms is not None))
    for name, ms in values.items():
        if ms is None:
            text = f"{name} — · needs at least {MIN_TURNS_P99} voice turns"
            row = Percentile(text=text, percent=0, above=False)
        else:
            above = ms > TARGET_MS
            text = f"{name} {_seconds(ms)}" + (" · above target" if above else "")
            row = Percentile(text=text, percent=100 * ms / scale, above=above)
        shown["percentiles"].append(row)
    shown["marker"] = 100 * TARGET_MS / scale
    shown["value"] = _seconds(waits["p95Ms"])
    shown.update(_change(waits["p95Ms"], earlier["latency"]["audible"]))  # type: ignore[typeddict-item]
    return shown


def conversation(latency: Mapping[str, Any] | None) -> tuple[str, bool]:
    """The p95 of one conversation and whether it is above the target; text has none."""
    waits = latency["audible"] if latency else None
    if waits is None:
        return "—", False
    return _seconds(waits["p95Ms"]), waits["p95Ms"] > TARGET_MS
