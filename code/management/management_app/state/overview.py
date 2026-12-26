"""Overview state: the live revision, read on the server for editors and testers."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, NamedTuple

import reflex as rx
from fastapi import FastAPI, HTTPException, Request
from reflex_base.registry import RegistrationContext

from management_app.reflex_security import ReflexEventGuard

LOADING = "Loading live revision"
READ_SECONDS = 10


class LiveRevision(NamedTuple):
    number: int
    live: bool


def authorize_reader(guard: ReflexEventGuard, test_role: str | None, sid: str, token: str) -> None:
    """Refuse everyone but editors and testers."""
    identity = guard.identity
    headers = guard.request_headers(sid, token, mutation=False)
    request = Request(
        {
            "type": "http",
            "headers": [
                (name.lower().encode("ascii"), value.encode("ascii"))
                for name, value in headers.items()
            ],
        }
    )
    roles = identity.browser_session(request, mutation=False).principal.roles
    if identity.policy.manager_role not in roles and (test_role is None or test_role not in roles):
        raise HTTPException(403, "permission_denied")


@dataclass(frozen=True, slots=True)
class OverviewServices:
    """Testers may not read the configuration, so nothing else from it leaves this class."""

    guard: ReflexEventGuard = field(repr=False)
    test_role: str | None
    read_active: Callable[[], Awaitable[tuple[dict[str, Any], str] | None]] = field(repr=False)

    async def live_revision(self, sid: str, token: str) -> LiveRevision:
        authorize_reader(self.guard, self.test_role, sid, token)
        async with asyncio.timeout(READ_SECONDS):
            publication = await self.read_active()
        if publication is None:
            raise RuntimeError("revision_unavailable")
        document = publication[0]
        return LiveRevision(
            int(document["revisionNumber"]),
            any(community["enabled"] is True for community in document["communities"]),
        )


class OverviewState(rx.State):
    headline: str = LOADING

    def _services(self) -> OverviewServices:
        api = RegistrationContext.ensure_context().app.api_transformer
        services = getattr(getattr(api, "state", None), "overview_services", None)
        if not isinstance(api, FastAPI) or not isinstance(services, OverviewServices):
            raise RuntimeError("overview_unavailable")
        return services

    # In the background, so that a slow read cannot hold up Service health.
    @rx.event(background=True)
    async def load(self) -> None:
        async with self:
            self.headline = LOADING
            session = self.router.session
        try:
            revision = await self._services().live_revision(
                session.session_id, session.client_token
            )
            headline = (
                f"Live on revision R{revision.number}" if revision.live else "Nothing is live yet"
            )
        except Exception:
            headline = "Live revision can't be read"
        async with self:
            self.headline = headline
