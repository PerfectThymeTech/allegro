"""Writes the short summary of a finished conversation into its record.

It happens after the end and beside everything else: a summary that fails or comes too late changes
nothing. Its log entry leads to no conversation.
"""

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from contextlib import suppress
from contextvars import Context
from datetime import datetime, timedelta
from time import monotonic
from typing import Final
from uuid import uuid4

from caller_runtime.adapters.foundry_judge import Tokens
from caller_runtime.adapters.record_repository import (
    RecordExpired,
    RecordRepository,
    RecordUnavailable,
    StoredRecord,
)
from caller_runtime.domain.shared_history import HistoryEntry
from caller_runtime.domain.summary import check_summary, summary_input
from caller_runtime.observability import Telemetry
from caller_runtime.services.judging import JudgeService
from caller_runtime.services.record_writer import Observer

LIMIT: Final = timedelta(seconds=30)
POLL_SECONDS: Final = 1.0
MAX_WAITING: Final = 256
# What was said. A voice call hands it over, and a text conversation reads it when it is needed.
type Words = Callable[[], Awaitable[Sequence[HistoryEntry]]]


class ConversationSummaries:
    def __init__(
        self,
        judge: JudgeService,
        store: Callable[[], Awaitable[RecordRepository]],
        *,
        utc_now: Callable[[], datetime],
        telemetry: Telemetry | None = None,
    ) -> None:
        self._judge, self._store, self._utc_now = judge, store, utc_now
        self._telemetry = telemetry
        self._tasks: dict[str, tuple[str, datetime, asyncio.Task[None]]] = {}

    def ended(self, words: Words, turn: Observer, at: datetime) -> None:
        """Never waits. A second notice of the same end counts only if it is earlier."""
        key = turn.delta.id
        known = self._tasks.get(key)
        if known is None and len(self._tasks) >= MAX_WAITING:
            return
        if known is not None:
            if known[0] == turn.nonce and known[1] <= at:
                return
            known[2].cancel()
        # The task starts without the request's context, which would connect its log entry.
        task = asyncio.create_task(self._write(words, turn, at), context=Context())
        self._tasks[key] = (turn.nonce, at, task)

        def done(ended: asyncio.Task[None]) -> None:
            if self._tasks.get(key, (None, None, None))[2] is ended:
                del self._tasks[key]

        task.add_done_callback(done)

    async def close(self) -> None:
        tasks = [task for *_, task in self._tasks.values()]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _write(self, words: Words, turn: Observer, at: datetime) -> None:
        while True:
            wait = (at - self._utc_now()).total_seconds()
            if wait <= 0:
                break
            await asyncio.sleep(min(wait, POLL_SECONDS))
        started, tokens, reason = monotonic(), Tokens(), "failed"
        # A cause could quote the conversation, so none is kept.
        with suppress(Exception):
            async with asyncio.timeout((at + LIMIT - self._utc_now()).total_seconds()):
                store = await self._store()
                stored = await self._ended(store, turn)
                question = summary_input(await words()) if stored else None
                if stored is None or question is None:
                    return
                answer, tokens = await self._judge.summary(question)
                record = stored.record.model_copy(update={"summary": check_summary(answer)})
                tried = False

                async def once() -> None:
                    nonlocal tried
                    if tried:
                        raise RecordUnavailable
                    tried = True

                await store.save(
                    record, mutation_id=uuid4().hex, previous=stored, before_attempt=once
                )
                reason = "written"
        if self._telemetry:
            with suppress(Exception):
                self._telemetry.record_event(
                    "summary",
                    reason,
                    monotonic() - started,
                    correlation_id=None,
                    traceparent="",
                    fields={"question_tokens": tokens.question, "answer_tokens": tokens.answer},
                )

    async def _ended(self, store: RecordRepository, turn: Observer) -> StoredRecord | None:
        """The record with this end, once it is stored; nothing if the conversation has gone on."""
        while True:
            stored = None
            with suppress(RecordUnavailable):
                try:
                    stored = await store.load(turn.delta.id)
                except RecordExpired:
                    return None
            if stored is not None:
                record = stored.record
                if record.turn_id != turn.nonce:
                    if turn.precedes(record) or record.end_reason == "goodbye":
                        return None
                elif record.summary is not None:
                    return None
                # A restart is a guess of another replica, which the real end replaces.
                elif record.status == "ended" and record.end_reason != "runtime_restart":
                    return stored
            await asyncio.sleep(POLL_SECONDS)
