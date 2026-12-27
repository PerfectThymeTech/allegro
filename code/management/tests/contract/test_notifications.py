"""`GET /v2/notifications` and `PUT /v2/notifications/read`: contract notifications.md of #146."""

# ruff: noqa: F811 - pytest injects the fixtures imported from test_security

import pytest
from fastapi.testclient import TestClient

from management_app.adapters.notification_store import NotificationStore
from management_app.services.notifications import Notifications
from tests.contract.test_configuration_api import AuditDouble, problem
from tests.notifications_double import NOW, Log, NotificationsDouble, event
from tests.unit.test_security import (  # noqa: F401 - shared fixtures
    ORIGIN,
    security,
    signed,
    signing_key,
)
from tests.unit.test_session_profile import TESTER, complete, sign_in_app

EDITOR = "Configuration.Manager"
APPROVER = "Configuration.Approver"
LIST, READ = "/v2/notifications", "/v2/notifications/read"
FIRST = "revision-published:revision-1"


@pytest.fixture
def container():
    double = NotificationsDouble()
    double.add(event(1), event(2))
    return double


@pytest.fixture
def sign_in(security, signing_key, container):
    """Return a browser client that is signed in with the given roles."""
    from management_app.api.notifications import create_router

    identity, _keys = security
    clients = []

    def start(*roles, signed_in=True):
        app = sign_in_app(identity, signing_key, roles=list(roles))
        app.include_router(
            create_router(
                notifications=Notifications(NotificationStore(container), Log(), lambda: NOW),
                identity=identity,
                test_role=TESTER,
                approver_role=APPROVER,
                audit=AuditDouble(),
            )
        )
        client = TestClient(app, base_url=ORIGIN)
        clients.append(client)
        if signed_in:
            assert complete(client).status_code == 303
            csrf = client.get("/auth/session").json()["csrf"]
            client.headers.update({"Origin": ORIGIN, "X-CSRF-Token": csrf})
        return client

    yield start
    for client in clients:
        client.close()


@pytest.mark.parametrize("role,href", [(EDITOR, "/releases?revision=2"), (TESTER, "/")])
def test_each_role_lists_and_marks(sign_in, role, href):
    client = sign_in(role)
    response = client.get(LIST, headers={"X-Correlation-ID": "made-up-1"})
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert response.headers["x-correlation-id"] == "made-up-1"
    body = response.json()
    assert body["unread"] == 2 and body["notifications"][0]["href"] == href
    marked = client.put(READ, json={"ids": [FIRST, "revision-published:unknown"]})
    assert marked.status_code == 200 and marked.headers["cache-control"] == "no-store"
    assert [row["unread"] for row in marked.json()["notifications"]] == [True, False]
    assert client.get(LIST).json() == marked.json()


@pytest.mark.parametrize("method,path", [("GET", LIST), ("PUT", READ)])
def test_without_a_browser_sign_in_or_role_it_is_refused(
    sign_in, signing_key, container, method, path
):
    body = {"ids": [FIRST]} if method == "PUT" else None
    token = {"Authorization": "Bearer " + signed(signing_key)}
    anonymous = sign_in(signed_in=False)
    assert problem(anonymous.request(method, path, json=body), 401)["code"]
    problem(anonymous.request(method, path, json=body, headers=token), 401)
    problem(sign_in(EDITOR).request(method, path, json=body, headers=token), 401)
    problem(sign_in("Runtime.Reader").request(method, path, json=body), 403)
    assert container.calls == []


@pytest.mark.parametrize(
    "headers", [{"Origin": "https://other.invalid"}, {"X-CSRF-Token": "x" * 43}]
)
def test_a_mark_needs_the_origin_and_the_csrf_token(sign_in, container, headers):
    problem(sign_in(EDITOR).put(READ, json={"ids": [FIRST]}, headers=headers), 403)
    assert container.calls == []


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"[]",
        b"{}",
        b'{"ids": []}',
        b'{"ids": [1]}',
        b'{"ids": ["x"], "all": true}',
        b'{"ids": ["' + b"x" * 200 + b'"]}',
        b'{"ids": [' + b",".join([b'"x"'] * 101) + b"]}",
        b" " * 40_000,
    ],
)
def test_any_other_form_is_refused(sign_in, container, body):
    problem(sign_in(EDITOR).put(READ, content=body), 422)
    assert container.calls == []


def test_parameters_are_refused(sign_in):
    client = sign_in(EDITOR)
    problem(client.get(LIST, params={"person": "someone"}), 422)
    problem(client.put(READ, params={"all": "1"}, json={"ids": [FIRST]}), 422)


def test_a_storage_fault_has_no_detail(sign_in, container):
    container.failing = True
    client = sign_in(EDITOR)
    problem(client.get(LIST), 503)
    problem(client.put(READ, json={"ids": [FIRST]}), 503)


def test_a_request_is_listed_only_for_an_approver_who_is_an_editor(sign_in, container):
    container.documents.clear()
    sent = event(1, audience=("approver",), type="review-requested", exceptFor="made-up-owner")
    del sent["revision"]
    container.add(sent | {"id": "review-requested:1", "draft": "0" * 32})
    assert sign_in(EDITOR, APPROVER).get(LIST).json()["unread"] == 1
    assert sign_in(EDITOR).get(LIST).json()["unread"] == 0
    assert sign_in(TESTER, APPROVER).get(LIST).json()["unread"] == 0
    problem(sign_in(APPROVER).get(LIST), 403)
