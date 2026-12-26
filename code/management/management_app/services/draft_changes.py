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


def _ordinary(graph: Document) -> dict[str, str]:
    return {
        agent["agentId"]: agent.get("communityId")
        for agent in graph.get("agents", [])
        if agent.get("role") == "ordinary"
    }


def _layout(live: Document, mine: Document, result: Document) -> Document:
    """Keep live positions; drop or move only those of nodes the resolved graph removes or moves.

    A resolved node that has no live position, such as one the draft added or one kept with
    "Use mine" after live deleted it, keeps its saved position.
    """
    layout: Document = copy.deepcopy(live["layout"])
    kept = {community["communityId"] for community in result["communities"]}
    removed = {community["communityId"] for community in live.get("communities", [])} - kept
    layout["communities"] = [row for row in layout["communities"] if row["nodeId"] not in removed]
    rows = layout["agentsByCommunity"]
    for community in removed:
        rows.pop(community, None)
    before, after = _ordinary(live), _ordinary(result)
    changed = {agent for agent, community in before.items() if after.get(agent) != community}
    for community in list(rows):
        rows[community] = [row for row in rows[community] if row["nodeId"] not in changed]
        if not rows[community]:
            del rows[community]
    # A resolved node with no live position keeps its saved one; a live position always wins.
    saved = mine.get("layout", {})
    placed = {row["nodeId"] for positions in rows.values() for row in positions}
    own = saved.get("agentsByCommunity", {})
    for agent in sorted(after.keys() - placed):
        community = after[agent]
        position = next((row for row in own.get(community, []) if row["nodeId"] == agent), None)
        if position is not None:
            rows.setdefault(community, []).append(copy.deepcopy(position))
    shown = {row["nodeId"] for row in layout["communities"]}
    for row in saved.get("communities", []):
        if row["nodeId"] in kept - shown:
            layout["communities"].append(copy.deepcopy(row))
            shown.add(row["nodeId"])
    return layout


def reconcile(
    base: Document, mine: Document, live: Document, choices: Document | None = None
) -> tuple[Document, Document]:
    """Preview without choices; applying requires exactly one decision per divergent field."""
    original, saved, current = targets(base), targets(mine), targets(live)
    conflicts: Document = {}
    missing = object()

    def resolve(key: str, old: Any, own: Any, published: Any) -> Any:
        if own == old or own == published:
            return published
        if published == old:
            return own
        conflicts[key] = {
            "mine": None if own is missing else own,
            "live": None if published is missing else published,
        }
        return own if choices and choices.get(key) == "mine" else published

    result: Document = {name: [] for name in COLLECTIONS}
    result.update(schemaVersion=live["schemaVersion"], layout=live["layout"])
    for key in dict.fromkeys((*current, *saved, *original)):
        old, own, published = original.get(key), saved.get(key), current.get(key)
        _, collection, identifier = key.split(":", 2)
        if collection == "conversationSettings":
            setting = resolve(key, old, own, published)
            if setting is not None:
                result.setdefault(collection, {})[identifier] = setting
            continue
        if old is None or own is None or published is None:
            row = resolve(key, old, own, published)
        else:
            row = {}
            for name in sorted(old.keys() | own.keys() | published.keys()):
                value = resolve(
                    f"{key}/{name}",
                    old.get(name, missing),
                    own.get(name, missing),
                    published.get(name, missing),
                )
                if value is not missing:
                    row[name] = value
        if row is not None:
            result[collection].append(row)
    if choices is not None and (
        choices.keys() != conflicts.keys()
        or any(v not in ("mine", "live") for v in choices.values())
    ):
        raise ValueError("invalid_draft_choices")
    result["layout"] = _layout(live, mine, result)
    return result, conflicts


def compare(
    base: Document,
    graph: Document,
    *,
    actor: str,
    now: datetime,
    previous: Document | None = None,
    stamps: dict[str, datetime] | None = None,
) -> list[Change]:
    """Only a new owner edit supplies a previous graph; reloads and merges keep saved stamps."""
    if now.utcoffset() is None:
        raise ValueError("draft_timestamp_required")
    original, saved = targets(base), targets(graph)
    prior = targets(previous) if previous is not None else None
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
        if stamps and key in stamps and (prior is None or prior.get(key) == after):
            edited = stamps[key]
            if edited.utcoffset() is None:
                raise ValueError("draft_timestamp_required")
        changes.append(
            Change(
                key, kind, operation, title, summary, before, after, actor, edited.astimezone(UTC)
            )
        )
    return changes
