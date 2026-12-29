"""How many conversations are running, read once for every browser of Console v2."""

import asyncio
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any

import reflex as rx
from reflex_base.registry import RegistrationContext

from management_app.adapters.record_client import RecordsOff
from management_app.observability import Telemetry
from management_app.state.overview_kpis import OverviewKpiState, forget
from management_app.state.overview_traffic import leave

REFRESH_SECONDS = 5
KEEP_SECONDS = 30
READ_SECONDS = 8
MAX_ROWS = 3


@dataclass(frozen=True)
class LiveRow:
    channel: str
    agent: str
    community: str
    started_at: str


@dataclass(frozen=True)
class LiveNow:
    """All that a browser gets. Without `updated_at` there are no values.

    `off` says that the runtime has no conversation records, so there can't be any.
    """

    total: int = 0
    voice: int = 0
    text: int = 0
    updated_at: str = ""
    age: float = 0
    asked: int = 0
    rows: list[LiveRow] = field(default_factory=list)
    off: bool = False


@dataclass
class LiveNowServices:
    """One shared result: at most one runtime read starts in any five seconds."""

    authorize: Callable[[str, str], object] = field(repr=False)
    live: Callable[[], Awaitable[list[dict[str, Any]]]] | None = field(repr=False)
    read_active: Callable[[], Awaitable[tuple[dict[str, Any], str] | None]] = field(repr=False)
    telemetry: Telemetry = field(repr=False)
    clock: Callable[[], float] = field(default=time.monotonic, repr=False)
    _values: LiveNow | None = field(default=None, init=False, repr=False)
    _off: bool = field(default=False, init=False, repr=False)
    _read_at: float = field(default=0, init=False, repr=False)
    _started_at: float | None = field(default=None, init=False, repr=False)
    _reading: asyncio.Task[None] | None = field(default=None, init=False, repr=False)
    _outcome: str = field(default="", init=False, repr=False)

    async def read(self, sid: str, token: str, asked: int) -> LiveNow:
        arrived = self.clock()
        self.authorize(sid, token)
        if self.live is None:
            return LiveNow(asked=asked)
        reading = self._reading is not None and not self._reading.done()
        if not reading and (
            self._started_at is None or self.clock() - self._started_at >= REFRESH_SECONDS
        ):
            self._started_at = self.clock()
            self._reading = asyncio.create_task(self._refresh(self.live))
        if self._reading is not None:
            # A browser that leaves must not cancel the read that the others wait for.
            await asyncio.shield(self._reading)
            self.authorize(sid, token)
        if self._values is None or self.clock() - self._read_at >= KEEP_SECONDS:
            return LiveNow(asked=asked, off=self._off)
        # The browser adds the time since it asked, so values read after that have a negative age.
        return replace(self._values, age=round(arrived - self._read_at, 3), asked=asked)

    async def _refresh(self, live: Callable[[], Awaitable[list[dict[str, Any]]]]) -> None:
        started = self.clock()
        counts: dict[str, int] = {}
        try:
            async with asyncio.timeout(READ_SECONDS):
                running = await live()
                read_at, updated_at = self.clock(), datetime.now(UTC)
                rows = await self._rows(running)
            voice = sum(item["channels"] == ["voice"] for item in running)
            counts = {"total": len(running), "voice": voice, "text": len(running) - voice}
            self._values = LiveNow(
                **counts,
                updated_at=updated_at.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                rows=rows,
                off=False,
            )
            self._read_at, self._off = read_at, False
            outcome = "success"
        except Exception as error:
            self._off = isinstance(error, RecordsOff)
            if self._off:
                self._values = None
            outcome = "failure"
        if outcome != self._outcome:
            self._outcome = outcome
            duration = max(0, round((self.clock() - started) * 1000))
            self.telemetry.event("live.read", outcome, fields={"duration_ms": duration, **counts})

    async def _rows(self, running: list[dict[str, Any]]) -> list[LiveRow]:
        """The longest running conversations, with names in place of every identifier."""
        if not running:
            return []
        publication = await self.read_active()
        if publication is None:
            raise RuntimeError("names_unavailable")
        document = publication[0]
        agents = {item["agentId"]: item["name"] for item in document["agents"]}
        communities = {item["communityId"]: item["name"] for item in document["communities"]}
        longest = sorted(running, key=lambda item: datetime.fromisoformat(item["startedAt"]))
        return [
            LiveRow(
                channel=item["channels"][0],
                agent=agents.get(item["currentAgentId"]) or "Unknown agent",
                community="Default"
                if item["currentCommunityId"] is None
                else communities.get(item["currentCommunityId"]) or "Unknown community",
                started_at=item["startedAt"],
            )
            for item in longest[:MAX_ROWS]
        ]


class LiveNowState(rx.State):
    live: LiveNow = LiveNow()

    def _services(self) -> LiveNowServices:
        api = RegistrationContext.ensure_context().app.api_transformer
        services = getattr(getattr(api, "state", None), "live_now_services", None)
        if not isinstance(services, LiveNowServices):
            raise RuntimeError("live_now_unavailable")
        return services

    # In the background, so that a slow read cannot hold up the rest of the page.
    @rx.event(background=True)
    async def refresh(self, asked: int, again: bool = False) -> AsyncIterator[Any]:
        """`asked` is the browser's own time. With `again` the card first says Loading."""
        async with self:
            if again:
                self.live = LiveNow(off=self.live.off)
            session, was_off = self.router.session, self.live.off
        try:
            live = await self._services().read(session.session_id, session.client_token, asked)
        except Exception:
            live = LiveNow(asked=asked)
        if live.off and not was_off:
            yield rx.call_script(leave("overview-records", "overview-range"))
        async with self:
            self.live = live
            if live.off and not was_off:
                await forget(await self.get_state(OverviewKpiState))
