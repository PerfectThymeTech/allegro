"""Scale, points, labels and peak of a stacked area, ready to draw from code or page state."""

from collections.abc import Sequence
from typing import Final, TypedDict

TIME: Final = "{time}"


class Moment(TypedDict):
    """A text; with an `instant`, the browser puts its clock time at the first `TIME`."""

    instant: str
    text: str


def finished(text: str) -> Moment:
    return Moment(instant="", text=text)


class Mark(TypedDict):
    """A label on an axis. `shift` keeps the first and last label inside the plot."""

    label: str
    at: str
    shift: str


class TimeMark(TypedDict):
    label: Moment
    at: str
    shift: str


class AreaRow(TypedDict):
    time: Moment
    lower: str
    upper: str
    total: str


class Area(TypedDict):
    """Lines hold points scaled to 0-100 on both axes, such as "0,100 100,0"."""

    lower: str
    upper: str
    band: str
    gutter: str
    peak: Moment
    peak_at: str
    peak_height: str
    ticks: list[Mark]
    times: list[TimeMark]
    rows: list[AreaRow]


def scale(maximum: int) -> list[int]:
    """Choose a rounded step with a full tick above even an exact maximum."""
    magnitude = 10 ** (len(str(max(1, maximum // 4))) - 1)
    steps = [n * magnitude for n in (1, 2, 5, 10)]
    if magnitude >= 10:
        steps.append(25 * (magnitude // 10))
    step = min(steps, key=lambda n: abs(4 * n - maximum))
    return list(range(0, maximum + step + 1, step))


def area(
    times: Sequence[str],
    lower: Sequence[int],
    upper: Sequence[int],
    *,
    peak_index: int | None = None,
    preposition: str = "at",
    clock: bool = False,
) -> Area:
    """Stack `upper` on `lower` for two or more times; the peak is the first highest total.

    With `clock`, `times` are ISO instants that the browser shows as clock times.
    """
    labels = [Moment(instant=time, text=TIME) if clock else finished(time) for time in times]
    totals = [a + b for a, b in zip(lower, upper, strict=True)]
    peak = totals.index(max(totals)) if peak_index is None else peak_index
    ticks, last = scale(max(totals)), len(times) - 1

    def x(i: int) -> str:
        return f"{100 * i / last:g}"

    def points(values: Sequence[int]) -> list[str]:
        return [f"{x(i)},{100 - 100 * value / ticks[-1]:g}" for i, value in enumerate(values)]

    base, top = points(lower), " ".join(points(totals))
    labelled = sorted({0, last, *(round(len(times) * n / 4) for n in range(1, 4))})
    return Area(
        lower=" ".join(base),
        upper=top,
        band=f"{top} {' '.join(reversed(base))}",
        gutter=f"{len(f'{ticks[-1]:,}') + 2}ch",
        peak=Moment(
            instant=labels[peak]["instant"],
            text=f"peak {totals[peak]:,} {preposition} {labels[peak]['text']}",
        ),
        peak_at=f"{x(peak)}%",
        peak_height=f"{100 * totals[peak] / ticks[-1]:g}%",
        ticks=[
            Mark(label=f"{tick:,}", at=f"{100 * tick / ticks[-1]:g}%", shift="") for tick in ticks
        ],
        times=[
            TimeMark(
                label=labels[i],
                at=f"{x(i)}%",
                shift="translateX(-100%)" if i == last else "translateX(-50%)" if i else "",
            )
            for i in labelled
            if i <= last
        ],
        rows=[
            AreaRow(time=time, lower=f"{a:,}", upper=f"{b:,}", total=f"{a + b:,}")
            for time, a, b in zip(labels, lower, upper, strict=True)
        ],
    )
