"""One conversation record as the texts of its panel: events, times, names and the summary."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

CHANNELS = {"text": "Text", "voice": "Voice"}
OUTCOMES = {
    "error": "Error",
    "tool_timeout": "Tool timeout",
    "ended_at_routing": "Ended at routing",
    "caller_left": "Caller left",
    "resolved": "Resolved",
    "unresolved": "Unresolved",
}
MOODS = {"good": "Good", "neutral": "Neutral", "bad": "Bad", "not_clear": "Not clear"}
_SUMMARY = {
    "reason": "Reason",
    "result": "Result",
    "nextStep": "Next step",
    "openQuestion": "Open question",
    "mood": "Mood at the end",
}
UNKNOWN_AGENT, UNKNOWN_TOOL = "Unknown agent", "Unknown tool"
Tone = Literal["normal", "warning", "error"]
_CALLS: dict[str, tuple[str, Tone]] = {
    "ok": ("Succeeded", "normal"),
    "error": ("Failed", "error"),
    "timeout": ("Timed out", "error"),
    "denied": ("Denied", "warning"),
}
# Every kind of event and its counter, in the order for equal times.
_EVENTS = {
    "reopenOffsetsMs": "reopenCount",
    "handovers": "handoverCount",
    "toolCalls": "toolCallCount",
    "interruptOffsetsMs": "interruptCount",
    "failedTurns": "failedTurnCount",
}


@dataclass(frozen=True, slots=True)
class Names:
    """The names in one revision; an agent also has its role."""

    agents: Mapping[str, tuple[str, str]] = field(default_factory=dict)
    communities: Mapping[str, str] = field(default_factory=dict)
    tools: Mapping[str, str] = field(default_factory=dict)
    # For an agent that isn't in this revision.
    unknown: str = UNKNOWN_AGENT

    @classmethod
    def of(cls, revision: Mapping[str, Any]) -> Names:
        return cls(
            {agent["agentId"]: (agent["name"], agent["role"]) for agent in revision["agents"]},
            {row["communityId"]: row["name"] for row in revision.get("communities", [])},
            {row["toolId"]: row["name"] for row in revision.get("tools", [])},
        )

    def agent(self, key: str) -> str:
        return self.agents.get(key, (self.unknown, ""))[0]


@dataclass(frozen=True, slots=True)
class Entry:
    # Since the start of the conversation.
    time: str
    title: str
    detail: str = ""
    tone: Tone = "normal"
    # Instead of `time`: a moment that the browser shows in the chosen zone.
    instant: str = ""
    # The id of the conversation that this entry leads to.
    link: str = field(default="", repr=False)


@dataclass(frozen=True, slots=True)
class Line:
    label: str
    value: str


@dataclass(frozen=True, slots=True)
class Timeline:
    """All that the panel shows about one conversation."""

    start: str
    duration: str
    channel: str
    p50: str
    p95: str
    interrupts: int
    tools: int
    entries: list[Entry]
    # What the conversation did, for the test case that an editor makes of it.
    agents: str = ""
    last_agent: str = ""
    called: str = ""
    outcome: str = ""
    # Only an editor gets the summary; then it can still be missing.
    summary: list[Line] = field(default_factory=list)
    summarized: bool = False


def channel_label(record: Mapping[str, Any]) -> str:
    return " and ".join(CHANNELS[channel] for channel in record["channels"])


def length(seconds: float) -> str:
    minutes, rest = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{rest:02}" if hours else f"{minutes}:{rest:02}"


def _in_words(seconds: float) -> str:
    minutes, rest = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    parts = [f"{hours} h"] if hours else []
    if hours or minutes:
        parts.append(f"{minutes} min")
    return " ".join([*parts, f"{rest} s"])


def _duration(milliseconds: int) -> str:
    return f"{milliseconds} ms" if milliseconds < 1000 else f"{milliseconds / 1000:.1f} s"


def _since(milliseconds: float) -> str:
    return f"+{length(milliseconds / 1000)}"


def _event(kind: str, row: Any, names: Names) -> Entry:
    time = _since(row if isinstance(row, int) else row["offsetMs"])
    if kind == "handovers":
        target = names.communities.get(row["communityId"]) or names.agent(row["toAgentId"])
        refused = row["result"] != "applied"
        return Entry(
            time,
            f"Handover to {target}{' refused' if refused else ''}",
            f"From {names.agent(row['fromAgentId'])} to {names.agent(row['toAgentId'])}",
            "warning" if refused else "normal",
        )
    if kind == "toolCalls":
        said, tone = _CALLS[row["outcome"]]
        name = names.tools.get(row["toolId"], UNKNOWN_TOOL)
        return Entry(time, name, f"{said} · {_duration(row['durationMs'])}", tone)
    if kind == "failedTurns":
        return Entry(time, "Turn failed", tone="error")
    return Entry(time, "Conversation continued" if kind == "reopenOffsetsMs" else "Interrupted")


def _path(record: Mapping[str, Any]) -> list[str]:
    path = [record["entryAgentId"]]
    path += [row["toAgentId"] for row in record["handovers"] if row["result"] == "applied"]
    # An incomplete record can lack the last handovers.
    return path if path[-1] == record["currentAgentId"] else [*path, record["currentAgentId"]]


def _summary(record: Mapping[str, Any]) -> list[Line]:
    summary = record.get("summary") or {}
    return [
        Line(label, MOODS[summary[key]] if key == "mood" else summary[key])
        for key, label in _SUMMARY.items()
        if key in summary
    ]


def timeline(
    record: Mapping[str, Any], names: Names, voices: Mapping[str, str] | None = None
) -> Timeline:
    start = record["startedAt"]
    channel = channel_label(record)
    started = [channel, f"R{record['revision']['number']}"]
    if voice := record.get("voice"):
        started.append((voices or {}).get(voice, voice))
    rows = [(kind, row) for kind in _EVENTS for row in record.get(kind) or []]
    # Sorting keeps the order above, then the recorded order, for equal times.
    rows.sort(key=lambda item: item[1] if isinstance(item[1], int) else item[1]["offsetMs"])
    entries = [
        Entry("", "Started", " · ".join(started), instant=start),
        *(_event(kind, row, names) for kind, row in rows),
    ]
    if any((record.get(count) or 0) > len(record.get(k) or []) for k, count in _EVENTS.items()):
        entries.append(Entry("", "Later events weren't recorded", tone="warning"))
    duration, outcome = "", "Still running"
    if record["status"] == "active":
        entries.append(Entry("", outcome))
    else:
        duration = _in_words(record["lengthSeconds"])
        begun, ended = (datetime.fromisoformat(at) for at in (start, record["endedAt"]))
        last = rows[-1][1] if rows else 0
        offset = max(
            (ended - begun).total_seconds() * 1000,
            last if isinstance(last, int) else last["offsetMs"],
        )
        outcome = OUTCOMES.get(record["outcome"], "Other")
        entries.append(Entry(_since(offset), "Ended", outcome))
    if other := record.get("linkedId"):
        if "voice" in record["channels"]:
            entries.append(Entry("", "Went on by text", link=other))
        else:
            entries.insert(0, Entry("", "Began as a call", link=other))
    calls = [row for kind, row in rows if kind == "toolCalls"]
    audible = (record.get("latency") or {}).get("audible")
    return Timeline(
        start=start,
        duration=duration,
        channel=channel,
        p50=f"{audible['p50Ms']:,} ms" if audible else "—",
        p95=f"{audible['p95Ms']:,} ms" if audible else "—",
        interrupts=record["interruptCount"],
        tools=record["toolCallCount"],
        entries=entries,
        agents=" → ".join(names.agent(key) for key in _path(record)),
        last_agent=names.agent(record["currentAgentId"]),
        called=", ".join(
            dict.fromkeys(names.tools.get(row["toolId"], UNKNOWN_TOOL) for row in calls)
        )
        or "None",
        outcome=outcome,
        summary=_summary(record),
    )
