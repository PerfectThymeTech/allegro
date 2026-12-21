"""Synthetic draft access requires a bound browser session and current editor grant."""

from dataclasses import replace
from datetime import timedelta

import pytest
from fastapi import HTTPException, Request

from management_app.reflex_security import DraftEventGuard
from management_app.security import COOKIE, DraftAccess
from tests.unit.test_security import ORIGIN
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key


@pytest.fixture
def draft_access(security, draft_environments):
    identity, _ = security
    environment, _ = draft_environments
    identity.sessions.clock = environment.clock
    return DraftAccess(identity=identity, authority=environment)


def request_for(ticket, method="GET", *, origin=ORIGIN, query=b"", extra=()):
    headers = [(b"origin", origin.encode()), (b"cookie", f"{COOKIE}={ticket.cookie}".encode())]
    if method == "PUT":
        headers.append((b"x-csrf-token", ticket.csrf.encode()))
    return Request(
        {
            "type": "http",
            "scheme": "https",
            "method": method,
            "path": "/draft/v1",
            "query_string": query,
            "headers": [*headers, *extra],
        }
    )


def test_draft_scope_is_bound_to_owner_environment_and_session(draft_access, draft_environments):
    environment, other = draft_environments
    owner, peer = environment.owners
    sessions = draft_access.identity.sessions
    ticket = sessions.issue(owner)
    request = request_for(ticket)
    scope = draft_access.require(request)
    assert (scope.environment_ref, scope.tenant_id, scope.actor_id) == (
        environment.environment_ref,
        owner.tenant_id,
        owner.actor_id,
    )
    assert draft_access.require(request_for(ticket, "PUT"), expected=scope) == scope
    for change in (
        {"actor_id": peer.actor_id},
        {"tenant_id": "another-tenant"},
        {"environment_ref": other.environment_ref},
    ):
        with pytest.raises(HTTPException):
            draft_access.require(request, expected=replace(scope, **change))
    for principal in (peer, owner):
        with pytest.raises(HTTPException):
            draft_access.require(request_for(sessions.issue(principal)), expected=scope)
    environment.advance(timedelta(minutes=15))
    with pytest.raises(HTTPException):
        draft_access.recheck(scope)


def test_draft_requests_reject_untrusted_identity_and_forged_writes(
    draft_access, draft_environments
):
    environment, _ = draft_environments
    owner, peer = environment.owners
    sessions = draft_access.identity.sessions
    ticket = sessions.issue(owner)
    tester = sessions.issue(replace(owner, roles=("Conversation.Tester",)))
    for request in (
        request_for(tester),
        request_for(ticket, extra=[(b"authorization", b"Bearer " + b"runtime")]),
        request_for(ticket, "PUT", origin="https://other.invalid"),
        request_for(ticket, extra=[(b"origin", b"https://other.invalid")]),
        request_for(ticket, query=f"owner={peer.actor_id}".encode()),
        request_for(ticket, "PUT", extra=[(b"x-csrf-token", b"duplicate")]),
        request_for(replace(ticket, csrf=sessions.issue(peer).csrf), "PUT"),
        request_for(ticket, "DELETE"),
    ):
        with pytest.raises(HTTPException):
            draft_access.require(request)
    assert not environment.container.batches


def test_draft_authority_must_be_present_and_verifiable(draft_access, monkeypatch):
    environment = draft_access.authority
    ticket = draft_access.identity.sessions.issue(environment.owners[0])
    with pytest.raises(ValueError):
        DraftAccess(identity=draft_access.identity, authority=None)

    def unavailable(principal):
        raise RuntimeError("private fixture failure")

    for check in (unavailable, lambda principal: None, lambda principal: "yes"):
        monkeypatch.setattr(environment, "authorized", check)
        with pytest.raises(HTTPException) as denied:
            draft_access.require(request_for(ticket))
        assert denied.value.status_code == 503
        assert "private" not in denied.value.detail
    monkeypatch.setattr(environment, "authorized", lambda principal: True)
    monkeypatch.setattr(environment, "environment_ref", "different")
    with pytest.raises(HTTPException):
        draft_access.require(request_for(ticket))


def test_draft_socket_rechecks_entitlement_and_revokes_open_sessions(
    draft_access, draft_environments
):
    environment, _ = draft_environments
    owner, peer = environment.owners
    identity = draft_access.identity
    ticket = identity.sessions.issue(owner)
    other_tab = request_for(identity.sessions.issue(owner))
    peer_request = request_for(identity.sessions.issue(peer))
    request = request_for(ticket)
    guard = DraftEventGuard(access=draft_access)
    tester = identity.sessions.issue(replace(owner, roles=("Conversation.Tester",)))
    with pytest.raises(HTTPException):
        guard.connect(
            "tester", {"QUERY_STRING": "token=test", "asgi.scope": request_for(tester).scope}
        )
    guard.connect("sid", {"QUERY_STRING": "token=tab", "asgi.scope": request.scope})
    scope = draft_access.require(request)
    assert guard.draft_scope("sid", "tab") == scope
    for sid, token in (("foreign", "tab"), ("sid", "foreign")):
        with pytest.raises(HTTPException):
            guard.draft_scope(sid, token)
    environment.revoke(owner)
    with pytest.raises(HTTPException):
        guard.request_headers("sid", "tab", mutation=True)
    environment.grants.add((owner.tenant_id, owner.actor_id))
    with pytest.raises(HTTPException):
        guard.authorize("sid", "tab")
    with pytest.raises(HTTPException):
        draft_access.recheck(scope)
    with pytest.raises(HTTPException):
        draft_access.require(other_tab)
    assert draft_access.require(peer_request).actor_id == peer.actor_id
    assert not environment.container.batches
