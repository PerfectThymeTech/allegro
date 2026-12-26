"""How long callers waited: counts for fixed steps, which add up over turns and conversations.

Voice (`audible`) runs from "caller stops" to the first audio, text (`reply`) from the request to
the completed reply. A percentile is the middle of its step and at most 10 percent off from 100 to
60,000 ms. Records store the counts, so changing `LIMITS` needs a new version in `Latency.steps`
and a way to read the old one.
"""

from bisect import bisect_right
from collections.abc import Iterable
from itertools import accumulate, pairwise
from math import isqrt
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from caller_runtime.domain.conversation import Metadata

Kind = Literal["audible", "reply"]
# fmt: off
LIMITS = (
    100, 119, 143, 170, 204, 243, 290, 347, 414, 495, 591, 706, 843, 1007, 1203, 1437, 1717, 2051,
    2449, 2926, 3495, 4174, 4986, 5956, 7114, 8497, 10149, 12123, 14481, 17296, 20660, 24677, 29476,
    35208, 42054, 50232, 60000,
)
# fmt: on
SIZE = len(LIMITS) + 1
MAX_COUNT = 999_999_999
# The rounded geometric middle of each step.
VALUES = (
    50,
    *((isqrt(4 * low * (high - 1)) + 1) // 2 for low, high in pairwise(LIMITS)),
    LIMITS[-1],
)


def _summary(counts: Iterable[int], estimated: int, percents: tuple[int, ...]) -> dict[str, int]:
    """Nearest ranks over all counted turns."""
    ranks = list(accumulate(counts))
    turns = ranks[-1]
    result = {"turns": turns, "estimated": estimated}
    for percent in percents:
        # The first step that reaches this rank.
        result[f"p{percent}Ms"] = VALUES[bisect_right(ranks, (percent * turns - 1) // 100)]
    return result


class Histogram(Metadata):
    counts: tuple[Annotated[int, Field(ge=0, le=MAX_COUNT)], ...] = Field(
        min_length=SIZE, max_length=SIZE
    )
    estimated: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_turns(self) -> Self:
        turns = sum(self.counts)
        if not turns or self.estimated > turns:
            raise ValueError("invalid_latency_counts")
        return self

    @classmethod
    def of(cls, wait_ms: int, *, estimated: bool) -> Self:
        step = bisect_right(LIMITS, wait_ms)
        return cls(counts=tuple(int(i == step) for i in range(SIZE)), estimated=int(estimated))

    def plus(self, other: Histogram) -> Histogram:
        counts = tuple(
            min(MAX_COUNT, a + b) for a, b in zip(self.counts, other.counts, strict=True)
        )
        return Histogram(
            counts=counts, estimated=min(sum(counts), self.estimated + other.estimated)
        )

    def minus(self, before: Histogram | None) -> Histogram | None:
        """The turns added since an earlier state, or None."""
        if before is None:
            return self
        if self.counts == before.counts:
            return None
        return Histogram(
            counts=tuple(a - b for a, b in zip(self.counts, before.counts, strict=True)),
            estimated=self.estimated - before.estimated,
        )

    def summary(self, *percents: int) -> dict[str, int]:
        return _summary(self.counts, self.estimated, percents)


class Latency(Metadata):
    """Timed turns of one conversation. A kind without turns is left out."""

    steps: int = Field(ge=1, le=1)
    audible: Histogram | None = Field(default=None, exclude_if=lambda v: v is None)
    reply: Histogram | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def validate_kinds(self) -> Self:
        if self.audible is None and self.reply is None:
            raise ValueError("invalid_latency")
        return self

    @classmethod
    def of(cls, kind: Kind, wait_ms: int, *, estimated: bool) -> Latency:
        turn = Histogram.of(wait_ms, estimated=estimated)
        if kind == "audible":
            return Latency(steps=1, audible=turn)
        return Latency(steps=1, reply=turn)

    def plus(self, other: Latency) -> Latency:
        def add(first: Histogram | None, second: Histogram | None) -> Histogram | None:
            return first.plus(second) if first and second else first or second

        return Latency(
            steps=1,
            audible=add(self.audible, other.audible),
            reply=add(self.reply, other.reply),
        )

    def minus(self, before: Latency | None) -> Latency | None:
        """The turns added since an earlier state, or None."""
        if before is None:
            return self
        audible = self.audible.minus(before.audible) if self.audible else None
        reply = self.reply.minus(before.reply) if self.reply else None
        if audible is None and reply is None:
            return None
        return Latency(steps=1, audible=audible, reply=reply)


class Tally:
    """Adds up the histograms of any number of conversations."""

    __slots__ = ("counts", "estimated")

    def __init__(self) -> None:
        self.counts = [0] * SIZE
        self.estimated = 0

    def add(self, histogram: Histogram | Tally) -> None:
        self.counts = [a + b for a, b in zip(self.counts, histogram.counts, strict=True)]
        self.estimated += histogram.estimated

    def summary(self, *percents: int) -> dict[str, int] | None:
        return _summary(self.counts, self.estimated, percents) if any(self.counts) else None
