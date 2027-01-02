"""Export events on the Conversations page: one whole, recorded file for an editor, or none.

`ConversationExport` reads every matching conversation, adds the names of its agents and
communities, and stores the audit record before it returns the file. `ConversationExportState`
offers the export to editors and says how it ended.
"""

import asyncio
import json
import time
from collections.abc import Awaitable, Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast
from uuid import uuid4

import reflex as rx
from fastapi import HTTPException

from management_app.adapters.record_client import RecordClient
from management_app.models.evaluation import EvaluationRefused
from management_app.observability import Telemetry
from management_app.services.audit import AuditRecord
from management_app.state.conversation_timeline import Names
from management_app.state.conversations import MAX_ROWS, ConversationsState, Document, Query
from management_app.state.evaluation_page import actor_of, app_state

EXPORT_SECONDS = 60
PAGE_SIZE = 100
MAX_BYTES = 10_000_000
UNKNOWN_COMMUNITY = "Unknown community"
TOO_MUCH = "Too much for one export. Narrow the filters."
NO_MATCH = "No conversations match these filters"
FAILED = "Export failed"


class ExportEnded(Exception):
    """The editor left the page or lost the role, so nothing is sent."""


@dataclass(frozen=True, slots=True)
class Export:
    """A whole file, or without data the reason why there is none."""

    message: str
    count: int | None = None
    name: str = ""
    data: str = field(default="", repr=False)


def editor_of(sid: str, token: str) -> str:
    """The signed-in editor's id; everyone else is refused."""
    session = SimpleNamespace(session_id=sid, client_token=token)
    actor = actor_of(app_state(), session, mutation=False)
    if not actor.editor:
        raise EvaluationRefused("forbidden")
    return actor.key


def _named(record: Document, names: Names) -> Document:
    """The record as returned, with the name of every agent and community in it."""
    steps = record["handovers"]
    agents = {record["entryAgentId"], record["currentAgentId"]}
    agents.update(step[side] for step in steps for side in ("fromAgentId", "toAgentId"))
    reached = [record.get("firstCommunityId"), record.get("currentCommunityId")]
    reached += [step["communityId"] for step in steps]
    return record | {
        "names": {
            "agents": {key: names.agent(key) for key in sorted(agents)},
            "communities": {
                key: names.communities.get(key, UNKNOWN_COMMUNITY)
                for key in sorted({key for key in reached if key is not None})
            },
        }
    }


def _lines(documents: Iterable[Document]) -> str:
    return "".join(json.dumps(document) + "\n" for document in documents)


@dataclass(frozen=True, slots=True)
class ConversationExport:
    """Reads, builds and records one export at a time on this server."""

    records: RecordClient | None = field(repr=False)
    read_revision: Callable[[str], Awaitable[Document | None]] = field(repr=False)
    audit: Callable[[AuditRecord], Awaitable[bool]] = field(repr=False)
    environment: str
    telemetry: Telemetry = field(repr=False)
    _turn: asyncio.Lock = field(default_factory=asyncio.Lock, init=False, repr=False)

    async def run(
        self,
        query: Query,
        picked: Mapping[str, tuple[str, str]],
        check: Callable[[], Awaitable[str]],
    ) -> Export:
        """`check` returns the editor's id, or raises `ExportEnded` once nothing may be sent."""
        started = time.monotonic()
        outcome, count = "failure", None
        try:
            # The time limit includes the wait for another export.
            async with asyncio.timeout(EXPORT_SECONDS), self._turn:
                export = await self._build(query, picked, check)
            outcome, count = "success", export.count
            return export
        except ExportEnded:
            outcome = "success"
            raise
        finally:
            self.telemetry.conversations_export(
                outcome=outcome, seconds=time.monotonic() - started, count=count
            )

    async def _build(
        self,
        query: Query,
        picked: Mapping[str, tuple[str, str]],
        check: Callable[[], Awaitable[str]],
    ) -> Export:
        await check()
        if self.records is None:
            raise RuntimeError("records_unavailable")
        exported = datetime.now(UTC)
        params = {**query.period, **query.filters, "pageSize": str(PAGE_SIZE)}
        names: dict[str, Names] = {}
        parts: list[str] = []
        count, size, incomplete, more = 0, 0, False, True
        while more:
            answer = await self.records.list_records(params, summaries=True)
            await check()
            items, cursor = answer["items"], answer["continuationToken"]
            count, more = count + len(items), cursor is not None
            incomplete = incomplete or answer["potentiallyIncomplete"]
            # The runtime returns a token only if another conversation matches.
            if count + more > MAX_ROWS:
                return Export(TOO_MUCH)
            params["continuationToken"] = cursor
            for revision in {item["revision"]["id"] for item in items} - names.keys():
                # A test on a draft names a frozen copy, which has no revision to read.
                known = revision.startswith("revision-")
                document = await self.read_revision(revision) if known else None
                names[revision] = Names() if document is None else Names.of(document)
            named = [_named(item, names[item["revision"]["id"]]) for item in items]
            parts.append(await asyncio.to_thread(_lines, named))
            # JSON escapes all but ASCII, so each character is one byte.
            size += len(parts[-1])
            if size > MAX_BYTES:
                return Export(TOO_MUCH)
        if not count:
            return Export(NO_MATCH)
        head = {
            "kind": "export",
            "schemaVersion": "1.0.0",
            "exportedAt": exported.isoformat(timespec="microseconds").replace("+00:00", "Z"),
            "environment": self.environment,
            "filters": {
                **query.period,
                **{kind: {"id": key, "name": name} for kind, (key, name) in picked.items()},
            },
            "count": count,
            "mayBeIncomplete": incomplete,
        }
        unique = uuid4().hex
        await self.audit(
            AuditRecord(
                id="audit-export-" + unique,
                timestamp=exported,
                action="conversations.export",
                outcome="success",
                actor_ref=await check(),
                revision_id=None,
                correlation_id=unique,
                reason_code="conversations_exported",
                filter_names=cast(Any, list(query.names)),
                conversation_count=count,
            )
        )
        # The role or the page can be lost while the record is written.
        await check()
        noun = "conversation" if count == 1 else "conversations"
        return Export(
            f"Export ready: {count:,} {noun}" + (". Some may be missing." if incomplete else ""),
            count,
            f"allegro-conversations-{exported:%Y%m%dT%H%M%SZ}.jsonl",
            _lines([head]) + "".join(parts),
        )


def _length(query: Query) -> timedelta:
    start, end = (datetime.fromisoformat(query.period[side]) for side in ("from", "to"))
    return end - start


class ConversationExportState(ConversationsState):
    # Only editors see the button; the server checks the role again for every export.
    export_offered: bool = False
    exporting: bool = False
    export_ready: str = ""
    export_id: int = 0
    _problem: str = ""
    # The load that the problem belongs to: other filters remove it.
    _problem_load: int = 0
    # Counts arrivals at and departures from the page, which end a running export.
    _visit: int = 0

    @rx.var
    def export_problem(self) -> str:
        return self._problem if self._problem_load == self._wanted else ""

    @rx.event
    def leave(self) -> None:
        self._visit += 1
        self.exporting, self.export_ready, self._problem = False, "", ""

    @rx.event
    def arrive(self) -> None:
        self._visit += 1
        self.exporting, self.export_ready, self._problem = False, "", ""
        try:
            _, sid, token = self._connection()
            editor_of(sid, token)
            self.export_offered = True
        except Exception:
            self.export_offered = False

    def _listed_query(self) -> Query | None:
        """The query of the listed rows, unless there are none or other filters wait."""
        listed, wanted = self._query, self._current_query()
        if (
            listed is None
            or not self.rows
            or self.by_id
            or self._loaded != self._wanted
            or listed.filters != wanted.filters
            or _length(listed) != _length(wanted)
        ):
            return None
        return listed

    @rx.event(background=True)
    async def export(self) -> Any:
        async with self:
            query, picked = self._listed_query(), dict(self._picked)
            visit, load = self._visit, self._wanted
            service = getattr(app_state(), "conversation_export", None)
            if self.exporting or query is None or not isinstance(service, ConversationExport):
                return None
            _, sid, token = self._connection()
            try:
                editor_of(sid, token)
            except HTTPException, EvaluationRefused:
                self.export_offered = False
                return None
            self.exporting, self.export_ready, self._problem = True, "", ""

        async def check() -> str:
            async with self:
                if self._visit != visit:
                    raise ExportEnded
                # A new connection of the same tab replaces the one that started the export.
                _, sid, token = self._connection()
            try:
                return editor_of(sid, token)
            except EvaluationRefused:
                raise ExportEnded from None

        export = None
        try:
            export = await service.run(query, picked, check)
        except ExportEnded:
            pass
        except Exception:
            export = Export(FAILED)
        async with self:
            if self._visit != visit:
                return None
            self.exporting = False
            if export is None:
                self.export_offered = False
                return None
            if not export.data:
                # The other messages are about the filters that the export started with.
                self._problem = export.message
                self._problem_load = self._wanted if export.message == FAILED else load
                return None
            self.export_ready, self.export_id = export.message, self.export_id + 1
        return rx.download(data=export.data, filename=export.name, mime_type="application/jsonl")
