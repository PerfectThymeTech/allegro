"""Sign-in return paths, role-aware sessions, the session profile and session extension."""

# ruff: noqa: F811 - pytest injects the fixtures imported from test_security

import time
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.unit.test_security import (  # noqa: F401 - shared fixtures
    CLIENT,
    ORIGIN,
    TENANT,
    security,
    signed,
    signing_key,
)

TESTER = "Conversation.Tester"
LEGACY_PROFILE_FIELDS = {
    "actor_ref",
    "csrf",
    "roles",
    "pages",
    "displayName",
    "account",
    "expiresAt",
    "tokenExpiresAt",
}


def sign_in_app(identity, signing_key, *, roles, telemetry=None, shell=None, **claims):
    from management_app.security import LoginFlow, create_auth_router

    class Oidc:
        async def begin(self, state):
            return LoginFlow(
                url=f"https://login.microsoftonline.com/{TENANT}/oauth2/v2.0/authorize?state={state}",
                state=state,
                private=None,
            )

        async def finish(self, flow, response):
            token = signed(
                signing_key, aud=CLIENT, nonce="fixture-nonce", scp=None, roles=roles, **claims
            )
            return token, "fixture-nonce"

    app = FastAPI()
    app.include_router(
        create_auth_router(
            identity=identity, oidc=Oidc(), test_role=TESTER, telemetry=telemetry, **(shell or {})
        )
    )
    return app


def complete(client, return_to=None, **callback):
    started = client.get(
        "/auth/login",
        params={"returnTo": return_to} if return_to is not None else None,
        follow_redirects=False,
    )
    state = parse_qs(urlsplit(started.headers["Location"]).query)["state"][0]
    return client.post(
        "/auth/callback",
        data={"state": state, "code": str(uuid4()), **callback},
        follow_redirects=False,
    )


@pytest.mark.parametrize(
    "return_to,location",
    [
        (None, "/"),
        ("/status", "/status"),
        ("/communities", "/communities"),
        ("/settings", "/settings"),
        ("/test", "/test"),
        ("/studio", "/"),
        ("/channels", "/"),
        ("https://evil.example/status", "/"),
        ("//evil.example", "/"),
        ("\\\\evil.example", "/"),
        ("/status?next=//evil", "/"),
        ("/status#x", "/"),
        ("/login", "/"),
        ("/unknown", "/"),
    ],
)
def test_callback_returns_only_to_an_allowed_page(security, signing_key, return_to, location):
    identity, _keys = security
    app = sign_in_app(identity, signing_key, roles=["Configuration.Manager"])
    with TestClient(app, base_url=ORIGIN) as client:
        response = complete(client, return_to)
    assert response.status_code == 303 and response.headers["Location"] == location


def test_candidate_callback_and_page_views_use_only_selected_pages(security, signing_key):
    from management_app.observability import Telemetry
    from management_app.page_registry import V2
    from management_app.settings import Display

    telemetry = Telemetry("management", "local", registry=V2)
    shell = {"registry": V2, "display": Display("DEV", "Development", "Local", "Fixture")}
    app = sign_in_app(security[0], signing_key, roles=[TESTER], telemetry=telemetry, shell=shell)
    try:
        with TestClient(app, base_url=ORIGIN) as client:
            assert client.get("/auth/session?page=studio").status_code == 401
            for path in [*V2.routes.values(), *V2.redirects, "/studio?x=1", "//other.invalid"]:
                response = complete(client, path, returnTo="/status")
                assert response.status_code == 303
                assert response.headers["Location"] == (path if path in V2.routes.values() else "/")
            for page in [
                *V2.routes,
                "dashboard",
                "communities",
                "status",
                "settings",
                "unknown",
                "login",
            ]:
                assert client.get("/auth/session", params={"page": page}).status_code == 200
        views = [event for event in telemetry.events if event["event"] == "ui.page_view"]
        assert [(event["page"], event["outcome"]) for event in views] == [
            ("studio", "login"),
            ("overview", "shown"),
            ("studio", "role_required"),
            ("channels", "role_required"),
            ("test", "role_required"),
            ("quality", "shown"),
            ("callers", "shown"),
            ("datasets", "shown"),
            ("judges", "shown"),
            ("conversations", "shown"),
            ("releases", "role_required"),
        ]
    finally:
        telemetry.close()


@pytest.mark.parametrize(
    "roles,expected_roles,pages",
    [
        (
            ["Configuration.Manager", TESTER],
            ["editor", "tester"],
            ["dashboard", "communities", "test", "status", "settings"],
        ),
        (["Configuration.Manager"], ["editor"], ["dashboard", "communities", "status", "settings"]),
        ([TESTER], ["tester"], ["dashboard", "status"]),
        ([], [], []),
        (None, [], []),
    ],
)
def test_any_role_mix_signs_in_and_the_session_reports_its_profile(
    security, signing_key, roles, expected_roles, pages
):
    identity, _keys = security
    claims = {"name": "Example Editor", "preferred_username": "editor@example.invalid"}
    app = sign_in_app(identity, signing_key, roles=roles, **claims)
    with TestClient(app, base_url=ORIGIN) as client:
        assert complete(client).status_code == 303
        response = client.get("/auth/session")
    assert response.headers["Cache-Control"] == "no-store"
    body = response.json()
    assert set(body) == LEGACY_PROFILE_FIELDS
    assert body["roles"] == expected_roles and body["pages"] == pages
    assert body["displayName"] == "Example Editor"
    assert body["account"] == "editor@example.invalid"
    assert body["expiresAt"].endswith("Z") and body["tokenExpiresAt"].endswith("Z")
    assert body["expiresAt"] <= body["tokenExpiresAt"]


@pytest.mark.parametrize(
    "roles,pages",
    [
        (
            ["Configuration.Manager", TESTER],
            [
                "overview",
                "studio",
                "channels",
                "test",
                "quality",
                "callers",
                "datasets",
                "judges",
                "conversations",
                "releases",
            ],
        ),
        (
            ["Configuration.Manager"],
            [
                "overview",
                "studio",
                "channels",
                "quality",
                "callers",
                "datasets",
                "judges",
                "conversations",
                "releases",
            ],
        ),
        ([TESTER], ["overview", "quality", "callers", "datasets", "judges", "conversations"]),
        ([], []),
    ],
)
def test_v2_display_only_on_authenticated_reads_and_renewals(security, signing_key, roles, pages):
    from management_app.page_registry import V2
    from management_app.settings import Display

    identity, _keys = security
    fields = {
        "environmentCode": "DEV",
        "environmentName": "Synthetic development",
        "environmentDescription": "Separate fixture",
        "tenantDisplayName": "Fixture <A>",
    }
    shell = {"registry": V2, "display": Display(*fields.values())}
    app = sign_in_app(identity, signing_key, roles=roles, shell=shell)
    with TestClient(app, base_url=ORIGIN) as client:
        anonymous = client.get("/auth/session")
        assert anonymous.status_code == 401 and fields.keys().isdisjoint(anonymous.json())
        assert complete(client).status_code == 303
        read = client.get("/auth/session")
        headers = {"Origin": ORIGIN, "X-CSRF-Token": read.json()["csrf"]}
        renewed = client.post("/auth/session/extend", headers=headers)
        for response in (read, renewed):
            assert response.status_code == 200
            assert response.headers["Cache-Control"] == "no-store"
            body = response.json()
            assert set(body) == LEGACY_PROFILE_FIELDS | fields.keys()
            assert {key: body[key] for key in fields} == fields
            assert body["pages"] == pages
        headers["X-CSRF-Token"] = renewed.json()["csrf"]
        cookie = client.cookies[identity.cookie_name]
        assert client.post("/auth/logout", headers=headers).status_code == 204
        client.cookies.set(identity.cookie_name, cookie)
        for refused in (
            client.get("/auth/session"),
            client.post("/auth/session/extend", headers=headers),
        ):
            assert refused.status_code == 401 and fields.keys().isdisjoint(refused.json())


@pytest.mark.parametrize(
    "roles,shown",
    [
        (["Configuration.Manager", "Configuration.Approver"], ["editor", "approver"]),
        (["Configuration.Approver"], []),
    ],
)
def test_the_user_card_names_an_approver_only_with_the_editor_role(
    security, signing_key, roles, shown
):
    shell = {"approver_role": "Configuration.Approver"}
    app = sign_in_app(security[0], signing_key, roles=roles, shell=shell)
    with TestClient(app, base_url=ORIGIN) as client:
        assert complete(client).status_code == 303
        assert client.get("/auth/session").json()["roles"] == shown


def test_v2_router_requires_display(security, signing_key):
    from management_app.page_registry import V2

    with pytest.raises(ValueError, match="shell_display"):
        sign_in_app(security[0], signing_key, roles=[], shell={"registry": V2})


@pytest.mark.parametrize(
    "roles,enabled,shown",
    [
        (["Configuration.Manager"], True, True),
        ([TESTER], True, True),
        ([], True, False),
        ([TESTER], False, False),
    ],
)
def test_the_session_names_notifications_only_with_the_storage_and_a_role(
    security, signing_key, roles, enabled, shown
):
    identity, _keys = security
    app = sign_in_app(identity, signing_key, roles=roles, shell={"notifications": enabled})
    with TestClient(app, base_url=ORIGIN) as client:
        assert complete(client).status_code == 303
        body = client.get("/auth/session").json()
    assert (body.get("notifications") is True) == ("notifications" in body) == shown


def test_badges_only_resolve_for_permitted_pages_and_never_go_stale(security, signing_key):
    from dataclasses import replace
    from unittest.mock import Mock

    from management_app.page_registry import V2, Badge
    from management_app.settings import Display

    provider = Mock(
        side_effect=[
            Badge("2", "warn", "2 warnings"),
            None,
            RuntimeError("private failure"),
            "invalid",
        ]
    )
    denied = Mock()
    registry = replace(
        V2,
        pages=(
            replace(V2.pages[0], badge_provider=provider),
            replace(V2.pages[1], badge_provider=denied),
            *V2.pages[2:],
        ),
    )
    shell = {"registry": registry, "display": Display("TST", "Test", "Isolated", "Fixture")}
    app = sign_in_app(security[0], signing_key, roles=[TESTER], shell=shell)
    with TestClient(app, base_url=ORIGIN) as client:
        assert client.get("/auth/session").status_code == 401
        provider.assert_not_called()
        complete(client)
        session = client.get("/auth/session").json()
        assert session["badges"] == {
            "overview": {"text": "2", "variant": "warn", "accessibleText": "2 warnings"}
        }
        assert provider.call_args.args[0].actor_id == session["actor_ref"]
        headers = {"Origin": ORIGIN, "X-CSRF-Token": session["csrf"]}
        assert "badges" not in client.post("/auth/session/extend", headers=headers).json()
        for _ in range(2):
            response = client.get("/auth/session")
            assert response.status_code == 200 and "badges" not in response.json()
            assert "private failure" not in response.text
    assert provider.call_count == 4
    denied.assert_not_called()


@pytest.mark.parametrize(
    "fields", [("", "live", "blank"), ("1", "unknown", "one"), ("2", "ok", "bad\nlabel")]
)
def test_invalid_badges_are_rejected(fields):
    from management_app.page_registry import Badge

    with pytest.raises(ValueError, match="invalid_badge"):
        Badge(*fields)


def test_tester_only_switch_ships_off_and_opens_the_test_page(security, signing_key, monkeypatch):
    from management_app import security as module

    assert module.TESTER_ONLY_TESTS is False
    identity, _keys = security
    app = sign_in_app(identity, signing_key, roles=[TESTER])
    with TestClient(app, base_url=ORIGIN) as client:
        complete(client)
        assert client.get("/auth/session").json()["pages"] == ["dashboard", "status"]
        monkeypatch.setattr(module, "TESTER_ONLY_TESTS", True)
        assert client.get("/auth/session").json()["pages"] == ["dashboard", "test", "status"]


@pytest.mark.parametrize("roles", [[TESTER], []])
def test_configuration_access_still_requires_the_editor_role(security, signing_key, roles):
    from tests.unit.test_security import http_client

    identity, _keys = security
    principal = identity.sessions.issue(
        __import__("management_app.security", fromlist=["Principal"]).Principal(
            str(uuid4()), TENANT, int(time.time()) + 300, tuple(roles)
        )
    )
    with http_client(identity) as client:
        client.cookies.set(identity.cookie_name, principal.cookie)
        assert client.get("/private").status_code == 403


def test_session_extend_requires_csrf_and_is_capped_by_the_token(security, signing_key):
    from management_app.security import Principal, create_auth_router

    identity, _keys = security
    now = [1000.0]
    identity.sessions.clock = lambda: now[0]
    ticket = identity.sessions.issue(
        Principal(str(uuid4()), TENANT, 1000 + 1200, ("Configuration.Manager",))
    )
    app = FastAPI()
    app.include_router(create_auth_router(identity=identity, oidc=None))
    with TestClient(app, base_url=ORIGIN) as client:
        client.cookies.set(identity.cookie_name, ticket.cookie)
        assert client.post("/auth/session/extend", headers={"Origin": ORIGIN}).status_code == 403
        now[0] = 1600.0
        headers = {"Origin": ORIGIN, "X-CSRF-Token": ticket.csrf}
        extended = client.post("/auth/session/extend", headers=headers)
        assert extended.status_code == 200
        assert extended.headers["Cache-Control"] == "no-store"
        assert set(extended.json()) == LEGACY_PROFILE_FIELDS
        # now + 15 minutes would be 2500; the sign-in token ends at 2200.
        assert extended.json()["expiresAt"] == extended.json()["tokenExpiresAt"]
        now[0] = 2300.0
        expired = client.post("/auth/session/extend", headers=headers)
        assert expired.status_code == 401 and expired.json()["detail"] == "session_expired"


def test_session_extend_moves_expiry_to_fifteen_minutes_from_now(security):
    from management_app.security import Principal, create_auth_router

    identity, _keys = security
    now = [1000.0]
    identity.sessions.clock = lambda: now[0]
    ticket = identity.sessions.issue(
        Principal(str(uuid4()), TENANT, 1000 + 7200, ("Configuration.Manager",))
    )
    app = FastAPI()
    app.include_router(create_auth_router(identity=identity, oidc=None))
    with TestClient(app, base_url=ORIGIN) as client:
        client.cookies.set(identity.cookie_name, ticket.cookie)
        now[0] = 1600.0
        extended = client.post(
            "/auth/session/extend", headers={"Origin": ORIGIN, "X-CSRF-Token": ticket.csrf}
        )
    assert extended.status_code == 200
    assert identity.sessions.resolve(ticket.cookie).expires_at == 1600.0 + 900


@pytest.mark.parametrize(
    "roles,outcome", [(["Configuration.Manager", TESTER], "shown"), ([], "no_access")]
)
def test_legacy_page_views(security, signing_key, roles, outcome):
    from management_app.observability import Telemetry

    identity, _keys = security
    telemetry = Telemetry("management", "local")
    app = sign_in_app(identity, signing_key, roles=roles, telemetry=telemetry)
    pages = ["dashboard", "communities", "test", "status", "settings"]
    try:
        with TestClient(app, base_url=ORIGIN) as client:
            assert complete(client).status_code == 303
            for page in [
                *pages,
                "login",
                "studio",
                "channels",
                "quality",
                "callers",
                "datasets",
                "judges",
                "conversations",
                "releases",
            ]:
                assert client.get("/auth/session", params={"page": page}).status_code == 200
        views = [event for event in telemetry.events if event["event"] == "ui.page_view"]
        assert [(event["page"], event["outcome"]) for event in views] == [
            (page, outcome) for page in pages
        ]
    finally:
        telemetry.close()


def test_frontend_events_carry_no_names_accounts_or_tokens(security, signing_key):
    from management_app.observability import Telemetry

    identity, _keys = security
    telemetry = Telemetry("management", "local")
    claims = {"name": "Private Person", "preferred_username": "private@example.invalid"}
    app = sign_in_app(identity, signing_key, roles=[TESTER], telemetry=telemetry, **claims)
    with TestClient(app, base_url=ORIGIN) as client:
        assert client.get("/auth/session", params={"page": "status"}).status_code == 401
        complete(client)
        client.get("/auth/session", params={"page": "status"})
        client.get("/auth/session", params={"page": "communities"})
        client.get("/auth/session", params={"page": "<script>"})
    events = [event for event in telemetry.events if event["event"] != "request"]
    assert [(event["event"], event["outcome"], event.get("page")) for event in events] == [
        ("ui.page_view", "login", "status"),
        ("auth.sign_in", "success", None),
        ("ui.page_view", "shown", "status"),
        ("ui.page_view", "role_required", "communities"),
    ]
    text = repr(events)
    assert "Private" not in text and "private@" not in text and "eyJ" not in text
    telemetry.close()
