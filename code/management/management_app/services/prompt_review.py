"""Ask for a review of one agent's prompt, with the texts that the agent gets at runtime.

The runtime asks the model, with the limits and places of `services/judging.py`. The texts come from
the open draft. Nothing of them or of the review is stored or logged here.
"""

import asyncio
from collections.abc import Mapping
from textwrap import indent
from typing import Any, Final

from management_app.adapters.judge_client import JudgeClient, JudgeFailed
from management_app.models.evaluation import EvaluationRefused
from management_app.services.agent_tools import is_on
from management_app.services.default_prompts import layers
from management_app.services.evaluation import Actor
from management_app.services.handover_rows import handover_rows
from management_app.services.judging import Judging
from management_app.services.secret_detection import SecretDetector

# From the click to the answer, also for the wait for a place. The page has 30 seconds.
REVIEW_SECONDS: Final = 28
KEYS: Final = ("important", "title", "reason", "field", "passage", "newText")
# What the runtime tells an agent, as in `caller_runtime/services/handover_rules.py`.
GOODBYE_DESCRIPTION: Final = "Published-policy goodbye"
FALLBACK: Final = " Choose this agent when no other agent of this community fits better."
WAY_BACK: Final = (
    " Also choose this agent for a request that you can't handle and that fits no other handover."
)


def _line(name: str, text: str) -> str:
    return f"- {name}: {text.strip()}" if text.strip() else f"- {name}"


def _agent(agent: Mapping[str, Any], end: str = "") -> str:
    return _line(agent["name"], (agent.get("description") or "") + end)


def _handovers(graph: Mapping[str, Any], source: Mapping[str, Any]) -> list[str]:
    """What the agent chooses by, for each handover that the runtime offers it."""
    agents = {agent["agentId"]: agent for agent in graph["agents"]}
    communities = {community["communityId"]: community for community in graph["communities"]}
    chooses = source["role"] == "routing"

    def community(identifier: str) -> str:
        reached = communities[identifier]
        entry = reached["entryAgentId"]
        team = [
            agent
            for agent in graph["agents"]
            if agent["communityId"] == identifier and agent["enabled"]
        ]
        end = FALLBACK if chooses and len(team) > 1 else ""
        lines = [_agent(agent, end if agent["agentId"] == entry else "") for agent in team]
        if not chooses:
            lines.insert(0, "Entry agent: " + agents[entry]["name"])
        name = _line(reached["name"], reached["routingDescription"])
        return name + "\n" + indent("\n".join(lines), "  ")

    def told(row: Mapping[str, Any]) -> str:
        if row["kind"] == "lifecycle":
            return _line(row["name"], GOODBYE_DESCRIPTION)
        if row["kind"] == "peer":
            back = row["agentId"] == communities[row["communityId"]]["entryAgentId"]
            return _agent(agents[row["agentId"]], WAY_BACK if back else "")
        if row["communityId"]:
            return community(row["communityId"])
        how = 'Reaches these communities. The agent names one, or answers "not sure".'
        reached = "\n".join(map(community, row["reaches"]))
        return _line(row["name"], how) + "\n" + indent(reached, "  ")

    return [told(row) for row in handover_rows(graph, source["agentId"]) if row["offered"]]


def _tools(graph: Mapping[str, Any], source: Mapping[str, Any]) -> list[str]:
    tools = {tool["toolId"]: tool for tool in graph["tools"]}
    connections = {item["connectionId"]: item for item in graph["mcpConnections"]}
    return [
        _line(tool["name"], f"{tool['description']} Actions: {', '.join(actions)}")
        for grant in source["capabilityAssignments"]
        if (tool := tools.get(grant["toolId"]))
        and (actions := grant["permittedActionNames"])
        and is_on(tool, connections.get(tool["mcpConnectionId"]))
    ]


def review_request(
    graph: Mapping[str, Any], settings: Mapping[str, Any] | None, agent_id: str
) -> dict[str, Any]:
    """The prompt and the description with everything around them, by the names the editor sees."""
    source = next(agent for agent in graph["agents"] if agent["agentId"] == agent_id)
    context = {}
    for mode, name in (("speech", "voice"), ("text", "text")):
        parts = layers(settings, source, mode)
        context["Platform rules for " + name] = parts["platformRules"]
        context["Global prompt for " + name] = parts["globalPrompt"]
        context[name.capitalize() + " addition"] = parts["addition"]
    context |= {
        "Name of the agent": source["name"],
        "Handovers": "\n".join(_handovers(graph, source)) or "none",
        "Tools": "\n".join(_tools(graph, source)) or "none",
        "Other agents": "\n".join(_agent(item) for item in graph["agents"] if item is not source),
    }
    return {
        "prompt": source["prompt"],
        "description": source.get("description") or "",
        "context": [
            {"label": label, "text": text} for label, text in context.items() if text.strip()
        ],
    }


class PromptReviews:
    def __init__(self, judging: Judging, client: JudgeClient, detector: SecretDetector) -> None:
        self._judging, self._client, self._detector = judging, client, detector
        self._running: dict[str, asyncio.Task[dict[str, Any]]] = {}

    async def review(
        self,
        actor: Actor,
        page: str,
        graph: Mapping[str, Any],
        settings: Mapping[str, Any] | None,
        agent_id: str,
    ) -> dict[str, Any] | None:
        """The review, None after `cancel`, or `EvaluationRefused` or `JudgeFailed`."""
        self._judging.require_editor(actor)
        request = review_request(graph, settings, agent_id)
        texts = {"Agent prompt": request["prompt"], "Handover description": request["description"]}
        texts |= {item["label"]: item["text"] for item in request["context"]}
        found = [label for label, text in texts.items() if self.has_secret(text)]
        if found:
            raise EvaluationRefused("invalid", tuple((label, "secret") for label in found))
        self._judging.count_try(actor)
        self.cancel(page)
        task = self._running[page] = asyncio.create_task(self._ask(request))
        try:
            await asyncio.wait({task})
            return None if task.cancelled() else task.result()
        finally:
            task.cancel()
            if self._running.get(page) is task:
                del self._running[page]

    def has_secret(self, text: str) -> bool:
        return bool(self._detector.text(text, ""))

    def cancel(self, page: str) -> None:
        if task := self._running.get(page):
            task.cancel()

    async def _ask(self, request: dict[str, Any]) -> dict[str, Any]:
        try:
            async with asyncio.timeout(REVIEW_SECONDS), self._judging.places.taken(trying=True):
                answer = await self._client.prompt_review(request)
        except TimeoutError:
            raise EvaluationRefused("time_limit") from None
        try:
            suggestions = [{key: item[key] for key in KEYS} for item in answer["suggestions"]]
            return {"summary": answer["summary"], "suggestions": suggestions}
        except KeyError, TypeError:
            raise JudgeFailed("unusable_answer") from None
