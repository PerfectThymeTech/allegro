"""Synthetic conversation records and the runtime's two reads over them."""

from datetime import UTC, datetime, timedelta

from management_app.adapters.record_client import RecordReadError

NOW = datetime(2026, 12, 26, 12, tzinfo=UTC)


def handover(target, result="applied"):
    return {"fromAgentId": "a-hello", "toAgentId": target, "result": result}


def waits(p95):
    """The waiting times of one conversation; a stored one has no p99."""
    timed = {"turns": 3, "estimated": 0, "p50Ms": 900, "p95Ms": p95}
    return {"audible": timed, "reply": None}


def record(number, minutes=5, now=NOW, **values):
    return {
        "id": f"{number:032x}",
        "startedAt": (now - timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z"),
        "channels": ["voice"],
        "status": "ended",
        "revision": {"id": "r13", "number": 13},
        "entryAgentId": "a-hello",
        "currentAgentId": "a-billing",
        "handovers": [handover("a-route"), handover("a-billing")],
        "truncated": False,
        "lengthSeconds": 192.4,
        "outcome": "resolved",
        "toolCalls": [{"toolId": "t-invoice", "arguments": "SECRET"}],
        "latency": waits(1900),
    } | values


class Records:
    """The runtime's two reads over a list: fixed period, newest first, resumable."""

    def __init__(self):
        self.items, self.calls, self.failing, self.incomplete = [], [], set(), set()
        self.during = None

    async def _matching(self, kind, params):
        self.calls.append((kind, dict(params)))
        if self.during is not None:
            await self.during(kind)
        if kind in self.failing:
            raise RecordReadError("http_status_503")
        exact = {
            "channel": lambda item: item["channels"],
            "outcome": lambda item: [item.get("outcome")],
            "recordId": lambda item: [item["id"]],
            "revisionId": lambda item: [item["revision"]["id"]],
            "toolId": lambda item: [tool["toolId"] for tool in item["toolCalls"]],
            "agentId": lambda item: [item["currentAgentId"]],
            "communityId": lambda item: [item.get("firstCommunityId")],
        }
        at = datetime.fromisoformat
        return sorted(
            (
                item
                for item in self.items
                if at(params["from"]) <= at(item["startedAt"]) < at(params["to"])
                and all(params[key] in read(item) for key, read in exact.items() if key in params)
            ),
            key=lambda item: (at(item["startedAt"]), item["id"]),
            reverse=True,
        )

    async def list_records(self, params):
        found = await self._matching("list", params)
        size, start = int(params["pageSize"]), 0
        if token := params.get("continuationToken"):
            start = next(i for i, item in enumerate(found) if item["id"] == token) + 1
        page = found[start : start + size]
        return {
            "items": page,
            "continuationToken": page[-1]["id"] if len(found) > start + size else None,
            "potentiallyIncomplete": "list" in self.incomplete,
        }

    async def aggregates(self, params):
        total = len(await self._matching("number", params))
        return {"totals": {"total": total}, "potentiallyIncomplete": "number" in self.incomplete}

    def of(self, kind):
        return [params for name, params in self.calls if name == kind]


def fixture_conversations(now, revision):
    """Sixty for the browser tests: two shown agents, a running one, then a tool timeout."""
    values = {
        "revision": {"id": revision, "number": 1},
        "entryAgentId": "agent-welcome",
        "currentAgentId": "agent-alpha",
        "handovers": [handover("agent-routing"), handover("agent-alpha")],
        "firstCommunityId": "community-alpha",
        "toolCalls": [],
    }
    rows = [record(n, minutes=2 + n, now=now, **values) for n in range(60)]
    rows[0] |= {"status": "active", "channels": ["text"]}
    rows[0]["latency"] = {"audible": None, "reply": None}
    rows[0].pop("outcome")
    rows[0].pop("lengthSeconds")
    rows[1] |= {
        "outcome": "tool_timeout",
        "latency": waits(2600),
        "currentAgentId": "agent-routing",
        "handovers": [handover("agent-routing")],
        "firstCommunityId": "community-beta",
    }
    return rows
