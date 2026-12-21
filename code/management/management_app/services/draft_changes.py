"""Compare owner-visible configuration targets independently of layout and revision metadata."""

import copy
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

Document = dict[str, Any]

COLLECTIONS = {
    "agents": ("Agent", "agentId"),
    "communities": ("Community", "communityId"),
    "relationships": ("Handover", "relationshipId"),
    "communityConnections": ("Handover", "connectionId"),
    "tools": ("Tool", "toolId"),
    "mcpConnections": ("Tool", "connectionId"),
}


@dataclass(frozen=True, slots=True)
class Change:
    key: str
    kind: str
    operation: Literal["add", "edit", "remove"]
    title: str = field(repr=False)
    summary: str = field(repr=False)
    before: Any = field(repr=False)
    after: Any = field(repr=False)
    actor: str
    edited_at: datetime

    @property
    def label(self) -> str:
        return f"{self.kind}: {self.title} — {self.summary}"


def targets(graph: Document) -> Document:
    result: Document = {}
    for collection, (kind, identifier) in COLLECTIONS.items():
        for item in graph.get(collection, []):
            key = f"{kind}:{collection}:{item[identifier]}"
            if key in result:
                raise ValueError("duplicate_draft_target")
            value = copy.deepcopy(item)
            if collection == "communities":
                value.setdefault("routable", True)
            result[key] = value
    for name, setting in (graph.get("conversationSettings") or {}).items():
        if setting is not None:
            result[f"Channel:conversationSettings:{name}"] = setting
    return result


def _words(name: str) -> str:
    return re.sub(r"(?<!^)([A-Z])", r" \1", name).lower()


def compare(
    base: Document,
    graph: Document,
    *,
    actor: str,
    now: datetime,
    previous: Document | None = None,
    stamps: dict[str, datetime] | None = None,
) -> list[Change]:
    if now.utcoffset() is None:
        raise ValueError("draft_timestamp_required")
    original, saved = targets(base), targets(graph)
    prior = targets(previous or {})
    changes = []
    for key in sorted(original.keys() | saved.keys()):
        before, after = original.get(key), saved.get(key)
        if before == after:
            continue
        kind, _, identifier = key.split(":", 2)
        item = saved[key] if key in saved else original[key]
        if kind == "Channel":
            title = _words(identifier).capitalize()
        elif kind == "Handover":
            source = item.get("sourceAgentId") or item["sourceCommunityId"]
            target = item.get("targetAgentId") or item["targetCommunityId"]
            title = f"{source} → {target}"
        else:
            title = item["name"]
        operation: Literal["add", "edit", "remove"]
        if before is None:
            operation, summary = "add", "Added"
        elif after is None:
            operation, summary = "remove", "Removed"
        else:
            operation, summary = "edit", "Changed"
            if isinstance(before, dict):
                fields = sorted(
                    k for k in before.keys() | after.keys() if before.get(k) != after.get(k)
                )
                summary += " " + ", ".join(map(_words, fields))
        edited = now
        if stamps and key in stamps and prior.get(key) == after:
            edited = stamps[key]
            if edited.utcoffset() is None:
                raise ValueError("draft_timestamp_required")
        changes.append(
            Change(
                key, kind, operation, title, summary, before, after, actor, edited.astimezone(UTC)
            )
        )
    return changes
