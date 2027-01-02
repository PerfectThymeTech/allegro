"""Titles and changes of published configuration revisions, for people to read.

`revision_row` describes one revision for a list. `compare` returns what differs between two graphs:
one change per changed field, or one per added or removed object, each with its lines. Objects match
by identifier and appear by name. The canvas layout is not compared, because publication never
stores one. Everything here is pure; callers decide who may see the result and must not log it.
"""

import json
import re
from collections.abc import Iterable, Iterator
from difflib import SequenceMatcher
from typing import Any, Final

from management_app.models.capabilities import shown

Document = dict[str, Any]

# Kind, section of the graph and the field that identifies an object in it, in reading order.
SECTIONS: Final = (
    ("Agent", "agents", "agentId"),
    ("Community", "communities", "communityId"),
    ("Handover", "relationships", "relationshipId"),
    ("Handover", "communityConnections", "connectionId"),
    ("Tool", "tools", "toolId"),
    ("Tool", "mcpConnections", "connectionId"),
)
# The section that names the object a reference points to, by the reference's last words.
REFERENCES: Final = (
    ("agentid", "agents", "agentId"),
    ("communityid", "communities", "communityId"),
    ("toolid", "tools", "toolId"),
    ("mcpconnectionid", "mcpConnections", "connectionId"),
)
LABELS: Final = {
    "idleTimeoutSeconds": "Idle timeout",
    "languageVoices": "Voices for single languages",
    "maxOutputTokens": "Reply length limit",
    "mcpConnectionId": "Connection",
    "pronunciations": "Pronunciation",
    "reviewedCapabilityCatalog": "Allowed tools",
    "aiIntroduction": "Introduction as an AI",
}
DEFAULTS: Final = {"communities": {"routable": True}}
MODELS: Final = {"fast": "Fast"}
CONTEXT_LINES: Final = 3
ABSENT: Final = object()


def revision_row(revision: Document, live_id: str) -> Document:
    """Describe a revision, or the part of one that a listing returns, without its content."""
    publication = revision.get("publication") or {}
    number = revision["revisionNumber"]
    origin = publication.get("origin")
    return {
        "id": revision["id"],
        "number": number,
        "publishedAt": revision["createdAt"],
        "author": publication.get("publishedByName") or "",
        "title": (publication.get("releaseNote") or "").partition("\n")[0].rstrip()
        or _title(number, revision["agents"], publication.get("agentStamps") or {}),
        "live": revision["id"] == live_id,
    } | ({"origin": _origin(origin)} if origin else {})


def _origin(origin: Document) -> str:
    changed = ", changed" if origin["changed"] else ""
    return f"From {origin['environment']}, R{origin['revisionNumber']}{changed}"


def _title(number: int, agents: Iterable[Document], stamps: Document) -> str:
    if number == 1:
        return "First revision"
    names = [
        agent["name"]
        for agent in agents
        if (stamps.get(agent["agentId"]) or {}).get("revisionNumber") == number
    ]
    if not names:
        return "Configuration update"
    if len(names) > 2:
        return f"{names[0]} and {len(names) - 1} more"
    return " and ".join(names)


def compare(before: Document, after: Document) -> list[Document]:
    return [change for _key, changes in compare_items(before, after) for change in changes]


def compare_items(before: Document, after: Document) -> Iterator[tuple[str, list[Document]]]:
    """Yield each object or setting that differs, by the item key of a draft, with its changes."""
    old_names, new_names = _names(before), _names(after)
    for kind, section, identifier in SECTIONS:
        defaults = DEFAULTS.get(section, {})
        old = {item[identifier]: defaults | item for item in before.get(section) or []}
        new = {item[identifier]: defaults | item for item in after.get(section) or []}
        for key in old | new:
            if key not in new:
                title = _object_title(old[key], old_names)
                lines = _object_lines(old[key], identifier, old_names)
                changes = [_change(kind, title, "Removed", lines, [])]
            elif key not in old:
                title = _object_title(new[key], new_names)
                lines = _object_lines(new[key], identifier, new_names)
                changes = [_change(kind, title, "Added", [], lines)]
            else:
                title = _object_title(new[key], new_names)
                changes = _fields(kind, title, old[key], new[key], old_names, new_names)
            if changes:
                yield f"{kind}:{section}:{key}", changes
    section = "conversationSettings"
    was, now = before.get(section) or {}, after.get(section) or {}
    for key in now | was:
        changes = _fields(
            "Channel",
            "",
            {key: was[key]} if key in was else {},
            {key: now[key]} if key in now else {},
            old_names,
            new_names,
        )
        if changes:
            yield f"Channel:{section}:{key}", changes


def _fields(
    kind: str,
    title: str,
    old: Document,
    new: Document,
    old_names: Document,
    new_names: Document,
) -> list[Document]:
    changes = []
    for key in new | old:
        before, after = old.get(key, ABSENT), new.get(key, ABSENT)
        if before == after:
            continue
        removed, added = _lines(key, before, old_names), _lines(key, after, new_names)
        if removed == added:
            # Different objects can share a name; their identifiers then tell them apart.
            removed, added = _lines(key, before, {}), _lines(key, after, {})
        if removed == added:
            # Text with its own quotes can still read like a quoted marker.
            removed, added = (
                [json.dumps(value)] if isinstance(value, str) else lines
                for value, lines in ((before, removed), (after, added))
            )
        label = f"{title} · {_label(key)}" if title else _label(key)
        changes.append(_change(kind, label, "Changed", removed, added))
    return changes


def _change(kind: str, title: str, summary: str, old: list[str], new: list[str]) -> Document:
    lines = _line_changes(old, new)
    return {
        "kind": kind,
        "title": title,
        "summary": summary,
        "added": sum(line["kind"] == "added" for line in lines),
        "removed": sum(line["kind"] == "removed" for line in lines),
        "lines": lines,
    }


def _line_changes(old: list[str], new: list[str]) -> list[Document]:
    result: list[Document] = []

    def add(kind: str, old_number: int | None, new_number: int | None, text: str) -> None:
        result.append({"kind": kind, "old": old_number, "new": new_number, "text": text})

    def gap(count: int) -> None:
        if count:
            add("gap", None, None, f"{count} unchanged line{'' if count == 1 else 's'}")

    shown = 0
    for group in SequenceMatcher(None, old, new).get_grouped_opcodes(CONTEXT_LINES):
        gap(group[0][1] - shown)
        for operation, old_start, old_end, new_start, new_end in group:
            if operation == "equal":
                for offset, text in enumerate(old[old_start:old_end], 1):
                    add("unchanged", old_start + offset, new_start + offset, text)
                continue
            for number, text in enumerate(old[old_start:old_end], old_start + 1):
                add("removed", number, None, text)
            for number, text in enumerate(new[new_start:new_end], new_start + 1):
                add("added", None, number, text)
        shown = group[-1][2]
    gap(len(old) - shown)
    return result


def _names(graph: Document) -> Document:
    return {
        suffix: {item[identifier]: item["name"] for item in graph.get(section) or []}
        for suffix, section, identifier in REFERENCES
    }


def _object_title(item: Document, names: Document) -> str:
    if "name" in item:
        return str(item["name"])
    ends = [
        _named(key, value, names)
        for prefix in ("source", "target")
        for key, value in item.items()
        if key.startswith(prefix)
    ]
    return " → ".join(ends)


def _object_lines(item: Document, identifier: str, names: Document) -> list[str]:
    result = []
    for key, value in item.items():
        if key == identifier:
            continue
        lines = _lines(key, value, names)
        if len(lines) == 1:
            result.append(f"{_label(key)}: {lines[0]}")
        else:
            result += [f"{_label(key)}:", *lines]
    return result


def _lines(key: str, value: Any, names: Document) -> list[str]:
    if key == "model" and (value is ABSENT or value in MODELS):
        # The text model of an agent. An unset one is the strong model.
        return [MODELS.get(value, "Thorough")]
    if value is ABSENT:
        return ["Default"]
    if value is None or value == []:
        return ["None"]
    if isinstance(value, bool):
        return ["Yes" if value else "No"]
    if key == "languageVoices":
        return [f"{language}: {voice}" for language, voice in sorted(value.items())]
    if key == "pronunciations":
        # Quotes show where a text ends, so a bracket in it never looks like the language.
        return [
            ": ".join(json.dumps(item[part], ensure_ascii=False) for part in ("word", "sayAs"))
            + (f" ({item['language']})" if item.get("language") else "")
            for item in value
        ]
    value = _named(key, value, names)
    if isinstance(value, dict | list):
        value = json.dumps(value, ensure_ascii=False, indent=2)
    elif key.endswith("Seconds"):
        value = f"{value} s"
    elif value in ("Default", "None"):
        # Quotes tell this text apart from an unset or empty value.
        value = json.dumps(value)
    if key in ("description", "reviewedCapabilityCatalog"):
        value = shown(str(value))
    return str(value).split("\n")


def _named(key: str, value: Any, names: Document) -> Any:
    """Replace references to agents, communities, tools and connections by their names."""
    if isinstance(value, dict):
        return {inner: _named(inner, item, names) for inner, item in value.items()}
    if isinstance(value, list):
        return [_named(key, item, names) for item in value]
    if isinstance(value, str):
        for suffix, known in names.items():
            if key.lower().endswith(suffix):
                return known.get(value, value)
    return value


def _label(key: str) -> str:
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", key.removesuffix("Id")).lower()
    return LABELS.get(key) or words[:1].upper() + words[1:]
