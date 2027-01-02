"""The only path to execute a capability: authorize, admit, then call, in that order.

Each attempt re-reads the permission authority and the pinned and active revisions, authorizes the
call through `CapabilityPolicy`, records an admission conditioned on the authority ETag and only
then runs the transport, all inside the caller's original deadline (10 s at most). A concurrent
revocation moves the ETag and forces another pass, so a revoked grant cannot run. Failures raise
`GatewayError` with a fixed status (403, 422, 503 or 504) and no detail.
"""

import asyncio
import json
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any, Literal, Protocol

from pydantic import SecretStr

from management_app.metrics import ManagementMetrics
from management_app.models.capabilities import (
    public_destination,
    server_identifier,
    tool_identifier,
)
from management_app.models.permissions import (
    CapabilityAdmission,
    CapabilityAttempt,
    PermissionAuthority,
    PermissionConflict,
)
from management_app.observability import Telemetry
from management_app.services.capability_policy import (
    AuthorizedCapability,
    CapabilityInputRejected,
    CapabilityPolicy,
    editor_request,
)

ERROR_CODES = {
    403: "capability_not_allowed",
    422: "invalid_capability_input",
    503: "capability_unavailable",
    504: "capability_deadline_exceeded",
}

MCP_ERRORS = {
    "mcp_servers_off": 403,
    "mcp_keys_off": 403,
    "mcp_blocked": 403,
    "mcp_tool_changes_data": 403,
    "mcp_key_exists": 409,
    "mcp_address_refused": 422,
    "mcp_header_refused": 422,
    "mcp_key_invalid": 422,
    "mcp_key_missing": 422,
    "mcp_key_refused": 422,
    "mcp_key_repeated": 422,
    "mcp_sign_in_needed": 422,
    "mcp_not_a_server": 422,
    "mcp_no_tools": 422,
    "mcp_too_many_tools": 422,
    "mcp_tool_gone": 422,
    "mcp_inputs_invalid": 422,
    "mcp_busy": 429,
    "mcp_key_store": 503,
    "mcp_not_reachable": 503,
    "mcp_too_slow": 504,
}
SERVER_REQUESTS = 4


class GatewayError(RuntimeError):
    def __init__(self, status: int, *, revision_id: str | None = None) -> None:
        self.status = status
        self.revision_id = revision_id
        self.code = ERROR_CODES[status]
        super().__init__(self.code)


class McpProblem(RuntimeError):
    """Why an editor gets no answer from a server; the code is the whole message."""

    def __init__(self, code: str) -> None:
        self.code, self.status = code, MCP_ERRORS[code]
        super().__init__(code)


class RetryableCapabilityError(RuntimeError):
    """A public read may be retried only with a fresh admission and original deadline."""


class AuthorityRepository(Protocol):
    async def read_authority(self) -> dict[str, Any]: ...

    async def read_active(self) -> tuple[dict[str, Any], str] | None: ...

    async def read_revision(self, revision_id: str) -> dict[str, Any] | None: ...

    async def admit_capability(
        self, request: CapabilityAttempt, *, if_match: str, actor_id: str
    ) -> CapabilityAdmission: ...


class CapabilityTransport(Protocol):
    async def execute(
        self, selected: AuthorizedCapability, *, request_id: str, deadline: float
    ) -> dict[str, Any]: ...


SignIn = Literal["key"] | None


class HeaderKey(Protocol):
    @property
    def header(self) -> str: ...

    @property
    def secret(self) -> SecretStr: ...


class KeyReader(Protocol):
    async def read(self, address: str) -> HeaderKey | None: ...


class ServerTransport(Protocol):
    async def tools(
        self, address: str, *, deadline: float, key: HeaderKey | None
    ) -> list[dict[str, Any]]: ...

    async def try_tool(
        self,
        address: str,
        name: str,
        inputs: dict[str, Any],
        *,
        confirmed: bool,
        deadline: float,
        key: HeaderKey | None,
    ) -> dict[str, str]: ...


class CapabilityGateway:
    def __init__(
        self,
        *,
        repository: AuthorityRepository,
        policy: CapabilityPolicy,
        transport: CapabilityTransport,
        telemetry: Telemetry,
        metrics: ManagementMetrics | None = None,
        read_pinned: Callable[[str], Awaitable[dict[str, Any] | None]] | None = None,
        servers: ServerTransport | None = None,
        keys: KeyReader | None = None,
    ) -> None:
        # Absent while the environment doesn't allow servers from the console.
        self._servers, self._server_requests = servers, 0
        self._keys = keys
        # Only a host with drafts passes `read_pinned`, which also reads their frozen copies.
        self._read_pinned = read_pinned
        self._repository, self._policy = repository, policy
        self._transport, self._telemetry = transport, telemetry
        self._metrics = metrics

    @asynccontextmanager
    async def _server(
        self, address: str, sign_in: SignIn, name: str = ""
    ) -> AsyncIterator[tuple[ServerTransport, float, HeaderKey | None]]:
        """The editor's role and the setting allow this request, not a published version."""
        if self._servers is None:
            raise McpProblem("mcp_servers_off")
        try:
            public_destination(address)
        except ValueError:
            raise McpProblem("mcp_address_refused") from None
        if self._server_requests >= SERVER_REQUESTS:
            raise McpProblem("mcp_busy")
        self._server_requests += 1
        deadline = asyncio.get_running_loop().time() + 10
        try:
            document = await self._repository.read_authority()
            blocks = PermissionAuthority.model_validate_json(json.dumps(document))
            if (
                server_identifier(address) in blocks.disabled_connection_ids
                or tool_identifier(address, name) in blocks.disabled_tool_ids
            ):
                raise McpProblem("mcp_blocked")
            key = await self._key(address) if sign_in else None
            yield self._servers, deadline, key
        finally:
            self._server_requests -= 1

    async def _key(self, address: str) -> HeaderKey:
        if self._keys is None:
            raise McpProblem("mcp_keys_off")
        try:
            key = await self._keys.read(address)
        except Exception:
            raise McpProblem("mcp_key_store") from None
        if key is None:
            raise McpProblem("mcp_key_missing")
        return key

    async def server_tools(self, address: str, *, sign_in: SignIn = None) -> list[dict[str, Any]]:
        """What a public server offers now. Agents can't reach this, and nothing is saved."""
        async with self._server(address, sign_in) as (servers, deadline, key):
            return await servers.tools(address, deadline=deadline, key=key)

    async def try_tool(
        self,
        address: str,
        name: str,
        inputs: dict[str, Any],
        *,
        confirmed: bool,
        sign_in: SignIn = None,
    ) -> dict[str, Any]:
        """What an agent would get from this tool, and how long it took."""
        async with self._server(address, sign_in, name) as (servers, deadline, key):
            started = time.perf_counter()
            result = await servers.try_tool(
                address, name, inputs, confirmed=confirmed, deadline=deadline, key=key
            )
            try:
                shown = self._policy.filter_result(editor_request(address), result)
            except PermissionError:
                raise McpProblem("mcp_not_reachable") from None
            return shown | {"durationMs": round((time.perf_counter() - started) * 1000)}

    async def execute(self, request: CapabilityAttempt, *, actor_id: str) -> dict[str, Any]:
        started = time.perf_counter()
        budget = max(0, min(10, (request.deadline_at - datetime.now(UTC)).total_seconds()))
        try:
            return await self._execute(request, actor_id=actor_id)
        finally:
            if self._metrics is not None:
                self._metrics.saturation(
                    "dependency_budget",
                    min(1, (time.perf_counter() - started) / budget) if budget else 1,
                )

    async def _execute(self, request: CapabilityAttempt, *, actor_id: str) -> dict[str, Any]:
        loop = asyncio.get_running_loop()
        remaining = min(10.0, (request.deadline_at - datetime.now(UTC)).total_seconds())
        if remaining <= 0:
            raise GatewayError(504)
        deadline = loop.time() + remaining
        dependency = "configuration_store"
        verified_revision: str | None = None
        with self._telemetry.span("capability.execute"):
            try:
                async with asyncio.timeout_at(deadline):
                    for _attempt in range(1 if request.single_attempt else 3):
                        # Re-read authority each pass: a revocation between attempts must win.
                        dependency = "configuration_store"
                        document = await self._repository.read_authority()
                        authority = PermissionAuthority.model_validate_json(json.dumps(document))
                        active = await self._repository.read_active()
                        read_pinned = self._read_pinned or self._repository.read_revision
                        pinned = await read_pinned(request.pinned_revision_id)
                        if active is None or pinned is None:
                            raise GatewayError(403)
                        if pinned.get("id") == request.pinned_revision_id:
                            verified_revision = request.pinned_revision_id
                        selected = self._policy.authorize(
                            request, pinned=pinned, current=active[0], authority=authority
                        )
                        if loop.time() >= deadline:
                            raise GatewayError(504)
                        try:
                            await self._repository.admit_capability(
                                request, if_match=document["_etag"], actor_id=actor_id
                            )
                        except PermissionConflict:
                            # The ETag moved (revocation or concurrent admit): authorize again.
                            continue
                        if loop.time() >= deadline:
                            raise GatewayError(504)
                        try:
                            dependency = (
                                "mcp" if selected.connection_id is not None else "public_tool"
                            )
                            result = await self._transport.execute(
                                selected, request_id=request.request_id, deadline=deadline
                            )
                        except RetryableCapabilityError:
                            # Only repeatable reads retry, and only with a fresh admission.
                            continue
                        return {
                            "requestId": request.request_id,
                            "sessionId": request.session_id,
                            "agentId": request.agent_id,
                            "agentEpoch": request.agent_epoch,
                            "result": self._policy.filter_result(selected, result),
                        }
                raise GatewayError(503)
            except GatewayError as error:
                if self._metrics is not None and error.status in {503, 504}:
                    self._metrics.dependency_failure(
                        dependency, "deadline" if error.status == 504 else "unavailable"
                    )
                raise
            except CapabilityInputRejected:
                raise GatewayError(422, revision_id=verified_revision) from None
            except PermissionError:
                raise GatewayError(403, revision_id=verified_revision) from None
            except TimeoutError:
                if self._metrics is not None:
                    self._metrics.dependency_failure(dependency, "deadline")
                raise GatewayError(504) from None
            except Exception:
                if self._metrics is not None:
                    self._metrics.dependency_failure(dependency, "unavailable")
                raise GatewayError(503) from None
