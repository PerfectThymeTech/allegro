"""Absolute sample deadlines and a restartable purge independent of inference."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import uuid4

from evaluation.audit import Action
from evaluation.datasets import deadline
from evaluation.manifests import REFS, Entries, fields, summary
from evaluation.observability import Signal
from evaluation.policy import Document

if TYPE_CHECKING:
    from evaluation.store import Store


def projection(entries: Entries, now: datetime) -> Document:
    future = []
    expired = []
    for case, entry in entries.items():
        due = deadline(entry)
        if due <= now:
            expired.append({"id": case, "expiresAt": due.isoformat()})
        else:
            future.append(due)
    return {
        "nextExpiryAt": min(future).isoformat() if future else None,
        "expiredCases": expired,
        "pinnable": not expired,
        "reasonCode": "dataset_case_expired" if expired else None,
    }


def sample_key(entry: Document) -> str:
    # Shared versions use the same immutable object, independent copies do not.
    ref = entry.get("textRef") or entry["audioRef"]
    return "sample:" + sha256(ref.encode()).hexdigest()


async def detail(store: Store, case: str, entry: Document, real: bool) -> Document:
    result = {**summary(case, entry), **fields(entry)}
    due = deadline(entry) if real else None
    result["expiresAt"] = due.isoformat() if due else None
    if due:
        state = await store._find(sample_key(entry)) or {}
        checked = state.get("checked", {})
        if store.now() >= due or state.get("expired"):
            result["status"] = "expired"
            passed = {k: v["value"] for k, v in checked.items() if v["status"] == "passed"}
            if passed:
                result["checked"] = passed
            return result
        result["checked"] = checked or {
            field: {"status": "pending"} for field in ("name", "expectedResult", "summary")
        }
    result.update(await store.media.content(entry), firstStoredAt=entry["firstStoredAt"])
    return result


@dataclass(frozen=True)
class Sample:
    case: str
    version: str
    locator: Document
    entry: Document

    @property
    def key(self) -> str:
        return sample_key(self.entry)

    @property
    def due(self) -> datetime:
        return deadline(self.entry)


async def inventory(store: Store, *, drafts: bool) -> AsyncIterator[Sample]:
    """Committed locators, not a volatile queue, own all retention work."""
    for prefix in ("pin:datasets:", "draft:") if drafts else ("pin:datasets:",):
        async for pointer in store.control.scan(store.partition, prefix):
            if not pointer.get("count") or pointer.get("deletedAt") or pointer.get("closed"):
                continue
            try:
                if prefix == "draft:":
                    asset = pointer["assetId"]
                    version = ""
                else:
                    _, _, asset, version = pointer["id"].split(":")
                if not pointer.get("real"):
                    head = await store._find("head:datasets:" + asset)
                    if not head or head["policy"] != "real":
                        continue
                entries = await store._entries(pointer)
                tag = drafts and not pointer.get("tagged")
                for case, entry in entries.items():
                    if any(k in entry for k in REFS):
                        sample = Sample(case, version, pointer, entry)
                        yield sample
                # On a policy raise, tag historical objects only after the
                # conditional publication succeeded. Retry interrupted passes.
                if tag:
                    for entry in entries.values():
                        if "firstStoredAt" in entry and deadline(entry) > store.now():
                            for field in REFS:
                                if ref := entry.get(field):
                                    await store.media.storage().protect(ref)
                    await store._fence({pointer["id"]: {**pointer, "tagged": True}})
            except Exception:
                store.telemetry.signals[Signal.PURGE_FAILURE].record(1)


async def expire(store: Store, sample: Sample) -> None:
    state = await store._find(sample.key) or {}
    if state.get("expired"):
        return
    if store.now() >= sample.due + timedelta(days=1):
        store.telemetry.signals[Signal.PURGE_LATE].record(1)
    # Verify every object before acknowledgement. A crash can only repeat
    # an idempotent erase, never extend a lease or enable another read.
    for field in REFS:
        if ref := sample.entry.get(field):
            await store.media.erase(ref)
    event = store.journal.intent(
        "retention", uuid4().hex, Action.EXPIRY, "cases", sample.case, sample.version
    )
    audit_key = "audit:expiry:" + sample.key
    result: Document = {"expired": True}
    if "checked" in state:
        result["checked"] = state["checked"]
    try:
        await store.control.commit(
            store.partition,
            {sample.key: (state.get("_etag"), result), audit_key: (None, {"event": event})},
        )
    except FileExistsError:
        if not (await store._get(sample.key)).get("expired"):
            raise
        return
    await store.journal.project(audit_key, event)


async def purge(store: Store) -> float:
    """One independent scheduled-job pass. Return seconds to the next primary wakeup."""
    wake = store.now() + timedelta(minutes=5)
    failed = False
    try:
        async for sample in inventory(store, drafts=True):
            try:
                if sample.due <= store.now():
                    await expire(store, sample)
                else:
                    wake = min(wake, sample.due)
            except Exception:
                failed = True
                store.telemetry.signals[Signal.PURGE_FAILURE].record(1)
        await store.recover()
    except Exception:
        failed = True
        store.telemetry.signals[Signal.PURGE_FAILURE].record(1)
    if not failed:
        store.telemetry.signals[Signal.HEARTBEAT].record(1)
    return max(0, (wake - store.now()).total_seconds())
