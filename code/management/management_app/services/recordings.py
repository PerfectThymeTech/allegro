"""Authorize a verified actor against this environment before reading any media index."""

import time
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime, timedelta

from management_app.adapters.recording_audit import RecordingAudit, Reservation
from management_app.adapters.recording_store import Location, Media, RecordingStore
from management_app.metrics import ManagementMetrics
from management_app.models.recording import RECORDING, RUN, Action
from management_app.services.recording_playback import Playback


@dataclass(frozen=True, slots=True)
class Actor:
    key: str
    tester: bool
    editor: bool


@dataclass(frozen=True, slots=True)
class Grant:
    audit: Reservation
    media: Media | None


class Recordings:
    def __init__(
        self,
        store: RecordingStore,
        audit: RecordingAudit,
        environment: str,
        clock: Callable[[], datetime],
    ) -> None:
        self.store, self.audit, self.environment, self.clock = store, audit, environment, clock
        self.metrics: ManagementMetrics | None = None
        self.playback = Playback(self._stream_saturation)

    async def read_window(self, media: Media, number: int) -> bytes:
        return await self.timed("store", self.store.read_window(media, number))

    def _stream_saturation(self, ratio: float) -> None:
        if self.metrics:
            with suppress(Exception):
                self.metrics.saturation("recording_streams", ratio)

    async def timed[T](self, dependency: str, operation: Awaitable[T]) -> T:
        start = time.monotonic()
        try:
            return await operation
        except Exception:
            if self.metrics:
                with suppress(Exception):
                    self.metrics.dependency_failure(
                        "audit_store" if dependency == "audit" else "recording_store", "unavailable"
                    )
            raise
        finally:
            if self.metrics:
                with suppress(Exception):
                    self.metrics.recording_latency(dependency, time.monotonic() - start)

    def _member(self, item: Location, run_id: str) -> bool:
        return (
            item.environment == self.environment
            and item.source in {"quality_run", "simulated_caller"}
            and item.run_id == run_id
            and item.id.startswith(f"r_{run_id}_")
            and RECORDING.fullmatch(item.id) is not None
        )

    async def _owns_run(self, actor: Actor, target: str) -> bool:
        if not RUN.fullmatch(target):
            return False
        saved = await self.timed("audit", self.audit.run(target))
        if saved is not None:
            return saved.record.actor == actor.key
        first = await self.timed("store", self.store.first(target))
        return first is not None and self._member(first, target) and first.owner_key == actor.key

    async def authorize(self, actor: Actor, action: Action, target: str) -> Grant | None:
        if not (actor.tester or actor.editor):
            return None
        if action == "delete_run":
            if not await self._owns_run(actor, target):
                return None
            audit = await self.timed(
                "audit", self.audit.reserve(action, target, actor.key, owner_run=True)
            )
            return Grant(audit, None)
        if not RECORDING.fullmatch(target):
            return None
        item = await self.timed("store", self.store.locate(target))
        if item is None or item.id != target or item.environment != self.environment:
            return None
        if item.source == "test_lab":
            if not (
                actor.tester
                and item.owner_key == actor.key
                and item.run_id is None
                and target.startswith("t_")
            ):
                return None
        elif not self._member(item, target[2:34]):
            return None
        elif action == "delete" and actor.key != item.owner_key:
            return None
        now = self.clock()
        if not timedelta(0) <= now - item.started_at < timedelta(days=30):
            return None
        media = await self.timed("store", self.store.open(item, now))
        if media.state not in {"complete", "incomplete", "failed"}:
            return None
        audit = await self.timed("audit", self.audit.reserve(action, target, actor.key))
        return Grant(audit, media)
