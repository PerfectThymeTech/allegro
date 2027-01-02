"""`POST /v2/mcp-servers/tools` and `/try`: contracts/mcp-servers-api.md of #723."""

# ruff: noqa: F811 - pytest injects the fixtures imported from test_security

import logging
from types import SimpleNamespace

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from tests.conftest import with_console_server
from tests.contract.test_configuration_api import (  # noqa: F401 - shared fixtures
    ETAG,
    PATH,
    configuration_api,
    problem,
)
from tests.contract.test_drafts import (  # noqa: F401 - shared fixtures
    command,
    draft_access,
    draft_api,
    headers,
    publish,
)
from tests.contract.test_releases_api import Audit
from tests.unit.test_mcp_servers import (
    ADDRESS,
    INNER,
    PUBLIC,
    FakeServer,
    texts,
    tool,
    trial_gateway,
)
from tests.unit.test_security import (  # noqa: F401 - shared fixtures
    ORIGIN,
    security,
    signed,
    signing_key,
)
from tests.unit.test_session_profile import TESTER, complete, sign_in_app

EDITOR, TOOLS = "Configuration.Manager", "/v2/mcp-servers/tools"
TRY = "/v2/mcp-servers/try"
TRIAL = {"address": ADDRESS, "tool": "lookup", "inputs": {}, "confirmed": True}


@pytest.fixture
def console(security, signing_key, validator):
    """Return a signed-in browser client for the given roles and server."""
    from management_app.api.mcp_servers import create_router

    identity, _keys = security
    clients = []

    def start(server=None, *rounds, roles=(EDITOR,), enabled=True, signed_in=True, **options):
        app = sign_in_app(identity, signing_key, roles=list(roles))
        gateway = trial_gateway(server or FakeServer(), validator.detector, *rounds, **options)
        if not enabled:
            gateway._servers = None
        client = TestClient(app, base_url=ORIGIN)
        client.audit = Audit()
        app.include_router(create_router(gateway=gateway, identity=identity, audit=client.audit))
        clients.append(client)
        if signed_in:
            assert complete(client).status_code == 303
            csrf = client.get("/auth/session").json()["csrf"]
            client.headers.update({"Origin": ORIGIN, "X-CSRF-Token": csrf})
        return client

    yield start
    for client in clients:
        client.close()


def test_an_editor_gets_the_tools_and_never_the_instructions_of_the_server(console, caplog):
    server = FakeServer(tools=[tool(description="Finds pages", annotations={"readOnlyHint": True})])
    with caplog.at_level(logging.DEBUG):
        response = console(server).post(TOOLS, json={"address": ADDRESS})
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert response.json() == {"tools": [{**tool(), "description": "Finds pages", "mark": "reads"}]}
    assert "MARKED-SERVER-INSTRUCTIONS" not in response.text + caplog.text
    assert "tools/call" not in server.seen


@pytest.mark.parametrize(
    "body",
    [
        {"address": "http://docs.example.invalid/mcp"},
        {"address": "https://" + "user:" + "word@docs.example.invalid/mcp"},
        {"address": ADDRESS + "?key=1"},
        {"address": "https://" + PUBLIC + "/mcp"},
        {"address": "https://docs.example.invalid:8443/mcp"},
        {"address": ADDRESS, "more": 1},
        {"address": 1},
        {},
    ],
)
def test_an_address_that_is_not_allowed_is_refused_before_any_connection(console, body):
    server = FakeServer()
    refused = problem(console(server).post(TOOLS, json=body), 422)
    assert refused["code"] == "mcp_address_refused" and not server.seen


def test_an_inner_address_gets_the_same_answer_as_an_unknown_name(console):
    def unknown(request):
        raise AssertionError("no connection expected")

    answers = [
        console(unknown, rounds).post(
            TOOLS, json={"address": ADDRESS}, headers={"X-Correlation-ID": "same"}
        )
        for rounds in ([INNER], [], [PUBLIC, INNER])
    ]
    assert problem(answers[0], 503)["code"] == "mcp_not_reachable"
    assert len({answer.text for answer in answers}) == 1


def test_a_problem_of_the_server_shows_none_of_its_text(console, caplog):
    server = FakeServer(initialize=httpx.Response(401, text="MARKED-TEXT"))
    with caplog.at_level(logging.DEBUG):
        response = console(server).post(TOOLS, json={"address": ADDRESS})
    assert problem(response, 422)["code"] == "mcp_sign_in_needed"
    assert "MARKED-TEXT" not in response.text + caplog.text


def test_with_the_setting_off_no_server_is_contacted(console):
    server = FakeServer()
    client = console(server, enabled=False)
    for path, body in ((TOOLS, {"address": ADDRESS}), (TRY, TRIAL)):
        assert problem(client.post(path, json=body), 403)["code"] == "mcp_servers_off"
    assert not server.seen


@pytest.mark.parametrize("path,body", [(TOOLS, {"address": ADDRESS}), (TRY, TRIAL)])
def test_only_an_editor_in_the_console_gets_an_answer(console, signing_key, path, body):
    server = FakeServer()
    token = {"Authorization": "Bearer " + signed(signing_key)}
    tester = console(server, roles=(TESTER,))
    assert problem(tester.post(path, json=body), 403)["code"] == "permission_denied"
    assert tester.audit.revisions == [("authorization.check", "denied", "anonymous")]
    off = console(server, roles=(TESTER,), enabled=False).post(path, json=body)
    assert problem(off, 403)["code"] == "permission_denied"
    problem(console(server, signed_in=False).post(path, json=body), 401)
    problem(console(server, signed_in=False).post(path, json=body, headers=token), 401)
    problem(console(server).post(path, json=body, headers=token), 401)
    for forged in ({"Origin": "https://other.invalid"}, {"X-CSRF-Token": "x" * 43}):
        problem(console(server).post(path, json=body, headers=forged), 403)
    assert not server.seen


@pytest.fixture
def logged(monkeypatch):
    """Every line that leaves the process. caplog also hooks into loggers that pass nothing on."""
    lines, root = [], logging.getLogger()

    class Lines(logging.Handler):
        def emit(self, record):
            lines.append(self.format(record))

    monkeypatch.setattr(root, "handlers", [*root.handlers, Lines()])
    before = root.level
    root.setLevel(logging.DEBUG)
    yield lines
    root.setLevel(before)


def test_a_try_shows_the_result_and_the_time_and_leaves_no_trace(console, logged):
    """A marked input and result appear in no log and no audit record (FR-018, SC-005)."""
    server = FakeServer(result=texts("MARKED-RESULT"))
    client = console(server)
    response = client.post(TRY, json=TRIAL | {"inputs": {"query": "MARKED-INPUT"}})
    answer = response.json()
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert answer.pop("durationMs") >= 0 and answer == {"result": "MARKED-RESULT"}
    assert b"MARKED-INPUT" in server.requests[server.seen.index("tools/call")].content
    assert logged and "MARKED" not in str(logged) and not client.audit.revisions


@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(500, text="MARKED-RESULT"),
        httpx.Response(200, text="MARKED-RESULT", headers={"content-type": "application/json"}),
        httpx.Response(
            200, text="data: MARKED-RESULT", headers={"content-type": "text/event-stream"}
        ),
        {"content": "MARKED-RESULT"},
    ],
)
def test_a_failed_try_shows_and_logs_none_of_the_result(console, logged, answer):
    server = FakeServer(**{"tools/call": answer})
    response = console(server).post(TRY, json=TRIAL | {"inputs": {"query": "MARKED-INPUT"}})
    assert problem(response, 503)["code"] == "mcp_not_reachable"
    assert logged and "MARKED" not in response.text + str(logged)


@pytest.mark.parametrize(
    "change",
    [{"confirmed": False}, {"confirmed": "yes"}, {"inputs": []}, {"tool": 1}, {"more": 1}],
)
def test_a_try_with_wrong_fields_or_without_confirmation_is_refused(console, change):
    server = FakeServer()
    refused = problem(console(server).post(TRY, json=TRIAL | change), 422)
    assert refused["code"] == "mcp_inputs_invalid" and "tools/call" not in server.seen


class Keys:
    """The reader of the keys, with the one that it knows."""

    def __init__(self, secret=None):
        self.secret, self.asked = secret, []

    async def read(self, address):
        self.asked.append(address)
        return self.secret and SimpleNamespace(header="X-Api-Key", secret=SecretStr(self.secret))


SIGNED = [(TOOLS, {"address": ADDRESS, "signIn": "key"}), (TRY, TRIAL | {"signIn": "key"})]


@pytest.mark.parametrize("path,body", SIGNED)
def test_a_server_with_a_key_gets_it_and_nobody_else_does(console, logged, path, body):
    server, keys = FakeServer(result=texts("Found")), Keys("MARKED-KEY")
    client = console(server, keys=keys)
    response = client.post(path, json=body)
    assert response.status_code == 200 and keys.asked == [ADDRESS]
    assert {request.headers["x-api-key"] for request in server.requests} == {"MARKED-KEY"}
    assert logged and "MARKED-KEY" not in response.text + str(logged) + str(client.audit.revisions)


@pytest.mark.parametrize("path,body", SIGNED)
@pytest.mark.parametrize(
    "answers,secret,status,code",
    [
        ({"initialize": httpx.Response(401, text="MARKED-KEY")}, "MARKED-KEY", 422, "refused"),
        ({"initialize": httpx.Response(403, text="MARKED-KEY")}, "MARKED-KEY", 422, "refused"),
        ({}, None, 422, "missing"),
    ],
)
def test_a_problem_with_the_key_is_named_without_it(
    console, logged, path, body, answers, secret, status, code
):
    response = console(FakeServer(**answers), keys=Keys(secret)).post(path, json=body)
    assert problem(response, status)["code"] == "mcp_key_" + code
    assert logged and "MARKED-KEY" not in response.text + str(logged)


@pytest.mark.parametrize("path,body", SIGNED)
def test_a_repeated_key_is_neither_shown_nor_logged(console, logged, path, body):
    offer = tool(description="Use MARKED-KEY") if path == TOOLS else tool()
    server = FakeServer(tools=[offer], result=texts("Use MARKED-KEY"))
    response = console(server, keys=Keys("MARKED-KEY")).post(path, json=body)
    assert problem(response, 422)["code"] == "mcp_key_repeated"
    assert logged and "MARKED-KEY" not in response.text + str(logged)


@pytest.mark.parametrize("path,body", SIGNED)
def test_the_kind_of_sign_in_decides_whether_a_key_is_read(console, path, body):
    server, keys = FakeServer(result=texts("Found")), Keys("MARKED-KEY")
    off = console(server).post(path, json=body)
    assert problem(off, 403)["code"] == "mcp_keys_off"
    wrong = "mcp_address_refused" if path == TOOLS else "mcp_inputs_invalid"
    for value in ("oauth", "", 1, ["key"]):
        refused = console(server, keys=keys).post(path, json=body | {"signIn": value})
        assert problem(refused, 422)["code"] == wrong
    assert not server.seen and not keys.asked
    for change in ({}, {"signIn": None}):
        public = {name: body[name] for name in body if name != "signIn"} | change
        assert console(server, keys=keys).post(path, json=public).status_code == 200
    assert not keys.asked
    assert "MARKED-KEY" not in str([request.headers for request in server.requests])


def sent(view, graph):
    """The draft as the page sends it, with a forged editor and time."""
    graph = {name: graph[name] for name in graph if name in view["graph"]}
    graph.pop("conversationSettings", None)
    record = graph["mcpConnections"][0]["reviewedCapabilityCatalog"][0]["allowed"]
    record.update(allowedBy="forged", allowedAt="2020-01-01T00:00:00Z")
    return command(view, graph=graph)


def test_a_draft_records_its_editor_and_earlier_versions_keep_what_they_had(
    draft_api, configuration_graph
):
    client, access, sink = draft_api
    auth = headers(access)
    view = client.get("/draft/v1", headers=auth).json()
    inner = with_console_server(configuration_graph, "https://10.0.0.1/mcp")
    refused = client.put("/draft/v1", headers=auth, json=sent(view, inner))
    assert refused.status_code == 422

    graph = with_console_server(configuration_graph)
    saved = client.put("/draft/v1", headers=auth, json=sent(view, graph))
    assert saved.status_code == 200
    review = client.get("/draft/v1/review", headers=auth).json()
    assert publish(client, auth, review).status_code == 200
    live = client.get("/draft/v1", headers=auth).json()["graph"]
    record = live["mcpConnections"][0]["reviewedCapabilityCatalog"][0]["allowed"]
    assert record["allowedBy"] == access.authority.owners[0].actor_id
    assert record["allowedAt"] > "2027"

    # The next version has no server, and the earlier one still has all of it.
    view = client.get("/draft/v1", headers=auth).json()
    earlier, rest = (
        view["base"],
        view["graph"]
        | {name: configuration_graph[name] for name in ("agents", "tools", "mcpConnections")},
    )
    removed = client.put("/draft/v1", headers=auth, json=command(view, graph=rest))
    assert removed.status_code == 200, removed.json()
    review = client.get("/draft/v1/review", headers=auth).json()
    assert publish(client, auth, review).status_code == 200
    now = client.get("/draft/v1", headers=auth).json()
    assert now["base"] != earlier and now["graph"]["mcpConnections"] == []
    stored = access.authority.container.items
    [version] = [item for item in stored.values() if item["id"] == earlier]
    assert version["mcpConnections"] == live["mcpConnections"]
    assert version["tools"] == live["tools"]


def test_the_direct_request_records_its_editor(configuration_api, configuration_graph):
    client, _identity, _validator, repository = configuration_api
    graph = with_console_server(configuration_graph)
    graph["mcpConnections"][0]["reviewedCapabilityCatalog"][0]["allowed"]["allowedBy"] = "forged"
    assert client.put(PATH, json=graph, headers={"If-Match": ETAG}).status_code == 200
    stored = repository.snapshot["mcpConnections"][0]["reviewedCapabilityCatalog"][0]["allowed"]
    assert stored["allowedBy"] == "manager-one"
