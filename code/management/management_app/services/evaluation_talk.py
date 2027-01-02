"""What every evaluation conversation shares: its technical caller, its permit and one turn.

Dataset runs and simulated callers hold their conversations with it. It knows neither runs nor
their storage.
"""

import asyncio
import math
import secrets
from collections import deque
from collections.abc import AsyncGenerator, Awaitable, Callable, Iterator
from contextlib import aclosing
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Final, Literal, Protocol

import httpx
from azure.core.exceptions import AzureError

from management_app.adapters.backend_connection import correlation_for
from management_app.adapters.text_relay import TURN_SECONDS as TURN_LIMIT
from management_app.adapters.text_relay import TurnFailure
from management_app.models.evaluation_runs import ITEM_TIME, RUNNING_ITEMS, TryReason
from management_app.models.test_session import NamedRevision, RecordingRequest, StartPermit

if TYPE_CHECKING:
    from management_app.services.agent_sound import AgentSound

# One technical caller per conversation: the runtime allows each caller one at a time.
CALLERS: Final = tuple(f"evaluation-{number}" for number in range(1, RUNNING_ITEMS + 1))
# One for the simulated side of each call at the same time. A try has the first one, because it
# takes two places like the first call of a run.
VOICE_CALLERS: Final = ("evaluation-voice-caller", "evaluation-voice-caller-2")
LONGEST_PAUSE: Final = 60
# How long a page or a call waits to learn whether recording is possible.
STATUS_LIMIT: Final = 3
# Longer than any item takes, so a running item this old was left behind by another instance.
ABANDONED_TIME: Final = timedelta(minutes=12)


def pause_seconds() -> Iterator[int]:
    """5, 10, 20, 40 and then always 60 seconds."""
    seconds = 5
    while True:
        yield seconds
        seconds = min(seconds * 2, LONGEST_PAUSE)


class Places:
    """The technical callers that hold no conversation, the one that is free the longest first."""

    def __init__(self) -> None:
        self._free = deque(CALLERS)

    def take(self) -> str | None:
        return self._free.popleft() if self._free else None

    def give_back(self, caller: str) -> None:
        self._free.append(caller)


class SendTurn(Protocol):
    """`send_turn` of the text client, bound to the runtime."""

    def __call__(
        self,
        text: str | None,
        *,
        conversation_id: str | None,
        permit: StartPermit,
        correlation_id: str,
    ) -> AsyncGenerator[tuple[str, dict[str, Any]]]: ...


class Waits(Exception):
    """The conversation can't start now, because the runtime is full or out of reach."""


class Ended(Exception):
    """The conversation can't go on."""

    def __init__(
        self,
        state: Literal["failed", "cancelled"],
        reason: TryReason | None = None,
        *,
        before_words: bool = False,
    ) -> None:
        super().__init__(state)
        self.state, self.reason = state, reason
        # Only the simulated caller's side failed, before either side was heard.
        self.before_words = before_words


@dataclass(slots=True)
class Talk:
    """What the app knows about a running conversation."""

    permit: StartPermit
    caller: str = VOICE_CALLERS[0]
    time: timedelta = ITEM_TIME
    conversation: str | None = None
    # When the runtime accepted the greeting, and the time of the loop when the talk must end.
    opened_at: datetime | None = None
    deadline: float = math.inf
    # The agent that answers after a handover. The Welcome agent answers first.
    agent: str | None = None
    # What the agent said in a call that a judge listens to.
    sound: AgentSound | None = None
    # The recording of this call, if its starter chose one and the runtime makes it.
    recording: str | None = None
    # The times to the answers of a call that is over, and its turns without one.
    timed: dict[str, Any] = field(default_factory=dict)

    @property
    def left(self) -> float:
        return self.deadline - asyncio.get_running_loop().time()


@dataclass(frozen=True, slots=True, repr=False)
class Said:
    """A piece of an answer, with the agent that wrote it."""

    message: str
    agent: str | None
    text: str


def texts_of(answer: list[Said]) -> list[str]:
    """The text of each message in an answer."""
    texts: dict[str, list[str]] = {}
    for said in answer:
        texts.setdefault(said.message, []).append(said.text)
    return ["".join(parts) for parts in texts.values()]


def _can_wait(error: Exception, talk: Talk) -> bool:
    """Whether the runtime was full or out of reach, so it hasn't begun to work on the turn."""
    if isinstance(
        error, httpx.ConnectError | httpx.ConnectTimeout | httpx.PoolTimeout | AzureError
    ):
        return True
    if not isinstance(error, TurnFailure):
        return False
    if talk.opened_at is not None:
        return error.reason in {"capacity_unavailable", "manager_busy"}
    # The runtime's own `internal_error` is a 500, so with a 503 the answer came from the gateway.
    return error.code in {"capacity_unavailable", "upstream_unavailable"} or (
        error.status == 503 and error.code == "internal_error"
    )


def recording_possible(
    fetch_status: Callable[[], Awaitable[dict[str, Any]]] | None,
    now: Callable[[], datetime],
    *,
    fresh_seconds: float,
    skew_seconds: float,
) -> Callable[[], Awaitable[bool]]:
    """Whether the calls of simulated callers can be recorded now; any doubt means no.

    Without a storage for recordings there is no `fetch_status`.
    """

    async def possible() -> bool:
        if fetch_status is None:
            return False
        try:
            async with asyncio.timeout(STATUS_LIMIT):
                voice = (await fetch_status())["voice"]
            age = (now() - datetime.fromisoformat(voice["checkedAt"])).total_seconds()
            return (
                voice["testRecordingAvailable"] is True
                and voice["simulatedRecordingAvailable"] is True
                and -skew_seconds <= age < fresh_seconds
            )
        except Exception:
            return False

    return possible


class Talks:
    """Opens conversations with the runtime and sends their turns."""

    def __init__(
        self,
        send: SendTurn,
        clock: Callable[[], datetime],
        *,
        issuer: str,
        audience: str,
        tenant_id: str,
    ) -> None:
        self._send, self._clock = send, clock
        self._issuer, self._audience, self._tenant_id = issuer, audience, tenant_id

    def permit(
        self,
        caller: str,
        origin: Literal["quality_run", "simulated_caller"],
        revision: NamedRevision | None = None,
        *,
        mode: Literal["text", "speech"] = "text",
        described: str | None = None,
        recording: RecordingRequest | None = None,
    ) -> StartPermit:
        """The permit of one conversation; `TurnPermits` makes a fresh one for every turn.

        Without a `revision` the conversation uses the live one. `described` is the hash of what
        the runtime learns about a caller that it speaks for.
        """
        named: dict[str, Any] = {} if revision is None else {"revision": revision}
        if described is not None:
            named["callerSha256"] = described
        if recording is not None:
            named["recording"] = recording
        now = self._clock()
        return StartPermit(
            iss=self._issuer,
            aud=self._audience,
            iat=int(now.timestamp()),
            exp=int(now.timestamp()) + 30,
            issuedAt=now,
            admissionStartedAt=now,
            admissionDeadlineUtc=now + timedelta(seconds=10),
            tenantId=self._tenant_id,
            actorId=caller,
            mode=mode,
            managementSessionDigest=secrets.token_hex(32),
            requestId="evaluation-" + secrets.token_hex(8),
            nonce=secrets.token_hex(32),
            authExpiresAt=now + ABANDONED_TIME,
            origin=origin,
            **named,
        )

    async def attempt(self, talk: Talk, text: str | None) -> list[Said] | None:
        """Send a turn once; None when the runtime was full or out of reach."""
        answer: list[Said] = []
        begun = complete = False
        try:
            async with asyncio.timeout(max(min(TURN_LIMIT + 5, talk.left), 0)):
                turn = self._send(
                    text,
                    conversation_id=talk.conversation,
                    permit=talk.permit,
                    correlation_id=correlation_for(talk.permit.request_id),
                )
                async with aclosing(turn):
                    async for kind, data in turn:
                        begun = True
                        if talk.opened_at is None:
                            talk.opened_at = self._clock()
                            now = asyncio.get_running_loop().time()
                            talk.deadline = now + talk.time.total_seconds()
                        if kind == "conversation":
                            if talk.conversation not in {None, data["conversationId"]}:
                                raise ValueError("another_conversation")
                            talk.conversation = data["conversationId"]
                        elif kind == "agent.changed":
                            talk.agent = data["agentId"]
                        elif kind in {"text.delta", "text.completed"}:
                            answer.append(Said(data["messageId"], talk.agent, data["text"]))
                            complete = kind == "text.completed"
            if talk.conversation is None or not complete:
                raise ValueError("incomplete_turn")
        except Exception as error:
            if not begun and _can_wait(error, talk):
                return None
            if talk.left <= 0:
                raise Ended("failed", "time_limit") from None
            if talk.opened_at is None and isinstance(error, TurnFailure):
                raise Ended("failed", "refused") from None
            raise Ended("failed", "conversation_broke") from None
        return answer
