"""Reflex socket and event authorization plus the reviewed-ingress allow-list.

`ReflexEventGuard` binds each Socket.IO connection to the browser session cookie and a client
token when it connects (same origin only, pages and connections bounded in total and per account)
and re-checks that binding on every event, so a revoked or foreign session stops at once. It
forgets a closed page once Reflex no longer has its state. `SecureEventNamespace` and
`EventAuthorizationMiddleware` apply the guard to the socket and to event processing, and
`ProtectedReflexBoundary` rejects any mutating HTTP route that was not reviewed, because Reflex
mounts mutating routes of its own. Cookie and authorization headers never reach Reflex handlers.
"""

import re
from collections.abc import Callable, Collection
from inspect import signature
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qs

from fastapi import HTTPException, Request
from reflex import constants
from reflex.app import EventNamespace
from reflex.istate.manager.memory import StateManagerMemory
from reflex.middleware.middleware import Middleware
from reflex.state import EventHandlerSetVar
from reflex_base.config import get_config
from reflex_base.event.processor.base_state_processor import _transform_event_payload
from reflex_base.registry import RegistrationContext
from reflex_base.utils.types import _isinstance
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from management_app.security import COOKIE, DraftAccess, DraftScope, IdentityService, unauthorized

if TYPE_CHECKING:
    from reflex.app import App
    from reflex.event import Event
    from reflex.state import BaseState, StateUpdate

    from management_app.observability import Telemetry

ACCOUNT_PAGES, TOTAL_PAGES = 500, 5000
ACCOUNT_CONNECTIONS, TOTAL_CONNECTIONS = 100, 2000


class ReflexEventGuard:
    def __init__(self, *, identity: IdentityService) -> None:
        self.identity = identity
        # Client tokens whose state Reflex still has, or None when nobody can tell.
        self.states: Callable[[], Collection[str] | None] = lambda: None
        # The account that a page belongs to, and when it was last used.
        self._owners: dict[str, tuple[str, float]] = {}
        self._connections: dict[str, tuple[str, str]] = {}
        self._session_handles: dict[str, str] = {}

    def connect(self, sid: str, environ: dict[str, Any]) -> dict[str, Any]:
        scope = dict(environ.get("asgi.scope", {}))
        scope["type"] = "http"
        scope["method"] = "GET"
        request = Request(scope)
        if request.headers.get("origin") != self.identity.policy.origin:
            # Browsers always send Origin on socket upgrades; a mismatch is a cross-site attempt.
            raise HTTPException(403, "csrf_validation_failed")
        session = self.identity.browser_session(request, mutation=False)
        query = parse_qs(environ.get("QUERY_STRING", ""), max_num_fields=16)
        tokens = query.get("token", [])
        if len(tokens) != 1 or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", tokens[0]):
            raise unauthorized()
        token_hash = self.identity.sessions.digest(tokens[0])
        actor = session.principal.actor_id
        self._forget_closed_pages()
        known = token_hash in self._owners
        if known and self._owners[token_hash][0] != actor:
            # A client token belongs to its first actor for as long as its state can exist.
            raise unauthorized()
        pages = [owner for owner, _ in self._owners.values()]
        connections = [self._owners[page][0] for _, page in self._connections.values()]
        if (
            (not known and (len(pages) >= TOTAL_PAGES or pages.count(actor) >= ACCOUNT_PAGES))
            or len(connections) >= TOTAL_CONNECTIONS
            or connections.count(actor) >= ACCOUNT_CONNECTIONS
        ):
            # Fixed caps keep a flood of sockets from growing server memory, and one account
            # from using up the places of the others.
            raise HTTPException(503, "identity_capacity_unavailable")
        self._owners[token_hash] = (actor, self.identity.sessions.clock())
        self._connections[sid] = (
            self.identity.sessions.digest(request.cookies[COOKIE]),
            token_hash,
        )
        self._session_handles[sid] = request.cookies[COOKIE]
        allowed_headers = {b"origin", b"user-agent", b"accept-language"}
        # Cookie and authorization never reach Reflex handlers; the guard keeps them server-side.
        scope["headers"] = [
            (name, value)
            for name, value in scope.get("headers", [])
            if name.lower() in allowed_headers
        ]
        cleaned = {key: value for key, value in environ.items() if not key.startswith("HTTP_")}
        cleaned["asgi.scope"] = scope
        return cleaned

    def _forget_closed_pages(self) -> None:
        connected = {page for _, page in self._connections.values()}
        oldest = self.identity.sessions.clock() - get_config().redis_token_expiration
        due = {
            page
            for page, (_, used) in self._owners.items()
            if used < oldest and page not in connected
        }
        states = self.states() if due else None
        if states is None:
            return
        # Whoever connects with the token of a state that still exists would get that state.
        for page in due - {self.identity.sessions.digest(token) for token in states}:
            del self._owners[page]

    def authorize(self, sid: str, token: str) -> str:
        # Checked on every event, not just at connect, so a revoked session stops at once.
        binding = self._connections.get(sid)
        if binding is None or binding[1] != self.identity.sessions.digest(token):
            raise unauthorized()
        session = self.identity.sessions.resolve_digest(binding[0])
        if self._owners[binding[1]][0] != session.principal.actor_id:
            raise unauthorized()
        return session.principal.actor_id

    def disconnect(self, sid: str) -> None:
        self._session_handles.pop(sid, None)
        binding = self._connections.pop(sid, None)
        if binding is not None:
            actor, _ = self._owners[binding[1]]
            self._owners[binding[1]] = (actor, self.identity.sessions.clock())

    def request_headers(self, sid: str, token: str, *, mutation: bool) -> dict[str, str]:
        self.authorize(sid, token)
        cookie = self._session_handles[sid]
        headers = {"Cookie": COOKIE + "=" + cookie, "Origin": self.identity.policy.origin}
        if mutation:
            headers["X-CSRF-Token"] = self.identity.sessions.csrf_for(cookie)
        return headers


class DraftEventGuard(ReflexEventGuard):
    """The isolated editor host binds a current draft authority to socket events."""

    def __init__(self, *, access: DraftAccess) -> None:
        super().__init__(identity=access.identity)
        self.access = access

    def _connect_securely(self, sid: str, environ: dict[str, Any]) -> dict[str, Any]:
        scope = environ.get("asgi.scope", {})
        headers = Headers(raw=scope.get("headers", []))
        if (
            scope.get("scheme") not in {"https", "wss"}
            or headers.getlist("authorization")
            or len(headers.getlist("cookie")) != 1
            or len(headers.getlist("origin")) != 1
        ):
            raise unauthorized()
        return super().connect(sid, environ)

    def connect(self, sid: str, environ: dict[str, Any]) -> dict[str, Any]:
        # A page that is forgotten now counts as new again, also when it is this one.
        self._forget_closed_pages()
        known = frozenset(self._owners)
        cleaned = self._connect_securely(sid, environ)
        try:
            self.access.require_session(self._connections[sid][0])
        except Exception:
            token_hash = self._connections[sid][1]
            self.disconnect(sid)
            if token_hash not in known:
                # A denied handshake must not keep one of the bounded owner slots.
                self._owners.pop(token_hash, None)
            raise
        return cleaned

    def draft_scope(self, sid: str, token: str) -> DraftScope:
        try:
            super().authorize(sid, token)
            return self.access.require_session(self._connections[sid][0])
        except Exception:
            binding = self._connections.get(sid)
            if binding is not None and binding[1] == self.identity.sessions.digest(token):
                # A revoked session or role must not keep holding a bounded connection slot.
                self.disconnect(sid)
            raise

    def authorize(self, sid: str, token: str) -> str:
        return self.draft_scope(sid, token).actor_id


class LiveDraftGuard(DraftEventGuard):
    """Testers use the same pages, so only a draft asks for the editor role here."""

    def connect(self, sid: str, environ: dict[str, Any]) -> dict[str, Any]:
        return self._connect_securely(sid, environ)

    def authorize(self, sid: str, token: str) -> str:
        return ReflexEventGuard.authorize(self, sid, token)

    def draft_scope(self, sid: str, token: str) -> DraftScope:
        """Refusing a draft keeps the connection, because the person is still signed in."""
        self.authorize(sid, token)
        return self.access.require_session(self._connections[sid][0])


class SecureEventNamespace(EventNamespace):
    def __init__(
        self, *, delegate: EventNamespace, guard: ReflexEventGuard, telemetry: Telemetry
    ) -> None:
        super().__init__(namespace=delegate.namespace, app=delegate.app)
        self.delegate = delegate
        self.guard = guard
        self.telemetry = telemetry

    async def trigger_event(self, event: str, *args: Any) -> Any:
        sid = args[0] if args else ""
        if event == "disconnect":
            self.guard.disconnect(sid)
            return await self.delegate.trigger_event(event, *args)
        try:
            if event == "connect":
                auth = args[2] if len(args) > 2 else None
                bootstrap = (
                    auth.get(constants.CompileVars.CONNECT_AUTH_EVENT)
                    if isinstance(auth, dict)
                    else None
                )
                if bootstrap is not None and not self.valid_event(bootstrap):
                    return False
                cleaned = self.guard.connect(sid, args[1])
                if isinstance(auth, dict) and bootstrap and not self.known_event(bootstrap):
                    # Still connect: Reflex then tells an outdated page to reload.
                    auth = {**auth, constants.CompileVars.CONNECT_AUTH_EVENT: None}
                return await self.delegate.trigger_event(event, sid, cleaned, auth)
            self.guard.authorize(sid, self.delegate.sid_to_token.get(sid, ""))
            if event == "event":
                data = args[1] if len(args) > 1 else None
                if not self.valid_event(data) or not self.known_event(data):
                    return {"error": "invalid_event"}
            return await self.delegate.trigger_event(event, *args)
        except Exception:
            if event == "connect":
                self.guard.disconnect(sid)
                return False
            return {"error": "authorization_required"}

    @staticmethod
    def valid_event(data: object) -> bool:
        return (
            isinstance(data, dict)
            and isinstance(data.get("name"), str)
            and isinstance(data.get("payload", {}), dict)
            and isinstance(data.get("router_data", {}), dict)
        )

    def known_event(self, data: Any) -> bool:
        """Reflex logs an event that it can't run together with its values, so refuse it first."""
        try:
            registry = self.app._registration_context
            handler = registry.event_handlers[data["name"]].handler
            payload = data.get("payload", {})
            signature(handler.fn).bind(None, **payload)
            # Some of Reflex's own events name a field or a state, which has to exist too.
            if isinstance(handler, EventHandlerSetVar):
                handler = getattr(handler.state, constants.SETTER_PREFIX + payload["var_name"])
                payload = signature(handler.fn).bind(None, payload["value"]).arguments
            if any(
                name.rpartition(".")[0] not in registry.base_states
                for name in payload.get("vars") or ()
            ):
                raise KeyError
            hints = handler._get_type_hints()
            # Text for a number, for example, is fine, because Reflex converts it.
            for name, value in _transform_event_payload(payload, hints).items():
                if name in hints and not _isinstance(value, hints[name], nested=2):
                    raise TypeError
        except Exception:
            self.telemetry.record("reflex_event_refused", outcome="failure")
            return False
        return True


class EventAuthorizationMiddleware(Middleware):
    def __init__(self, *, guard: ReflexEventGuard) -> None:
        self.guard = guard

    async def preprocess(self, app: App, state: BaseState, event: Event) -> StateUpdate | None:
        from reflex.state import StateUpdate

        try:
            sid = event.router_data.get(constants.RouteVar.SESSION_ID)
            token = event.router_data.get(constants.RouteVar.CLIENT_TOKEN)
            if sid is None:
                sid = state.router.session.session_id
            if token is None:
                token = state.router.session.client_token
            self.guard.authorize(sid, token)
        except Exception:
            return StateUpdate(delta={}, events=[], final=True)
        return None

    async def postprocess(
        self, app: App, state: BaseState, event: Event, update: StateUpdate
    ) -> StateUpdate:
        return update


def install_reflex_security(
    application: App, *, guard: ReflexEventGuard, telemetry: Telemetry
) -> None:
    from reflex.app import EventNamespace

    if application.sio is None:
        raise RuntimeError("reflex_transport_not_initialized")
    delegates = [
        namespace
        for namespace in application.sio.namespace_handlers.values()
        if isinstance(namespace, EventNamespace)
    ]
    if len(delegates) != 1:
        raise RuntimeError("reflex_transport_unavailable")

    def states() -> Collection[str] | None:
        # Read on every call, because Reflex can replace its state manager.
        manager = application.state_manager
        return manager.states if isinstance(manager, StateManagerMemory) else None

    guard.states = states
    application.sio.register_namespace(
        SecureEventNamespace(delegate=delegates[0], guard=guard, telemetry=telemetry)
    )
    application.add_middleware(EventAuthorizationMiddleware(guard=guard), index=0)


class ProtectedReflexBoundary:
    def __init__(
        self,
        app: ASGIApp,
        *,
        registration: RegistrationContext,
        additional_paths: frozenset[str] = frozenset(),
    ) -> None:
        if not additional_paths <= {
            "/v1/runtime/capabilities/execute",
            "/v1/security/revocations",
            "/v1/security/revocations/lift",
            "/v1/console/tickets",
            "/v1/recordings",
            "/v1/evaluation/clips",
            "/v2/mcp-servers/tools",
            "/v2/mcp-servers/try",
            "/v2/mcp-servers/key",
            "/v2/mcp-servers/key/delete",
            "/v2/mcp-servers/keys",
        }:
            raise ValueError("unreviewed_business_ingress")
        self.app = app
        self.registration = registration
        self.recordings = "/v1/recordings" in additional_paths
        self.allowed = {
            "/auth/callback",
            "/auth/logout",
            "/auth/session/extend",
            "/v2/configuration",
            "/_event",
            "/_event/",
        } | (additional_paths - {"/v1/recordings"})

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # The server compares a page's version with the states registered here. A request starts
        # with those of the app that was built on import, not with those of this app.
        RegistrationContext.set(self.registration)
        if scope["type"] == "http" and scope["method"] not in {"GET", "HEAD", "OPTIONS"}:
            # Reflex mounts mutating routes of its own; only reviewed paths may change state.
            recording = (
                self.recordings
                and scope["method"] == "DELETE"
                and scope["path"].startswith("/v1/recordings/")
            )
            if scope["path"] not in self.allowed and not recording:
                response = JSONResponse(
                    {"error": "unreviewed_ingress_prohibited"},
                    status_code=403,
                    headers={"Cache-Control": "no-store"},
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
