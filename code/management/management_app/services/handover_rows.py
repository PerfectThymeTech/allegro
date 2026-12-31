"""The rows of the Handovers tab: where an agent can hand over to, and why (feature 164).

`handover_rows` lists for one agent of a graph every handover it has, in the order the tab shows.
A row with `offered` is a handover that the call runtime offers callers (`destinations` in
`caller_runtime/services/handover_rules.py`); `code/contracts/handover_vectors.py` compares both.
Any other row says in `blocked` why callers don't get it. An agent can always return to the entry
agent of its own community (feature 659): without an arrow that is a fixed row.
"""

from collections.abc import Iterable, Mapping
from typing import Any

from management_app.services.graph_view import Document, _agents, _communities, _name

AUTOMATIC = "Happens automatically after the greeting"


def _row(kind: str, name: str, reason: str, blocked: str = "", **fields: Any) -> Document:
    """`kind` is the runtime's path. A row with an `itemId` can be removed, the others are fixed."""
    row: Document = {
        "kind": kind,
        "name": name,
        "agentId": "",
        "communityId": None,
        "entry": "",
        "reaches": [],
        "itemId": "",
        "reason": reason,
        "blocked": blocked,
    }
    row.update(fields)
    row["offered"] = not blocked and reason != AUTOMATIC
    row["removable"] = bool(row["itemId"])
    return row


def _by_name(rows: Iterable[Document]) -> list[Document]:
    return sorted(rows, key=lambda row: (row["name"].casefold(), row["itemId"]))


def _entry_problem(community: Mapping[str, Any], entry: Mapping[str, Any] | None) -> str:
    if community["enabled"] is not True:
        return "This community is disabled"
    if entry is None or entry["role"] != "ordinary":
        return "Its entry agent is missing"
    if entry["enabled"] is not True:
        return "Its entry agent is disabled"
    if entry["communityId"] != community["communityId"]:
        return "Its entry agent is in another community"
    return ""


def _community_row(
    kind: str, community: Mapping[str, Any], agents: Mapping[str, Document], **fields: Any
) -> Document:
    entry = agents.get(community["entryAgentId"])
    return _row(
        kind,
        _name(community, community["communityId"]),
        blocked=_entry_problem(community, entry),
        agentId=community["entryAgentId"],
        communityId=community["communityId"],
        entry=_name(entry, entry["agentId"]) if entry else "",
        **fields,
    )


def _peer_row(target: Mapping[str, Any], own: str, reason: str, **fields: Any) -> Document:
    blocked = ""
    if target["enabled"] is not True:
        blocked = "This agent is disabled"
    elif target["communityId"] != own:
        blocked = "This agent is in another community"
    return _row(
        "peer",
        _name(target, target["agentId"]),
        reason,
        blocked,
        agentId=target["agentId"],
        communityId=target["communityId"],
        **fields,
    )


def _closed(
    rows: list[Document], source: Mapping[str, Any], communities: Mapping[str, Document]
) -> list[Document]:
    """The rows; none is offered when the selected agent or its community is disabled."""
    community = communities.get(source["communityId"])
    closed = ""
    if source["enabled"] is not True:
        closed = "The selected agent is disabled"
    elif source["role"] == "ordinary" and (community is None or community["enabled"] is not True):
        closed = "The community of the selected agent is disabled"
    if closed:
        for row in rows:
            row.update(blocked=closed, offered=False)
    return rows


def handover_rows(graph: Mapping[str, Any], agent_id: str) -> list[Document]:
    agents = _agents(graph)
    communities = _communities(graph)
    fixed = {agent["role"]: agent for agent in graph["agents"] if agent["role"] != "ordinary"}
    source = agents.get(agent_id)
    if source is None or source["role"] == "goodbye":
        return []
    if source["role"] == "welcome":
        automatic = _row("routing", "Routing", AUTOMATIC, agentId=fixed["routing"]["agentId"])
        return _closed([automatic], source, communities)
    goodbye = _row(
        "lifecycle", "Goodbye", "Default for every agent", agentId=fixed["goodbye"]["agentId"]
    )
    routable = [item for item in communities.values() if item.get("routable", True) is True]
    if source["role"] == "routing":
        routed = (
            _community_row(
                "routing", item, agents, reason="Routed community", itemId=item["communityId"]
            )
            for item in routable
        )
        return _closed([*_by_name(routed), goodbye], source, communities)

    own = source["communityId"]
    entry_id = communities[own]["entryAgentId"] if own in communities else agent_id
    peers = []
    for edge in graph["relationships"]:
        target = agents.get(edge["targetAgentId"])
        if edge["sourceAgentId"] != agent_id or target is None:
            continue
        peers.append(_peer_row(target, own, "Same community", itemId=edge["relationshipId"]))
    if entry_id not in (agent_id, *(row["agentId"] for row in peers)):
        entry = agents.get(entry_id)
        reason = "Entry agent of this community"
        if entry is None or entry["role"] != "ordinary":
            missing = "The entry agent is missing"
            peers.append(_row("peer", "Entry agent", reason, missing, communityId=own))
        else:
            peers.append(_peer_row(entry, own, reason))
    connections = {
        edge["targetCommunityId"]: edge["connectionId"]
        for edge in graph["communityConnections"]
        if edge["sourceCommunityId"] == own and edge["targetCommunityId"] in communities
    }
    connected = (
        _community_row(
            "direct", communities[target], agents, reason="Connected community", itemId=identifier
        )
        for target, identifier in connections.items()
    )
    reached = sorted(
        (
            item
            for item in routable
            if item["communityId"] != own
            and item["communityId"] not in connections
            and not _entry_problem(item, agents.get(item["entryAgentId"]))
        ),
        key=lambda item: (item["name"].casefold(), item["communityId"]),
    )
    names = ", ".join(_name(item, item["communityId"]) for item in reached)
    routing = _row(
        "routing",
        "Routing",
        "Default for every agent" + (", reaches " + names if names else ""),
        "" if reached else "It can reach no other community from here",
        agentId=fixed["routing"]["agentId"],
        reaches=[item["communityId"] for item in reached],
    )
    rows = [*_by_name(peers), *_by_name(connected), routing, goodbye]
    return _closed(rows, source, communities)
