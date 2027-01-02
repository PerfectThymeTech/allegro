"""The review of a prompt: the texts the model gets, and the limits of the request."""

import asyncio
import copy
import json
import logging
import runpy
from pathlib import Path

import httpx
import pytest

from management_app.adapters.judge_client import JudgeFailed
from management_app.models.evaluation import EvaluationRefused
from management_app.services import default_prompts
from management_app.services.prompt_review import (
    FALLBACK,
    GOODBYE_DESCRIPTION,
    WAY_BACK,
    PromptReviews,
    review_request,
)
from management_app.services.secret_detection import SecretDetector
from tests.integration.test_evaluation_runs import EDITOR, TESTER, play, refused
from tests.integration.test_judging import BUSY, UNUSABLE, Bench, refusal

CONTRACTS = Path(__file__).parents[3] / "contracts"
EXAMPLES = runpy.run_path(str(CONTRACTS / "handover_vectors.py"))["EXAMPLES"]
POLICY = json.loads((CONTRACTS / "secret-detection-policy.json").read_text())
MARK = "made-up private words"
SECRET = "Password" + "=" + "made-up-hunter-22"  # pragma: allowlist secret
REVIEW = {
    "summary": "One thing is missing.",
    "suggestions": [
        {
            "important": True,
            "title": "No rule for missing facts",
            "reason": "The agent would make up a price.",
            "field": "prompt",
            "passage": "Help.",
            "newText": "Help. Never guess a price.",
        }
    ],
}


def drafted(name="every kind of handover", **agent):
    """A graph of the shared examples and its agent, with other texts for this agent."""
    graph, agent_id, expected = copy.deepcopy(EXAMPLES[name])
    graph |= {"tools": [], "mcpConnections": []}
    source = next(item for item in graph["agents"] if item["agentId"] == agent_id)
    source.update(agent)
    return graph, agent_id, expected


def sent(graph, agent_id, settings=None):
    request = review_request(graph, settings, agent_id)
    return request, {item["label"]: item["text"] for item in request["context"]}


def with_tool(graph, agent_id, *, tool=True, connection=True):
    graph["tools"] = [
        {
            "toolId": "cards",
            "name": "Card help",
            "description": "Finds cards.",
            "enabled": tool,
            "mcpConnectionId": "link",
        }
    ]
    graph["mcpConnections"] = [{"connectionId": "link", "enabled": connection}]
    source = next(item for item in graph["agents"] if item["agentId"] == agent_id)
    source["capabilityAssignments"] = [
        {"toolId": "cards", "permittedActionNames": ["find", "list"]},
        {"toolId": "gone", "permittedActionNames": ["find"]},
    ]


def test_an_agent_with_everything_is_sent_with_all_its_texts():
    settings = {
        "voicePlatformRules": "Voice rules.",
        "textPlatformRules": "Text rules.",
        "voiceGlobalPrompt": "Be kind on the phone.",
        "textGlobalPrompt": "Be kind in writing.",
    }
    graph, agent_id, _ = drafted(
        prompt="Help.", description="Invoices", voiceAddition="Slowly.", textAddition="Short."
    )
    with_tool(graph, agent_id)
    request, context = sent(graph, agent_id, settings)
    assert (request["prompt"], request["description"]) == ("Help.", "Invoices")
    agent = next(item for item in graph["agents"] if item["agentId"] == agent_id)
    rules = {
        mode: default_prompts.layers(settings, agent, mode)["platformRules"]
        for mode in ("speech", "text")
    }
    others = context.pop("Other agents")
    handovers = context.pop("Handovers")
    assert list(context.items()) == [
        ("Platform rules for voice", rules["speech"]),
        ("Global prompt for voice", "Be kind on the phone."),
        ("Voice addition", "Slowly."),
        ("Platform rules for text", rules["text"]),
        ("Global prompt for text", "Be kind in writing."),
        ("Text addition", "Short."),
        ("Name of the agent", "Ana"),
        ("Tools", "- Card help: Finds cards. Actions: find, list"),
    ]
    assert "- Ben" in handovers and "- Ben" in others and "- Ana" not in others


def test_an_agent_without_anything_says_none_and_leaves_empty_texts_out():
    graph, _, _ = drafted()
    request, context = sent(graph, "goodbye", {"voiceGlobalPrompt": "", "textGlobalPrompt": " "})
    assert request["description"] == ""
    assert context["Handovers"] == context["Tools"] == "none"
    assert not [label for label in context if "Global" in label or "addition" in label]


@pytest.mark.parametrize("off", ["tool", "connection"])
def test_a_tool_that_is_off_is_not_named(off):
    graph, agent_id, _ = drafted()
    with_tool(graph, agent_id, **{off: False})
    assert sent(graph, agent_id)[1]["Tools"] == "none"


def tree(text):
    """The names of a handover list, each with the names below it."""
    found = {}
    for line in text.splitlines():
        name = line.strip().removeprefix("- ").split(":")[0]
        if line.startswith("- "):
            below = found[name] = set()
        elif line.startswith("  - "):
            below.add(name)
    return found


@pytest.mark.parametrize("name", EXAMPLES)
def test_the_handovers_are_exactly_the_offered_ones(name):
    graph, agent_id, expected = drafted(name)
    listed = tree(sent(graph, agent_id)[1]["Handovers"])
    offered = {}
    for path, target, community, reaches in expected:
        if agent_id == "routing" and community:
            offered.setdefault(community.title(), set()).add(target.title())
        elif path == "direct":
            offered[community.title()] = {"Sam"}
        else:
            offered[target.title()] = {item.title() for item in reaches}
    assert listed == offered


def test_each_handover_says_what_an_ordinary_agent_chooses_by():
    graph, agent_id, _ = drafted("way back without an arrow")
    for item in graph["agents"]:
        item["description"] = f"Does {item['name']}."
    lines = [
        "- Ana: Does Ana." + WAY_BACK,
        "- Sales: Synthetic routing for sales",
        "  Entry agent: Sam",
        "  - Sam: Does Sam.",
        '- Routing: Reaches these communities. The agent names one, or answers "not sure".',
        "  - Travel: Synthetic routing for travel",
        "    Entry agent: Tia",
        "    - Tia: Does Tia.",
        "- Goodbye: " + GOODBYE_DESCRIPTION,
    ]
    assert sent(graph, agent_id)[1]["Handovers"].splitlines() == lines


def test_routing_chooses_an_agent_of_a_community():
    graph, agent_id, _ = drafted("routing")
    for item in graph["agents"]:
        item["description"] = "" if item["name"] == "Ben" else f"Does {item['name']}."
    lines = [
        "- Billing: Synthetic routing for billing",
        "  - Ana: Does Ana." + FALLBACK,
        "  - Ben",
        "- Sales: Synthetic routing for sales",
        "  - Sam: Does Sam.",
        "- Travel: Synthetic routing for travel",
        "  - Tia: Does Tia.",
        "- Goodbye: " + GOODBYE_DESCRIPTION,
    ]
    assert sent(graph, agent_id)[1]["Handovers"].splitlines() == lines


def test_a_long_description_is_sent_whole():
    graph, agent_id, _ = drafted()
    long = "x" * 1024
    next(item for item in graph["agents"] if item["agentId"] == "ben")["description"] = long
    context = sent(graph, agent_id)[1]
    assert f"- Ben: {long}" in context["Handovers"] and f"- Ben: {long}" in context["Other agents"]


class Desk(Bench):
    """A stand-in for the runtime behind the real client."""

    def __init__(self):
        super().__init__()
        self.service = PromptReviews(
            self.judging, self.parts[1], SecretDetector(POLICY, frozenset())
        )
        self.graph, self.agent_id, _ = drafted(prompt="Help. " + MARK)

    async def judge(self, request):
        assert str(request.url).endswith("/v1/evaluation/prompt-review")
        self.asked.append(
            (json.loads(request.content), json.loads(request.headers["X-Caller-Permit"]))
        )
        self.busy += 1
        self.seen()
        try:
            await asyncio.sleep(self.pause)
        finally:
            self.busy -= 1
        reply = self.replies.pop(0) if self.replies else REVIEW
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, httpx.Response) else httpx.Response(200, json=reply)

    def review(self, actor=EDITOR, settings=None, page="page"):
        return self.service.review(actor, page, self.graph, settings, self.agent_id)

    async def started(self):
        asked = asyncio.Event()
        self.seen = asked.set
        task = asyncio.create_task(self.review())
        await asked.wait()
        return task


def test_the_draft_is_sent_once_as_it_is_now():
    async def scenario():
        desk = Desk()
        assert await desk.review() == REVIEW
        agent = next(item for item in desk.graph["agents"] if item["agentId"] == desk.agent_id)
        agent["prompt"] = "Changed and not saved."
        await desk.review()
        assert [body["prompt"] for body, _ in desk.asked] == [
            "Help. " + MARK,
            "Changed and not saved.",
        ]

    play(scenario)


@pytest.mark.parametrize(
    ("place", "label"),
    [
        ({"prompt": SECRET}, "Agent prompt"),
        ({"description": SECRET}, "Handover description"),
        ({"voiceAddition": SECRET}, "Voice addition"),
        ({"name": SECRET}, "Name of the agent"),
        ("settings", "Global prompt for text"),
        ("tool", "Tools"),
        ("handover", "Handovers"),
        ("other", "Other agents"),
    ],
)
def test_a_secret_in_any_text_sends_nothing_and_names_only_the_label(place, label):
    async def scenario():
        desk, settings = Desk(), None
        agents = {item["agentId"]: item for item in desk.graph["agents"]}
        if isinstance(place, dict):
            agents[desk.agent_id].update(place)
        elif place == "settings":
            settings = {"textGlobalPrompt": SECRET}
        elif place == "tool":
            with_tool(desk.graph, desk.agent_id)
            desk.graph["tools"][0]["description"] = SECRET
        elif place == "handover":
            for community in desk.graph["communities"]:
                community["routingDescription"] = SECRET
        else:
            # An agent that this one can't hand over to, so only the last list names it.
            agents["lee"]["description"] = SECRET
        with pytest.raises(EvaluationRefused, match="^invalid$") as error:
            await desk.review(settings=settings)
        assert error.value.problems == ((label, "secret"),) and desk.asked == []

    play(scenario)


def test_only_an_editor_can_ask():
    async def scenario():
        desk = Desk()
        await refused(desk.review(TESTER), "forbidden")
        assert desk.asked == []

    play(scenario)


def test_the_tries_are_shared_with_the_judges():
    async def scenario():
        desk = Desk()
        for _ in range(9):
            desk.judging.count_try(EDITOR)
        await desk.review()
        await refused(desk.review(), "limit_reached")
        assert len(desk.asked) == 1

    play(scenario)


@pytest.mark.parametrize("waiting", [True, False])
def test_it_ends_after_28_seconds_also_while_it_waits(waiting):
    async def scenario():
        desk, clock = Desk(), asyncio.get_running_loop()
        desk.pause = 40
        began = clock.time()
        if waiting:
            places = desk.judging.places
            async with places.taken(trying=True), places.taken(trying=True):
                await refused(desk.review(), "time_limit")
        else:
            await refused(desk.review(), "time_limit")
        assert clock.time() - began <= 28.1 and len(desk.asked) == (not waiting)
        desk.pause = 2
        assert await desk.review() == REVIEW

    play(scenario)


@pytest.mark.parametrize(
    ("reply", "code"),
    [
        (refusal(400, "invalid_request"), "refused"),
        (refusal(401, "unauthorized"), "refused"),
        (refusal(403, "invalid_permit"), "refused"),
        (refusal(413, "too_long"), "too_long"),
        (UNUSABLE, "unusable_answer"),
        (BUSY, "capacity_unavailable"),
        (refusal(503, "upstream_unavailable"), "upstream_unavailable"),
        (httpx.Response(404), "upstream_unavailable"),
        (httpx.ConnectError(MARK), "upstream_unavailable"),
        (httpx.Response(200, json=["no review"]), "unusable_answer"),
        (httpx.Response(200, json={"summary": "x", "suggestions": [{}]}), "unusable_answer"),
    ],
)
def test_a_refusal_is_told_after_one_request(reply, code):
    async def scenario():
        desk = Desk()
        desk.replies = [reply]
        with pytest.raises(JudgeFailed) as error:
            await desk.review()
        assert error.value.code == code and len(desk.asked) == 1

    play(scenario)


def test_cancel_ends_the_request_and_frees_the_place():
    async def scenario():
        desk, clock = Desk(), asyncio.get_running_loop()
        began = clock.time()
        running = await desk.started()
        desk.service.cancel("another page")
        assert not running.done()
        desk.service.cancel("page")
        assert await running is None and desk.busy == 0
        places = desk.judging.places
        async with places.taken(trying=True), places.taken(trying=True):
            pass
        assert clock.time() - began < desk.pause
        desk.service.cancel("page")

    play(scenario)


def test_no_text_gets_into_a_log_or_a_record(caplog):
    async def scenario():
        desk = Desk()
        desk.replies = [REVIEW, httpx.ConnectError(MARK)]
        records = copy.deepcopy(desk.records.documents)
        await desk.review()
        with pytest.raises(JudgeFailed):
            await desk.review()
        running = await desk.started()
        desk.service.cancel("page")
        await running
        assert desk.records.documents == records

    with caplog.at_level(logging.DEBUG):
        play(scenario)
    assert MARK not in caplog.text and "missing facts" not in caplog.text
