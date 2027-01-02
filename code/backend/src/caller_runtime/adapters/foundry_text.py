"""Foundry Responses API model for text turns, wrapped so the application owns every dispatch.

The adapter gives the Agents SDK a model whose calls go through admission (an attempt is recorded
before the request and settled after), use a managed-identity token, and travel over a bounded
transport: no environment proxies, no retries, identity encoding only and responses capped at
256 KiB. Failures surface as fixed codes; provider text, tokens and request bodies are never logged
or returned.
"""

import asyncio
import hashlib
import json
import logging
import math
import re
from collections.abc import (
    AsyncGenerator,
    AsyncIterator,
    Awaitable,
    Callable,
    Mapping,
    Sequence,
)
from contextlib import aclosing
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, Literal, Protocol, Self, TypeVar, cast
from urllib.parse import urlsplit
from uuid import uuid4

import httpx2
from agents import ModelSettings, set_tracing_disabled
from agents.agent_output import AgentOutputSchemaBase
from agents.handoffs import Handoff
from agents.items import ModelResponse, TResponseInputItem, TResponseStreamEvent
from agents.models.interface import Model, ModelTracing
from agents.models.openai_responses import OpenAIResponsesModel
from agents.tool import FunctionTool, Tool
from azure.core.credentials import AccessToken
from openai import APIStatusError, AsyncOpenAI
from openai.types.responses import Response
from openai.types.responses.response_prompt_param import ResponsePromptParam

from caller_runtime.domain.configuration import instructions_fit
from caller_runtime.domain.conversation import (
    UNCONFIRMED_PREFIX,
    AttemptIntent,
    TestSlot,
    WorkBudget,
    utc,
)
from caller_runtime.observability import Telemetry
from caller_runtime.services.admission import (
    AdmissionError,
    SettlementObserver,
    TestAdmissionService,
)
from caller_runtime.services.model_health import ModelHealth, ModelName
from caller_runtime.settings import REASONING_EFFORT, REASONING_EFFORTS, ReasoningEffort

Reply = TypeVar("Reply")
READINESS_INPUT = "Initialize the published Welcome conversation without invoking actions."
# The provider minimum; a full Welcome reply on a reasoning model can outlast the startup budget.
READINESS_OUTPUT_TOKENS = 16
# A greeting is at most two short sentences; the configured effort (default low) keeps it fast.
GREETING_OUTPUT_TOKENS = 256
# The condensed account of the oldest history entries (feature 007, R11).
CONDENSE_OUTPUT_TOKENS = 2048
# A request still running when its work budget ends is left to finish in the background up to
# this cap, so its outcome is known and the slot can be released; it is never sent again.
MODEL_REQUEST_CAP_SECONDS = 60.0
# After this time without use, a connection isn't used again, since the service may be closing it.
IDLE_CONNECTION_SECONDS = 45.0
# How long the end of a finished answer may take, before its connection is closed instead of reused.
ANSWER_END_SECONDS = 1.0
# How long the next request waits for that end, so that it can use the same connection.
CONNECTION_WAIT_SECONDS = 0.05
# How long a model may take for its first words if the other one can still answer.
FIRST_WORDS_SECONDS = 6.0
# How long the close of a failed request may hold up the next one.
ABANDON_SECONDS = 2.0
# Events after which the provider has finished the request.
# A complete answer without words or a tool call.
WITHOUT_ANSWER = "model_without_answer"
FINISHED_EVENTS = frozenset({"response.completed", "response.incomplete", "response.failed"})
# Codes a model failure diagnostic may carry; anything else is replaced by the failing stage.
FIXED_CODE = re.compile(r"[a-z][a-z0-9_]{0,63}")
# Codes of a request that the runtime cut, since the caller went on or the conversation ended.
CUT_CODES = frozenset(
    {
        "stale_owner",
        "stale_generation",
        "stale_agent_epoch",
        "session_closing",
        "session_expired",
        "terminal",
    }
)
PROVIDER_CODE = re.compile(r"[a-z][a-z0-9_]{0,40}")
# Detached request drains and the ends of answers, held strongly until they finish.
_DRAINS: set[asyncio.Task[None]] = set()


def _answered(response: Response) -> bool:
    # A reasoning model may spend the whole cap on reasoning; the cap still proves an answer.
    return response.status == "completed" or (
        response.status == "incomplete"
        and response.incomplete_details is not None
        and response.incomplete_details.reason == "max_output_tokens"
    )


def _short_line(response: Response) -> str:
    """The words of a greeting or goodbye; empty if they can't be used."""
    text = response.output_text.strip() if response.status == "completed" else ""
    return text if len(text.encode("utf-8")) <= 4096 else ""


class _ModelFailed(PermissionError):
    """A model gave no answer, and nobody heard a part of one; the other model may be asked."""


def _sign_in_refused(error: Exception) -> bool:
    """Both models have the same sign-in, so the other one would refuse it too."""
    return isinstance(error, APIStatusError) and error.status_code in {401, 403}


def _begins(event: TResponseStreamEvent) -> bool:
    """Whether the answer itself begins here: with its first words or with a tool call."""
    return event.type in {"response.output_text.delta", "response.refusal.delta"} or (
        event.type == "response.output_item.added" and event.item.type == "function_call"
    )


def _reasoning_tokens(usage: object) -> int | None:
    tokens = getattr(getattr(usage, "output_tokens_details", None), "reasoning_tokens", None)
    return tokens if type(tokens) is int else None


@dataclass(frozen=True, slots=True)
class RequestReport:
    """How one sent request went, without content. The tokens are missing without an answer."""

    reason: Literal["ready", "unavailable", "deadline", "interrupted"]
    seconds: float
    connection_reused: bool
    input_tokens: int | None
    cached_tokens: int | None
    # The other model answers in the place of the agent's one.
    replaced: bool = False


RequestObserver = Callable[[RequestReport], None]


class _RequestWatch:
    """Reports one request to its observer when the runtime no longer waits for the answer."""

    def __init__(self, observer: RequestObserver | None, replaced: bool) -> None:
        self._observer, self._replaced = observer, replaced
        self._started = 0.0
        self._ended: float | None = None
        self._sent = self._answered = self._connected = self._transmitted = False
        self._tokens: tuple[int | None, int | None] = (None, None)

    def start(self) -> None:
        """The request is ready; what it waits for from here on counts."""
        self._started = asyncio.get_running_loop().time()

    def sent(self) -> None:
        self._sent = True

    def answer(self, usage: object, *, complete: bool) -> None:
        self._ended, self._answered = asyncio.get_running_loop().time(), complete
        read = getattr(usage, "input_tokens", None)
        if type(read) is int:
            reused = getattr(getattr(usage, "input_tokens_details", None), "cached_tokens", None)
            self._tokens = read, reused if type(reused) is int else 0

    async def trace(self, name: str, _info: Mapping[str, Any]) -> None:
        """Steps of the connection: only a new one connects before it sends the request."""
        if name == "connection.connect_tcp.started":
            self._connected = True
        elif name.endswith(".send_request_headers.started"):
            self._transmitted = True

    def _reason(
        self, error: BaseException | None
    ) -> Literal["ready", "unavailable", "deadline", "interrupted"]:
        code = str(error) if isinstance(error, (AdmissionError, PermissionError)) else ""
        if isinstance(error, TimeoutError) or code == "work_deadline_exceeded":
            return "deadline"
        if self._answered and str(error) != WITHOUT_ANSWER:
            return "ready"
        if isinstance(error, (asyncio.CancelledError, GeneratorExit)) or code in CUT_CODES:
            return "interrupted"
        return "unavailable"

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, _kind: object, error: BaseException | None, _trace: object) -> None:
        if self._observer is None or not self._sent:
            return
        ended = asyncio.get_running_loop().time() if self._ended is None else self._ended
        try:
            self._observer(
                RequestReport(
                    self._reason(error),
                    max(0.0, ended - self._started),
                    self._transmitted and not self._connected,
                    *self._tokens,
                    self._replaced,
                )
            )
        except Exception:
            pass  # A log entry never decides over an answer.


class FoundryCredential(Protocol):
    async def get_token(self, *scopes: str) -> AccessToken: ...


class _BoundedStream(httpx2.AsyncByteStream):
    def __init__(self, source: httpx2.AsyncByteStream, limit: int) -> None:
        self._source, self._limit, self._closed = source, limit, False

    async def __aiter__(self) -> AsyncIterator[bytes]:
        total = 0
        async for chunk in self._source:
            if len(chunk) > self._limit - total:
                raise ValueError("model_response_limit")
            total += len(chunk)
            yield chunk

    async def aclose(self) -> None:
        if not self._closed:
            self._closed = True
            await self._source.aclose()


class _BoundedTransport(httpx2.AsyncBaseTransport):
    def __init__(
        self,
        delegate: httpx2.AsyncBaseTransport | None,
        limit: int,
        *,
        shared: bool = False,
        watch: _RequestWatch | None = None,
    ) -> None:
        self._limit, self._shared, self._watch = limit, shared, watch
        self._streams: list[_BoundedStream] = []
        self._delegate = (
            delegate
            if delegate is not None
            else httpx2.AsyncHTTPTransport(
                verify=True,
                trust_env=False,
                retries=0,
            )
        )

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        # Compressed bodies could expand past the size bound after the limit check.
        request.headers["Accept-Encoding"] = "identity"
        if self._watch is not None:
            request.extensions = {**request.extensions, "trace": self._watch.trace}
        response = await self._delegate.handle_async_request(request)
        length = response.headers.get("content-length")
        if (
            not isinstance(response.stream, httpx2.AsyncByteStream)
            or response.headers.get("content-encoding", "identity").lower() != "identity"
            or (length is not None and (not length.isdecimal() or int(length) > self._limit))
        ):
            await response.aclose()
            raise ValueError("model_response_limit")
        stream = _BoundedStream(response.stream, self._limit)
        self._streams.append(stream)
        return httpx2.Response(
            response.status_code,
            headers=response.headers,
            stream=stream,
            extensions=response.extensions,
        )

    async def aclose(self) -> None:
        """End what this client still reads; connections of a shared pool stay open for others."""
        try:
            for stream in self._streams:
                await stream.aclose()
        finally:
            if not self._shared:
                await self._delegate.aclose()


def connection_pool() -> httpx2.AsyncBaseTransport:
    """The connections of one conversation; nothing is sent twice."""
    return httpx2.AsyncHTTPTransport(
        verify=True,
        trust_env=False,
        retries=0,
        limits=httpx2.Limits(keepalive_expiry=IDLE_CONNECTION_SECONDS),
    )


def request_size(
    instructions: str | None,
    inputs: str | list[TResponseInputItem],
    tools: Sequence[Tool],
    handoffs: Sequence[Handoff[Any, Any]],
) -> int:
    """What a model request counts against `max_input_tokens`: one for each byte, and a reserve."""
    descriptors = [
        {"name": tool.name, "description": tool.description, "schema": tool.params_json_schema}
        for tool in tools
        if isinstance(tool, FunctionTool)
    ] + [
        {
            "name": item.tool_name,
            "description": item.tool_description,
            "schema": item.input_json_schema,
        }
        for item in handoffs
    ]
    try:
        size = len(
            json.dumps(
                {"instructions": instructions, "input": inputs, "tools": descriptors},
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")
        )
    except ValueError, TypeError, RecursionError:
        raise PermissionError("invalid_model_context") from None
    return size + 4096 + (len(tools) + len(handoffs)) * 1024


def bounded_client(
    endpoint: str,
    token: str,
    transport: httpx2.AsyncBaseTransport | None,
    seconds: float,
    limit: int = 256 * 1024,
    *,
    shared: bool = False,
    watch: _RequestWatch | None = None,
) -> AsyncOpenAI:
    """A client for one request; with `shared`, closing it leaves `transport` open."""
    http = httpx2.AsyncClient(
        transport=_BoundedTransport(transport, limit, shared=shared, watch=watch),
        verify=True,
        trust_env=False,
        follow_redirects=False,
        timeout=httpx2.Timeout(seconds),
    )
    return AsyncOpenAI(
        api_key=token,
        base_url=endpoint + "/openai/v1/",
        max_retries=0,
        http_client=http,
        timeout=seconds,
    )


def quiet_model_diagnostics() -> None:
    set_tracing_disabled(True)
    for name in tuple(logging.Logger.manager.loggerDict):
        if (
            name == "openai"
            or name.startswith("openai.")
            or name == "httpx2"
            or name.startswith("httpx2.")
        ):
            logging.getLogger(name).disabled = True


class FoundryTextAdapter:
    def __init__(
        self,
        *,
        endpoint: str,
        deployment: str,
        fast_deployment: str | None = None,
        approved_hosts: frozenset[str],
        credential: FoundryCredential,
        admission: TestAdmissionService,
        utc_now: Callable[[], datetime],
        max_input_tokens: int,
        max_output_tokens: int,
        transport: httpx2.AsyncBaseTransport | None = None,
        settlement_observer: SettlementObserver | None = None,
        telemetry: Telemetry | None = None,
        health: ModelHealth | None = None,
        call_observer: Callable[[bool], None] | None = None,
        request_cap_seconds: float = MODEL_REQUEST_CAP_SECONDS,
        reasoning_effort: ReasoningEffort = REASONING_EFFORT,
    ) -> None:
        try:
            parts = urlsplit(endpoint)
            if (
                parts.scheme != "https"
                or parts.hostname not in approved_hosts
                or not parts.hostname
                or not parts.hostname.endswith((".openai.azure.com", ".services.ai.azure.com"))
                or parts.username is not None
                or parts.password is not None
                or parts.path not in {"", "/"}
                or parts.query
                or parts.fragment
                or parts.port not in {None, 443}
                or "\\" in endpoint
                or any(ord(character) < 33 for character in endpoint)
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", deployment)
                or deployment == "gpt-live-1"
                or (
                    fast_deployment is not None
                    and (
                        not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", fast_deployment)
                        or fast_deployment in {deployment, "gpt-live-1"}
                    )
                )
                or credential is None
                or admission is None
                or type(max_input_tokens) is not int
                or not 1024 <= max_input_tokens <= 131072
                or type(max_output_tokens) is not int
                or not 1 <= max_output_tokens <= 4096
                or type(request_cap_seconds) not in (int, float)
                or not 0 < request_cap_seconds <= MODEL_REQUEST_CAP_SECONDS
                or reasoning_effort not in REASONING_EFFORTS
            ):
                raise ValueError("invalid_binding")
        except ValueError, TypeError:
            raise ValueError("invalid_foundry_text_binding") from None
        self.endpoint, self.deployment = endpoint.rstrip("/"), deployment
        self.fast_deployment = fast_deployment
        self.credential, self.admission, self.utc_now = credential, admission, utc_now
        self.max_input_tokens, self.max_output_tokens = max_input_tokens, max_output_tokens
        # Every request of the conversation uses these connections, to either model.
        self._transport = connection_pool() if transport is None else transport
        self._closed = False
        self._clients: set[AsyncOpenAI] = set()
        self._settlement_observer = settlement_observer
        self._call_observer = call_observer
        self._telemetry, self._health = telemetry, health or ModelHealth(telemetry)
        # Whether this conversation tries a model last, decided when it first wants it.
        self._avoided: dict[ModelName, bool] = {}
        self._active_operations = 0
        self._disposal_unknown = False
        self._request_cap = float(request_cap_seconds)
        # Set unless a greeting is asked for, or its last request holds the session's model slot.
        self._greeting_asked, self._greeting_over = asyncio.Event(), asyncio.Event()
        self._greeting_asked.set()
        self._greeting_over.set()
        self.reasoning_effort = reasoning_effort
        # Whether the last request was sent and no model began to answer it.
        self.no_answer = False
        self._drains: set[asyncio.Task[None]] = set()
        self._detached: set[AsyncOpenAI] = set()
        # Answers that are complete, but whose connection isn't free yet.
        self._endings: set[asyncio.Task[None]] = set()
        # Failed requests that are still being closed; the next request waits for them.
        self._cuts: set[asyncio.Task[None]] = set()
        # Attempts left running after their budget, until they settle: id -> (intent, settled).
        self._open: dict[str, tuple[AttemptIntent, asyncio.Event]] = {}
        self.binding_hash = self._binding_hash(deployment)
        quiet_model_diagnostics()

    def _binding_hash(self, deployment: str) -> str:
        return hashlib.sha256(
            json.dumps(
                {"endpoint": self.endpoint, "deployment": deployment, "mode": "responses"},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()

    def _deployment(self, fast: bool) -> str:
        """The deployment of one request; without a second model, "Fast" uses the strong one."""
        return self.fast_deployment if fast and self.fast_deployment else self.deployment

    def _name(self, deployment: str) -> ModelName:
        return "strong" if deployment == self.deployment else "fast"

    def _order(self, slot: TestSlot, deployment: str) -> list[str]:
        """The models for one request: the one of the agent first, unless it counts as broken."""
        other = self.fast_deployment if deployment == self.deployment else self.deployment
        if not other:
            return [deployment]
        name = self._name(deployment)
        if name not in self._avoided:
            self._avoided[name] = self._health.avoided(name, self._name(other))
        if self._avoided[name]:
            self._health.replaced(slot.mode, f"{name}_avoided")
            return [other, deployment]
        return [deployment, other]

    def _count(self, slot: TestSlot, deployment: str, answered: bool) -> None:
        self.no_answer = not answered
        self._health.count(self._name(deployment), answered, slot.mode)

    def _ran_out(self, slot: TestSlot, deployment: str, ends: float) -> bool:
        """Count a cancelled request without a word until its time was over; whether to close it.

        The timer of the whole turn can fire just before its own. With a single model, the request
        goes on in the background.
        """
        if not self.no_answer or asyncio.get_running_loop().time() < ends - 0.05:
            return False
        self._count(slot, deployment, False)
        return self.fast_deployment is not None

    def model_for(
        self,
        slot: TestSlot,
        work: WorkBudget,
        *,
        fast: bool = False,
        observer: RequestObserver | None = None,
    ) -> Model:
        if self._closed:
            raise PermissionError("model_unavailable")
        return _FoundryModel(self, slot, work, self._deployment(fast), observer)

    @property
    def disposed(self) -> bool:
        return (
            self._closed
            and not self._clients
            and not self._active_operations
            and not self._disposal_unknown
        )

    @property
    def draining(self) -> bool:
        return bool(self._drains)

    async def drained(self) -> None:
        """Wait until every request left running after its budget has finished or been cut."""
        while self._drains:
            await asyncio.wait(tuple(self._drains))

    async def settle_abandoned(self, *, within: float = 1.0) -> bool:
        """Cancel every request still running after its budget and settle it as unconfirmed.

        Called by the close at its deadline, behind the fence (FR-016). True when an attempt
        was settled this way.
        """
        self._closed = True
        drains = tuple(self._drains)
        for drain in drains:
            drain.cancel()
        if drains:
            await asyncio.wait(drains, timeout=within)
        settled = False
        for attempt_id, (intent, done) in tuple(self._open.items()):
            if done.is_set():
                self._open.pop(attempt_id, None)
                continue
            reference = UNCONFIRMED_PREFIX + uuid4().hex
            if self._settlement_observer is not None:
                self._settlement_observer.record(intent, reference)
            await self.admission.settle_attempt(intent, settlement_ref=reference)
            done.set()
            self._open.pop(attempt_id, None)
            settled = True
        return settled

    def _observe_call(self, success: bool, deployment: str | None) -> None:
        # The status names the strong model, so it tells only how that one's last call went.
        if self._call_observer is not None and deployment in {None, self.deployment}:
            try:
                self._call_observer(success)
            except Exception:
                pass

    async def _settle(self, intent: AttemptIntent, prefix: str = "model-") -> None:
        reference = prefix + uuid4().hex
        if self._settlement_observer is not None:
            self._settlement_observer.record(intent, reference)
        await self.admission.settle_attempt(intent, settlement_ref=reference)

    async def _settle_refusal(self, intent: AttemptIntent | None, error: APIStatusError) -> bool:
        """A 4xx answer proves the provider finished the request; 5xx and no answer stay open."""
        if intent is not None and 400 <= error.status_code < 500:
            try:
                await self._settle(intent)
                return True
            except Exception:
                pass
        return False

    async def _settle_unsent(self, intent: AttemptIntent, settled: asyncio.Event) -> None:
        """An attempt that was recorded but never dispatched reached no provider.

        A cancel ends only the wait; the request counts as active until the settlement ends.
        """

        async def settle() -> None:
            try:
                await self._settle(intent, "model-unsent-")
            except Exception:
                pass
            finally:
                settled.set()
                self._active_operations -= 1

        self._active_operations += 1
        await asyncio.shield(self.admission.finish_unsent(settle()))

    def _failed(self, slot: TestSlot, error: Exception, stage: str) -> None:
        """Name why a model call failed: exception class and one fixed code, no provider text."""
        if self._telemetry is None:
            return
        if isinstance(error, APIStatusError):
            provider = getattr(error, "code", None)
            code = f"http_{error.status_code}" + (
                "_" + provider
                if isinstance(provider, str) and PROVIDER_CODE.fullmatch(provider)
                else ""
            )
        elif type(error) is ValueError and FIXED_CODE.fullmatch(str(error)):
            code = str(error)
        else:
            code = stage
        try:
            self._telemetry.diagnostic(
                "test.model.failure", mode=slot.mode, error=type(error).__name__, code=code
            )
        except Exception:
            pass

    async def _dispose_client(self, client: AsyncOpenAI) -> None:
        if client not in self._clients:
            return  # Already closed, or `_end_answer` closes it.
        try:
            await client.close()
            self._clients.discard(client)
        except BaseException:
            self._disposal_unknown = True
            raise

    async def _dispose_pool(self) -> None:
        try:
            await self._transport.aclose()
        except BaseException:
            self._disposal_unknown = True
            raise

    def _end_answer(
        self, source: AsyncGenerator[TResponseStreamEvent], client: AsyncOpenAI
    ) -> bool:
        """Read a complete answer to its end in the background, which frees its connection.

        The request is over for everybody else: it neither counts as running nor delays the close.
        """
        if self._closed or client not in self._clients:
            return False
        self._clients.discard(client)

        async def finish() -> None:
            try:
                try:
                    async with asyncio.timeout(ANSWER_END_SECONDS):
                        async for _event in source:
                            pass
                finally:
                    await source.aclose()
            except Exception:
                pass  # The answer is complete; only its connection is lost.
            finally:
                try:
                    await client.close()
                except Exception:
                    self._disposal_unknown = True

        ending = asyncio.create_task(finish())
        for tasks in (self._endings, _DRAINS):
            tasks.add(ending)
            ending.add_done_callback(tasks.discard)
        return True

    async def _connection_free(self) -> None:
        """Give the last answer a moment to end; otherwise the request opens a connection."""
        if self._cuts:
            await asyncio.wait(tuple(self._cuts), timeout=ABANDON_SECONDS)
        if self._endings:
            await asyncio.wait(
                tuple(self._endings),
                timeout=CONNECTION_WAIT_SECONDS,
                return_when=asyncio.FIRST_COMPLETED,
            )

    def _settings(
        self,
        instructions: str | None,
        inputs: str | list[TResponseInputItem],
        settings: ModelSettings,
        tools: list[Tool],
        handoffs: list[Handoff[Any, Any]],
        previous_response_id: str | None,
        conversation_id: str | None,
        prompt: ResponsePromptParam | None,
    ) -> ModelSettings:
        if (
            previous_response_id is not None
            or conversation_id is not None
            or prompt is not None
            or len(tools) + len(handoffs) > 128
            or any(not isinstance(tool, FunctionTool) for tool in tools)
            or any(not isinstance(item, Handoff) for item in handoffs)
            or any(
                value is not None
                for value in (
                    settings.extra_query,
                    settings.extra_body,
                    settings.extra_headers,
                    settings.extra_args,
                    settings.metadata,
                    settings.prompt_cache_retention,
                    settings.prompt_cache_options,
                    settings.context_management,
                    settings.response_include,
                    settings.timeout,
                )
            )
        ):
            raise PermissionError("unapproved_model_request")
        if settings.retry is not None and (
            settings.retry.max_retries != 0
            or settings.retry.backoff is not None
            or settings.retry.policy is not None
        ):
            raise PermissionError("unapproved_model_request")
        size = request_size(instructions, inputs, tools, handoffs)
        # A prompt (16 KiB) plus the modality's platform rules and agent additions fit in 36 KiB.
        if (instructions is not None and not instructions_fit(instructions)) or (
            size > self.max_input_tokens
        ):
            raise PermissionError("model_context_limit")
        return replace(
            settings,
            store=False,
            parallel_tool_calls=False,
            include_usage=True,
            max_tokens=min(settings.max_tokens or self.max_output_tokens, self.max_output_tokens),
            prompt_cache_retention=None,
            preserve_raw_usage=False,
        )

    async def _response(
        self,
        slot: TestSlot,
        work: WorkBudget,
        instructions: str | None,
        inputs: str | list[TResponseInputItem],
        settings: ModelSettings,
        tools: list[Tool],
        output_schema: AgentOutputSchemaBase | None,
        handoffs: list[Handoff[Any, Any]],
        previous_response_id: str | None,
        conversation_id: str | None,
        prompt: ResponsePromptParam | None,
        deployment: str,
        observer: RequestObserver | None,
    ) -> ModelResponse:
        if self._closed:
            raise PermissionError("model_unavailable")
        checked = self._settings(
            instructions,
            inputs,
            settings,
            tools,
            handoffs,
            previous_response_id,
            conversation_id,
            prompt,
        )

        async def request(client: AsyncOpenAI, deployment: str) -> ModelResponse:
            # Reasoning deployments accept function tools only on the Responses API.
            delegate = OpenAIResponsesModel(model=deployment, openai_client=client)
            return await delegate.get_response(
                system_instructions=instructions,
                input=inputs,
                model_settings=checked,
                tools=tools,
                output_schema=output_schema,
                handoffs=handoffs,
                tracing=ModelTracing.DISABLED,
            )

        result = await self._attempt(slot, work, request, deployment=deployment, observer=observer)
        if self._telemetry is not None:
            self._telemetry.model_usage(
                mode=slot.mode,
                input_tokens=result.usage.input_tokens,
                output_tokens=result.usage.output_tokens,
                reasoning_tokens=_reasoning_tokens(result.usage),
            )
        return result

    async def ready(self, slot: TestSlot, work: WorkBudget, *, instructions: str) -> None:
        """Prove the pinned deployment answers a bounded, tool-free request; keep no output."""
        if self._closed:
            raise PermissionError("model_unavailable")
        self._settings(instructions, READINESS_INPUT, ModelSettings(), [], [], None, None, None)
        asked: list[str] = []

        async def request(client: AsyncOpenAI, deployment: str) -> Response:
            asked.append(deployment)
            return await client.responses.create(
                model=deployment,
                instructions=instructions,
                input=READINESS_INPUT,
                store=False,
                max_output_tokens=READINESS_OUTPUT_TOKENS,
            )

        response = await self._attempt(
            slot, work, request, usable=lambda reply: _answered(reply) and bool(reply.output)
        )
        # The call keeps the model that passed.
        self._avoided["strong"] = asked[-1] != self.deployment
        if self._telemetry is not None and response.usage is not None:
            self._telemetry.model_usage(
                mode=slot.mode,
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
                reasoning_tokens=_reasoning_tokens(response.usage),
            )

    async def wait_for_greeting(self) -> bool:
        """Wait until no greeting's request holds the model slot; return whether it had to wait."""
        if self._greeting_asked.is_set() and self._greeting_over.is_set():
            return False
        await self._greeting_asked.wait()
        await self._greeting_over.wait()
        return True

    async def greeting(
        self,
        slot: TestSlot,
        work: WorkBudget,
        *,
        instructions: str,
        prompt: str,
        fast: bool = False,
        observer: RequestObserver | None = None,
    ) -> str:
        """Ask for a short, tool-free greeting; cancelling the caller abandons the request."""
        self._greeting_asked, self._greeting_over = asyncio.Event(), asyncio.Event()
        self._greeting_over.set()  # Until a request holds the slot.
        try:
            return await self._line(
                slot,
                work,
                instructions,
                prompt,
                self.reasoning_effort,
                self._deployment(fast),
                observer,
                self._greeting_over,
            )
        finally:
            self._greeting_asked.set()

    async def goodbye(
        self,
        slot: TestSlot,
        work: WorkBudget,
        *,
        instructions: str,
        inputs: list[TResponseInputItem],
        fast: bool = False,
        observer: RequestObserver | None = None,
    ) -> str:
        """Ask the Goodbye agent for a short, tool-free goodbye from the shared history (R9)."""
        return await self._line(
            slot, work, instructions, inputs, "low", self._deployment(fast), observer
        )

    async def _line(
        self,
        slot: TestSlot,
        work: WorkBudget,
        instructions: str,
        inputs: str | list[TResponseInputItem],
        effort: ReasoningEffort,
        deployment: str,
        observer: RequestObserver | None,
        settled: asyncio.Event | None = None,
    ) -> str:
        """One short line without tools, from either model."""
        if self._closed:
            raise PermissionError("model_unavailable")
        self._settings(instructions, inputs, ModelSettings(), [], [], None, None, None)

        async def request(client: AsyncOpenAI, deployment: str) -> Response:
            return await client.responses.create(
                model=deployment,
                instructions=instructions,
                input=inputs,
                store=False,
                reasoning={"effort": effort},
                max_output_tokens=GREETING_OUTPUT_TOKENS,
            )

        response = await self._attempt(
            slot,
            work,
            request,
            settled=settled,
            deployment=deployment,
            observer=observer,
            usable=lambda reply: bool(_short_line(reply)),
        )
        if self._telemetry is not None and response.usage is not None:
            self._telemetry.model_usage(
                mode=slot.mode,
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
                reasoning_tokens=_reasoning_tokens(response.usage),
            )
        return _short_line(response)

    async def condense(
        self,
        slot: TestSlot,
        work: WorkBudget,
        *,
        instructions: str,
        inputs: list[TResponseInputItem],
    ) -> str:
        """Ask for a condensed account of history entries; one bounded, tool-free request."""
        if self._closed:
            raise PermissionError("model_unavailable")
        self._settings(instructions, inputs, ModelSettings(), [], [], None, None, None)

        async def request(client: AsyncOpenAI, deployment: str) -> Response:
            return await client.responses.create(
                model=deployment,
                instructions=instructions,
                input=inputs,
                store=False,
                reasoning={"effort": self.reasoning_effort},
                max_output_tokens=CONDENSE_OUTPUT_TOKENS,
            )

        response = await self._attempt_once(slot, work, request, self.deployment)
        if self._telemetry is not None and response.usage is not None:
            self._telemetry.model_usage(
                mode=slot.mode,
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
                reasoning_tokens=_reasoning_tokens(response.usage),
            )
        text = response.output_text.strip() if response.status == "completed" else ""
        if not text:
            raise PermissionError("model_unavailable")
        return text

    async def _attempt(
        self,
        slot: TestSlot,
        work: WorkBudget,
        call: Callable[[AsyncOpenAI, str], Awaitable[Reply]],
        *,
        settled: asyncio.Event | None = None,
        deployment: str | None = None,
        observer: RequestObserver | None = None,
        usable: Callable[[Response], bool] = _answered,
    ) -> Reply:
        """Ask the agent's model, and once the other one if it fails or takes too long."""
        own, settled = deployment or self.deployment, settled or asyncio.Event()
        order = self._order(slot, own)
        for model in order[:-1]:
            settled.clear()
            try:
                return await self._attempt_once(
                    slot,
                    work,
                    call,
                    model,
                    observer,
                    settled,
                    follows=True,
                    replaced=model != own,
                    usable=usable,
                )
            except _ModelFailed as error:
                # Only one request may be open, so one that could not be closed has no successor.
                if not settled.is_set():
                    raise
                self._health.replaced(slot.mode, f"{self._name(model)}_failed", error.__cause__)
        settled.clear()
        return await self._attempt_once(
            slot, work, call, order[-1], observer, settled, replaced=order[-1] != own, usable=usable
        )

    async def _attempt_once(
        self,
        slot: TestSlot,
        work: WorkBudget,
        call: Callable[[AsyncOpenAI, str], Awaitable[Reply]],
        deployment: str,
        observer: RequestObserver | None = None,
        settled: asyncio.Event | None = None,
        *,
        follows: bool = False,
        replaced: bool = False,
        usable: Callable[[Response], bool] = _answered,
    ) -> Reply:
        watch = _RequestWatch(observer, replaced)
        client: AsyncOpenAI | None = None
        intent: AttemptIntent | None = None
        dispatched: list[asyncio.Task[Reply]] = []
        settled = settled or asyncio.Event()
        stage, failed, limited = "admission", False, False
        cap = asyncio.get_running_loop().time() + self._request_cap
        self._active_operations += 1
        try:
            await self.admission.check_work(
                slot.session_id, slot.owner_epoch, generation=slot.generation, work=work
            )
            remaining = work.remaining(utc(self.utc_now()))
            work.require(utc(self.utc_now()))
            ends = asyncio.get_running_loop().time() + remaining
            async with watch, asyncio.timeout(remaining) as limit:
                stage = "identity"
                token = await self.credential.get_token("https://ai.azure.com/.default")
                if (
                    not token.token
                    or not math.isfinite(token.expires_on)
                    or token.expires_on <= work.work_deadline_utc.timestamp()
                ):
                    raise PermissionError("model_identity_unavailable")
                watch.start()
                await self._connection_free()
                client = self._client(token.token, watch)
                opened = client
                stage = "admission"
                intent = await self.admission.begin_attempt(
                    slot.session_id,
                    slot.owner_epoch,
                    kind="model",
                    binding_hash=self._binding_hash(deployment),
                    generation=slot.generation,
                    work=work,
                )
                recorded = intent

                async def request() -> Reply:
                    # Settles in this task, so a reply that lands after the budget still counts.
                    try:
                        result = await call(opened, deployment)
                    except APIStatusError as error:
                        self._observe_call(False, deployment)
                        if await self._settle_refusal(recorded, error):
                            settled.set()
                        raise
                    except BaseException:
                        self._observe_call(False, deployment)
                        raise
                    self._observe_call(
                        not isinstance(result, Response) or _answered(result), deployment
                    )
                    if isinstance(result, (Response, ModelResponse)):
                        watch.answer(
                            result.usage,
                            complete=not isinstance(result, Response)
                            or result.status == "completed",
                        )
                    await self._settle(recorded)
                    settled.set()
                    if isinstance(result, Response) and not usable(result):
                        raise ValueError(WITHOUT_ANSWER)
                    return result

                async def dispatch() -> asyncio.Task[Reply]:
                    self.no_answer = True
                    dispatched.append(asyncio.create_task(request()))
                    watch.sent()
                    return dispatched[0]

                pending = await self.admission.perform(intent, dispatch, work=work)
                stage = "request"
                limited = follows and self._limit_first_words(limit)
                reply = await asyncio.shield(pending)
                self._count(slot, deployment, True)
                return reply
        except AdmissionError as error:
            self.no_answer = False
            raise PermissionError(error.code) from None
        except asyncio.CancelledError:
            failed = stage == "request" and self._ran_out(slot, deployment, ends)
            raise
        except PermissionError:
            self.no_answer = False
            raise
        except TimeoutError as error:
            if stage == "request" and self.no_answer:
                self._count(slot, deployment, False)
                failed = self.fast_deployment is not None
            if limited:
                self.no_answer = failed = True
                raise _ModelFailed("model_unavailable") from error
            # The work budget ran out; the logs must tell this apart from a failed model call.
            raise PermissionError("work_deadline_exceeded") from None
        except Exception as error:
            self._failed(slot, error, stage)
            failed = stage == "request"
            self.no_answer = failed and not _sign_in_refused(error)
            if self.no_answer:
                self._count(slot, deployment, False)
                raise _ModelFailed("model_unavailable") from error
            raise PermissionError("model_unavailable") from None
        finally:
            try:
                if not dispatched:
                    if intent is None:
                        settled.set()
                    else:
                        await self._settle_unsent(intent, settled)
                if (
                    dispatched
                    and not (dispatched[0].done() and settled.is_set())
                    and client is not None
                ):
                    assert intent is not None
                    await self._leave(dispatched[0], client, intent, cap, settled, failed)
                    client = None
                if client is not None:
                    await self._dispose_client(client)
            finally:
                self._active_operations -= 1

    def _client(self, token: str, watch: _RequestWatch) -> AsyncOpenAI:
        # The request may run in the background up to the cap, so the client timeout is the cap.
        if self._closed:
            raise PermissionError("model_unavailable")
        client = bounded_client(
            self.endpoint, token, self._transport, self._request_cap, shared=True, watch=watch
        )
        self._clients.add(client)
        return client

    @staticmethod
    def _limit_first_words(limit: asyncio.Timeout) -> bool:
        """Shorten the wait if more time is left than a model may take for its first words."""
        first = asyncio.get_running_loop().time() + FIRST_WORDS_SECONDS
        whole = limit.when()
        if whole is None or whole <= first:
            return False
        limit.reschedule(first)
        return True

    async def _leave(
        self,
        pending: asyncio.Task[Any],
        client: AsyncOpenAI,
        intent: AttemptIntent,
        cap: float,
        settled: asyncio.Event,
        failed: bool,
    ) -> None:
        """Close a failed request at once, since only one may be open; let any other one finish."""
        closed = cut = False
        try:
            if failed:
                async with asyncio.timeout(ABANDON_SECONDS):
                    pending.cancel()
                    await asyncio.wait({pending})
                    if not pending.cancelled():
                        pending.exception()
                    await self._dispose_client(client)
                    if not settled.is_set():
                        await self._settle(intent, "model-abandoned-")
                        settled.set()
                    closed = True
        except asyncio.CancelledError:
            cut = True  # The turn is over, so it is closed in a task of its own.
            raise
        except Exception:
            pass  # It stays open until the cap, as one that the caller left.
        finally:
            if not closed:
                drain = self._detach(pending, client, intent, 0.0 if cut else cap, settled)
                if cut:
                    self._cuts.add(drain)
                    drain.add_done_callback(self._cuts.discard)

    def _detach(
        self,
        pending: asyncio.Task[Any],
        client: AsyncOpenAI,
        intent: AttemptIntent,
        cap: float,
        settled: asyncio.Event,
    ) -> asyncio.Task[None]:
        self._detached.add(client)
        self._active_operations += 1
        if not settled.is_set():
            self._open[intent.attempt_id] = (intent, settled)
        drain = asyncio.create_task(self._drain(pending, client, intent, cap, settled))
        for tasks in (self._drains, _DRAINS):
            tasks.add(drain)
            drain.add_done_callback(tasks.discard)
        return drain

    async def _drain(
        self,
        pending: asyncio.Task[Any],
        client: AsyncOpenAI,
        intent: AttemptIntent,
        cap: float,
        settled: asyncio.Event,
    ) -> None:
        """Let a dispatched request finish; it settles itself on a definite provider outcome.

        Past the cap the request is cut, and only a confirmed client disposal lets the attempt
        count as settled, since nothing can still be running for it. A request that failed
        without a definite outcome is settled the same way once the cap has passed.
        """
        loop = asyncio.get_running_loop()
        try:
            done, _ = await asyncio.wait({pending}, timeout=max(0.0, cap - loop.time()))
            if not done:
                pending.cancel()
                await asyncio.wait({pending}, timeout=1)
            elif not pending.cancelled():
                pending.exception()
            try:
                await self._dispose_client(client)
            except Exception:
                return
            if pending.done() and not settled.is_set():
                # The provider may still be working on it, so it counts until the cap.
                await asyncio.sleep(max(0.0, cap - loop.time()))
                try:
                    await self._settle(intent, "model-abandoned-")
                    settled.set()
                except Exception:
                    pass
        except asyncio.CancelledError:
            # The close cut the request at its deadline; it is settled there as unconfirmed.
            pending.cancel()
            try:
                async with asyncio.timeout(1):
                    await self._dispose_client(client)
            except BaseException:
                pass
            raise
        finally:
            self._detached.discard(client)
            try:
                if self._closed and not self._detached:
                    await self._dispose_pool()
            finally:
                self._active_operations -= 1
            if settled.is_set():
                self._open.pop(intent.attempt_id, None)

    async def _stream(
        self,
        slot: TestSlot,
        work: WorkBudget,
        *request: Any,
        deployment: str,
        observer: RequestObserver | None,
    ) -> AsyncIterator[TResponseStreamEvent]:
        """Stream from the agent's model; the other one takes over only before the first words."""
        order = self._order(slot, deployment)
        for model in order:
            settled, follows = asyncio.Event(), model != order[-1]
            answer = self._stream_once(
                slot,
                work,
                *request,
                deployment=model,
                observer=observer,
                settled=settled,
                follows=follows,
                replaced=model != deployment,
            )
            try:
                async with aclosing(answer) as events:
                    async for event in events:
                        yield event
                return
            except _ModelFailed as error:
                if not follows or not settled.is_set():
                    raise
                self._health.replaced(slot.mode, f"{self._name(model)}_failed", error.__cause__)

    async def _stream_once(
        self,
        slot: TestSlot,
        work: WorkBudget,
        instructions: str | None,
        inputs: str | list[TResponseInputItem],
        settings: ModelSettings,
        tools: list[Tool],
        output_schema: AgentOutputSchemaBase | None,
        handoffs: list[Handoff[Any, Any]],
        previous_response_id: str | None,
        conversation_id: str | None,
        prompt: ResponsePromptParam | None,
        *,
        deployment: str,
        observer: RequestObserver | None,
        settled: asyncio.Event,
        follows: bool,
        replaced: bool,
    ) -> AsyncGenerator[TResponseStreamEvent]:
        if self._closed:
            raise PermissionError("model_unavailable")
        checked = self._settings(
            instructions,
            inputs,
            settings,
            tools,
            handoffs,
            previous_response_id,
            conversation_id,
            prompt,
        )
        watch = _RequestWatch(observer, replaced)
        client: AsyncOpenAI | None = None
        iterator: AsyncGenerator[TResponseStreamEvent] | None = None
        intent: AttemptIntent | None = None
        dispatched: list[asyncio.Task[None]] = []
        stage, failed, limited, begun = "admission", False, False, False
        held: list[TResponseStreamEvent] = []
        cap = asyncio.get_running_loop().time() + self._request_cap
        self._active_operations += 1
        try:
            await self.admission.check_output(
                slot.session_id, slot.owner_epoch, generation=slot.generation
            )
            remaining = work.remaining(utc(self.utc_now()))
            work.require(utc(self.utc_now()))
            ends = asyncio.get_running_loop().time() + remaining
            async with watch, asyncio.timeout(remaining) as limit:
                stage = "identity"
                token = await self.credential.get_token("https://ai.azure.com/.default")
                if not token.token or token.expires_on <= work.work_deadline_utc.timestamp():
                    raise PermissionError("model_identity_unavailable")
                watch.start()
                await self._connection_free()
                client = self._client(token.token, watch)
                opened = client
                delegate = OpenAIResponsesModel(model=deployment, openai_client=client)
                stage = "admission"
                intent = await self.admission.begin_attempt(
                    slot.session_id,
                    slot.owner_epoch,
                    kind="model",
                    binding_hash=self._binding_hash(deployment),
                    generation=slot.generation,
                    work=work,
                )
                recorded = intent
                source = iterator = cast(
                    AsyncGenerator[TResponseStreamEvent],
                    delegate.stream_response(
                        system_instructions=instructions,
                        input=inputs,
                        model_settings=checked,
                        tools=tools,
                        output_schema=output_schema,
                        handoffs=handoffs,
                        tracing=ModelTracing.DISABLED,
                    ),
                )
                events: asyncio.Queue[TResponseStreamEvent | Exception | None] = asyncio.Queue()

                async def pump() -> None:
                    # Reads the provider stream in its own task, so a consumer that stops early
                    # never cuts the request; a finished response settles the attempt here.
                    observed = ending = False
                    try:
                        async for event in source:
                            if event.type in FINISHED_EVENTS:
                                complete = event.type == "response.completed"
                                self._observe_call(complete, deployment)
                                watch.answer(
                                    getattr(getattr(event, "response", None), "usage", None),
                                    complete=complete,
                                )
                                observed = True
                                await self._settle(recorded)
                                settled.set()
                                ending = self._end_answer(source, opened)
                                events.put_nowait(event)
                                return
                            events.put_nowait(event)
                        events.put_nowait(None)
                    except APIStatusError as error:
                        if not observed:
                            self._observe_call(False, deployment)
                            observed = True
                        if await self._settle_refusal(recorded, error):
                            settled.set()
                        events.put_nowait(error)
                    except Exception as error:
                        events.put_nowait(error)
                    finally:
                        if not observed:
                            self._observe_call(False, deployment)
                        try:
                            if not ending:
                                await source.aclose()
                        except BaseException:
                            self._disposal_unknown = True
                            raise

                async def dispatch() -> asyncio.Task[None]:
                    self.no_answer = True
                    dispatched.append(asyncio.create_task(pump()))
                    watch.sent()
                    return dispatched[0]

                await self.admission.perform(intent, dispatch, work=work)
                stage = "request"
                whole = limit.when()
                limited = follows and self._limit_first_words(limit)
                output_bytes = 0
                while True:
                    item = await events.get()
                    if item is None:
                        raise ValueError("model_stream_incomplete")
                    if isinstance(item, Exception):
                        raise item
                    event = item
                    work.require(utc(self.utc_now()))
                    await self.admission.check_output(
                        slot.session_id, slot.owner_epoch, generation=slot.generation
                    )
                    if not begun:
                        # Until the answer begins, the other model can still take over.
                        begun = _begins(event)
                        if not begun:
                            if event.type in FINISHED_EVENTS:
                                raise ValueError(WITHOUT_ANSWER)
                            held.append(event)
                            continue
                        if limited:
                            limited = False
                            limit.reschedule(whole)
                        self._count(slot, deployment, True)
                        for earlier in held:
                            yield earlier
                    if event.type == "response.output_text.delta":
                        output_bytes += len(event.delta.encode("utf-8"))
                        if output_bytes > 64 * 1024:
                            raise PermissionError("model_output_limit")
                    if event.type == "response.completed":
                        if self._telemetry is not None:
                            usage = event.response.usage
                            self._telemetry.model_usage(
                                mode=slot.mode,
                                input_tokens=usage.input_tokens if usage is not None else None,
                                output_tokens=usage.output_tokens if usage is not None else None,
                                reasoning_tokens=_reasoning_tokens(usage),
                            )
                        yield event
                        return
                    yield event
                    if event.type in FINISHED_EVENTS:
                        raise PermissionError("model_unavailable")
        except AdmissionError as error:
            self.no_answer = False
            raise PermissionError(error.code) from None
        except asyncio.CancelledError:
            failed = stage == "request" and self._ran_out(slot, deployment, ends)
            raise
        except GeneratorExit:
            raise
        except PermissionError:
            self.no_answer = False
            raise
        except TimeoutError as error:
            if stage == "request" and self.no_answer:
                self._count(slot, deployment, False)
                failed = self.fast_deployment is not None
            if limited:
                self.no_answer = failed = True
                raise _ModelFailed("model_unavailable") from error
            raise PermissionError("work_deadline_exceeded") from None
        except Exception as error:
            self._failed(slot, error, stage)
            failed = stage == "request"
            self.no_answer = failed and not begun and not _sign_in_refused(error)
            if self.no_answer:
                self._count(slot, deployment, False)
                raise _ModelFailed("model_unavailable") from error
            raise PermissionError("model_unavailable") from None
        finally:
            try:
                if intent is not None and not dispatched:
                    await self._settle_unsent(intent, settled)
                if (
                    dispatched
                    and not (dispatched[0].done() and settled.is_set())
                    and client is not None
                ):
                    assert intent is not None
                    await self._leave(dispatched[0], client, intent, cap, settled, failed)
                    client = None
                elif not dispatched and iterator is not None:
                    try:
                        await iterator.aclose()
                    except BaseException:
                        self._disposal_unknown = True
                        raise
            finally:
                try:
                    if client is not None:
                        await self._dispose_client(client)
                finally:
                    self._active_operations -= 1

    async def close(self) -> None:
        self._closed = True
        # A detached request keeps its client until its outcome is known or the cap cuts it.
        clients = tuple(self._clients - self._detached)
        for client in clients:
            await self._dispose_client(client)
        endings = tuple(self._endings)
        for ending in endings:
            ending.cancel()
        if endings:
            await asyncio.wait(endings)
        # The last detached request closes the connections after itself.
        if not self._detached:
            await self._dispose_pool()


class _FoundryModel(Model):
    def __init__(
        self,
        adapter: FoundryTextAdapter,
        slot: TestSlot,
        work: WorkBudget,
        deployment: str,
        observer: RequestObserver | None,
    ) -> None:
        self._adapter, self._slot, self._work = adapter, slot, work
        self._deployment, self._observer = deployment, observer

    async def get_response(
        self,
        system_instructions: str | None,
        input: str | list[TResponseInputItem],
        model_settings: ModelSettings,
        tools: list[Tool],
        output_schema: AgentOutputSchemaBase | None,
        handoffs: list[Handoff[Any, Any]],
        tracing: ModelTracing,
        previous_response_id: str | None = None,
        conversation_id: str | None = None,
        prompt: ResponsePromptParam | None = None,
    ) -> ModelResponse:
        return await self._adapter._response(
            self._slot,
            self._work,
            system_instructions,
            input,
            model_settings,
            tools,
            output_schema,
            handoffs,
            previous_response_id,
            conversation_id,
            prompt,
            self._deployment,
            self._observer,
        )

    def stream_response(
        self,
        system_instructions: str | None,
        input: str | list[TResponseInputItem],
        model_settings: ModelSettings,
        tools: list[Tool],
        output_schema: AgentOutputSchemaBase | None,
        handoffs: list[Handoff[Any, Any]],
        tracing: ModelTracing,
        previous_response_id: str | None = None,
        conversation_id: str | None = None,
        prompt: ResponsePromptParam | None = None,
    ) -> AsyncIterator[TResponseStreamEvent]:
        return self._adapter._stream(
            self._slot,
            self._work,
            system_instructions,
            input,
            model_settings,
            tools,
            output_schema,
            handoffs,
            previous_response_id,
            conversation_id,
            prompt,
            deployment=self._deployment,
            observer=self._observer,
        )
