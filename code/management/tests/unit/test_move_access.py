"""The two accesses of the workflow that moves a version: off by default, one role each."""

import asyncio
import time
from uuid import uuid4

import pytest
from fastapi import HTTPException, Request

from management_app.live import management_request, reviewed_fingerprint
from management_app.security import MOVE_PATHS, MoveAccess
from management_app.settings import StartupError
from tests.unit.test_live_settings import DRAFTS, INT_SHELL, VERSION_MOVE, complete, load
from tests.unit.test_security import (  # noqa: F401 - fixtures of pytest
    ACTOR,
    CLIENT,
    TENANT,
    security,
    signed,
    signing_key,
)

CHECK, PUBLISH = "Caller.Version.Check", "Caller.Version.Publish"
ON = complete() | INT_SHELL | DRAFTS | VERSION_MOVE


def request(token: str, *more: tuple[bytes, bytes]) -> Request:
    headers = [(b"authorization", b"Bearer " + token.encode()), *more]
    return Request({"type": "http", "method": "POST", "headers": headers})


def app_token(key, role, **changes) -> str:
    claims = {"roles": [role], "scp": None, "idtyp": "app", "azp": str(uuid4())}
    return signed(key, **claims | changes)


@pytest.mark.parametrize("role", [CHECK, PUBLISH])
@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ({}, None),
        ({"roles": []}, 403),
        ({"roles": ["Configuration.Manager"]}, 403),
        ({"roles": [CHECK, PUBLISH]}, 403),
        ({"roles": [CHECK, CHECK]}, 403),
        ({"roles": [PUBLISH, "Configuration.Manager"]}, 403),
        ({"idtyp": "user"}, 401),
        ({"idtyp": None}, 401),
        ({"scp": "Configuration.ReadWrite"}, 401),
        ({"aud": CLIENT}, 401),
        ({"tid": str(uuid4())}, 401),
        ({"iss": "https://token.actions.githubusercontent.com"}, 401),
        ({"iat": -1790, "exp": 60}, None),
        ({"iat": -1810, "exp": 60}, 401),
        ({"iat": -60, "exp": -1}, 401),
    ],
)
def test_only_a_fresh_token_of_the_workflow_with_exactly_this_role_passes(
    security,  # noqa: F811
    signing_key,  # noqa: F811
    role,
    changes,
    status,
):
    identity, _ = security
    now = int(time.time())
    times = {name: now + value for name, value in changes.items() if name in ("iat", "exp")}
    token = app_token(signing_key, role, **changes | times)
    if status is None:
        principal = asyncio.run(identity.verifier.verify_move(request(token), role=role))
        assert (principal.actor_id, principal.roles) == (ACTOR, (role,))
        return
    with pytest.raises(HTTPException) as refused:
        asyncio.run(identity.verifier.verify_move(request(token), role=role))
    assert refused.value.status_code == status


def test_the_other_role_a_cookie_and_a_second_token_are_refused(
    security,  # noqa: F811
    signing_key,  # noqa: F811
):
    identity, _ = security
    token = app_token(signing_key, CHECK)
    more = (b"authorization", b"Bearer " + token.encode())
    for sent, role, status in (
        (request(token), PUBLISH, 403),
        (request(token, (b"cookie", b"a=b")), CHECK, 401),
        (request(token, more), CHECK, 401),
        (Request({"type": "http", "method": "POST", "headers": []}), CHECK, 401),
    ):
        with pytest.raises(HTTPException) as refused:
            asyncio.run(identity.verifier.verify_move(sent, role=role))
        assert refused.value.status_code == status


def test_the_access_holds_for_its_own_drafts_until_the_token_expires(
    security,  # noqa: F811
    signing_key,  # noqa: F811
):
    identity, _ = security
    sent = request(app_token(signing_key, PUBLISH))
    principal = asyncio.run(identity.verifier.verify_move(sent, role=PUBLISH))
    access = MoveAccess("int", principal)
    scope = access.scope
    assert (scope.environment_ref, scope.tenant_id, scope.actor_id) == ("int", TENANT, ACTOR)
    assert scope.author == "GitHub Actions"
    access.recheck(scope)
    later = MoveAccess("int", type(principal)(ACTOR, TENANT, int(time.time()), (PUBLISH,)))
    for other in (MoveAccess("tst", principal), later):
        with pytest.raises(HTTPException):
            other.recheck(scope)


@pytest.mark.parametrize(
    ("values", "code"),
    [
        (ON | {"CALLER_VERSION_MOVE": ""}, "settings_invalid"),
        (ON | {"CALLER_VERSION_MOVE": "enabled"}, "settings_invalid"),
        (ON | {"CALLER_VERSION_MOVE": "https://github.com/a/b"}, "settings_invalid"),
        (ON | {"CALLER_VERSION_MOVE": "a/b\n"}, "settings_invalid"),
        (complete() | INT_SHELL | VERSION_MOVE, "version_move_needs_drafts"),
        (complete() | DRAFTS | VERSION_MOVE, "version_move_needs_drafts"),
        ({"CALLER_MODE": "local"} | VERSION_MOVE, "version_move_needs_drafts"),
    ],
)
def test_a_wrong_setting_stops_the_start(monkeypatch, values, code):
    with pytest.raises(StartupError, match=f"^{code}$"):
        load(monkeypatch, values).validate_startup()


# The reviewed fingerprint from before this setting existed.
BEFORE = (
    "1bd57309d8c045c16cd796550539739e4c8e77ee5b5a20956927fa58b0143f64"  # pragma: allowlist secret
)


def test_the_setting_is_reviewed_and_changes_nothing_while_it_is_left_out(monkeypatch):
    off = load(monkeypatch, complete() | INT_SHELL | DRAFTS).live()
    assert management_request(off).version_move is None
    assert reviewed_fingerprint(off) == BEFORE
    on = load(monkeypatch, ON).live()
    assert management_request(on).version_move == VERSION_MOVE["CALLER_VERSION_MOVE"]
    assert reviewed_fingerprint(on) != reviewed_fingerprint(off)


def test_the_console_lets_the_three_paths_in_only_if_they_are_named():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from reflex_base.registry import RegistrationContext

    from management_app.reflex_security import ProtectedReflexBoundary

    registration = RegistrationContext.ensure_context()
    assert MOVE_PATHS == {f"/v1/move/{name}" for name in ("export", "check", "publish")}
    for paths, status in ((frozenset(), 403), (MOVE_PATHS, 404)):
        boundary = ProtectedReflexBoundary(
            FastAPI(), registration=registration, additional_paths=paths
        )
        with TestClient(boundary) as client:
            assert {client.post(path).status_code for path in MOVE_PATHS} == {status}
            assert client.post("/v1/move/other").status_code == 403
