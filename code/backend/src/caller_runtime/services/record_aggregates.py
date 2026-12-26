"""UTC conversation counts over committed records, independent of list pagination."""

from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.domain.records import RecordSummary
from caller_runtime.services.record_queries import BUCKETS, Query, ReadResult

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


async def aggregates(
    repository: RecordRepository, query: Query, utc_now: Callable[[], datetime]
) -> ReadResult:
    assert query.bucket is not None
    width, _ = BUCKETS[query.bucket]
    start, end = datetime.fromisoformat(query.start), datetime.fromisoformat(query.end)
    first = start - (start - EPOCH) % width
    last = (end - first - timedelta.resolution) // width
    buckets = [_Counts() for _ in range(last + 1)]
    totals = _Counts()
    expires = None
    incomplete = False
    async for record, expiry in query.matches(repository, utc_now()):
        expires = min(expires, expiry) if expires else expiry
        if record is None:
            incomplete = True
            continue
        buckets[(record.started_at - first) // width].add(record)
        totals.add(record)

    result = ReadResult(
        {
            "bucket": query.bucket,
            "buckets": [
                {
                    "start": (first + i * width).isoformat().replace("+00:00", "Z"),
                    "counts": counts.data(),
                }
                for i, counts in enumerate(buckets)
            ],
            "totals": totals.data(),
            "potentiallyIncomplete": incomplete,
        },
        expires,
    )
    result.check_expiry(utc_now())
    return result
