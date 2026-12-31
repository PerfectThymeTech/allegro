"""Which agents the active agent may hand over to, built from the pinned revision (FR-008, FR-028).

`destinations` lists, for one agent, exactly the handovers its role and the published graph allow,
sorted by destination name and named `handover_<n>`: Routing reaches the entry agent of every
enabled, routable community and Goodbye, and then, as optional ones, the other enabled agents of
these communities, also without a link (feature 587); an ordinary agent reaches its colleagues along
relationships, the entry agents of connected communities, Routing for a routable community that is
neither its own nor connected, and Goodbye, and then, as an optional one, the entry agent of its own
community, also without a relationship (feature 659); Welcome and Goodbye reach no one. The list
grants nothing on its own: `ConversationPolicy.handover` rechecks every choice against the same
rules.
"""

from dataclasses import dataclass, replace
from typing import Any, Literal

from caller_runtime.domain.configuration import RevisionSnapshot

HandoverPath = Literal["peer", "direct", "routing", "lifecycle"]
DESCRIPTION_CHARS = 1000
GOODBYE_DESCRIPTION = "Published-policy goodbye"
# Added to an entry agent's description when Routing is offered other agents of its community.
FALLBACK = " Choose this agent when no other agent of this community fits better."
# Ends an entry agent's description at the other agents of its community (feature 659).
WAY_BACK = (
    " Also choose this agent for a request that you can't handle and that fits no other handover."
)


@dataclass(frozen=True, slots=True)
class Destination:
    """One offered handover: its tool name, path, destination agent and model-facing text."""

    name: str
    path: HandoverPath
    agent_id: str
    agent_name: str
    role: str
    community_id: str | None
    description: str
    community_choices: tuple[str, ...] = ()
    # Left out when the model request has no room for it (feature 587).
    optional: bool = False
    # Set for the agents that Routing chooses from.
    community_name: str = ""


def _key(name: str, identifier: str) -> tuple[str, str]:
    return name.casefold(), identifier


def _own_text(agent: dict[str, Any]) -> str:
    text: str = agent.get("description") or agent["name"]
    return text


def _way_back(entry_agent: dict[str, Any]) -> str:
    return _own_text(entry_agent)[: DESCRIPTION_CHARS - len(WAY_BACK)] + WAY_BACK


def _entry(graph: dict[str, Any], community: dict[str, Any]) -> dict[str, Any] | None:
    """The enabled entry agent of an enabled community, if both are usable."""
    if community["enabled"] is not True:
        return None
    for agent in graph["agents"]:
        if (
            agent["agentId"] == community["entryAgentId"]
            and agent["enabled"] is True
            and agent["role"] == "ordinary"
            and agent["communityId"] == community["communityId"]
        ):
            entry: dict[str, Any] = agent
            return entry
    return None


def destinations(snapshot: RevisionSnapshot, agent_id: str) -> list[Destination]:
    graph = snapshot.for_runtime()
    agents = {agent["agentId"]: agent for agent in graph["agents"]}
    source = agents.get(agent_id)
    if source is None or source["enabled"] is not True:
        return []
    by_role = {agent["role"]: agent for agent in graph["agents"] if agent["role"] != "ordinary"}
    communities = {community["communityId"]: community for community in graph["communities"]}
    routable = {
        identifier: (community, entry)
        for identifier, community in communities.items()
        if community.get("routable", True) is True
        and (entry := _entry(graph, community)) is not None
    }
    found: list[tuple[HandoverPath, dict[str, Any], str | None, str, tuple[str, ...]]] = []
    goodbye = by_role["goodbye"]
    # The entry agent that an ordinary agent can return to; an entry agent has none.
    back: dict[str, Any] | None = None
    if source["role"] == "routing":
        for identifier, (community, entry) in routable.items():
            found.append(("routing", entry, identifier, community["routingDescription"], ()))
        found.append(("lifecycle", goodbye, None, GOODBYE_DESCRIPTION, ()))
    elif source["role"] == "ordinary":
        own = source["communityId"]
        if own not in communities or communities[own]["enabled"] is not True:
            return []
        entry_agent = _entry(graph, communities[own])
        if entry_agent is not None and entry_agent["agentId"] != agent_id:
            back = entry_agent
        for edge in graph["relationships"]:
            target = agents.get(edge["targetAgentId"])
            if (
                edge["sourceAgentId"] == agent_id
                and target is not None
                and target["agentId"] != agent_id
                and target["enabled"] is True
                and target["role"] == "ordinary"
                and target["communityId"] == own
            ):
                text = _way_back(target) if back and target is back else _own_text(target)
                found.append(("peer", target, own, text, ()))
        connected = set()
        for edge in graph["communityConnections"]:
            community = communities.get(edge["targetCommunityId"])
            if edge["sourceCommunityId"] != own or community is None:
                continue
            connected.add(community["communityId"])
            entry = _entry(graph, community)
            if entry is not None and community["communityId"] != own:
                found.append(
                    ("direct", entry, community["communityId"], community["routingDescription"], ())
                )
        others = sorted(
            (
                community
                for identifier, (community, _) in routable.items()
                if identifier != own and identifier not in connected
            ),
            key=lambda community: _key(community["name"], community["communityId"]),
        )
        if others:
            names = ", ".join(community["name"] for community in others)
            choices = tuple(community["communityId"] for community in others)
            reach = "Routing can reach: " + names
            found.append(("routing", by_role["routing"], None, reach, choices))
        found.append(("lifecycle", goodbye, None, GOODBYE_DESCRIPTION, ()))
    found.sort(key=lambda row: _key(row[1]["name"], row[1]["agentId"]))
    first = len(found)
    if source["role"] == "routing":
        further = [
            agent
            for agent in graph["agents"]
            if agent["role"] == "ordinary"
            and agent["enabled"] is True
            and agent["communityId"] in routable
            and agent["agentId"] != routable[agent["communityId"]][1]["agentId"]
        ]
        further.sort(key=lambda agent: _key(agent["name"], agent["agentId"]))
        for agent in further:
            found.append(("routing", agent, agent["communityId"], _own_text(agent), ()))
    elif back is not None and all(row[1] is not back for row in found):
        found.append(("peer", back, back["communityId"], _way_back(back), ()))
    return [
        Destination(
            name=f"handover_{index}",
            path=path,
            agent_id=agent["agentId"],
            agent_name=agent["name"],
            role=agent["role"],
            community_id=community_id,
            description=description[:DESCRIPTION_CHARS],
            community_choices=choices,
            optional=index >= first,
            community_name=(
                communities[community_id]["name"]
                if source["role"] == "routing" and community_id is not None
                else ""
            ),
        )
        for index, (path, agent, community_id, description, choices) in enumerate(found)
    ]


def with_fallback(offered: list[Destination]) -> list[Destination]:
    """Next to further agents, name the community of each agent, and say which entry agents are the
    choice when no other offered agent of theirs fits better."""
    shared = {destination.community_id for destination in offered if destination.optional}

    def described(destination: Destination) -> Destination:
        if not shared or not destination.community_name:
            return destination
        last = destination.community_id in shared and not destination.optional
        end = FALLBACK if last else ""
        text = f"{destination.community_name}: {destination.description}"
        return replace(destination, description=text[: DESCRIPTION_CHARS - len(end)] + end)

    return [described(destination) for destination in offered]


def enabled(destination: Destination, pending: str | None) -> bool:
    """Routing during a transfer may only hand over to an agent of the pending destination."""
    return pending is None or (
        destination.path == "routing" and destination.community_id == pending
    )
