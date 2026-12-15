"""Recording access is checked before invoking an operation or disclosing media details."""

import hashlib
import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI, Request, Response
from fastapi.testclient import TestClient

from management_app.security import Principal
from tests.unit.test_security import ACTOR, ORIGIN, TENANT, signed
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key

NOW = datetime(2026, 12, 15, tzinfo=UTC)
TESTER, EDITOR = "Voice.Tester", "Configuration.Manager"
OWNER = hashlib.sha256(f"{TENANT}\0{ACTOR}".encode()).hexdigest()
RUN = "a" * 32
LAB = "t_" + "1" * 32
MEMBER = f"r_{RUN}_" + "2" * 32
MISSING = "t_" + "3" * 32


def browser(identity, actor=ACTOR, roles=(TESTER,)):
    ticket = identity.sessions.issue(Principal(actor, TENANT, int(time.time()) + 120, roles))
    return {
        "Cookie": f"{identity.cookie_name}={ticket.cookie}",
        "Origin": ORIGIN,
        "X-CSRF-Token": ticket.csrf,
    }


@pytest.fixture
def access(security):
    from management_app.api.recordings import RecordingAccess
    from management_app.services.recordings import Recordings

    identity, _ = security
    store, audit, telemetry = AsyncMock(), AsyncMock(), Mock()
    audit.run.return_value = None
    item = SimpleNamespace(
        id=LAB, owner_key=OWNER, environment="int", source="test_lab", run_id=None, started_at=NOW
    )
    store.locate.return_value = store.first.return_value = item
    store.open.return_value = SimpleNamespace(state="complete")
    clock = Mock(return_value=NOW)
    gate = RecordingAccess(identity, TESTER, Recordings(store, audit, "int", clock), telemetry)
    operation = AsyncMock(return_value=Response(status_code=204))
    app = FastAPI()

    @app.api_route("/{action}/{target}", methods=["GET", "DELETE"])
    async def exercise(request: Request, action: str, target: str):
        return await gate.dispatch(request, action, target, operation)

    with TestClient(app, base_url=ORIGIN) as client:
        yield SimpleNamespace(
            client=client,
            identity=identity,
            item=item,
            store=store,
            clock=clock,
            operation=operation,
            audit=audit,
            telemetry=telemetry,
            gate=gate,
        )


def invoke(access, action, target, headers):
    return access.client.request(
        "DELETE" if action.startswith("delete") else "GET",
        f"/{action}/{target}?actor={ACTOR}&role={TESTER}",
        headers=headers,
    )


def missing(response):
    assert response.status_code == 404 and response.json() == {"code": "not_found"}
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["cross-origin-resource-policy"] == "same-origin"
    assert response.headers["x-content-type-options"] == "nosniff"
    return response.content, dict(response.headers)


@pytest.mark.parametrize("action", ["play", "peaks", "delete", "delete_run"])
@pytest.mark.parametrize("source", ["test_lab", "quality_run", "simulated_caller"])
@pytest.mark.parametrize(
    "actor,roles",
    [(ACTOR, (TESTER,)), ("other", (TESTER,)), ("editor", (EDITOR,)), ("outsider", ())],
)
def test_only_the_authorized_actor_reaches_the_operation(access, action, source, actor, roles):
    synthetic = source != "test_lab"
    item = access.item
    item.id, item.source, item.run_id = (MEMBER, source, RUN) if synthetic else (LAB, source, None)
    target = RUN if action == "delete_run" else item.id
    headers = browser(access.identity, actor, roles)
    result = invoke(access, action, target, headers)
    allowed = actor == ACTOR and (action != "delete_run" or synthetic)
    if synthetic and action in ("play", "peaks"):
        allowed = bool(roles)
    if allowed:
        assert result.status_code == 204
        access.operation.assert_awaited_once()
    else:
        missing(result)
        access.operation.assert_not_awaited()


@pytest.mark.parametrize("action", ["play", "peaks", "delete"])
def test_foreign_open_expired_and_invalid_targets_are_identical_to_missing(access, action):
    headers = browser(access.identity) | {"Range": "bytes=invalid"}
    access.store.locate.return_value = None
    expected = missing(invoke(access, action, MISSING, headers))
    access.store.locate.return_value = access.item
    for target in ("invalid-private-path", LAB.upper(), MISSING):
        assert missing(invoke(access, action, target, headers)) == expected
    for name, value in (
        ("environment", "dev"),
        ("owner_key", "b" * 64),
        ("run_id", RUN),
        ("source", "quality_run"),
        ("started_at", NOW - timedelta(days=30)),
    ):
        before = getattr(access.item, name)
        setattr(access.item, name, value)
        assert missing(invoke(access, action, LAB, headers)) == expected
        setattr(access.item, name, before)
    access.store.open.assert_not_awaited()
    access.store.open.return_value.state = "open"
    assert missing(invoke(access, action, LAB, headers)) == expected
    access.operation.assert_not_awaited()


def test_each_range_rechecks_expiry_and_browser_session(access):
    headers = browser(access.identity) | {"Range": "bytes=44-45"}
    access.clock.return_value = NOW + timedelta(days=30, microseconds=-1)
    assert invoke(access, "play", LAB, headers).status_code == 204
    access.clock.return_value += timedelta(microseconds=1)
    missing(invoke(access, "play", LAB, headers))
    access.clock.return_value = NOW
    access.identity.sessions.revoke(headers["Cookie"].partition("=")[2])
    missing(invoke(access, "play", LAB, headers))
    access.operation.assert_awaited_once()


def test_browser_origin_csrf_and_application_identity(access, signing_key):
    headers = browser(access.identity)
    token = signed(signing_key, roles=[TESTER], idtyp="app", scp=None)
    application = {"Authorization": "Bearer " + token}
    for refused in (
        {},
        headers | application,
        headers | {"Origin": "https://foreign.invalid"},
        headers | {"Sec-Fetch-Site": "cross-site"},
        headers | {"X-CSRF-Token": ""},
        {k: v for k, v in headers.items() if k != "Origin"},
        {"Authorization": "Bearer " + signed(signing_key, roles=[TESTER])},
    ):
        missing(invoke(access, "delete", LAB, refused))
    missing(invoke(access, "play", LAB, headers | application))
    missing(invoke(access, "play", LAB, headers | {"Sec-Fetch-Site": "cross-site"}))
    access.store.locate.assert_not_awaited()
    assert invoke(access, "play", LAB, application).status_code == 204
    access.item.owner_key = "b" * 64
    missing(invoke(access, "play", LAB, application))
    access.operation.assert_awaited_once()
