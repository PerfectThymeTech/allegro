"""Clock-based availability and verified removal from durable sample inventory."""

from datetime import datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import uuid4

from evaluation.audit import Action
from evaluation.datasets import deadline
from evaluation.manifests import CHUNK_SIZE, REFS, Entries, fields, summary
from evaluation.observability import Signal
from evaluation.policy import Batch, Document
from evaluation.policy import restricted as is_restricted
from evaluation.validation import Refusal

if TYPE_CHECKING:
    from evaluation.store import Store


def expiry(entry: Document) -> datetime:
    if "expiresAt" in entry:
        return datetime.fromisoformat(entry["expiresAt"])
    return deadline(entry)


def projection(entries: Entries, now: datetime, *, restricted: bool = False) -> Document:
    future = []
    expired = []
    blocked = restricted
    for case, entry in entries.items():
        if not restricted and not is_restricted(entry):
            continue
        blocked = True
        due = expiry(entry)
        if due <= now:
            expired.append({"id": case, "expiresAt": due.isoformat()})
        else:
            future.append(due)
    return {
        "nextExpiryAt": min(future).isoformat() if future else None,
        "expiredCases": expired,
        "pinnable": not blocked,
        "reasonCode": "dataset_case_expired"
        if expired
        else ("real_data_disabled" if blocked else None),
    }


def sample_key(entry: Document) -> str:
    # Shared versions use the same immutable object, independent copies do not.
    ref = entry.get("textRef") or entry["audioRef"]
    return "sample:" + sha256(ref.encode()).hexdigest()


def expired_fields(entry: Document) -> Document:
    result = fields(entry)
    if "duration" in entry:
        result["duration"] = entry["duration"]
    result["expiresAt"] = expiry(entry).isoformat()
    return result


async def detail(store: Store, case: str, entry: Document, real: bool) -> Document:
    if real or is_restricted(entry):
        if store.now() < expiry(entry):
            raise Refusal("real_data_disabled", status=403)
        return {"id": case, "status": "expired", **expired_fields(entry)}
    return {
        **summary(case, entry),
        **fields(entry),
        **await store.media.content(entry),
        "firstStoredAt": entry["firstStoredAt"],
        "expiresAt": None,
    }


async def expire(store: Store, case: str, version: str, entry: Document) -> None:
    key = sample_key(entry)
    state = await store._find(key) or {}
    if store.now() > expiry(entry):
        store.telemetry.signal(Signal.PURGE_LATE)
    for field in REFS:
        if ref := entry.get(field):
            await store.media.erase(ref)
    if legacy := state.get("publication"):
        await store.erase_record(legacy, legacy)
    if state.get("expired"):
        return
    event = store.journal.intent("retention", uuid4().hex, Action.EXPIRY, "cases", case, version)
    audit_key = "audit:expiry:" + key
    writes: Batch = {
        key: (state.get("_etag"), {"expired": True}),
        audit_key: (None, {"event": event}),
    }
    try:
        await store.control.commit(store.partition, writes)
    except FileExistsError:
        if not (await store._get(key)).get("expired"):
            raise
        return
    await store.journal.project(audit_key, event)


class Sweep:
    def __init__(self, store: Store):
        self.store = store
        self.wake = store.now() + timedelta(minutes=5)
        self.failed = False

    def failure(self) -> None:
        self.failed = True
        self.store.telemetry.signal(Signal.PURGE_FAILURE)

    async def chunk(self, pointer: Document, version: str, real: bool, offset: int) -> None:
        store = self.store
        bucket = store.partition + ":" + pointer["publication"]
        key = f"cases:{offset}"
        chunk = await store.records.read(bucket, key)
        entries = dict(chunk["entries"])
        if len(entries) != min(CHUNK_SIZE, pointer["count"] - offset):
            raise ValueError("incomplete_manifest")
        changed = False
        for case, entry in entries.items():
            if not (real or is_restricted(entry)) or not any(k in entry for k in REFS):
                continue
            try:
                due = expiry(entry)
                if due <= store.now():
                    await expire(store, case, version, entry)
                    entries[case] = expired_fields(entry)
                    changed = True
                else:
                    self.wake = min(self.wake, due)
                    if not pointer.get("tagged"):
                        for field in REFS:
                            if ref := entry.get(field):
                                await store.media.storage().protect(ref)
            except Exception:
                self.failure()
        # A failed erase leaves its references in place for the next independent pass.
        if changed:
            await store.records.commit(
                bucket, {key: (chunk["_etag"], {"entries": list(entries.items())})}
            )

    async def inventory(self, prefix: str) -> None:
        store = self.store
        async for pointer in store.control.scan(store.partition, prefix):
            if not pointer.get("count") or pointer.get("deletedAt") or pointer.get("closed"):
                continue
            try:
                if prefix == "draft:":
                    asset, version = pointer["assetId"], ""
                else:
                    _, _, asset, version = pointer["id"].split(":")
                head = await store._find("head:datasets:" + asset)
                real = is_restricted(head or {}) or await store._restricted(pointer)
                for offset in range(0, pointer["count"], CHUNK_SIZE):
                    try:
                        await self.chunk(pointer, version, real, offset)
                    except Exception:
                        self.failure()
                if real and not self.failed and not pointer.get("tagged"):
                    await store._fence({pointer["id"]: {**pointer, "tagged": True}})
            except Exception:
                self.failure()

    async def retire_legacy(self) -> None:
        # Include orphaned results and leases, even if their owning locator is gone.
        store = self.store
        async for state in store.control.scan(store.partition, "sample:"):
            if not any(k in state for k in ("publication", "lease", "until")):
                continue
            try:
                if legacy := state.get("publication"):
                    await store.erase_record(legacy, legacy)
                await store.control.commit(
                    store.partition,
                    {state["id"]: (state["_etag"], {"expired": bool(state.get("expired"))})},
                )
            except Exception:
                self.failure()


async def purge(store: Store, *, scheduled: bool = False) -> float:
    """One independent scheduled-job pass. Return seconds to the next primary wakeup."""
    sweep = Sweep(store)
    for prefix in ("pin:datasets:", "draft:"):
        try:
            await sweep.inventory(prefix)
        except Exception:
            sweep.failure()
    for recover in (sweep.retire_legacy, store.recover):
        try:
            await recover()
        except Exception:
            sweep.failure()
    if sweep.failed and scheduled:
        raise RuntimeError("purge_failed")
    if not sweep.failed:
        store.telemetry.signal(Signal.HEARTBEAT)
        if scheduled:
            store.telemetry.event("scheduled.heartbeat", "success")
    return max(0, (sweep.wake - store.now()).total_seconds())
