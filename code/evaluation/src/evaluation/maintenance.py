"""Recover committed work across replicas without coupling purge to model availability."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import datetime
from uuid import uuid4

from evaluation.audit import Action
from evaluation.deidentification import FIELDS
from evaluation.observability import Signal
from evaluation.policy import Batch, Document
from evaluation.retention import Sample, check_events, inventory, purge
from evaluation.store import Store

type Processor = Callable[[Document, datetime], Awaitable[Document]]


async def guards(store: Store, sample: Sample) -> Batch:
    if not store.settings.allow_real_personal_data or store.now() >= sample.due:
        return {}
    key = sample.locator["id"]
    head_key = "head:datasets:" + key.split(":")[2]
    head = await store._get(head_key)
    locator = await store._get(key)
    if (
        head["policy"] != "real"
        or head.get("deletedAt")
        or locator.get("publication") != sample.locator["publication"]
    ):
        return {}
    return {key: (locator["_etag"], locator), head_key: (head["_etag"], head)}


async def process_sample(store: Store, sample: Sample, processor: Processor | None) -> None:
    state = await store._find(sample.key) or {}
    now = store.now()
    if state.get("expired") or state.get("publication") or now >= sample.due:
        return
    age = now - datetime.fromisoformat(sample.locator["updatedAt"])
    store.telemetry.signals[Signal.BACKLOG].record(max(0, age.total_seconds()))
    if state.get("until", 0) > now.timestamp():
        return
    writes = await guards(store, sample)
    if not writes:
        return
    operation = uuid4().hex
    audit_key = "audit:read:" + operation
    event = store.journal.intent(
        "deidentification", operation, Action.READ, "cases", sample.case, sample.version
    )
    writes[audit_key] = (None, {"event": event})
    writes[sample.key] = (state.get("_etag"), {"lease": operation, "until": now.timestamp() + 300})
    await store.control.commit(store.partition, writes)
    await store.journal.project(audit_key, event)
    lease = await store._get(sample.key)
    if lease.get("lease") != operation or store.now() >= sample.due:
        return
    content = await store.media.content(sample.entry)
    # A deletion or lease replacement may have raced the Blob download.
    writes = await guards(store, sample)
    if not writes:
        return
    writes[sample.key] = (lease["_etag"], lease)
    await store.control.commit(store.partition, writes)
    lease = await store._get(sample.key)
    if (
        lease.get("lease") != operation
        or store.now().timestamp() >= lease["until"]
        or not store.settings.allow_real_personal_data
        or store.now() >= sample.due
    ):
        return
    try:
        if processor is None:
            raise ValueError("model_unavailable")
        async with asyncio.timeout(240):
            checked = await processor(content, sample.due)
    except Exception:
        store.telemetry.failure("model")
        checked = {key: {"status": "unverified"} for key in FIELDS}
    if any(field["status"] == "unverified" for field in checked.values()):
        store.telemetry.failure("privacy")
    writes = await guards(store, sample)
    if not writes:
        return
    # Keep the potentially large checked text in a separate records bucket.
    # The lease, pin and head must all still match when making it visible.
    publication = await store._stage(writes, {"checked": checked})
    writes[sample.key] = (lease["_etag"], {"publication": publication})
    events = check_events(store, sample, checked, operation)
    writes.update(events)
    if (
        not store.settings.allow_real_personal_data
        or store.now() >= sample.due
        or store.now().timestamp() >= lease["until"]
    ):
        return
    await store.control.commit(store.partition, writes)
    for key, (_, intent) in events.items():
        await store.journal.project(key, intent["event"])


async def enrich(store: Store, processor: Processor | None) -> None:
    if not store.settings.allow_real_personal_data:
        return
    async for sample in inventory(store, drafts=False):
        try:
            await process_sample(store, sample, processor)
        except FileExistsError:
            # Another writer won the conditional lease or changed visibility.
            continue
        except Exception:
            store.telemetry.failure("store")


class Maintenance:
    def __init__(self, store: Store, processor: Processor | None):
        self.store = store
        self.processor = processor
        self.retention = asyncio.Event()
        self.pending = asyncio.Event()

    def wake(self) -> None:
        self.retention.set()
        self.pending.set()

    async def _loop(self, signal: asyncio.Event) -> None:
        while True:
            signal.clear()
            delay = 60.0
            try:
                if signal is self.retention:
                    delay = await purge(self.store)
                else:
                    await enrich(self.store, self.processor)
            except Exception:
                self.store.telemetry.failure("store")
            try:
                await asyncio.wait_for(signal.wait(), max(0.1, delay))
            except TimeoutError:
                pass

    @asynccontextmanager
    async def running(self) -> AsyncIterator[None]:
        tasks = [asyncio.create_task(self._loop(self.retention))]
        if self.store.settings.allow_real_personal_data:
            tasks.append(asyncio.create_task(self._loop(self.pending)))
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
