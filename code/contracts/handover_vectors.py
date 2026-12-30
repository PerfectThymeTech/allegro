"""Synthetic example graphs with the handovers callers are offered, for both apps."""


def _agent(identifier, community, *, role="ordinary", enabled=True):
    return {
        "agentId": identifier,
        "name": identifier.title(),
        "prompt": "Synthetic prompt for " + identifier,
        "enabled": enabled,
        "role": role,
        "communityId": community,
        "capabilityAssignments": [],
    }


def _community(identifier, entry, **fields):
    return {
        "communityId": identifier,
        "name": identifier.title(),
        "routingDescription": "Synthetic routing for " + identifier,
        "enabled": True,
        "entryAgentId": entry,
        **fields,
    }


def _graph(**changes):
    """Billing (Ana, Ben and the disabled Cleo) connects to Sales and to Orders, whose entry agent
    is disabled. Travel has no connection. Legal isn't routable and Closed is disabled."""
    fields = ["request_summary", "transfer_reason"]
    graph = {
        "agents": [
            _agent("welcome", None, role="welcome"),
            _agent("routing", None, role="routing"),
            _agent("goodbye", None, role="goodbye"),
            _agent("ana", "billing"),
            _agent("ben", "billing"),
            _agent("cleo", "billing", enabled=False),
            _agent("sam", "sales"),
            _agent("oli", "orders", enabled=False),
            _agent("tia", "travel"),
            _agent("lee", "legal"),
            _agent("cam", "closed"),
        ],
        "communities": [
            _community("billing", "ana"),
            _community("sales", "sam", routable=True),
            _community("orders", "oli"),
            _community("travel", "tia"),
            _community("legal", "lee", routable=False),
            _community("closed", "cam", enabled=False),
        ],
        "relationships": [
            {
                "relationshipId": f"{source}-{target}",
                "sourceAgentId": source,
                "targetAgentId": target,
                "allowedContextFields": list(fields),
            }
            for source, target in (("ana", "cleo"), ("ana", "ben"), ("ben", "ana"))
        ],
        "communityConnections": [
            {
                "connectionId": f"{source}-{target}",
                "sourceCommunityId": source,
                "targetCommunityId": target,
                "allowedContextFields": list(fields),
            }
            for source, target in (
                ("billing", "sales"),
                ("billing", "orders"),
                ("closed", "sales"),
            )
        ],
    }
    for item in graph["agents"] + graph["communities"]:
        item.update(changes.get(item.get("agentId", item["communityId"]), {}))
    return graph


_GOODBYE = ("lifecycle", "goodbye", None, ())
_SALES = ("direct", "sam", "sales", ())

# Each example: the graph, the selected agent, and per offered handover its path, target agent,
# community and the communities that Routing reaches from there.
EXAMPLES = {
    "every kind of handover": (
        _graph(),
        "ana",
        {
            ("peer", "ben", "billing", ()),
            _SALES,
            ("routing", "routing", None, ("travel",)),
            _GOODBYE,
        },
    ),
    "no colleague and no connection": (
        _graph(),
        "tia",
        {("routing", "routing", None, ("billing", "sales")), _GOODBYE},
    ),
    "community that isn't routable": (
        _graph(),
        "lee",
        {("routing", "routing", None, ("billing", "sales", "travel")), _GOODBYE},
    ),
    "nothing left for Routing": (
        _graph(travel={"routable": False}),
        "ben",
        {("peer", "ana", "billing", ()), _SALES, _GOODBYE},
    ),
    "entry agent in another community": (
        _graph(sales={"entryAgentId": "tia"}),
        "ben",
        {
            ("peer", "ana", "billing", ()),
            ("routing", "routing", None, ("travel",)),
            _GOODBYE,
        },
    ),
    "disabled agent": (_graph(), "cleo", set()),
    "disabled community": (_graph(), "cam", set()),
    "routing": (
        _graph(),
        "routing",
        {
            ("routing", "ana", "billing", ()),
            ("routing", "ben", "billing", ()),
            ("routing", "sam", "sales", ()),
            ("routing", "tia", "travel", ()),
            _GOODBYE,
        },
    ),
    "disabled routing": (_graph(routing={"enabled": False}), "routing", set()),
    "welcome": (_graph(), "welcome", set()),
    "goodbye": (_graph(), "goodbye", set()),
}
