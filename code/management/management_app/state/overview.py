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
AGENT_READ_SECONDS = 2


class LiveRevision(NamedTuple):
    number: int
    live: bool


class DatasetAgents(NamedTuple):
    choices: list[str]
    missing: set[str]


@dataclass(frozen=True, slots=True)
class OverviewServices:
    """Authorize and project live configuration reads for console pages."""

    guard: ReflexEventGuard = field(repr=False)
    test_role: str | None
    read_active: Callable[[], Awaitable[tuple[dict[str, Any], str] | None]] = field(repr=False)

    def authorize(self, sid: str, token: str) -> bool:
        """Refuse everyone but editors and testers; return whether the person is an editor."""
        identity = self.guard.identity
        headers = self.guard.request_headers(sid, token, mutation=False)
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
        editor = identity.policy.manager_role in roles
        if not editor and (self.test_role is None or self.test_role not in roles):
            raise HTTPException(403, "permission_denied")
        return editor

    async def live_revision(self, sid: str, token: str) -> LiveRevision:
        self.authorize(sid, token)
        async with asyncio.timeout(READ_SECONDS):
            publication = await self.read_active()
        if publication is None:
            raise RuntimeError("revision_unavailable")
        document = publication[0]
        return LiveRevision(
            int(document["revisionNumber"]),
            any(community["enabled"] is True for community in document["communities"]),
        )

    async def dataset_agents(self, sid: str, token: str, expected: set[str]) -> DatasetAgents:
        """Return only missing stored names for testers; editors also get the available choices."""
        editor = self.authorize(sid, token)
        if not editor and not expected:
            return DatasetAgents([], set())
        async with asyncio.timeout(AGENT_READ_SECONDS):
            publication = await self.read_active()
        if publication is None:
            return DatasetAgents([], set())
        names: list[str] = [agent["name"] for agent in publication[0]["agents"]]
        return DatasetAgents(names if editor else [], expected.difference(names))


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
