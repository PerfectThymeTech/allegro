"""Synthetic conversation records and the runtime's reads over them."""

from datetime import UTC, datetime, timedelta

from management_app.adapters.record_client import RecordReadError, RecordsOff

NOW = datetime(2026, 12, 26, 12, tzinfo=UTC)


COUNTERS = {
    "handovers": "handoverCount",
    "toolCalls": "toolCallCount",
    "interruptOffsetsMs": "interruptCount",
    "failedTurns": "failedTurnCount",
    "reopenOffsetsMs": "reopenCount",
}


def handover(target, result="applied", at=0, **values):
    return {
        "fromAgentId": "a-hello",
        "toAgentId": target,
        "communityId": None,
        "result": result,
        "offsetMs": at,
    } | values


def tool_call(outcome="ok", at=0, took=840, tool="t-invoice"):
    return {
        "toolId": tool,
        "actionName": "SECRET",
        "arguments": "SECRET",
        "offsetMs": at,
        "durationMs": took,
        "outcome": outcome,
    }


def waits(p95):
    """The waiting times of one conversation; a stored one has no p99."""
    timed = {"turns": 3, "estimated": 0, "p50Ms": 900, "p95Ms": p95}
    return {"audible": timed, "reply": None}


SUMMARY = {
    "reason": "Invoice charged twice",
    "result": "The second charge is refunded.",
    "nextStep": "The refund arrives in … days.",
    "openQuestion": "Why was it charged twice?",
    "mood": "bad",
}


def record(number, minutes=5, now=NOW, **values):
    """One conversation; its counters count what it holds unless a test sets them."""
    result = {
        "id": f"{number:032x}",
        "startedAt": (now - timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z"),
        "endedAt": (now - timedelta(minutes=minutes, seconds=-192.4)).isoformat(),
        "channels": ["voice"],
        "status": "ended",
        "revision": {"id": "r13", "number": 13},
        "entryAgentId": "a-hello",
        "currentAgentId": "a-billing",
        "handovers": [handover("a-route"), handover("a-billing")],
        "truncated": False,
        "lengthSeconds": 192.4,
        "outcome": "resolved",
        "toolCalls": [tool_call()],
        "interruptOffsetsMs": [],
        "latency": None,
    } | values
    return {name: len(result.get(kind, [])) for kind, name in COUNTERS.items()} | result


class Records:
    """The runtime's reads over a list: fixed period, newest first, resumable."""

    def __init__(self):
        self.items, self.calls, self.failing, self.incomplete = [], [], set(), set()
        self.during, self.off = None, set()
        # Whether each read of rows or of one record asked for the summaries.
        self.asked = []

    def _sent(self, item, summaries):
        """Like the runtime, send a summary only if the read asked for it."""
        return item if summaries else {key: item[key] for key in item if key != "summary"}

    async def _matching(self, kind, params):
        self.calls.append((kind, dict(params)))
        if self.during is not None:
            await self.during(kind)
        if kind in self.off:
            raise RecordsOff("records_off")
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

    async def list_records(self, params, *, summaries=False):
        self.asked.append(summaries)
        found = await self._matching("list", params)
        size, start = int(params["pageSize"]), 0
        if token := params.get("continuationToken"):
            start = next(i for i, item in enumerate(found) if item["id"] == token) + 1
        page = found[start : start + size]
        return {
            "items": [self._sent(item, summaries) for item in page],
            "continuationToken": page[-1]["id"] if len(found) > start + size else None,
            "potentiallyIncomplete": "list" in self.incomplete,
        }

    async def aggregates(self, params):
        total = len(await self._matching("number", params))
        return {"totals": {"total": total}, "potentiallyIncomplete": "number" in self.incomplete}

    async def detail(self, key, *, summaries=False):
        self.asked.append(summaries)
        self.calls.append(("detail", key))
        if self.during is not None:
            await self.during("detail")
        if "detail" in self.failing:
            raise RecordReadError("records_unavailable")
        for item in self.items:
            if item["id"] == key:
                return self._sent(item, summaries)
        raise RecordReadError("record_not_found")

    def of(self, kind):
        return [params for name, params in self.calls if name == kind]


def fixture_conversations(now, revision):
    """Sixty for the browser tests: a running one, a tool timeout, and one with four values."""
    values = {
        "revision": {"id": revision, "number": 1},
        "entryAgentId": "agent-welcome",
        "currentAgentId": "agent-alpha",
        "handovers": [handover("agent-routing"), handover("agent-alpha")],
        "firstCommunityId": "community-alpha",
        "toolCalls": [],
        "latency": waits(1900),
    }
    rows = [record(n, minutes=2 + n, now=now, **values) for n in range(60)]
    rows[0] |= {"status": "active", "channels": ["text"]}
    rows[0]["latency"] = {"audible": None, "reply": None}
    rows[0].pop("outcome")
    rows[0].pop("lengthSeconds")
    rows[1] |= {
        "voice": "nuri",
        "summary": SUMMARY | {"result": "The <b>second</b> charge is refunded."},
        "outcome": "tool_timeout",
        "latency": waits(2600),
        "currentAgentId": "agent-routing",
        "handovers": [
            handover("agent-routing", at=4000, fromAgentId="agent-welcome"),
            handover("agent-alpha", "refused", at=9000, fromAgentId="agent-routing"),
        ],
        "firstCommunityId": "community-beta",
        "toolCalls": [tool_call("timeout", at=11000, took=8000)],
        "interruptOffsetsMs": [6000],
    }
    rows[1] |= {"handoverCount": 2, "toolCallCount": 1, "interruptCount": 1}
    rows[40] |= {
        "latency": {"audible": {"p50Ms": 840, "p95Ms": 1520}},
        "interruptOffsetsMs": [5000, 7000, 9000],
        "toolCalls": [tool_call(at=12000), tool_call(at=15000)],
    }
    rows[40] |= {"toolCallCount": 2, "interruptCount": 3}
    # A call that went on by text.
    rows[5]["linkedId"], rows[0]["linkedId"] = rows[0]["id"], rows[5]["id"]
    return rows
