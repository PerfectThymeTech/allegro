"""Turns validation issues into sentences that name the item and say what to fix.

An issue carries only a path and a rule. `sentences` looks the item up in the graph that was
checked and never repeats a path, rule, identifier or refused value. A caller without that graph
gets the names from the server, which adds them with `named`. Without a usable name, the sentence
names the kind of item. Both results are content: they hold names, so callers must not log them.
"""

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any, Final

from management_app.services.brand_voice import (
    ENTRY_LIMIT,
    SAY_AS_LIMIT,
    STYLE_LIMIT,
    WORD_LIMIT,
)
from management_app.services.revision_changes import SECTIONS, _label
from management_app.services.secret_detection import Issue

Document = dict[str, Any]

# For each section: the word before a name, without a name, and for the whole list.
KINDS: Final = {
    "agents": ("Agent", "An agent", "The list of agents"),
    "communities": ("Community", "A community", "The list of communities"),
    "relationships": ("Handover", "A handover", "The list of handovers"),
    "communityConnections": ("Handover", "A handover", "The list of handovers"),
    "tools": ("Tool", "A tool", "The list of tools"),
    "mcpConnections": ("Connection", "A connection", "The list of connections"),
}
WHOLE: Final = "The configuration"
OTHERS: Final = {
    "conversationSettings": "The channel settings",
    "layout": "The canvas layout",
    "releaseNote": "The release note",
}
IDENTIFIERS: Final = {section: identifier for _kind, section, identifier in SECTIONS}
FIELDS: Final = {
    "allowedContextFields": "shared information",
    "approvedDestinationRef": "address",
    "approvedEndpointRef": "address",
    "capabilityAssignments": "tool access",
    "credentialRef": "credential",
    "outputAllowlist": "list of results",
    "reviewedCapabilityCatalog": "list of reviewed actions",
}
# The one rule whose issues need different steps, by their code.
QUALITY: Final = {
    "quality_failed": "The draft didn't pass its quality run. Correct it and run it on Quality.",
    "quality_outdated": "The draft changed after its quality run. Run it again on Quality.",
    "quality_not_run": "The draft has no quality run yet. Run it on Quality.",
    "quality_pending": "The quality run isn't finished. Wait for its result.",
    "quality_no_verdict": (
        "The quality run has no verdict. Turn on the gate for a judge and run it again."
    ),
    "quality_damaged": "The result of the quality run can't be read. Run it again on Quality.",
    "quality_unavailable": "The result of the quality run can't be read now. Try again.",
    "quality_needs_draft": "Save this change as a draft and run it on Quality before publishing.",
}
PREDEFINED: Final = "The Welcome, Routing and Goodbye agents"
GENERAL: Final = "{where} doesn't pass the checks. Correct it."
UNREVIEWED: Final = "{item} uses an action of {tool} that isn't approved. Remove the action."
TOO_LARGE: Final = "The configuration is too large. Shorten texts or remove what isn't needed."
LAYOUT: Final = "The canvas layout doesn't match the agents and communities. Save it again."
SENTENCES: Final = {
    "approval": "These changes aren't approved. Ask another person to approve them on Releases.",
    "quality_gate": "The draft needs a quality run that passed. Run it on Quality.",
    "private_key_pem": "{where} contains a private key. Remove it.",
    "uri_userinfo": "{where} contains an address with sign-in details. Remove them.",
    "connection_string": "{where} contains a connection string with a key. Remove it.",
    "sas_signature": "{where} contains a signed link. Remove it.",
    "bearer_token": "{where} contains an access token. Remove it.",
    "secret_reference": "{where} refers to a secret that isn't approved. Use an approved one.",
    "document_depth": "{where} is nested too deeply. Simplify it.",
    "schema": "{where} is missing or not valid. Correct it.",
    "snapshot_bytes": TOO_LARGE,
    "batch_bytes": TOO_LARGE,
    "connection_count": "There are too many handovers. Keep at most 1,000.",
    "conversation_voice": "{where} isn't available. Choose another one in Channels.",
    "brand_entry": (
        f"{{item}} can't be used. Write the word in at most {WORD_LIMIT} characters and how it "
        f"is said in at most {SAY_AS_LIMIT}, each on one line."
    ),
    "brand_twice": "{item} has the same word and language as an earlier one. Remove one of them.",
    "brand_count": f"The pronunciation list has more than {ENTRY_LIMIT} words. Remove some.",
    "brand_style": (
        f"The speaking style can't be used. Write one line of at most {STYLE_LIMIT} characters."
    ),
    "brand_room": (
        "Voice instructions, speaking style and pronunciation list are too long together. "
        "Shorten a text or remove words."
    ),
    "conversation_limit": "{where} is outside the allowed range. Change it in Channels.",
    "text_limit": "{where} is too long. Shorten it.",
    "text_required": "{where} is empty. Write it or restore the default in Channels.",
    "platform_rules": "{where} changed. Confirm the change before publishing.",
    "composed_limit": (
        "{item} gets too much text in total. Shorten its prompt or additions, "
        "or the texts in Channels."
    ),
    "enabled_prompt": "{item} is on but has no prompt. Write one in Agent Studio.",
    "community_membership": "{item} isn't in a community. Choose one for it.",
    "protected_capability": "{item} can't use tools. Remove its tools.",
    "effective_tool_count": "{item} has too many tool actions. Keep at most 128.",
    "assignment_reference": (
        "{item} uses {tool}, which doesn't exist or is listed twice. Remove it from the agent."
    ),
    "assignment_actions": "{item} lists an action of {tool} twice. Remove one of them.",
    "unreviewed_action": "{item} uses an action of {tool} that wasn't reviewed. Remove the action.",
    "public_address": "{item} doesn't have a public HTTPS address. Remove it and add it again.",
    "servers_off": "{item} can't be added or changed in this environment. Undo the change.",
    "console_server": "{item} isn't complete. Remove it and add it again.",
    "capability_review": "{item} isn't approved. Remove it or have it reviewed.",
    "protected_role": f"{PREDEFINED} must each exist once and be on. Restore them.",
    "protected_identity": f"{PREDEFINED} can't be replaced. Restore the original ones.",
    "unique_name": "More than one agent is named {names}. Rename all but one.",
    "unique_id": "{item} contains the same item twice. Remove one of them.",
    "community_description_required": (
        "{item} has no routing description. Describe when callers should go there."
    ),
    "introduction_unclear": (
        'Say clearly that it is an AI, for example "your digital assistant", "your AI assistant" '
        'or "your chatbot". If your words in another language aren\'t recognized, use "chatbot" '
        'or "AI" with a word for assistant, for example "din AI-assistent".'
    ),
    "reserved_name": "{item} uses a reserved name. Create it again under another name.",
    "community_entry": "{item} needs an entry agent that belongs to it and is on. Choose one.",
    "relationship_reference": "{item} uses an agent that doesn't exist. Remove the handover.",
    "unique_path": "{item} exists twice or leads back to its start. Remove it.",
    "lifecycle_path": "{item} starts or ends at a predefined agent. Remove the handover.",
    "foreign_direct_path": (
        "{item} joins agents of different communities. Connect the communities instead."
    ),
    "context_fields": "{item} shares the same information twice. Remove one entry.",
    "community_connection_reference": (
        "{item} uses a community that doesn't exist. Remove the handover."
    ),
    "layout_reference": LAYOUT,
    "unique_position": LAYOUT,
    "approved_destination": "{item} uses an address that isn't approved. Use an approved one.",
    "reviewed_actions": "{item} lists a reviewed action twice. Remove one of them.",
    "input_schema": "{item} doesn't describe its input correctly. Have the description corrected.",
    "connection_reference": "{item} uses a connection that doesn't exist. Choose another one.",
}
PATH: Final = re.compile(r"(\w+)(?:\[(\d+)\])?(?:\.(\w+)(?:\[(\d+)\])?)?")


def sentences(issues: Iterable[Mapping[str, Any]], graph: Document | None = None) -> list[str]:
    """One sentence per different problem. `graph` is the graph the issues are about, if known."""
    issues = list(issues)
    names = _names(graph or {}, _refused(issues))
    return list(dict.fromkeys(_sentence(issue, graph or {}, names) for issue in issues))


def named(issues: list[Issue], graph: Document) -> list[Issue]:
    """The issues with their item's name, unless there is none or it was refused."""
    names = _names(graph, _refused(issues))
    result: list[Issue] = []
    for issue in issues:
        match = PATH.match(issue["path"])
        name = _at(names.get(match[1], []), match[2]) if match else ""
        result.append({**issue, "name": name} if name else issue)
    return result


def item_names(graph: Document, issues: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    """The names by `section:identifier`; empty when there is none or it was refused."""
    names = _names(graph, {str(issue["path"]) for issue in issues})
    return {
        f"{section}:{row.get(identifier)}": name
        for _kind, section, identifier in SECTIONS
        for row, name in zip(_rows(graph, section), names[section], strict=True)
    }


def after_discard(graph: Document, change: Document) -> Document:
    """The graph the server checked when it refused to discard `change`, for its names."""
    _kind, section, identifier = change["key"].split(":", 2)
    if section not in IDENTIFIERS:
        return graph
    rows = list(graph[section])
    field = IDENTIFIERS[section]
    index = next((i for i, row in enumerate(rows) if row[field] == identifier), len(rows))
    rows[index : index + 1] = [change["before"]] if change["before"] else []
    return graph | {section: rows}


def _sentence(issue: Mapping[str, Any], graph: Document, names: dict[str, list[str]]) -> str:
    rule = str(issue["rule_id"])
    match = PATH.match(str(issue["path"]))
    section, index, field, inner = match.groups() if match else ("", None, None, None)
    if section in KINDS:
        kind, nameless, everything = KINDS[section]
        name = _at(names[section], index) or issue.get("name", "")
        item = everything if index is None else f'{kind} "{name}"' if name else nameless
    else:
        item = OTHERS.get(section, WHOLE)
        if section == "conversationSettings" and field and field != "unknown":
            label = _label(field)
            if rule == "conversation_voice" and field == "languageVoices":
                label = "Voice for " + str(issue["path"]).rpartition(".")[2]
            item, field = f'The setting "{label}"', None
            if inner is not None:
                item = f"Entry {int(inner) + 1} of the pronunciation list"
    where = item
    if section in KINDS and field and field != "unknown":
        where += f": the {FIELDS.get(field) or _label(field).lower()}"
    text = SENTENCES.get(rule, GENERAL)
    if rule == "quality_gate":
        text = QUALITY.get(str(issue.get("code")), text)
    if rule == "capability_review" and section == "agents":
        text = UNREVIEWED
    if rule == "unique_name":
        doubled = [name for name, count in Counter(names["agents"]).items() if name and count > 1]
        if not doubled:
            return "More than one agent has the same name. Rename all but one."
        return text.format(names=" and ".join(f'"{name}"' for name in doubled))
    return text.format(item=item, where=where, tool=_tool(graph, names, index, inner))


def _refused(issues: Iterable[Mapping[str, Any]]) -> set[str]:
    return {str(issue["path"]) for issue in issues if issue["rule_id"] != "reserved_name"}


def _names(graph: Document, refused: set[str]) -> dict[str, list[str]]:
    """Every item's name by position; empty when it has none or the name itself was refused."""
    names: dict[str, list[str]] = {}
    known: dict[str, dict[str, str]] = {}
    for _kind, section, identifier in SECTIONS:
        rows = _rows(graph, section)
        names[section] = []
        for index, row in enumerate(rows):
            name = row.get("name")
            if name is None and section in ("relationships", "communityConnections"):
                key = "AgentId" if section == "relationships" else "CommunityId"
                there = known["agents" if section == "relationships" else "communities"]
                ends = [there.get(str(row.get(side + key))) for side in ("source", "target")]
                name = " → ".join(end for end in ends if end) if all(ends) else ""
            usable = isinstance(name, str) and f"{section}[{index}].name" not in refused
            names[section].append(str(name).strip() if usable else "")
        known[section] = {
            str(row.get(identifier)): name
            for row, name in zip(rows, names[section], strict=True)
            if name
        }
    return names


def _rows(graph: Document, section: str) -> list[Document]:
    rows = graph.get(section)
    if not isinstance(rows, list):
        return []
    return [row if isinstance(row, dict) else {} for row in rows]


def _at(names: list[str], index: str | None) -> str:
    return names[int(index)] if index is not None and int(index) < len(names) else ""


def _tool(graph: Document, names: dict[str, list[str]], agent: str | None, use: str | None) -> str:
    """The tool that an agent's assignment uses, by name."""
    if agent is None or use is None:
        return "a tool"
    agents = _rows(graph, "agents")
    uses = _rows(agents[int(agent)], "capabilityAssignments") if int(agent) < len(agents) else []
    wanted = uses[int(use)].get("toolId") if int(use) < len(uses) else None
    for row, name in zip(_rows(graph, "tools"), names["tools"], strict=True):
        if name and row.get("toolId") == wanted:
            return f'the tool "{name}"'
    return "a tool"
