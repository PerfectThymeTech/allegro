"""The Overview's live revision reader: who may read it, and what it returns."""

import asyncio
import time
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from reflex.istate.data import SessionData

from management_app.page_registry import LEGACY, V2
from management_app.security import Principal
from management_app.state.overview import OverviewState
from tests.integration.test_live_composition import (  # noqa: F401  (fixture and helpers)
    TENANT,
    compose,
    reflex_environment,
    settings_for,
)
from tests.unit.test_live_settings import INT_SHELL

EDITOR, TESTER = "Caller.Editor", "Caller.Tester"


def composed(monkeypatch, registry):
    settings = settings_for(monkeypatch, INT_SHELL if registry.v2 else {})
    return asyncio.run(compose(settings, registry=registry)).api.state


def connect(state, *roles: str) -> tuple[str, str]:
    identity = state.management_identity
    ticket = identity.sessions.issue(Principal(str(uuid4()), TENANT, int(time.time()) + 300, roles))
    sid, token = uuid4().hex, uuid4().hex
    state.overview_services.guard.connect(
        sid,
        {
            "QUERY_STRING": "token=" + token,
            "asgi.scope": {
                "type": "websocket",
                "headers": [
                    (b"origin", identity.policy.origin.encode()),
                    (b"cookie", f"{identity.cookie_name}={ticket.cookie}".encode()),
                ],
            },
        },
    )
    return sid, token


def test_an_editor_and_a_tester_read_exactly_two_values_and_nobody_else(monkeypatch):
    state = composed(monkeypatch, V2)
    services = state.overview_services
    document = asyncio.run(state.management_repository.read_active())[0]
    expected = (document["revisionNumber"], any(c["enabled"] for c in document["communities"]))
    for role in (EDITOR, TESTER):
        assert asyncio.run(services.live_revision(*connect(state, role))) == expected
        assert services.authorize(*connect(state, role)) is (role == EDITOR)
    for roles in ((), ("Caller.Runtime",)):
        with pytest.raises(HTTPException) as refused:
            asyncio.run(services.live_revision(*connect(state, *roles)))
        assert refused.value.status_code == 403


@pytest.mark.parametrize(
    ("answer", "text"),
    [
        ({"return_value": None}, "Nothing is live yet"),
        ({"side_effect": RuntimeError}, "Live revision can't be read"),
    ],
)
def test_nothing_published_and_a_failed_read_are_told_apart(monkeypatch, answer, text):
    state = composed(monkeypatch, V2)
    existing = state.overview_services
    services = type(existing)(existing.guard, existing.test_role, AsyncMock(**answer))
    sid, token = connect(state, TESTER)
    page = MagicMock()
    page.router.session = SessionData(session_id=sid, client_token=token)
    page._services.return_value = services
    asyncio.run(OverviewState.load.fn(page))
    assert page.headline == text


def test_the_legacy_shell_has_no_live_revision_reader(monkeypatch):
    assert not hasattr(composed(monkeypatch, LEGACY), "overview_services")


def test_dataset_agents_authorizes_before_returning_the_role_limited_projection(monkeypatch):
    state = composed(monkeypatch, V2)
    existing = state.overview_services
    read_active = AsyncMock(
        return_value=({"agents": [{"name": "Current"}, {"name": "Unrelated"}]}, '"etag"')
    )
    services = type(existing)(existing.guard, existing.test_role, read_active)
    expected = {"Current", "Retired"}

    with pytest.raises(HTTPException) as refused:
        asyncio.run(services.dataset_agents(*connect(state), expected))
    assert refused.value.status_code == 403
    read_active.assert_not_awaited()

    assert asyncio.run(services.dataset_agents(*connect(state, TESTER), expected)) == (
        [],
        {"Retired"},
    )
    assert asyncio.run(services.dataset_agents(*connect(state, EDITOR), expected)) == (
        ["Current", "Unrelated"],
        {"Retired"},
    )
