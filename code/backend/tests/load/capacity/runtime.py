"""The real runtime as a program of its own, next to the stand-ins (feature 735).

It is put together as in an environment, with the real adapters. Only their addresses lead to the
stand-ins, and only this process raises the limit of calls.
"""

import base64
import json
import sys
import time
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import httpx
import uvicorn
from annotated_types import MaxLen
from azure.cosmos.aio import CosmosClient
from fastapi import HTTPException

from caller_runtime.adapters import foundry_text
from caller_runtime.adapters.azure_clients import AzureClients
from caller_runtime.adapters.gpt_live import LiveSocket, sdk_socket
from caller_runtime.composition import RuntimeOptions
from caller_runtime.domain.conversation import TestAuthority
from caller_runtime.live import LiveConversationRuntime
from caller_runtime.main import create_app
from tests import conftest
from tests.integration import test_conversation
from tests.model_server import ToLocal

HOST = "127.0.0.1"
WORKLOAD = "capacity-measurement"


def raise_limit(calls: int) -> None:
    """Let the stored record hold `calls`, in this process only."""
    TestAuthority.model_fields["slots"].metadata[:] = [MaxLen(calls)]
    TestAuthority.model_rebuild(force=True)


def options() -> dict[str, Any]:
    reviewed = test_conversation.reviewed_runtime_options.__wrapped__()  # type: ignore[attr-defined]
    return {**reviewed, "records_enabled": True, "max_clock_skew_seconds": 1.0}


def configuration() -> dict[str, Any]:
    """The published version of the tests, without pytest."""
    graph: Any = conftest.community_configuration.__wrapped__()  # type: ignore[attr-defined]
    for fixture in (conftest.community_configuration_v2, conftest.revision_document_v2):
        graph = fixture.__wrapped__(graph)  # type: ignore[attr-defined]
    found: dict[str, Any] = conftest.runtime_revision_v2.__wrapped__(None, graph)()  # type: ignore[attr-defined]
    return found


class Credential:
    async def get_token(self, *scopes: str, **options: Any) -> SimpleNamespace:
        return SimpleNamespace(token="synthetic", expires_on=int(time.time()) + 86400)

    async def close(self) -> None:
        pass


class Identity:
    async def require_runtime(self, request: Any) -> str:
        if request.headers.get("authorization") != WORKLOAD:
            raise HTTPException(401)
        return WORKLOAD


def database(url: str, **policy: Any) -> CosmosClient:
    """The real client, as `AzureClients` sets it up."""
    # The stand-in accepts every key, so this one is made up.
    policy["credential"] = base64.b64encode(b"synthetic").decode()
    return CosmosClient(url, enable_endpoint_discovery=False, **policy)


def build(*, peers: int, calls: int, key: str) -> LiveConversationRuntime:
    revision = configuration()

    async def published(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=revision, headers={"etag": '"capacity"'})

    async def voice(_url: str, *, token: str, **connection: Any) -> LiveSocket:
        # The stand-in has no certificate.
        connection.pop("ssl", None)
        return await sdk_socket(f"http://{HOST}:{peers}", token=token, **connection)

    # As in an environment: each call opens connections of its own and closes them at its end.
    foundry_text.connection_pool = lambda: ToLocal(peers)
    clients = AzureClients(
        SimpleNamespace(  # type: ignore[arg-type]
            azure_client_id="capacity",
            cosmos_endpoint=f"http://{HOST}:{peers}",
            cosmos_database="capacity",
            records_enabled=True,
        ),
        credential_factory=lambda **_: Credential(),
        cosmos_factory=database,
    )
    return LiveConversationRuntime(
        clients=clients,
        http=httpx.AsyncClient(),
        options=RuntimeOptions(**options()),
        owner_id="capacity-measurement",
        container_factory=clients.container,
        history_scripts=clients.history_scripts,
        credential_factory=clients.credential,
        workload_identity=Identity(),
        verification_keys={"capacity": key.encode()},
        utc_now=lambda: datetime.now(UTC),
        monotonic=time.monotonic,
        configuration_transport=httpx.MockTransport(published),
        live_socket_factory=voice,
        max_calls=calls,
    )


if __name__ == "__main__":
    given = json.loads(sys.argv[1])
    raise_limit(given["calls"])
    runtime = build(peers=given["peers"], calls=given["calls"], key=given["key"])
    # As in the Dockerfile.
    uvicorn.run(
        create_app(runtime=runtime),
        host=HOST,
        port=given["port"],
        loop="asyncio",
        ws_max_size=65536,
        forwarded_allow_ips="*",
    )
