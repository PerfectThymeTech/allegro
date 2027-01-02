"""Public MCP servers that an editor adds: which addresses are used and what ends a call."""

import asyncio
import copy
import json
import time
from datetime import UTC, datetime, timedelta

import httpx2 as httpx
import pytest
from referencing.exceptions import Unresolvable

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


TEXT = {"type": "string"}
CHAIN = {f"d{n}": {"allOf": [{"$ref": f"#/$defs/d{n + 1}"}] * 2} for n in range(18)} | {"d18": {}}
REFERENCE = "http://inner.example.invalid/schema"
MANY = [{"n": n} for n in range(1300)]
OLD = "http://json-schema.org/draft-04/schema#"
LONG = {
    "number": {"const": 10**4200},
    "text": {"const": "x" * 4000},
    "name": {"required": [], "properties": {"y" * 4000: {}}},
}
DEEP: dict = {"type": "string"}
for _ in range(150):
    DEEP = {"not": DEEP}
SLOW = {
    "a name": {"pattern": TEXT, "$id": TEXT},
    "pattern": {"type": "object", "properties": {"q": TEXT | {"pattern": "^(a+)+$"}}},
    "pattern of names": {"type": "object", "patternProperties": {"^(a+)+$": TEXT}},
    "unevaluated": {"type": "object", "unevaluatedProperties": False},
    "chain": {"type": "object", "$ref": "#/$defs/d0", "$defs": CHAIN},
    "loop": {"type": "object", "properties": {"q": {"$ref": "#"}}},
    "nowhere": {"type": "object", "$ref": "#/$defs/none"},
    "decoy of a name": {"type": "object", "$ref": "#/$defs/d~0", "$defs": {"d~0": {}, "d~": TEXT}},
    "decoy of a place": {"type": "object", "$ref": "#/%24defs/d0", "%24defs": {"d0": {}}},
    "recursive": {"type": "object", "properties": {"q": {"$recursiveRef": "#"}}},
    "types": {"type": "object", "properties": {"q": {"type": MANY}}},
    "required": {"type": "object", "properties": {"q": {"required": MANY}}},
    "unique": {"type": "object", "properties": {"q": {"allOf": [{"uniqueItems": True}] * 10}}},
    "unique by a number": {
        "type": "object",
        "properties": {"q": {"allOf": [{"uniqueItems": 1}] * 10}},
    },
    "place without a check": {
        "type": "object",
        "default": {"allOf": [{"type": "array"}]},
        "properties": {"q": {"$ref": "#/default"}},
    },
    "older part": {"type": "object", "$defs": {"d0": {"$schema": OLD, "id": "#x/$defs/d0"}}},
    **{
        f"long {key}": {
            "type": "object",
            "properties": {"q": {"anyOf": [{"$ref": f"#/$defs/{key}"}] * 30}},
            "$defs": LONG,
        }
        for key in LONG
    },
    "deep": {"type": "object", "properties": {"q": DEEP}},
    "reference": {"type": "object", "$ref": REFERENCE},
    "hidden reference": {
        "type": "object",
        "$ref": "#/$defs/$defs",
        "$defs": {
            "$defs": {
                "$schema": "http://json-schema.org/draft-04/schema#",
                "$id": REFERENCE,
                "allOf": [{"$ref": "#/zz"}],
                "properties": {"q": {"$ref": "#/zz"}},
            }
        },
    },
}


@pytest.fixture
def fetched(monkeypatch):
    """The addresses that the schema library would have opened, without our checks."""
    opened = []

    def urlopen(request, *args, **kwargs):
        opened.append(getattr(request, "full_url", request))
        raise OSError("closed")

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    return opened


@pytest.mark.parametrize("key", ["reference", "hidden reference"])
def test_a_schema_never_makes_the_console_open_an_address(attempt, fetched, key):
    from management_app.services.configuration_validation import fits

    with pytest.raises(Unresolvable):
        fits(SLOW[key], {"q": "x"})
    offer = tool(inputSchema=SLOW[key])
    assert attempt(FakeServer(tools=[offer]), {"q": "x"}) == "mcp_inputs_invalid"
    assert fetched == []


@pytest.mark.parametrize("key", list(SLOW)[1:])
def test_a_schema_that_could_take_long_cannot_be_published(validator, configuration_graph, key):
    from tests.conftest import with_console_server

    graph = with_console_server(configuration_graph, ADDRESS)
    graph["mcpConnections"][-1]["reviewedCapabilityCatalog"][0]["inputSchema"] = SLOW[key]
    rules = {issue["rule_id"] for issue in validator.validate(graph, publishing=True)}
    assert rules & {"input_schema", "document_depth"}


@pytest.mark.parametrize(
    "first,second,same",
    [
        ({"a": [1, {"b": "x"}]}, {"a": [1, {"b": "x"}]}, True),
        ({"const": 1}, {"const": True}, False),
        ({"default": [False]}, {"default": [0]}, False),
        ({"maximum": 1}, {"maximum": 1.0}, True),
        ({"a": 1}, {"a": 1, "b": 1}, False),
        ({"enum": [1]}, {"enum": [1, 2]}, False),
    ],
)
def test_two_offers_are_the_same_only_if_json_says_so(first, second, same):
    from management_app.models.capabilities import same_offer

    assert same_offer(first, second) is same


def test_characters_that_an_editor_cannot_see_are_shown_as_codes():
    from management_app.state.mcp_servers import _inputs, _text

    hidden = "Find\U000e0061\u200b\u202e\ufe0f \xfcber\nall"
    shown = "Find\\u{e0061}\\u{200b}\\u{202e}\\u{fe0f} \xfcber\nall"
    schema = {"type": "object", "properties": {"q": {"description": hidden}}}
    assert shown in _text({"mark": "reads", "description": hidden, "inputSchema": {}})
    assert _inputs(schema)[0]["description"] == shown
    texts = [
        _text({"mark": "reads", "description": text, "inputSchema": {}})
        for text in ("\u200b", "\\u{200b}", "\u2800", " ")
    ]
    assert len(set(texts)) == 4 and "\\u{2800}" in texts[2]


def test_inputs_that_are_no_plain_list_of_names_can_be_entered_as_json():
    from management_app.services.configuration_validation import fits
    from management_app.state.mcp_servers import _entered, _inputs

    query = {
        "type": "object",
        "properties": {"query": {"type": "string"}},
        "required": ["query"],
    }
    schema = {"$ref": "#/$defs/search", "$defs": {"search": query}}
    (field,) = _inputs(schema)
    assert field["needed"] == "yes" and "query" in field["description"]
    entered = _entered(schema, {field["field"]: '{"query": "storage"}'})
    assert entered == {"query": "storage"} and fits(schema, entered)
    for text in ("", "storage", "[1]", '{"query": "storage",}'):
        assert _entered(schema, {field["field"]: text}) is None
    assert _entered(schema, {field["field"]: "{}"}) == {}
    # Also if only a part of the inputs stands in the plain list.
    mixed = schema | {"properties": {"limit": {"type": "integer"}}}
    (field,) = _inputs(mixed)
    entered = _entered(mixed, {field["field"]: '{"query": "storage", "limit": 1}'})
    assert entered == {"query": "storage", "limit": 1} and fits(mixed, entered)
    # A plain list keeps one field for each name, and a tool without inputs has none.
    assert [field["name"] for field in _inputs(query)] == ["query"]
    assert _inputs({"type": "object"}) == [] and _entered({"type": "object"}, {}) == {}


def test_the_list_of_changes_shows_characters_that_nobody_can_see(capability_graph):
    from management_app.services.revision_changes import compare
    from tests.conftest import with_console_server

    before = with_console_server(capability_graph, lookup="Finds.")
    after = with_console_server(capability_graph, lookup="Finds.\U000e0061")
    found = json.dumps(compare(before, after), ensure_ascii=False)
    assert "Finds.\\\\u{e0061}" in found and "\U000e0061" not in found


def test_usual_inputs_with_references_and_lists_can_be_chosen():
    from management_app.services.configuration_validation import slow_schema

    names = {"type": "array", "uniqueItems": True, "items": {"$ref": "#/$defs/name"}}
    fields = {f"input_{n}": TEXT | {"description": "One of many."} for n in range(150)}
    either = {"anyOf": [TEXT, {"type": "null"}], "enum": ["a", 1, None], "default": None}
    schema = {"type": "object", "properties": fields | {"names": names, "either": either}}
    assert not slow_schema(schema | {"required": list(fields), "$defs": {"name": TEXT}})


def test_a_long_list_of_costly_tools_is_read_quickly():
    schemas = [SLOW["types"]] * 30
    started = time.perf_counter()
    found = offers(FakeServer(tools=[tool(f"t{n}", inputSchema=s) for n, s in enumerate(schemas)]))
    assert {item["problem"] for item in found} == {"invalid_inputs"}
    assert time.perf_counter() - started < 2


def test_reading_many_tools_ends_in_time_and_lets_others_go_on(monkeypatch):
    from management_app.adapters.mcp import McpTransport
    from management_app.services.capability_gateway import McpProblem

    turns, during = [], []

    def offered(tool):
        time.sleep(0.02)
        during.append(len(turns))
        return {}

    monkeypatch.setattr("management_app.adapters.mcp.offered", offered)

    async def other():
        while True:
            turns.append(1)
            await asyncio.sleep(0)

    async def scenario():
        task = asyncio.create_task(other())
        transport = McpTransport(
            resolver=resolver(),
            network=httpx.MockTransport(FakeServer(tools=[tool(f"t{n}") for n in range(100)])),
        )
        deadline = asyncio.get_running_loop().time() + 0.5
        try:
            with pytest.raises(McpProblem, match="^mcp_too_slow$"):
                await transport.tools(ADDRESS, deadline=deadline)
        finally:
            task.cancel()
        assert asyncio.get_running_loop().time() < deadline + 0.5

    asyncio.run(scenario())
    assert during == sorted(set(during))  # Another task had a turn between each two tools.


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
        ({"name": "look\u200bup"}, "unknown", "invalid_inputs"),
        (
            {"inputSchema": {"type": "object", "properties": {"q\U000e0061": {}}}},
            "unknown",
            "invalid_inputs",
        ),
        ({"inputSchema": {"type": "object", "properties": SLOW["a name"]}}, "unknown", None),
        *(({"inputSchema": SLOW[key]}, "unknown", "invalid_inputs") for key in list(SLOW)[1:]),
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
            async def tools(self, address, *, deadline, key):
                started.release()
                await release.wait()
                return [address]

        gateway = CapabilityGateway(
            repository=Blocks(), policy=None, transport=None, telemetry=None, servers=Servers()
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


class Blocks:
    """The stored blocks of a manager."""

    def __init__(self, **blocked):
        self.blocked = blocked

    async def read_authority(self):
        empty = {"disabledToolIds": [], "disabledConnectionIds": [], "revokedAssignments": []}
        return {
            **empty,
            **self.blocked,
            "id": "security-authority",
            "organizationId": "default",
            "policyVersion": 1,
            "admissionSequence": 0,
            "updatedAt": "2027-01-01T00:00:00Z",
            "updatedBy": "synthetic-manager",
            "_etag": "synthetic",
        }


def trial_gateway(server, detector, *rounds, blocks=None, **options):
    from management_app.adapters.mcp import McpTransport
    from management_app.models.capabilities import ApprovedCapabilities
    from management_app.services.capability_gateway import CapabilityGateway
    from management_app.services.capability_policy import CapabilityPolicy

    return CapabilityGateway(
        repository=blocks or Blocks(),
        policy=CapabilityPolicy(
            reviewed=ApprovedCapabilities(), destinations={}, detector=detector
        ),
        transport=None,
        telemetry=None,
        servers=McpTransport(resolver=resolver(*rounds), network=httpx.MockTransport(server)),
        **options,
    )


@pytest.fixture
def attempt(validator):
    """Try a tool as an editor; a problem is returned as its code."""
    from management_app.services.capability_gateway import McpProblem

    def start(server, inputs=None, *, name="lookup", confirmed=True, blocks=None):
        gateway = trial_gateway(server, validator.detector, blocks=blocks)
        try:
            return asyncio.run(gateway.try_tool(ADDRESS, name, inputs or {}, confirmed=confirmed))
        except McpProblem as problem:
            return problem.code

    return start


def texts(*values):
    return {"content": [{"type": "text", "text": value} for value in values]}


PICTURE = {"type": "image", "data": "AAAA", "mimeType": "image/png"}
CUT = "The result was longer. The rest is missing."
FAILED = "The tool reported an error."
PARTIAL = "Parts of the result that aren't text are missing."


@pytest.mark.parametrize(
    "result,text,note",
    [
        ({"content": [], "structuredContent": {"name": "Fünf"}}, '{"name": "Fünf"}', None),
        (
            {**texts("ignored"), "structuredContent": {"a": {"b": [1, None]}}},
            '{"a": {"b": [1, null]}}',
            None,
        ),
        (texts("Plain text"), "Plain text", None),
        (texts('{"kept": "as it is"}'), '{"kept": "as it is"}', None),
        (texts("one", "two"), "one\ntwo", None),
        (texts("x" * 16_000), "x" * 16_000, None),
        (texts("x" * 16_001), "x" * 16_000, CUT),
        (texts("語" * 16_000), "語" * 16_000, None),
        (texts("😀" * 13_000), "😀" * 12_288, CUT),
        ({**texts("No such page"), "isError": True}, "No such page", FAILED),
        ({"content": [*texts("one")["content"], PICTURE]}, "one", PARTIAL),
        ({"content": []}, "", None),
        (texts("\x00\t" * 9_000), " \t" * 8_000, CUT),
    ],
)
def test_a_result_becomes_one_text_with_a_note_if_something_is_missing(attempt, result, text, note):
    tried = attempt(FakeServer(result=result))
    assert tried.pop("durationMs") >= 0
    assert tried == {"result": text} | ({"note": note} if note else {})


NEEDS_QUERY = {
    "type": "object",
    "properties": {"query": {"type": "string"}},
    "required": ["query"],
    "additionalProperties": False,
}


@pytest.mark.parametrize(
    "fields,inputs,confirmed,code",
    [
        ({}, {}, False, "mcp_inputs_invalid"),
        ({"inputSchema": NEEDS_QUERY}, {}, True, "mcp_inputs_invalid"),
        ({"inputSchema": NEEDS_QUERY}, {"query": 1}, True, "mcp_inputs_invalid"),
        (
            {"inputSchema": {"type": "object", "$ref": "#/$defs/none"}},
            {},
            True,
            "mcp_inputs_invalid",
        ),
        ({"description": "x" * 5000}, {}, True, "mcp_inputs_invalid"),
        ({"annotations": {"readOnlyHint": False}}, {}, True, "mcp_tool_changes_data"),
        ({"annotations": {"destructiveHint": True}}, {}, True, "mcp_tool_changes_data"),
        ({"name": "other"}, {}, True, "mcp_tool_gone"),
    ],
)
def test_a_refused_try_never_reaches_the_tool(attempt, fields, inputs, confirmed, code):
    server = FakeServer(tools=[tool(**fields)])
    assert attempt(server, inputs, confirmed=confirmed) == code
    assert "tools/list" in server.seen and "tools/call" not in server.seen


def test_a_tool_that_only_reads_needs_no_confirmation_and_gets_the_inputs(attempt):
    server = FakeServer(tools=[tool(inputSchema=NEEDS_QUERY, annotations={"readOnlyHint": True})])
    assert attempt(server, {"query": "Seiten"}, confirmed=False)["result"] == '{"name": "Found"}'
    sent = json.loads(server.requests[server.seen.index("tools/call")].content)
    assert sent["params"]["arguments"] == {"query": "Seiten"}


def test_a_blocked_server_or_tool_is_not_contacted(attempt):
    from management_app.models.capabilities import server_identifier, tool_identifier

    for blocked in (
        {"disabledConnectionIds": [server_identifier(ADDRESS)]},
        {"disabledToolIds": [tool_identifier(ADDRESS, "lookup")]},
    ):
        server = FakeServer()
        assert attempt(server, blocks=Blocks(**blocked)) == "mcp_blocked" and not server.seen
    other = Blocks(disabledToolIds=[tool_identifier(ADDRESS, "other")])
    assert "result" in attempt(FakeServer(), blocks=other)


def test_a_result_that_looks_like_a_secret_is_not_shown(attempt):
    secret = texts("https://user:" + "synthetic-word@docs.example.invalid/page")
    assert attempt(FakeServer(result=secret)) == "mcp_not_reachable"


def test_a_try_that_takes_too_long_ends_with_its_own_code():
    from management_app.adapters.mcp import McpTransport
    from management_app.services.capability_gateway import McpProblem

    class Waits(FakeServer):
        async def __call__(self, request):
            answer = await super().__call__(request)
            if self.seen[-1] == "tools/call":
                await asyncio.sleep(30)
            return answer

    async def run():
        server = Waits()
        transport = McpTransport(resolver=resolver(), network=httpx.MockTransport(server))
        with pytest.raises(McpProblem, match="^mcp_too_slow$"):
            await transport.try_tool(
                ADDRESS,
                "lookup",
                {},
                confirmed=True,
                deadline=asyncio.get_running_loop().time() + 0.3,
            )
        assert server.seen[-1] != "initialize"

    asyncio.run(run())


def says(name="search", **fields):
    """A tool as the server offered it when `with_console_server` allowed it."""
    inputs = {"type": "object", "properties": {"query": {"type": "string"}}}
    allowed = {
        "description": "Search the docs",
        "inputSchema": inputs,
        "annotations": {"readOnlyHint": True},
    }
    return {"name": name} | allowed | fields


@pytest.fixture
def agent_call(validator, configuration_graph):
    """Call a tool of a published server as an agent; a refusal is returned as its status."""
    from management_app.adapters.configuration_repository import LocalConfigurationRepository
    from management_app.adapters.mcp import McpTransport
    from management_app.models.capabilities import ApprovedCapabilities, tool_identifier
    from management_app.observability import Telemetry
    from management_app.services.capability_gateway import CapabilityGateway, GatewayError
    from management_app.services.capability_policy import CapabilityPolicy
    from tests.conftest import with_console_server
    from tests.unit.test_permission_ordering import attempt as requested

    telemetry = Telemetry("management", "local")

    def start(
        server,
        name="search",
        *,
        on=True,
        blocks=None,
        versions=(),
        started=-1,
        inputs=None,
        seconds=5,
        **allowed,
    ):
        """Publish `versions` one after another; the conversation began on number `started`."""
        first = with_console_server(configuration_graph, ADDRESS, **allowed)

        async def run():
            repository = LocalConfigurationRepository(validator=validator)
            published = [(await repository.initialize(first, actor_id="editor"))[0]]
            if blocks:
                authority = await repository.read_authority()
                empty = {"disabledToolIds": [], "disabledConnectionIds": []}
                await repository.revoke_capabilities(
                    empty | {"revokedAssignments": []} | blocks,
                    if_match=authority["_etag"],
                    actor_id="manager",
                )
            for change in versions:
                _, etag = await repository.read_active()
                graph = change(first)
                published.append(
                    (await repository.publish(graph, if_match=etag, actor_id="editor"))[0]
                )
            gateway = CapabilityGateway(
                repository=repository,
                policy=CapabilityPolicy(
                    reviewed=ApprovedCapabilities(),
                    destinations={},
                    detector=validator.detector,
                    console_servers=on,
                ),
                transport=McpTransport(resolver=resolver(), network=httpx.MockTransport(server)),
                telemetry=telemetry,
            )
            request = requested(
                pinnedRevisionId=published[started]["id"],
                toolId=tool_identifier(ADDRESS, name),
                actionId=name,
                inputs={"query": "MARKED-INPUT"} if inputs is None else inputs,
                deadlineAt=datetime.now(UTC) + timedelta(seconds=seconds),
            )
            return (await gateway.execute(request, actor_id="runtime"))["result"]

        try:
            return asyncio.run(run())
        except GatewayError as refusal:
            return refusal.status

    yield start
    assert not any("MARKED" in span.to_json() for span in telemetry.spans)
    telemetry.close()


def test_an_agent_gets_the_result_of_an_allowed_tool(agent_call):
    server = FakeServer(tools=[says()], result=texts("one", "two"))
    assert agent_call(server) == {"result": "one\ntwo"}
    call = json.loads(server.requests[server.seen.index("tools/call")].content)["params"]
    assert call["name"] == "search" and call["arguments"] == {"query": "MARKED-INPUT"}
    long = FakeServer(tools=[says()], result={**texts("x" * 16_001), "isError": True})
    assert agent_call(long) == {"result": "x" * 16_000, "note": f"{FAILED} {CUT}"}


def test_the_rules_of_a_server_for_its_results_are_not_checked(agent_call):
    """They could take long, and the comparison doesn't contain them."""
    rules = {"type": "object", "properties": {"q": TEXT | {"pattern": "^(a+)+$"}}}
    answer = {"content": [], "structuredContent": {"q": "a" * 40 + "!"}}
    server = FakeServer(tools=[says(outputSchema=rules)], result=answer)
    assert agent_call(server, seconds=1)["result"] == '{"q": "' + "a" * 40 + '!"}'


def test_a_tool_that_did_not_say_that_it_reads_can_be_called(agent_call):
    def unmarked(graph):
        graph = copy.deepcopy(graph)
        del graph["mcpConnections"][0]["reviewedCapabilityCatalog"][0]["allowed"]["readOnly"]
        return graph

    answer = agent_call(FakeServer(tools=[says(annotations=None)]), versions=[unmarked])
    assert answer == {"result": '{"name": "Found"}'}
    assert agent_call(FakeServer(tools=[says()]), versions=[unmarked]) == 403


@pytest.mark.parametrize(
    "offer",
    [
        [says(description="Search everything")],
        [says(inputSchema={"type": "object", "properties": {"query": {"type": "number"}}})],
        [says(annotations={"readOnlyHint": False})],
        [says(annotations={"readOnlyHint": True, "destructiveHint": True})],
        [says(annotations=None)],
        [says(name="another")],
        [says(), says()],
    ],
    ids=["description", "inputs", "changes", "deletes", "no mark", "gone", "twice"],
)
def test_a_changed_tool_is_refused_and_another_one_still_works(
    agent_call, configuration_graph, offer
):
    from management_app.models.capabilities import server_identifier, tool_identifier
    from management_app.services.agent_tools import server_states
    from tests.conftest import with_console_server

    two = {"search": "Search the docs", "fetch": "Read a page"}
    server = FakeServer(tools=[*offer, says("fetch", description="Read a page")])
    assert agent_call(server, **two) == 403
    assert "tools/call" not in server.seen
    assert agent_call(server, "fetch", **two) == {"result": '{"name": "Found"}'}
    if len(offer) == 2:
        # Two tools with one name aren't a list that can be read.
        assert no_list(server) == "mcp_not_a_server"
        return
    # The console says the same about the same offers.
    graph, known = with_console_server(configuration_graph, ADDRESS, **two), offers(server)
    assert server_states(graph, {server_identifier(ADDRESS): known}, True) == {
        server_identifier(ADDRESS): "Changed",
        tool_identifier(ADDRESS, "search"): "Changed",
        tool_identifier(ADDRESS, "fetch"): "OK",
    }


def without_server(graph):
    graph = copy.deepcopy(graph)
    graph["agents"][3]["capabilityAssignments"] = []
    return graph | {"tools": [], "mcpConnections": []}


def turned_off(graph):
    graph = copy.deepcopy(graph)
    graph["mcpConnections"][0]["enabled"] = False
    return graph


def server_block(address):
    from management_app.models.capabilities import server_identifier

    return {"disabledConnectionIds": [server_identifier(address)]}


@pytest.mark.parametrize(
    "case",
    [
        {"on": False},
        {"blocks": server_block(ADDRESS)},
        {"blocks": server_block(ADDRESS), "versions": [without_server, lambda graph: graph]},
        {"versions": [without_server], "started": 0},
        {"versions": [turned_off]},
    ],
    ids=["setting off", "blocked", "blocked, removed and added again", "not published", "off"],
)
def test_a_refused_call_never_contacts_the_server(agent_call, case):
    server = FakeServer(tools=[says()])
    assert agent_call(server, **case) == 403
    assert server.seen == []


def test_a_block_covers_one_address_only(agent_call):
    server = FakeServer(tools=[says()])
    assert agent_call(server, blocks=server_block(ADDRESS + "/other")) == {
        "result": '{"name": "Found"}'
    }


def test_a_conversation_from_before_allow_again_is_refused_until_it_ends(agent_call):
    def again(graph):
        graph = copy.deepcopy(graph)
        allowed = graph["mcpConnections"][0]["reviewedCapabilityCatalog"][0]["allowed"]
        allowed["description"] = "Search everything"
        return graph

    for text in ("Search the docs", "Search everything"):
        server = FakeServer(tools=[says(description=text)])
        assert agent_call(server, versions=[again], started=0) == 403
        assert server.seen == []
    assert agent_call(server, versions=[again]) == {"result": '{"name": "Found"}'}


def test_inputs_that_do_not_fit_and_a_slow_server_keep_their_own_status(agent_call):
    server = FakeServer(tools=[says()])
    assert agent_call(server, inputs={"query": 3}) == 422 and server.seen == []
    assert agent_call(server, versions=[limited_to_nowhere]) == 403

    async def silent(_request):
        await asyncio.sleep(30)

    assert agent_call(silent, seconds=0.3) == 504
    assert agent_call(FakeServer(initialize=httpx.Response(500))) == 503


def limited_to_nowhere(graph):
    graph = copy.deepcopy(graph)
    grant = graph["agents"][3]["capabilityAssignments"][-1]
    grant["allowedInputConstraints"] = {"$ref": "#/$defs/missing"}
    return graph


def test_an_address_with_a_key_is_refused_for_each_call(configuration_graph):
    """Validation never lets this through, so the decision about a call is checked alone."""
    from management_app.models.capabilities import ApprovedCapabilities
    from tests.conftest import with_console_server

    graph = with_console_server(configuration_graph, ADDRESS)
    assert ApprovedCapabilities().including(graph).connections
    graph["mcpConnections"][0]["credentialRef"] = "secret://fixture-connection"
    assert ApprovedCapabilities().including(graph).connections == []
