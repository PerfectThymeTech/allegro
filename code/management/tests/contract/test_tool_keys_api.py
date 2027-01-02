"""Requests of the console for keys: contracts/tool-keys-api.md of #739."""

# ruff: noqa: F811 - pytest injects the fixtures imported from test_security

import json
import logging

import pytest
from fastapi.testclient import TestClient

from tests.contract.test_configuration_api import problem
from tests.contract.test_releases_api import Audit
from tests.unit.test_mcp_servers import ADDRESS, FakeServer, trial_gateway
from tests.unit.test_security import (  # noqa: F401 - shared fixtures
    ORIGIN,
    security,
    signed,
    signing_key,
)
from tests.unit.test_session_profile import TESTER, complete, sign_in_app
from tests.unit.test_tool_keys import MARKED, URI, Credential, FakeVault

EDITOR = "Configuration.Manager"
ENTER = "/v2/mcp-servers/key"
DELETE, LIST = ENTER + "/delete", ENTER + "s"
BODY = {"address": ADDRESS, "server": "CRM", "header": "Authorization", "replace": False}
ENTRY = BODY | {"secret": MARKED}
REQUESTS = ((ENTER, ENTRY), (DELETE, {"address": ADDRESS}), (LIST, {}))


@pytest.fixture
def console(security, signing_key, validator):
    """Return a signed-in browser client with a vault behind it."""
    from management_app.adapters.tool_keys import ToolKeyVault
    from management_app.api.mcp_servers import create_router
    from management_app.observability import Telemetry
    from management_app.services.tool_keys import ToolKeys

    identity, _keys = security
    clients = []

    def start(*, roles=(EDITOR,), enabled=True):
        app = sign_in_app(identity, signing_key, roles=list(roles), name="Erika Editor")
        client = TestClient(app, base_url=ORIGIN)
        client.audit, client.vault, client.server = Audit(), FakeVault(), FakeServer()
        keys = ToolKeys(
            vault=ToolKeyVault(URI, Credential(), transport=client.vault),
            audit=client.audit,
            telemetry=Telemetry("management", "local"),
        )
        gateway = trial_gateway(client.server, validator.detector)
        app.include_router(
            create_router(
                gateway=gateway,
                identity=identity,
                audit=client.audit,
                keys=keys if enabled else None,
            )
        )
        clients.append(client)
        assert complete(client).status_code == 303
        csrf = client.get("/auth/session").json()["csrf"]
        client.headers.update({"Origin": ORIGIN, "X-CSRF-Token": csrf})
        return client

    yield start
    for client in clients:
        client.close()


def test_an_editor_enters_lists_and_deletes_a_key_that_no_answer_shows(console, caplog):
    client = console()
    with caplog.at_level(logging.DEBUG):
        entered = client.post(ENTER, json=ENTRY)
        listed = client.post(LIST, json={})
        deleted = client.post(DELETE, json={"address": ADDRESS, "version": "another"})
        assert len(client.post(LIST, json={}).json()["keys"]) == 1
        gone = [client.post(DELETE, json={"address": ADDRESS}) for _ in range(2)]
    answers = [entered, listed, deleted, *gone]
    assert all(a.status_code == 200 for a in answers)
    assert all(a.headers["cache-control"] == "no-store" for a in answers)
    assert entered.json().keys() == {"version", "by", "at"}
    [key] = listed.json()["keys"]
    assert key.keys() == {"keyName", "server", "by", "at"}
    assert (key["server"], key["by"]) == ("CRM", "Erika Editor")
    assert [a.json() for a in (deleted, *gone)] == [{}, {}, {}]
    assert client.post(LIST, json={}).json() == {"keys": []}
    assert MARKED not in "".join(a.text for a in answers) + caplog.text
    assert not client.server.seen


def test_an_existing_key_is_replaced_only_if_asked(console):
    client = console()
    assert client.post(ENTER, json=ENTRY).status_code == 200
    assert problem(client.post(ENTER, json=ENTRY), 409)["code"] == "mcp_key_exists"
    assert client.post(ENTER, json=ENTRY | {"replace": True}).status_code == 200


REFUSED_HEADERS = """Host Cookie Connection Keep-Alive TE Trailer Upgrade Expect Transfer-Encoding
Range Via Forwarded User-Agent Origin Referer Last-Event-ID Content-Type Accept Accept-Language
Proxy-Authorization Sec-Fetch-Mode If-Match X-Forwarded-For Mcp-Session-Id HOST mcp-name""".split()


@pytest.mark.parametrize(
    "header", [*REFUSED_HEADERS, "", "X Key", "X-Key:", "X_Key", "X-Kéy", "X-Key\r\n", "X" * 65]
)
def test_a_header_name_that_is_not_allowed_is_refused(console, header):
    client = console()
    answer = client.post(ENTER, json=ENTRY | {"header": header})
    assert problem(answer, 422)["code"] == "mcp_header_refused"
    assert not client.vault.calls and not client.audit.revisions


@pytest.mark.parametrize(
    ("entered", "change"),
    [
        ("MARKED7", {}),
        ("M" * 4097, {}),
        (" MARKED-KEY", {}),
        ("MARKED-KEY ", {}),
        ("MARKED\nKEY", {}),
        ("MARKED\tKEY", {}),
        ("MARKED-KÉY", {}),
        (12345678, {}),
        ("MARKED-KEY", {"server": "The MARKED-KEY server"}),
        (ADDRESS[-9:], {}),
        ("X-MARKED-KEY", {"header": "X-MARKED-KEY"}),
        (MARKED, {"more": "MARKED-KEY"}),
        (MARKED, {"server": ""}),
        (MARKED, {"replace": "MARKED-KEY"}),
    ],
)
def test_a_key_in_the_wrong_form_is_refused_and_never_repeated(console, caplog, entered, change):
    client = console()
    with caplog.at_level(logging.DEBUG):
        answer = client.post(ENTER, json=ENTRY | {"secret": entered} | change)
    assert problem(answer, 422)["code"] == "mcp_key_invalid"
    assert not client.vault.calls and not client.audit.revisions
    assert "MARKED" not in answer.text + caplog.text and MARKED not in answer.text + caplog.text


@pytest.mark.parametrize("secret", ["8-visibl", "k" * 4096, 'with a blank "and" \\ signs'])
def test_each_allowed_form_of_a_key_is_stored_as_entered(console, secret):
    client = console()
    answer = client.post(ENTER, json=ENTRY | {"secret": secret, "header": "X-Api-Key"})
    assert answer.status_code == 200
    [body] = client.vault.bodies
    assert json.loads(body["value"])["secret"] == secret


def test_an_address_that_is_not_allowed_gets_no_key(console):
    client = console()
    for path, body in REQUESTS[:2]:
        answer = client.post(path, json=body | {"address": "http://docs.example.invalid/mcp"})
        assert problem(answer, 422)["code"] == "mcp_address_refused"
    assert not client.vault.calls


@pytest.mark.parametrize("broken", ["vault", "audit"])
def test_a_store_that_does_not_answer_is_one_code(console, broken, caplog):
    client = console()
    if broken == "vault":
        client.vault.fail = {"get": 500, "names": 500}
    else:

        async def fail(_):
            raise RuntimeError("MARKED-DETAIL")

        client.audit.record = fail
    for path, body in REQUESTS[:1] if broken == "audit" else REQUESTS:
        answer = client.post(path, json=body)
        assert problem(answer, 503)["code"] == "mcp_key_store"
        assert MARKED not in answer.text + caplog.text


def test_with_the_setting_off_each_request_says_so(console):
    client = console(enabled=False)
    for path, body in REQUESTS:
        assert problem(client.post(path, json=body), 403)["code"] == "mcp_keys_off"
    # The servers without a sign-in don't notice it.
    assert client.post("/v2/mcp-servers/tools", json={"address": ADDRESS}).status_code == 200


@pytest.mark.parametrize("enabled", [True, False])
def test_only_an_editor_may_ask_and_a_refused_attempt_is_recorded(console, enabled):
    client = console(roles=(TESTER,), enabled=enabled)
    for path, body in REQUESTS:
        assert problem(client.post(path, json=body), 403)["code"] == "permission_denied"
    assert client.audit.revisions == [("authorization.check", "denied", "anonymous")] * 3
    assert not client.vault.calls


def test_a_forged_request_changes_nothing(console):
    client = console()
    for changed in ({"Origin": "https://evil.example"}, {"X-CSRF-Token": "forged"}):
        for path, body in REQUESTS:
            assert client.post(path, json=body, headers=changed).status_code == 403
    assert client.post(ENTER, json=ENTRY, headers={"Authorization": "******"}).status_code == 401
    assert not client.vault.calls


def test_a_change_may_take_longer_than_the_other_requests():
    from management_app.api import mcp_servers
    from management_app.services import tool_keys

    assert mcp_servers.KEY_TIME_LIMIT == 35 > tool_keys.CHANGE_SECONDS + 4
