"""One conversation of a simulated caller with the agents, from the greeting to its ending.

It knows no page, no run and no storage: whoever starts it says how to reach them.
"""

import asyncio
from collections.abc import Awaitable, Callable, Iterable, Set
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from functools import partial
from typing import Any, Literal, Protocol, Self

from management_app.adapters.judge_client import WAITING, JudgeClient, JudgeFailed
from management_app.models.evaluation import Caller, EvaluationRefused
from management_app.models.evaluation_runs import CallerEnding, CallerTurn
from management_app.services.evaluation_talk import (
    Ended,
    Said,
    Talk,
    Talks,
    Waits,
    pause_seconds,
)


class KeepMessage(Protocol):
    def __call__(
        self, turn: int, speaker: Literal["caller", "agent"], agent: str | None, text: str
    ) -> Awaitable[None]: ...


@dataclass(frozen=True, slots=True)
class Agents:
    names: dict[str, str]
    welcome: str
    closing: frozenset[str]

    @classmethod
    def of(cls, agents: Iterable[tuple[str, str, str]]) -> Self:
        """From the ID, name and role of each agent."""
        found = list(agents)
        return cls(
            names={identifier: name for identifier, name, _ in found},
            welcome=next(identifier for identifier, _, role in found if role == "welcome"),
            closing=frozenset(identifier for identifier, _, role in found if role == "goodbye"),
        )


async def read_agents(
    read_revision: Callable[[str], Awaitable[dict[str, Any] | None]], revision_id: str
) -> Agents:
    try:
        revision = await read_revision(revision_id)
    except Exception:
        raise EvaluationRefused("unavailable") from None
    if revision is None:
        raise EvaluationRefused("unavailable")
    agents = revision["agents"]
    return Agents.of((agent["agentId"], agent["name"], agent["role"]) for agent in agents)


async def ask_caller(
    client: JudgeClient,
    place: Callable[[], AbstractAsyncContextManager[None]],
    talk: Talk,
    request: dict[str, Any],
    go_on: Callable[[], Awaitable[None]],
) -> CallerTurn:
    """The caller's next message, asked for with a place at the model."""
    async with place():
        # The conversation can be over since it began to wait for the place.
        await go_on()
        return await client.caller_turn(
            request,
            actor_id=talk.permit.actor_id,
            conversation_id=talk.conversation or "",
        )


async def available[Found](operation: Callable[[], Awaitable[Found]]) -> Found | None:
    """The answer of the storage, or None while it doesn't answer."""
    try:
        return await operation()
    except EvaluationRefused as refusal:
        if refusal.code != "unavailable":
            raise
        return None


async def patiently[Found](talk: Talk, operation: Callable[[], Awaitable[Found | None]]) -> Found:
    """Try again until there is an answer or the time of the conversation is over."""
    try:
        async with asyncio.timeout(max(talk.left, 0)):
            for pause in pause_seconds():
                found = await operation()
                if found is not None:
                    return found
                await asyncio.sleep(pause)
    except TimeoutError:
        pass
    raise Ended("failed", "time_limit")


async def store_patiently[Found](talk: Talk, store: Callable[[], Awaitable[Found]]) -> Found:
    """Store a message; `not_stored` when the time was over before the storage had it."""
    try:
        return await patiently(talk, partial(available, store))
    except Ended as end:
        if end.reason == "time_limit":
            raise Ended("failed", "not_stored") from None
        raise


def _messages(answer: list[Said]) -> list[tuple[str | None, str]]:
    """One message for each agent that spoke, in order; a handover starts the next one."""
    spoken: list[tuple[str | None, list[Said]]] = []
    for said in answer:
        if not spoken or spoken[-1][0] != said.agent:
            spoken.append((said.agent, []))
        spoken[-1][1].append(said)
    found = []
    for agent, parts in spoken:
        texts: dict[str, str] = {}
        for said in parts:
            texts[said.message] = texts.get(said.message, "") + said.text
        if text := "\n".join(filter(None, map(str.strip, texts.values()))):
            found.append((agent, text))
    return found


async def converse(
    caller: Caller,
    talk: Talk,
    talks: Talks,
    *,
    ask: Callable[[dict[str, Any], Callable[[], Awaitable[None]]], Awaitable[CallerTurn]],
    keep: KeepMessage,
    go_on: Callable[[], Awaitable[None]],
    closing: Set[str],
) -> CallerEnding:
    """Hold the conversation; `Waits` when it couldn't begin, `Ended` when it can't go on."""
    transcript: list[dict[str, str]] = []

    async def hear(turn: int, answer: list[Said]) -> bool:
        """Keep the agents' messages; True when one of them says goodbye."""
        messages = _messages(answer)
        if not messages:
            raise Ended("failed", "conversation_broke")
        for agent, text in messages:
            transcript.append({"speaker": "agent", "text": text})
            await keep(turn, "agent", agent, text)
        return any(agent in closing for agent, _ in messages)

    async def next_message() -> CallerTurn | None:
        try:
            return await ask(
                {
                    "instructions": caller.instructions,
                    "mood": caller.persona.mood,
                    "language": caller.persona.language_accent,
                    "transcript": transcript,
                },
                go_on,
            )
        except JudgeFailed as failure:
            if failure.code in WAITING:
                return None
            raise Ended("failed", "caller_failed") from None

    await go_on()
    greeting = await talks.attempt(talk, None)
    if greeting is None:
        raise Waits
    over, turn = await hear(0, greeting), 0
    while not over:
        turn += 1
        said = await patiently(talk, next_message)
        text = said.message.strip()
        if said.next != "go_on":
            if text:
                await keep(turn, "caller", None, text)
            return said.next
        # The caller was asked once more, so a goal that it just reached wins over the limit.
        if turn > caller.limits.turns:
            return "turn_limit"
        transcript.append({"speaker": "caller", "text": text})
        await keep(turn, "caller", None, text)

        async def send(text: str = text) -> list[Said] | None:
            # Also after a pause, because the run can be over since the last attempt.
            await go_on()
            return await talks.attempt(talk, text)

        over = await hear(turn, await patiently(talk, send))
    return "ended_by_agents"
