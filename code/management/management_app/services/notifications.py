"""Sends events, lists them for one person and keeps what this person has read.

Another feature calls `send` once, after its own change succeeded. It returns at once and never
raises; a failure is logged without content and the event is lost.
"""

import asyncio
import time
from collections.abc import Callable, Mapping
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Final, Literal, Protocol

from management_app.adapters.notification_store import NotificationStore, NotificationsUnavailable
from management_app.models.evaluation_runs import Run
from management_app.models.notifications import Event, NewEvent, Role, row

KEPT: Final = timedelta(days=30)
READ_LIMIT: Final = 200
MARK_TRIES: Final = 5


class Log(Protocol):
    def event(
        self, name: str, outcome: str, *, fields: Mapping[str, str | int] | None = None
    ) -> None: ...


class Sender(Protocol):
    def send(self, event: NewEvent) -> None: ...


def send_published(sender: Sender | None, revision: Mapping[str, Any], person: str) -> None:
    """Tell every editor and tester; the same revision is one event, however often it is sent."""
    if sender is not None:
        sender.send(
            {
                "type": "revision-published",
                "subject": revision["id"],
                "audience": ["editor", "tester"],
                "revision": revision["revisionNumber"],
                "person": person,
            }
        )


def send_requested(
    sender: Sender | None, request: str, draft_id: str, person: str, owner: str
) -> None:
    """Tell every approver except the draft's owner; one request is one event."""
    if sender is not None:
        sender.send(
            {
                "type": "review-requested",
                "subject": request,
                "audience": ["approver"],
                "draft": draft_id,
                "person": person,
                "exceptFor": owner,
            }
        )


def send_decided(
    sender: Sender,
    outcome: Literal["draft-approved", "draft-rejected"],
    request: str,
    draft_id: str,
    person: str,
    owner: str,
) -> None:
    """Tell the draft's owner; one decision is one event, however often it is sent."""
    sender.send(
        {
            "type": outcome,
            "subject": request,
            "audience": ["editor"],
            "draft": draft_id,
            "person": person,
            "onlyFor": owner,
        }
    )


def send_quality_run(sender: Sender, run: Run, outcome: str) -> None:
    """Tell who started a Quality run; one run is one event, however often it is sent."""
    sender.send(
        {
            "type": "quality-run",
            "subject": str(run.number),
            "audience": ["editor"],
            "revision": run.revision_number,
            "person": "",
            "onlyFor": run.started_by,
            "tested": "live" if run.draft is None else "draft",
            "outcome": outcome,
        }
    )


@dataclass(frozen=True, slots=True)
class Reader:
    """The signed-in person and the roles they have right now."""

    person: str
    roles: tuple[Role, ...]


class Notifications:
    def __init__(
        self,
        store: NotificationStore,
        log: Log,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._store, self._log, self._clock = store, log, clock
        self._sending: set[asyncio.Task[None]] = set()

    def send(self, event: NewEvent) -> None:
        started = time.monotonic()
        try:
            values: dict[str, Any] = dict(event)
            values["id"] = f"{values['type']}:{values.pop('subject')}"
            built = Event(**values, at=self._clock().replace(microsecond=0))
            loop = asyncio.get_running_loop()
        except Exception:
            self._failed(started)
            return
        task = loop.create_task(self._add(built, started), name="notification")
        self._sending.add(task)
        task.add_done_callback(self._sending.discard)

    async def settle(self) -> None:
        """Wait for events that are still being stored; each takes two seconds at most."""
        await asyncio.gather(*self._sending, return_exceptions=True)

    async def page(self, reader: Reader) -> dict[str, Any]:
        """The newest 100 notifications of the person, newest first."""
        started = time.monotonic()
        try:
            events = await self._events(reader, started)
            read, _etag = await self._store.reading(reader.person)
        except NotificationsUnavailable:
            self._failed(started)
            raise
        return _page(reader, events, read)

    async def mark(self, reader: Reader, ids: list[str]) -> dict[str, Any]:
        """Mark what the person can see now as read, and return their new list."""
        started = time.monotonic()
        try:
            events = await self._events(reader, started)
            marked = {event.id: event.at for event in events if event.id in ids}
            for _try in range(MARK_TRIES):
                read, etag = await self._store.reading(reader.person)
                if marked.keys() <= read.keys():
                    return _page(reader, events, read)
                since = self._clock() - KEPT
                kept = [item for item in (read | marked).items() if item[1] >= since]
                read = dict(sorted(kept, key=lambda item: item[1], reverse=True)[:READ_LIMIT])
                if await self._store.save_reading(reader.person, read, etag):
                    return _page(reader, events, read)
            raise NotificationsUnavailable
        except NotificationsUnavailable:
            self._failed(started)
            raise

    async def _events(self, reader: Reader, started: float) -> list[Event]:
        since = self._clock() - KEPT
        events, damaged = await self._store.events(reader.person, reader.roles, since)
        if damaged:
            self._failed(started)
        return events

    async def _add(self, event: Event, started: float) -> None:
        try:
            await self._store.add(event)
        except NotificationsUnavailable:
            self._failed(started)

    def _failed(self, started: float) -> None:
        with suppress(Exception):
            duration = int((time.monotonic() - started) * 1000)
            self._log.event("notification", "failure", fields={"duration_ms": duration})


def _page(reader: Reader, events: list[Event], read: Mapping[str, datetime]) -> dict[str, Any]:
    editor = "editor" in reader.roles
    rows = [row(event, editor=editor, unread=event.id not in read) for event in events]
    return {"notifications": rows, "unread": sum(item["unread"] for item in rows)}
