"""Public MCP servers that an editor adds: which addresses are used and what ends a call."""

import asyncio
import json
import time

import httpx2 as httpx
import pytest

ADDRESS = "https://docs.example.invalid/mcp"
PUBLIC = "93.184.216.34"
INNER = "10.60.0.4"


class FakeServer:
    """An MCP server behind a fake network; `answers` replaces an answer by method name."""

    def __init__(self, *, tools=None, result=None, **answers):
        self.tools = [{"name": "lookup", "inputSchema": {"type": "object"}}]
        self.tools = self.tools if tools is None else tools
        self.result = result or {"content": [], "structuredContent": {"name": "Found"}}
        self.answers, self.seen, self.requests = answers, [], []

    async def __call__(self, request):
        """Stream every answer, because a real one is counted while it is read."""
        answer = self.answer(request)
        if answer.is_stream_consumed:
            return httpx.Response(
                answer.status_code,
                headers=answer.headers,
                stream=httpx.ByteStream(answer.content),
            )
        return answer

    def answer(self, request):
        payload = json.loads(request.content) if request.content else {}
        method = payload.get("method", request.method)
        self.seen.append(method)
        self.requests.append(request)
        answer = self.answers.get(method)
        if callable(answer):
            answer = answer(payload)
        if isinstance(answer, httpx.Response):
            return answer
        if request.method in {"GET", "DELETE"}:
            return httpx.Response(405)
        if "id" not in payload:
            return httpx.Response(202)
        if method == "initialize":
            answer = {
                "protocolVersion": payload["params"]["protocolVersion"],
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "synthetic", "version": "1"},
                "instructions": "MARKED-SERVER-INSTRUCTIONS",
            }
        elif method == "tools/list":
            answer = answer or {"tools": self.tools}
        else:
            answer = answer or self.result
        return httpx.Response(
            200,
            json={"jsonrpc": "2.0", "id": payload["id"], "result": answer},
            headers={"mcp-session-id": "synthetic-session"},
        )


def resolver(*rounds):
    """Return each round of addresses once and repeat the last one."""
    remaining = list(rounds or [[PUBLIC]])

    async def resolve(host):
        return remaining.pop(0) if len(remaining) > 1 else remaining[0]

    return resolve


def selected(address=ADDRESS):
    from management_app.services.capability_policy import AuthorizedCapability

    return AuthorizedCapability(
        tool_id="tool",
        action_id="lookup",
        destination=address,
        connection_id="server",
        credential_ref=None,
        output_allowlist=("name",),
        _inputs=b"{}",
    )


async def call(server, *rounds, seconds=5.0):
    from management_app.adapters.mcp import McpTransport

    transport = McpTransport(resolver=resolver(*rounds), network=httpx.MockTransport(server))
    deadline = asyncio.get_running_loop().time() + seconds
    return await transport.execute(selected(), request_id="request", deadline=deadline)


def refused(server, *rounds):
    with pytest.raises(RuntimeError, match="^capability_transport_unavailable$"):
        asyncio.run(call(server, *rounds))


@pytest.mark.parametrize(
    "value",
    [
        "10.0.0.1",
        "127.0.0.1",
        "100.64.0.1",
        "169.254.169.254",
        "168.63.129.16",
        "224.0.0.1",
        "239.1.2.3",
        "192.0.0.9",
        "192.0.0.10",
        "192.31.196.1",
        "192.52.193.1",
        "192.88.99.1",
        "192.175.48.1",
        "255.255.255.255",
        "0.0.0.0",
        "64:ff9b::a00:1",
        "64:ff9b:1::a00:1",
        "2002:a00:1::",
        "::ffff:93.184.216.34",
        "2606:2800:220:1:248:1893:25c8:1946",
        "not-an-address",
        "",
    ],
)
def test_an_address_that_is_not_public_ipv4_is_refused(value):
    from management_app.services.capability_policy import public_address

    assert not public_address(value)


@pytest.mark.parametrize("value", [PUBLIC, "13.107.246.45", "8.8.8.8", "192.0.1.1"])
def test_a_public_ipv4_address_is_accepted(value):
    from management_app.services.capability_policy import public_address

    assert public_address(value)


@pytest.mark.parametrize(
    "value",
    [
        "http://docs.example.invalid/mcp",
        "HTTPS://docs.example.invalid/mcp",
        "https://Docs.example.invalid/mcp",
        "https://döcs.example.invalid/mcp",
        "https://docs。example.invalid/mcp",
        "https://docs.example.invalid./mcp",
        "https://docs.example.invalid:443/mcp",
        "https://docs.example.invalid:/mcp",
        "https://docs.example.invalid:8443/mcp",
        "https://user@docs.example.invalid/mcp",
        "https://user" + ":word@docs.example.invalid/mcp",
        "https://@docs.example.invalid/mcp",
        "https://docs.example.invalid/mcp?key=value",
        "https://docs.example.invalid/mcp?",
        "https://docs.example.invalid/mcp#part",
        "https://docs.example.invalid/mcp#",
        "https://docs.example.invalid/./mcp",
        "https://docs.example.invalid/a/../mcp",
        "https://docs.example.invalid/mcp/..",
        "https://docs.example.invalid/mcp/.",
        "https://docs.example.invalid/a/%2e%2E/mcp",
        "https://docs.example.invalid\\mcp",
        "https://docs.example.invalid/m cp",
        "https://docs.example.invalid/mcp\n",
        "https://docs.example.invalid/möp",
        "https://localhost/mcp",
        "https://server/mcp",
        "https://server.localhost/mcp",
        "https://server.local/mcp",
        "https://server.internal/mcp",
        "https://93.184.216.34/mcp",
        "https://93.55318/mcp",
        "https://1572395042/mcp",
        "https://0x5d.0xb8.0xd8.0x22/mcp",
        "https://0135.0270.0330.042/mcp",
        "https://[2606:2800:220:1:248:1893:25c8:1946]/mcp",
        "https://docs..invalid/mcp",
        "https://-docs.example.invalid/mcp",
        "https:///mcp",
        "",
    ],
)
def test_an_address_with_another_spelling_is_refused(value):
    from management_app.services.capability_policy import public_destination

    with pytest.raises(ValueError, match="^invalid_capability_destination$"):
        public_destination(value)


@pytest.mark.parametrize(
    "value",
    [
        "https://learn.microsoft.com/api/mcp",
        "https://docs.example.invalid",
        "https://docs.example.invalid/a.b/..c/mcp/",
        "https://xn--dcs-sna.example.invalid/mcp",
    ],
)
def test_a_normal_address_is_accepted_unchanged(value):
    from management_app.services.capability_policy import public_destination

    assert public_destination(value) == value


def test_lookup_and_certificate_use_the_stored_spelling():
    names = []

    async def resolve(host):
        names.append(host)
        return [PUBLIC]

    async def scenario():
        from management_app.adapters.mcp import McpTransport

        server = FakeServer()
        transport = McpTransport(resolver=resolve, network=httpx.MockTransport(server))
        address = "https://xn--dcs-sna.example.invalid/mcp"
        deadline = asyncio.get_running_loop().time() + 5
        await transport.execute(selected(address), request_id="request", deadline=deadline)
        return server

    server = asyncio.run(scenario())
    assert set(names) == {"xn--dcs-sna.example.invalid"}
    assert len(names) == len(server.requests)
    for request in server.requests:
        assert request.url.host == PUBLIC
        assert request.extensions["sni_hostname"] == "xn--dcs-sna.example.invalid"
        assert request.headers["host"] == "xn--dcs-sna.example.invalid"
        assert request.headers["accept-encoding"] == "identity"


def test_only_ipv4_is_looked_up(monkeypatch):
    import socket

    from management_app.adapters import public_tools

    families = []

    async def scenario():
        async def getaddrinfo(host, port, *, family=0, type=0):
            families.append(family)
            return [(family, type, 6, "", (PUBLIC, port))]

        monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", getaddrinfo)
        return await public_tools.resolve_public("docs.example.invalid")

    assert asyncio.run(scenario()) == [PUBLIC]
    assert families == [socket.AF_INET]


def test_a_server_that_answers_background_requests_with_405_works():
    server = FakeServer()
    assert asyncio.run(call(server)) == {"name": "Found"}
    assert {"GET", "DELETE", "tools/call"} <= set(server.seen)


@pytest.mark.parametrize("position", range(4))
def test_a_name_that_points_to_an_inner_address_ends_the_call(position):
    server = FakeServer()
    refused(server, *[[PUBLIC]] * position, [PUBLIC, INNER])
    assert len(server.seen) == position


@pytest.mark.parametrize("method", ["GET", "DELETE", "notifications/initialized"])
def test_a_refused_background_request_ends_the_call(method):
    server = FakeServer(
        **{method: httpx.Response(307, headers={"location": "https://10.60.0.4/mcp"})}
    )
    refused(server)
    assert method in server.seen


@pytest.mark.parametrize("encoding", ["gzip", "br", "identity, gzip", "GZIP", ""])
@pytest.mark.parametrize("method", ["initialize", "GET"])
def test_a_compressed_answer_is_refused_before_it_is_unpacked(encoding, method):
    def answer(payload):
        return httpx.Response(
            200,
            headers={"content-encoding": encoding, "content-type": "text/event-stream"},
            stream=httpx.ByteStream(b"never unpacked"),
        )

    refused(FakeServer(**{method: answer}))


def test_an_answer_marked_as_identity_is_accepted():
    def answer(payload):
        result = {"tools": [{"name": "lookup", "inputSchema": {"type": "object"}}]}
        return httpx.Response(
            200,
            headers={"content-encoding": "identity"},
            json={"jsonrpc": "2.0", "id": payload["id"], "result": result},
        )

    assert asyncio.run(call(FakeServer(**{"tools/list": answer}))) == {"name": "Found"}


def catalog(size, **more):
    return {
        "tools": [{"name": "lookup", "inputSchema": {"type": "object"}, "description": "x" * size}],
        **more,
    }


def test_an_answer_may_have_512_kib_and_not_more():
    assert asyncio.run(call(FakeServer(**{"tools/list": catalog(500 * 1024)})))
    refused(FakeServer(**{"tools/list": catalog(512 * 1024)}))


def test_a_background_answer_beyond_the_limit_ends_the_call():
    def answer(payload):
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=b": " + b"x" * (512 * 1024) + b"\n\n",
        )

    refused(FakeServer(GET=answer))


def test_one_call_may_have_one_mebibyte_and_not_more():
    pages = iter(range(4))

    def answer(payload):
        page = next(pages)
        tools = catalog(400 * 1024)["tools"] if page == 0 else []
        result = {"tools": tools, "nextCursor": f"page-{page}"}
        if page:
            result["_meta"] = {"text": "x" * 400 * 1024}
        if page == 3:
            del result["nextCursor"]
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": payload["id"], "result": result})

    server = FakeServer(**{"tools/list": answer})
    refused(server)
    assert server.seen.count("tools/list") == 3


def test_one_call_may_have_32_requests_and_not_more():
    from management_app.adapters.public_tools import PinnedTransport

    async def scenario():
        server = FakeServer()
        transport = PinnedTransport(
            destination=ADDRESS,
            resolver=resolver(),
            network=httpx.MockTransport(server),
            deadline=asyncio.get_running_loop().time() + 5,
        )
        async with httpx.AsyncClient(transport=transport) as client:
            for _ in range(32):
                await client.get(ADDRESS)
            with pytest.raises(RuntimeError, match="capability_request_limit"):
                await client.get(ADDRESS)
        assert transport.refused and len(server.seen) == 32

    asyncio.run(scenario())


@pytest.mark.parametrize("other", ["https://docs.example.invalid/other", "https://x.invalid/mcp"])
def test_another_path_or_name_is_refused_and_blocks_later_requests(other):
    from management_app.adapters.public_tools import PinnedTransport

    async def scenario():
        server = FakeServer()
        transport = PinnedTransport(
            destination=ADDRESS,
            resolver=resolver(),
            network=httpx.MockTransport(server),
            deadline=asyncio.get_running_loop().time() + 5,
        )
        async with httpx.AsyncClient(transport=transport) as client:
            for address in (other, ADDRESS):
                with pytest.raises(RuntimeError, match="capability_destination_mismatch"):
                    await client.get(address)
        assert server.seen == []

    asyncio.run(scenario())


def test_a_server_that_never_answers_ends_with_a_timeout():
    async def never(request):
        await asyncio.sleep(60)

    started = time.monotonic()
    with pytest.raises(TimeoutError):
        asyncio.run(call(never, seconds=0.2))
    assert time.monotonic() - started < 5


def offers(server, *rounds, seconds=5.0):
    from management_app.adapters.mcp import McpTransport

    async def run():
        transport = McpTransport(resolver=resolver(*rounds), network=httpx.MockTransport(server))
        deadline = asyncio.get_running_loop().time() + seconds
        return await transport.tools(ADDRESS, deadline=deadline)

    return asyncio.run(run())


def no_list(server, *rounds, seconds=5.0):
    from management_app.services.capability_gateway import McpProblem

    with pytest.raises(McpProblem) as problem:
        offers(server, *rounds, seconds=seconds)
    assert problem.value.__cause__ is None
    return problem.value.code


def tool(name="lookup", **fields):
    return {"name": name, "inputSchema": {"type": "object"}, **fields}


@pytest.mark.parametrize(
    "fields,mark,problem",
    [
        ({"annotations": {"readOnlyHint": True}}, "reads", None),
        ({}, "unknown", None),
        ({"annotations": {"title": "Lookup"}}, "unknown", None),
        ({"annotations": {"readOnlyHint": False}}, "changes", "changes_data"),
        ({"annotations": {"destructiveHint": True}}, "changes", "changes_data"),
        (
            {"annotations": {"readOnlyHint": True, "destructiveHint": True}},
            "changes",
            "changes_data",
        ),
        ({"description": "x" * 4096}, "unknown", None),
        ({"description": "x" * 4097}, "unknown", "too_large"),
        ({"name": "n" * 129}, "unknown", "too_large"),
        ({"inputSchema": {"type": "object", "title": "x" * 16_384}}, "unknown", "too_large"),
        (
            {"inputSchema": {"type": "object", "properties": {"a": {"type": "strin"}}}},
            "unknown",
            "invalid_inputs",
        ),
        ({"name": " lookup"}, "unknown", "invalid_inputs"),
    ],
)
def test_a_list_says_what_the_server_says_and_why_a_tool_cannot_be_chosen(fields, mark, problem):
    wanted = tool(**fields)
    server = FakeServer(tools=[wanted, tool("other")])
    shown, other = offers(server)
    assert other == {**tool("other"), "description": "", "mark": "unknown"}
    assert shown["mark"] == mark and shown.get("problem") == problem
    assert shown["name"] == wanted["name"] and shown["inputSchema"] == wanted["inputSchema"]
    assert shown["description"] == wanted.get("description", "")
    assert "tools/call" not in server.seen


@pytest.mark.parametrize(
    "server,rounds,code",
    [
        (FakeServer(initialize=httpx.Response(401)), (), "mcp_sign_in_needed"),
        (FakeServer(initialize=httpx.Response(403)), (), "mcp_sign_in_needed"),
        (FakeServer(**{"tools/list": httpx.Response(401)}), (), "mcp_sign_in_needed"),
        (FakeServer(initialize=httpx.Response(200, html="<p>Hello")), (), "mcp_not_a_server"),
        (FakeServer(initialize=httpx.Response(404)), (), "mcp_not_a_server"),
        (FakeServer(initialize=httpx.Response(405)), (), "mcp_not_a_server"),
        (FakeServer(tools=[tool(), tool()]), (), "mcp_not_a_server"),
        (FakeServer(tools=[{"name": "lookup", "inputSchema": 1}]), (), "mcp_not_a_server"),
        (FakeServer(tools=[]), (), "mcp_no_tools"),
        (FakeServer(tools=[tool(f"t{n}") for n in range(129)]), (), "mcp_too_many_tools"),
        (FakeServer(tools=[tool(f"t{n}") for n in range(257)]), (), "mcp_too_many_tools"),
        (FakeServer(initialize=httpx.Response(503)), (), "mcp_not_reachable"),
        (
            FakeServer(initialize=httpx.Response(302, headers={"location": ADDRESS})),
            (),
            "mcp_not_reachable",
        ),
        (FakeServer(**{"tools/list": httpx.Response(500)}), (), "mcp_not_reachable"),
        (FakeServer(tools=[tool(description="x" * 600_000)]), (), "mcp_not_reachable"),
        (FakeServer(), ([INNER],), "mcp_not_reachable"),
        (FakeServer(), ([],), "mcp_not_reachable"),
        (FakeServer(), ([PUBLIC], [INNER]), "mcp_not_reachable"),
    ],
)
def test_each_problem_of_a_server_has_one_code(server, rounds, code):
    assert no_list(server, *rounds) == code


def test_a_host_without_connection_and_a_slow_one_have_their_own_codes():
    def closed(request):
        raise httpx.ConnectError("refused", request=request)

    async def slow(request):
        await asyncio.sleep(5)

    assert no_list(closed) == "mcp_not_reachable"
    assert no_list(slow, seconds=0.2) == "mcp_too_slow"


def test_at_most_128_tools_over_several_pages_are_listed():
    def page(payload):
        cursor = (payload["params"] or {}).get("cursor") if payload.get("params") else None
        names = range(64) if cursor is None else range(64, 128)
        rest = {"nextCursor": "second"} if cursor is None else {}
        answer = {"tools": [tool(f"t{n}") for n in names], **rest}
        body = {"jsonrpc": "2.0", "id": payload["id"], "result": answer}
        return httpx.Response(200, json=body)

    assert len(offers(FakeServer(**{"tools/list": page}))) == 128


def test_a_fifth_request_at_the_same_time_is_refused_and_the_next_one_works():
    from management_app.services.capability_gateway import CapabilityGateway, McpProblem

    async def run():
        release, started = asyncio.Event(), asyncio.Semaphore(0)

        class Servers:
            async def tools(self, address, *, deadline):
                started.release()
                await release.wait()
                return [address]

        gateway = CapabilityGateway(
            repository=None, policy=None, transport=None, telemetry=None, servers=Servers()
        )
        tasks = [asyncio.create_task(gateway.server_tools(ADDRESS)) for _ in range(4)]
        for _ in tasks:
            await started.acquire()
        with pytest.raises(McpProblem, match="^mcp_busy$"):
            await gateway.server_tools(ADDRESS)
        tasks[0].cancel()
        await asyncio.gather(tasks[0], return_exceptions=True)
        release.set()
        assert await asyncio.gather(*tasks[1:]) == [[ADDRESS]] * 3
        assert await gateway.server_tools(ADDRESS) == [ADDRESS]

    asyncio.run(run())
