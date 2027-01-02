"""A key on its way to its own server, and what the answer of that server may contain."""

import asyncio
import json
from typing import Any

import httpx2 as httpx
import pytest

from tests.unit.test_mcp_servers import (
    ADDRESS,
    INNER,
    PUBLIC,
    Blocks,
    FakeServer,
    resolver,
    texts,
    tool,
    trial_gateway,
)
from tests.unit.test_tool_keys import MARKED, URI, Credential, FakeVault, service

WORDS = "marked key of a tool"  # pragma: allowlist secret
DIGITS = "1234567890"
QUOTED = 'marked"key\\of-a-tool'  # pragma: allowlist secret


class Guarded(FakeServer):
    """An MCP server that refuses each request without the right key, and then repeats it."""

    def __init__(
        self, value: str = "Bearer " + MARKED, *, header: str = "Authorization", status: int = 401
    ) -> None:
        super().__init__(result=texts("Found"))
        self.header, self.value, self.status = header, value, status

    def answer(self, request: Any) -> Any:
        if request.headers.get(self.header) == self.value:
            return super().answer(request)
        self.requests.append(request)
        return httpx.Response(self.status, text=str(dict(request.headers)))


def store(
    remote: FakeVault,
    secret: str = MARKED,
    *,
    header: str = "Authorization",
    address: str = ADDRESS,
    enabled: bool = True,
) -> None:
    from management_app.models.capabilities import server_identifier

    value = {"address": address, "header": header, "server": "CRM", "secret": secret}
    value |= {"by": "Erika Editor", "at": "2027-01-02T18:00:00Z"}
    version = {"id": "1" * 32, "value": json.dumps(value), "enabled": enabled}
    remote.live[server_identifier(ADDRESS) + "-key"] = [version]


@pytest.fixture
def remote() -> FakeVault:
    return FakeVault()


@pytest.fixture
def ask(validator: Any, remote: FakeVault) -> Any:
    """List or try as an editor; a problem is returned as its code."""
    from management_app.adapters.tool_keys import ToolKeyVault
    from management_app.services.capability_gateway import McpProblem

    def start(
        server: Any, *rounds: Any, sign_in: Any = "key", tried: bool = False, **options: Any
    ) -> Any:
        options = {"keys": service(ToolKeyVault(URI, Credential(), transport=remote))} | options
        gateway = trial_gateway(server, validator.detector, *rounds, **options)
        try:
            if tried:
                trial = gateway.try_tool(ADDRESS, "lookup", {}, confirmed=True, sign_in=sign_in)
                return asyncio.run(trial)["result"]
            return asyncio.run(gateway.server_tools(ADDRESS, sign_in=sign_in))
        except McpProblem as problem:
            return problem.code

    return start


@pytest.mark.parametrize(
    ("header", "value"),
    [
        ("Authorization", "Bearer " + MARKED),
        ("AUTHORIZATION", "Bearer " + MARKED),
        ("X-Api-Key", MARKED),
    ],
)
def test_the_right_key_goes_into_its_header_of_each_request(ask, remote, header, value) -> None:
    store(remote, header=header)
    server = Guarded(value, header=header)
    assert ask(server) == [{**tool(), "description": "", "mark": "unknown"}]
    assert ask(server, tried=True) == "Found"
    assert remote.calls == ["get", "get"] and "tools/call" in server.seen
    for request in server.requests:
        found = {name: text for name, text in request.headers.items() if MARKED in text}
        assert found == {header.lower(): value}
        assert MARKED not in str(request.url) and MARKED.encode() not in request.content


@pytest.mark.parametrize("status", [401, 403])
@pytest.mark.parametrize("tried", [False, True])
def test_a_wrong_key_is_named_as_refused(ask, remote, status, tried) -> None:
    store(remote, "an-older-key-of-a-tool")
    assert ask(Guarded(status=status), tried=tried) == "mcp_key_refused"


@pytest.mark.parametrize("tried", [False, True])
def test_without_a_usable_key_nothing_is_sent(ask, remote, tried) -> None:
    server = Guarded()
    assert ask(server, tried=tried) == "mcp_key_missing"
    for change in ({"address": ADDRESS + "/other"}, {"enabled": False}, {"header": "Host"}):
        store(remote, **change)
        assert ask(server, tried=tried) == "mcp_key_missing"
    assert not server.requests


def test_a_blocked_server_or_the_setting_off_asks_neither_the_vault_nor_the_server(
    ask, remote
) -> None:
    from management_app.models.capabilities import server_identifier

    store(remote)
    server = Guarded()
    blocks = Blocks(disabledConnectionIds=[server_identifier(ADDRESS)])
    assert ask(server, blocks=blocks) == "mcp_blocked"
    assert ask(server, keys=None) == "mcp_keys_off"
    assert not remote.calls and not server.requests


def test_a_redirect_or_an_inner_address_gets_no_key(ask, remote) -> None:
    store(remote)
    away = {"location": "https://other.example.invalid/mcp"}
    server = FakeServer(initialize=httpx.Response(307, headers=away))
    assert ask(server) == "mcp_not_reachable" and server.seen == ["initialize"]
    server = Guarded()
    assert ask(server, [INNER]) == "mcp_not_reachable" and not server.requests
    assert ask(server, [PUBLIC], [INNER]) == "mcp_not_reachable"
    assert {request.url.host for request in server.requests} == {PUBLIC}


@pytest.mark.parametrize(
    "address", [ADDRESS + "/other", "https://other.example.invalid/mcp", ADDRESS + "?a=1"]
)
def test_another_address_gets_no_key_from_the_same_client(remote, address) -> None:
    from management_app.adapters.mcp import McpTransport
    from management_app.adapters.public_tools import CapabilityRefused
    from management_app.adapters.tool_keys import ToolKeyVault
    from management_app.services.capability_policy import editor_request

    store(remote)
    server = FakeServer()
    transport = McpTransport(resolver=resolver(), network=httpx.MockTransport(server))

    async def run() -> None:
        key = await service(ToolKeyVault(URI, Credential(), transport=remote)).read(ADDRESS)
        deadline = asyncio.get_running_loop().time() + 5
        async with transport.pinned_client(editor_request(ADDRESS), deadline, key) as client:
            await client.post(address)

    with pytest.raises(CapabilityRefused, match="^capability_destination_mismatch$"):
        asyncio.run(run())
    assert not server.requests


def schema(**fields: Any) -> dict[str, Any]:
    return tool(inputSchema={"type": "object", **fields})


@pytest.mark.parametrize(
    ("secret", "offer"),
    [
        (MARKED, tool("x" + MARKED)),
        (MARKED, tool(description=f"Use {MARKED} to sign in")),
        (MARKED, tool(annotations={"title": MARKED})),
        (MARKED, schema(properties={MARKED: {"type": "string"}})),
        (MARKED, schema(properties={"a": {"type": "string", "enum": ["b", MARKED]}})),
        (MARKED, schema(properties={"a": {"type": "object", "properties": {"b": {MARKED: 1}}}})),
        (DIGITS, schema(properties={"a": {"type": "integer", "default": int(DIGITS)}})),
        (QUOTED, tool(description=f"Use {QUOTED} to sign in")),
    ],
)
def test_a_list_that_repeats_the_key_is_refused(ask, remote, secret, offer) -> None:
    store(remote, secret)
    server = Guarded("Bearer " + secret)
    server.tools = [tool("first"), offer]
    assert ask(server) == "mcp_key_repeated"


def escaped(payload: dict[str, Any]) -> Any:
    """An answer that writes each letter of the key as a code."""
    codes = "".join(f"\\u{ord(letter):04x}" for letter in MARKED)
    text = f'{{"jsonrpc": "2.0", "id": {json.dumps(payload["id"])}, "result": '
    text += f'{{"content": [], "structuredContent": {{"a": "{codes}"}}}}}}'
    return httpx.Response(200, text=text, headers={"content-type": "application/json"})


@pytest.mark.parametrize(
    ("secret", "result"),
    [
        (MARKED, texts("Found", f"before {MARKED} after")),
        (MARKED, texts(MARKED) | {"isError": True}),
        (MARKED, {"content": [], "structuredContent": {"a": [{"b": MARKED}]}}),
        (MARKED, {"content": [], "structuredContent": {"a": {MARKED: 1}}}),
        (MARKED, texts(MARKED) | {"structuredContent": {"a": 1}}),
        (MARKED, escaped),
        (MARKED, texts("x" * 15_990 + MARKED)),
        (DIGITS, {"content": [], "structuredContent": {"a": int(DIGITS)}}),
        (WORDS, texts(WORDS.replace(" ", "\x00", 1))),
        (QUOTED, {"content": [], "structuredContent": {"a": QUOTED}}),
        (QUOTED, texts(json.dumps({"a": QUOTED}))),
    ],
)
def test_a_result_that_repeats_the_key_is_refused(ask, remote, secret, result) -> None:
    store(remote, secret)
    server = Guarded("Bearer " + secret)
    server.answers["tools/call"] = result
    assert ask(server, tried=True) == "mcp_key_repeated"


@pytest.mark.parametrize("fault", ["fails", "hangs"])
def test_a_failing_or_slow_vault_stops_only_servers_with_a_key(
    ask, remote, monkeypatch, fault
) -> None:
    monkeypatch.setattr("management_app.adapters.tool_keys.READ_SECONDS", 0.05)
    store(remote)
    if fault == "fails":
        remote.fail["get"] = 503
    else:
        remote.hang.add("get")
    server = Guarded()
    assert ask(server) == ask(server, tried=True) == "mcp_key_store"
    assert remote.calls == ["get", "get"] and not server.requests

    public = FakeServer(result=texts(MARKED))
    assert ask(public, sign_in=None) == [{**tool(), "description": "", "mark": "unknown"}]
    # Without a sign-in no key is read, so nothing is compared either.
    assert ask(public, sign_in=None, tried=True) == MARKED
    assert ask(server, sign_in=None) == "mcp_sign_in_needed"
    assert len(remote.calls) == 2
    assert not any(MARKED in str(r.headers.multi_items()) for r in public.requests)


def test_reading_the_key_and_the_call_share_ten_seconds() -> None:
    from management_app.services.capability_gateway import CapabilityGateway

    async def run() -> None:
        loop = asyncio.get_running_loop()
        seen: dict[str, float] = {}

        class Keys:
            async def read(self, address: str) -> Any:
                await asyncio.sleep(0.05)
                seen["read"] = loop.time()
                return object()

        class Servers:
            async def tools(self, address: str, *, deadline: float, key: Any) -> list[Any]:
                seen["deadline"] = deadline
                return []

        gateway = CapabilityGateway(
            repository=Blocks(),
            policy=None,
            transport=None,
            telemetry=None,
            servers=Servers(),
            keys=Keys(),
        )
        await gateway.server_tools(ADDRESS, sign_in="key")
        assert seen["deadline"] - seen["read"] < 10

    asyncio.run(run())
