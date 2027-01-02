"""`POST /v2/mcp-servers/tools`: contracts/mcp-servers-api.md of #723."""

# ruff: noqa: F811 - pytest injects the fixtures imported from test_security

import logging

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient

from tests.contract.test_configuration_api import problem
from tests.contract.test_releases_api import Audit
from tests.unit.test_mcp_servers import ADDRESS, INNER, PUBLIC, FakeServer, resolver, tool
from tests.unit.test_security import (  # noqa: F401 - shared fixtures
    ORIGIN,
    security,
    signed,
    signing_key,
)
from tests.unit.test_session_profile import TESTER, complete, sign_in_app

EDITOR, TOOLS = "Configuration.Manager", "/v2/mcp-servers/tools"


@pytest.fixture
def console(security, signing_key):
    """Return a signed-in browser client for the given roles and server."""
    from management_app.adapters.mcp import McpTransport
    from management_app.api.mcp_servers import create_router
    from management_app.services.capability_gateway import CapabilityGateway

    identity, _keys = security
    clients = []

    def start(server=None, *rounds, roles=(EDITOR,), enabled=True, signed_in=True):
        transport = McpTransport(
            resolver=resolver(*rounds), network=httpx.MockTransport(server or FakeServer())
        )
        app = sign_in_app(identity, signing_key, roles=list(roles))
        gateway = CapabilityGateway(
            repository=None,
            policy=None,
            transport=None,
            telemetry=None,
            servers=transport if enabled else None,
        )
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
    response = console(server, enabled=False).post(TOOLS, json={"address": ADDRESS})
    assert problem(response, 403)["code"] == "mcp_servers_off" and not server.seen


def test_only_an_editor_in_the_console_gets_an_answer(console, signing_key):
    server, body = FakeServer(), {"address": ADDRESS}
    token = {"Authorization": "Bearer " + signed(signing_key)}
    tester = console(server, roles=(TESTER,))
    assert problem(tester.post(TOOLS, json=body), 403)["code"] == "permission_denied"
    assert tester.audit.revisions == [("authorization.check", "denied", "anonymous")]
    off = console(server, roles=(TESTER,), enabled=False).post(TOOLS, json=body)
    assert problem(off, 403)["code"] == "permission_denied"
    problem(console(server, signed_in=False).post(TOOLS, json=body), 401)
    problem(console(server, signed_in=False).post(TOOLS, json=body, headers=token), 401)
    problem(console(server).post(TOOLS, json=body, headers=token), 401)
    for forged in ({"Origin": "https://other.invalid"}, {"X-CSRF-Token": "x" * 43}):
        problem(console(server).post(TOOLS, json=body, headers=forged), 403)
    assert not server.seen
