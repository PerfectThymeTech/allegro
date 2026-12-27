"""UTC conversation counts over committed records, independent of list pagination."""

from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.domain.latency import Kind, Latency, Tally
from caller_runtime.domain.records import RecordSummary
from caller_runtime.services.record_queries import BUCKETS, KINDS, Query, ReadResult

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def percentiles(samples: Iterable[int]) -> dict[str, int | None]:
    """Nearest ranks over all turns in one scope, never over bucket percentiles."""
    ordered = sorted(samples)
    return {
        f"p{p}": ordered[(p * len(ordered) - 1) // 100] if ordered else None for p in (50, 95, 99)
    }


@dataclass(slots=True)
class _Counts:
    total: int = 0
    channels: Counter[str] = field(default_factory=Counter)
    switches: int = 0
    outcomes: Counter[str] = field(default_factory=Counter)
    communities: Counter[str] = field(default_factory=Counter)
    interrupts: int = 0

    def add(self, record: RecordSummary) -> None:
        self.total += 1
        for channel in record.channels:
            self.channels[channel] += 1
        self.switches += record.switch_count
        self.interrupts += record.interrupt_count
        if record.outcome is not None:
            self.outcomes[record.outcome] += 1
        if record.first_community_id is not None:
            self.communities[record.first_community_id] += 1

    def data(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "byChannel": self.channels,
            "switches": self.switches,
            "byOutcome": self.outcomes,
            "byFirstCommunity": self.communities,
            "interrupts": self.interrupts,
        }


class _Waits:
    """Turns, not conversations: percentiles need the added up counts."""

    def __init__(self) -> None:
        self.tallies: dict[Kind, Tally] = {kind: Tally() for kind in KINDS}

    def add(self, waits: Latency | _Waits) -> None:
        for kind, tally in self.tallies.items():
            turns = waits.tallies[kind] if isinstance(waits, _Waits) else getattr(waits, kind)
            if turns is not None:
                tally.add(turns)

    def data(self) -> dict[str, Any]:
        return {kind: tally.summary(50, 95, 99) for kind, tally in self.tallies.items()}


async def aggregates(
    repository: RecordRepository,
    query: Query,
    utc_now: Callable[[], datetime],
    *,
    latency: bool = False,
) -> ReadResult:
    assert query.bucket is not None
    width, _ = BUCKETS[query.bucket]
    start, end = datetime.fromisoformat(query.start), datetime.fromisoformat(query.end)
    first = start - (start - EPOCH) % width
    last = (end - first - timedelta.resolution) // width
    buckets = [_Counts() for _ in range(last + 1)]
    totals = _Counts()
    waits = [_Waits() for _ in buckets] if latency else []
    expires = None
    incomplete = False
    async for record, expiry in query.matches(repository, utc_now()):
        expires = min(expires, expiry) if expires else expiry
        if record is None:
            incomplete = True
            continue
        index = (record.started_at - first) // width
        buckets[index].add(record)
        totals.add(record)
        if latency and record.latency:
            waits[index].add(record.latency)

    counts = [bucket.data() for bucket in buckets]
    total = totals.data()
    if latency:
        all_waits = _Waits()
        for data, bucket_waits in zip(counts, waits, strict=True):
            data["latency"] = bucket_waits.data()
            all_waits.add(bucket_waits)
        total["latency"] = all_waits.data()
    result = ReadResult(
        {
            "bucket": query.bucket,
            "buckets": [
                {"start": (first + i * width).isoformat().replace("+00:00", "Z"), "counts": data}
                for i, data in enumerate(counts)
            ],
            "totals": total,
            "potentiallyIncomplete": incomplete,
        },
        expires,
    )
    result.check_expiry(utc_now())
    return result
