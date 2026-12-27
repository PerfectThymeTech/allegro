"""Data-driven Console charts with native text and table equivalents."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from sys import float_info
from typing import Any, Literal, cast

import reflex as rx
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.display import MeterSegment, card, meter
from management_app.components.time_display import moment_text
from management_app.services.area_points import Area, area
from management_app.theme import var

type Series = tuple[str, str, Sequence[int]]
type Tone = Literal["voice", "text", "agent", "tool", "muted", "warn"]


def _each(rows: Any, render: Callable[[Any], rx.Component]) -> list[rx.Component]:
    """Render rows known now, or rows that page state delivers later."""
    if isinstance(rows, rx.Var):
        return [cast(rx.Component, rx.foreach(rows.to(list[dict[str, Any]]), render))]
    return [render(row) for row in rows]


def _is_sequence(value: object) -> bool:
    return isinstance(value, Sequence) and not isinstance(value, str | bytes | bytearray)


def _has_rows(rows: Sequence[Sequence[object]], fields: int) -> bool:
    return (
        _is_sequence(rows)
        and bool(rows)
        and all(_is_sequence(row) and len(row) == fields for row in rows)
    )


def _label(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected a nonblank chart label")
    return value


def _ink(tone: str) -> str:
    if tone == "muted":
        return var("fg-muted")
    if tone not in ("voice", "text", "agent", "tool", "warn"):
        raise ValueError("Unsupported chart tone")
    return var(f"{tone}-ink")


def legend(entries: Sequence[tuple[str, str]]) -> rx.Component:
    """Key the lower solid and upper dashed boundaries to their series names."""
    if not _has_rows(entries, 2) or len(entries) != 2:
        raise ValueError("Expected two legend entries")
    first, second = (_label(name).strip() for name, _ in entries)
    if first == second:
        raise ValueError("Expected distinct series names")
    return cast(
        rx.Component,
        rx.el.ul(
            *(
                rx.el.li(
                    rx.el.span(
                        aria_hidden="true",
                        border_top=f"3px {style} {_ink(tone)}",
                        width="18px",
                        flex_shrink="0",
                    ),
                    name,
                    display="flex",
                    align_items="center",
                    gap=f"{var('v-6')} {var('sp-6')}",
                )
                for (name, tone), style in zip(entries, ("solid", "dashed"), strict=True)
            ),
            aria_label="Series",
            display="flex",
            flex_wrap="wrap",
            gap=f"{var('v-10')} {var('sp-10')}",
            max_width="50%",
            margin="0",
            padding="0",
            font_size=var("fs-12"),
            color=var("fg-2"),
        ),
    )


class _PlotFrame(rx.Component):
    """Fit intermediate tick labels locally without resending chart data."""

    tag = "AllegroPlotFrame"

    def add_imports(self) -> ImportDict:
        return {"react": [ImportVar(tag=t) for t in ("createElement", "useLayoutEffect", "useRef")]}

    def add_custom_code(self) -> list[str]:
        return [
            """
function AllegroPlotFrame({children}) {
    const ref = useRef(null);
    useLayoutEffect(() => {
        const plot = ref.current;
        const ticks = [...plot.querySelectorAll("[data-tick]")];
        let timer;
        function layout() {
            const width = plot.clientWidth;
            if (!width || !ticks.length) return;
            const space = Math.max(...ticks.map(t => t.offsetWidth)) + 12;
            const compact = width < space * ticks.length * 1.5;
            for (const tick of ticks.slice(1, -1)) {
                tick.style.visibility = compact ? "hidden" : "visible";
            }
        }
        layout();
        const observer = new ResizeObserver(() => {
            clearTimeout(timer);
            timer = setTimeout(layout, 100);
        });
        observer.observe(plot);
        for (const tick of ticks) observer.observe(tick);
        return () => { clearTimeout(timer); observer.disconnect(); };
    }, [children]);
    return createElement("div", {ref}, children);
}
"""
        ]


def _server_line(points: rx.Var[str], tone: str) -> rx.Component:
    # The last segment has no length: its round cap turns a single point into a dot.
    return cast(
        rx.Component,
        rx.el.svg.path(
            d=f"M{points} l0,0",
            custom_attrs={
                "stroke": _ink(tone),
                "strokeWidth": rx.cond(points.to(str).contains(" "), 2, 7),
                "strokeLinejoin": "round",
                "strokeLinecap": "round",
                "vectorEffect": "non-scaling-stroke",
                "fill": "none",
            },
        ),
    )


def _line(points: str | rx.Var[str], tone: str, *, dashed: bool = False) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.svg.path(
            d=f"M{points}",
            custom_attrs={
                "stroke": _ink(tone),
                "strokeWidth": 2,
                "strokeDasharray": "6 3" if dashed else "none",
                "strokeLinejoin": "round",
                "vectorEffect": "non-scaling-stroke",
                "fill": "none",
            },
        ),
    )


def _band(points: str | rx.Var[str], tone: str) -> rx.Component:
    fill = var("fg-muted" if tone == "muted" else tone)
    return cast(
        rx.Component,
        rx.el.svg.path(d=f"M{points}Z", fill=fill, style={"fill_opacity": 0.18}),
    )


def sparkline(
    values: Sequence[float] | rx.Var[str],
    *,
    tone: Tone,
    summary: str | rx.Var[str] | None = None,
    decorative: bool = False,
) -> rx.Component:
    """Fit a trend to its range; hide it only when adjacent text conveys the change.

    A `Var` holds points the server scaled to 0-100 on both axes, such as "0,100 100,0". That
    line fills the width of its container, and one point is a dot.
    """
    if not isinstance(decorative, bool):
        raise ValueError("Expected a boolean decorative flag")
    if isinstance(values, rx.Var):
        return _trend([_server_line(values, tone)], summary, decorative, width="100%")
    if (
        not _is_sequence(values)
        or not values
        or any(
            type(v) not in (int, float) or not -float_info.max <= v <= float_info.max
            for v in values
        )
    ):
        raise ValueError("Expected finite trend observations")
    ink = _ink(tone)
    if len(values) == 1:
        shapes = [rx.el.svg.circle(cx="50", cy="50", r="9", fill=ink)]
    else:
        low, high = min(values), max(values)
        span = high - low
        if span > float_info.max:
            raise ValueError("Trend range exceeds the drawing scale")
        points = " ".join(
            f"{100 * i / (len(values) - 1):g},{50 if not span else (high - v) / span * 100:g}"
            for i, v in enumerate(values)
        )
        shapes = [_band(f"0,100 {points} 100,100", tone), _line(points, tone)]
    return _trend(shapes, summary, decorative, fit="xMidYMid meet" if len(values) == 1 else "none")


def _trend(
    shapes: list[rx.Component],
    summary: str | rx.Var[str] | None,
    decorative: bool,
    *,
    width: str = "108px",
    fit: str = "none",
) -> rx.Component:
    if not decorative and not isinstance(summary, rx.Var):
        summary = _label(summary or "")
    return cast(
        rx.Component,
        rx.el.svg(
            *shapes,
            view_box="0 0 100 100",
            preserve_aspect_ratio=fit,
            width=width,
            height="32px",
            style={"max_width": "100%", "overflow": "visible", "display": "block"},
            role=None if decorative else "img",
            aria_hidden="true" if decorative else None,
            aria_label=None if decorative else summary,
        ),
    )


@dataclass(frozen=True)
class Share:
    """One independent routing percentage and an optional visible warning."""

    label: str
    percent: float
    tone: Tone = "agent"
    warning: str | None = None


def _state_share(row: Any) -> rx.Component:
    text = f"{row['label']} {row['percent']}%"

    def bar(tone: Literal["agent", "muted"]) -> rx.Component:
        return meter(text, [MeterSegment(row["percent"].to(float), tone)], height=7)

    return cast(rx.Component, rx.el.li(rx.cond(row["muted"], bar("muted"), bar("agent"))))


def percentage_bars(
    rows: Sequence[Share] | rx.Var[list[dict[str, Any]]], *, name: str
) -> rx.Component:
    """Show the owner's percentages without normalising or silently clamping them.

    A `Var` holds rows with a `label`, a `percent` and `muted` for a row that stands apart.
    """
    if isinstance(rows, rx.Var):
        items = [cast(rx.Component, rx.foreach(rows.to(list[dict[str, Any]]), _state_share))]
        return _bars(items, name)
    if not _is_sequence(rows) or not rows:
        raise ValueError("Expected at least one percentage")
    items = []
    for row in rows:
        if not isinstance(row, Share):
            raise ValueError("Expected a percentage share")
        if type(row.percent) not in (int, float) or not 0 <= row.percent <= 100:
            raise ValueError("Expected a percentage between zero and one hundred")
        _ink(row.tone)
        if row.tone == "warn" and row.warning is None:
            raise ValueError("Expected warning text")
        warning = (
            rx.el.span(_label(row.warning), color=var("warn-ink"))
            if row.warning is not None
            else None
        )
        items.append(
            rx.el.li(
                meter(
                    f"{_label(row.label)} {row.percent}%",
                    [MeterSegment(row.percent, row.tone)],
                    height=7,
                ),
                warning,
            )
        )
    return _bars(items, name)


def _bars(items: list[rx.Component], name: str) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.ul(
            *items,
            aria_label=_label(name),
            display="grid",
            gap=f"{var('v-10')} {var('sp-10')}",
            margin="0",
            padding="0",
            list_style="none",
            font_size=var("fs-13"),
        ),
    )


def _duration(value: float, *, positive: bool = False) -> Decimal:
    if (
        type(value) not in (int, float)
        or not 0 <= value <= float_info.max
        or (positive and not value)
    ):
        raise ValueError("Expected a finite duration in range")
    # Compare and sum owner-supplied decimal times without binary rounding at boundaries.
    return Decimal(str(value))


_TIMINGS = {
    "display": "grid",
    "gap": f"{var('v-10')} {var('sp-10')}",
    "margin": "0",
    "padding": "0",
    "list_style": "none",
    "font_size": var("fs-13"),
    "font_variant_numeric": "tabular-nums",
}


def _percentile(
    text: str | rx.Var[str],
    percent: float | rx.Var[float],
    marker: float | rx.Var[float],
    above: bool,
) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.li(
            meter(
                text, [MeterSegment(percent, "warn" if above else "voice")], height=7, target=marker
            ),
            color=var("warn-ink" if above else "fg"),
        ),
    )


def percentile_meters(
    values: Sequence[tuple[str, float]] | rx.Var[list[dict[str, Any]]],
    *,
    name: str,
    target: float,
    unit: str,
    marker: rx.Var[float] | None = None,
) -> rx.Component:
    """Compare ordered percentiles with a common target on the same scale.

    A `Var` holds rows with the whole `text`, the `percent` of the bar and `above` for a value
    above the target; `marker` is then the position of the target on the scale of the bars.
    """
    _label(unit)
    limit = _duration(target, positive=True)
    rows = []
    if isinstance(values, rx.Var):
        if marker is None:
            raise ValueError("Expected the position of the target")
        place = marker

        def draw(row: Any) -> rx.Component:
            shown = row["text"].to(str), row["percent"].to(float), place
            return cast(
                rx.Component,
                rx.cond(row["above"], _percentile(*shown, True), _percentile(*shown, False)),
            )

        rows.append(cast(rx.Component, rx.foreach(values.to(list[dict[str, Any]]), draw)))
    else:
        if not _has_rows(values, 2):
            raise ValueError("Expected labelled percentile values")
        times = [_duration(value) for _, value in values]
        scale = max(limit, max(times))
        for (label, value), time in zip(values, times, strict=True):
            above = time > limit
            text = f"{_label(label)} {value} {unit}" + (" · above target" if above else "")
            share = float(time / scale * 100)
            rows.append(_percentile(text, share, float(limit / scale * 100), above))
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.ul(*rows, role="list", aria_label=_label(name), style=_TIMINGS),
            rx.el.p(
                f"Marker shows the {target} {unit} target",
                margin=f"{var('v-10')} 0 0",
                color=var("fg-muted"),
                font_size=var("fs-12"),
            ),
        ),
    )


@dataclass(frozen=True)
class WaterfallStep:
    """An interval relative to the start of a trace, optionally a nested operation."""

    label: str
    start: float
    duration: float
    tone: Tone = "muted"
    nested: bool = False


def _fill(tone: Tone) -> str:
    _ink(tone)
    return var("fg-muted" if tone == "muted" else tone)


def waterfall(
    steps: Sequence[WaterfallStep], *, total_label: str, elapsed: float, unit: str
) -> rx.Component:
    """Position ordered intervals against elapsed time, allowing overlapping work."""
    if not _is_sequence(steps) or not steps:
        raise ValueError("Expected at least one interval")
    scale = _duration(elapsed, positive=True)
    _label(unit)
    rows = []
    for step in steps:
        if not isinstance(step, WaterfallStep) or type(step.nested) is not bool:
            raise ValueError("Expected a trace step")
        start, duration = _duration(step.start), _duration(step.duration)
        if start + duration > scale:
            raise ValueError("Invalid trace interval")
        label = _label(step.label)
        if step.nested:
            label = f"Substep: {label}"
        rows.append(
            rx.el.li(
                rx.el.div(
                    f"{label} {step.duration} {unit} · start {step.start} {unit}",
                    padding_left=var("sp-12") if step.nested else "0",
                    color=var("fg-muted" if step.nested else "fg"),
                ),
                rx.el.div(
                    rx.el.div(
                        position="absolute",
                        left=f"{start / scale * 100}%",
                        width=f"{duration / scale * 100}%",
                        height="100%",
                        background=_fill(step.tone),
                        border_radius=var("r-legacy-4"),
                    ),
                    aria_hidden="true",
                    position="relative",
                    height="10px",
                    background=var("surface-3"),
                    border_radius=var("r-legacy-4"),
                ),
            )
        )
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.ol(*rows, role="list", aria_label=_label(total_label), style=_TIMINGS),
            rx.el.div(
                f"{total_label} {elapsed} {unit}",
                border_top=f"1px dashed {var('line')}",
                margin_top=var("v-12"),
                padding_top=var("v-8"),
                font_weight=var("fw-650"),
            ),
        ),
    )


def sequence_bar(
    steps: Sequence[tuple[str, float, Tone]], *, total_label: str, unit: str
) -> rx.Component:
    """Divide consecutive durations proportionally and retain instant steps in the legend."""
    if not _has_rows(steps, 3):
        raise ValueError("Expected a label, duration and tone for each step")
    times = [_duration(duration) for _, duration, _ in steps]
    total = sum(times, Decimal(0))
    if not 0 < total <= float_info.max:
        raise ValueError("Expected a positive finite sequence duration")
    _label(unit)
    segments = []
    entries = []
    for (label, duration, tone), time in zip(steps, times, strict=True):
        fill = _fill(tone)
        if time:
            segments.append(rx.el.span(flex=f"{time / total * 100} 1 0", background=fill))
        entries.append(
            rx.el.li(
                rx.el.span(
                    aria_hidden="true",
                    display="inline-block",
                    width="9px",
                    height="9px",
                    margin_right=var("sp-6"),
                    background=fill,
                ),
                f"{_label(label)} {duration} {unit}",
            )
        )
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.strong(f"{_label(total_label)} {total.normalize():f} {unit}"),
            rx.el.div(
                *segments,
                aria_hidden="true",
                display="flex",
                height="10px",
                gap=var("sp-2"),
                margin_block=var("v-8"),
                border_radius=var("r-legacy-4"),
                overflow="hidden",
            ),
            rx.el.ol(
                *entries,
                role="list",
                aria_label=total_label,
                style={**_TIMINGS, "display": "flex", "flex_wrap": "wrap"},
            ),
        ),
    )


def _gap_cell() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.td(
            "0",
            aria_label="0 · No cases yet",
            title="No cases yet",
            color=var("warn-ink"),
            border=f"1px dashed {var('warn-ink')}",
        ),
    )


def _tinted_cell(count: Any, maximum: Any, fill: str) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.td(
            rx.el.span(
                aria_hidden="true",
                position="absolute",
                inset="0",
                border_radius="inherit",
                background=fill,
                opacity=0.06 + 0.24 * (count / maximum),
            ),
            rx.el.span(count, position="relative"),
            position="relative",
        ),
    )


def _agreement_cell(count: int, agree: bool) -> rx.Component:
    tone = "ok" if agree else "warn"
    return cast(
        rx.Component,
        rx.el.td(
            rx.el.strong(str(count), font_size=var("fs-18")),
            " agree" if agree else " disagree",
            color=var(f"{tone}-ink"),
            background=var(f"{tone}-soft"),
            height="44px",
        ),
    )


def _count_table(
    name: str,
    rows: Sequence[str],
    columns: Sequence[str],
    counts: Sequence[Sequence[int]],
    fills: Sequence[str] | None = None,
) -> rx.Component:
    _label(name)
    if not all(_is_sequence(axis) for axis in (rows, columns, counts)):
        raise ValueError("Expected row labels, column labels and a count grid")
    if fills is None and (len(rows) != 2 or len(columns) != 2):
        raise ValueError("Expected two judge and two people outcomes")
    if not rows or not columns or len(counts) != len(rows):
        raise ValueError("Expected a count row for each named row")
    for row in counts:
        if (
            not _is_sequence(row)
            or len(row) != len(columns)
            or any(type(value) is not int or value < 0 for value in row)
        ):
            raise ValueError("Expected a nonnegative integer for each column")
    maximum = max(max(row) for row in counts)

    def cell(count: int, fill: str) -> rx.Component:
        return _tinted_cell(count, maximum, fill) if count else _gap_cell()

    body = []
    for i, row in enumerate(counts):
        body.append(
            rx.el.tr(
                rx.el.th(_label(rows[i]), scope="row", text_align="start"),
                *(
                    cell(count, fills[j]) if fills is not None else _agreement_cell(count, i == j)
                    for j, count in enumerate(row)
                ),
            )
        )
    return _count_region(name, columns, *body)


def _live_coverage(
    name: str,
    rows: rx.Var[list[str]],
    columns: Sequence[str],
    counts: rx.Var[list[list[int]]],
    fills: Sequence[str],
) -> rx.Component:
    """Draw counts that only the browser knows; their owner keeps the grid rectangular."""
    maximum = rx.Var(f"Math.max(1, ...{counts}.flat())").to(int)

    def cell(count: Any, fill: str) -> rx.Component:
        return cast(rx.Component, rx.cond(count, _tinted_cell(count, maximum, fill), _gap_cell()))

    def row(label: Any, i: Any) -> rx.Component:
        return cast(
            rx.Component,
            rx.el.tr(
                rx.el.th(label, scope="row", text_align="start"),
                *(cell(cast(Any, counts)[i][j], fill) for j, fill in enumerate(fills)),
            ),
        )

    return _count_region(name, columns, rx.foreach(rows, row))


def _count_region(name: str, columns: Sequence[str], *body: rx.Component) -> rx.Component:
    _label(name)
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.table(
                rx.el.thead(
                    rx.el.tr(
                        rx.el.td(width="168px"),
                        *(rx.el.th(_label(column), scope="col") for column in columns),
                    )
                ),
                rx.el.tbody(*body),
                aria_label=name,
                width="100%",
                min_width=f"{168 + 110 * len(columns)}px",
                table_layout="fixed",
                border_spacing=var("sp-4"),
                border_collapse="separate",
                color=var("fg"),
                font_size=var("fs-12"),
                font_variant_numeric="tabular-nums",
                text_align="center",
                overflow_wrap="anywhere",
                style={
                    "& th": {"color": var("fg-muted"), "font_weight": var("fw-650")},
                    "& thead th": {"font_size": var("fs-10-5"), "text_transform": "uppercase"},
                    "& tbody td": {
                        "border_radius": var("r-6"),
                        "padding": f"{var('v-4')} {var('sp-4')}",
                    },
                },
            ),
            overflow_x="auto",
            tab_index=0,
            role="region",
            aria_label=f"{name} data",
        ),
    )


def heatmap(
    rows: Sequence[str] | rx.Var[list[str]],
    columns: Sequence[tuple[str, Tone]],
    counts: Sequence[Sequence[int]] | rx.Var[list[list[int]]],
    *,
    name: str,
) -> rx.Component:
    """Show counts by scenario and source, with untinted gaps for missing coverage.

    Rows and counts are either both fixed or both live values from a state.
    """
    if not _has_rows(columns, 2):
        raise ValueError("Expected a label and tone for each source")
    labels = [label for label, _ in columns]
    fills = [_fill(tone) for _, tone in columns]
    if isinstance(rows, rx.Var) and isinstance(counts, rx.Var):
        return _live_coverage(name, rows, labels, counts, fills)
    if isinstance(rows, rx.Var) or isinstance(counts, rx.Var):
        raise ValueError("Expected rows and counts that are both fixed or both live")
    return _count_table(name, rows, labels, counts, fills)


def confusion_matrix(
    judge: Sequence[str], people: Sequence[str], counts: Sequence[Sequence[int]], *, name: str
) -> rx.Component:
    """Compare two outcomes in the same order on both axes, including zero counts."""
    return _count_table(name, judge, people, counts)


def _plot(drawn: Any, tones: tuple[str, str]) -> rx.Component:
    peak_at, peak_height = drawn["peak_at"], drawn["peak_height"]
    return cast(
        rx.Component,
        rx.el.div(
            *_each(
                drawn["ticks"],
                lambda tick: rx.el.div(
                    rx.el.span(
                        tick["label"],
                        position="absolute",
                        right="calc(100% + 6px)",
                        transform="translateY(-50%)",
                        white_space="nowrap",
                    ),
                    position="absolute",
                    bottom=tick["at"],
                    width="100%",
                    border_top=f"1px solid {var('line-soft')}",
                ),
            ),
            rx.el.svg(
                _band(f"0,100 {drawn['lower']} 100,100", tones[0]),
                _band(drawn["band"], tones[1]),
                _line(drawn["lower"], tones[0]),
                _line(drawn["upper"], tones[1], dashed=True),
                aria_hidden="true",
                view_box="0 0 100 100",
                preserve_aspect_ratio="none",
                width="100%",
                height="100%",
                style={"position": "absolute", "overflow": "visible"},
            ),
            rx.el.div(
                data_peak="true",
                position="absolute",
                left=peak_at,
                bottom="0",
                height=peak_height,
                min_height="6px",
                border_left=f"1px dashed {var('fg-muted')}",
            ),
            rx.el.strong(
                moment_text(drawn["peak"]),
                position="absolute",
                left=peak_at,
                transform=f"translateX(-{peak_at})",
                bottom=f"calc({peak_height} + 6px)",
                color=var("fg"),
                background=var("surface"),
                font_size=var("fs-12"),
                width="max-content",
                max_width="100%",
            ),
            *_each(
                drawn["times"],
                lambda time: rx.el.span(
                    moment_text(time["label"]),
                    data_tick="true",
                    position="absolute",
                    top="calc(100% + 6px)",
                    left=time["at"],
                    transform=time["shift"],
                    white_space="nowrap",
                ),
            ),
            position="relative",
            height="134px",
            font_size=var("fs-10-5"),
            font_variant_numeric="tabular-nums",
            color=var("fg-subtle"),
        ),
    )


def _data_table(title: str, names: Sequence[str], rows: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.details(
            rx.el.summary(
                "Show data",
                cursor="pointer",
                padding=f"{var('v-6')} 0",
                color=var("voice-ink"),
                font_weight=var("fw-650"),
            ),
            rx.el.div(
                rx.el.table(
                    rx.el.thead(
                        rx.el.tr(
                            *(rx.el.th(name, scope="col") for name in ("Time", *names, "Total"))
                        )
                    ),
                    rx.el.tbody(
                        *_each(
                            rows,
                            lambda row: rx.el.tr(
                                rx.el.th(moment_text(row["time"]), scope="row"),
                                rx.el.td(row["lower"]),
                                rx.el.td(row["upper"]),
                                rx.el.td(row["total"]),
                            ),
                        )
                    ),
                    aria_label=title,
                    width="100%",
                    font_variant_numeric="tabular-nums",
                    style={
                        "& th, & td": {"text_align": "end", "padding": f"{var('v-4')} 8px"},
                        "& th:first-child": {"text_align": "start"},
                        "& tbody tr:nth-child(odd)": {"background": var("surface-2")},
                    },
                ),
                overflow_x="auto",
                tab_index=0,
                role="region",
                aria_label=f"{title} data",
            ),
            font_size=var("fs-13"),
        ),
    )


def area_plot(
    drawn: Area | rx.Var[dict[str, Any]],
    series: Sequence[tuple[str, str]],
    *,
    title: str,
    summary: str | rx.Var[dict[str, str]],
) -> rx.Component:
    """Draw an `area_points.area` and its table without a card, also from page state.

    A `Var` summary is a `Moment`. An attribute can't hold its time, so a hidden element names
    the picture.
    """
    named = f"{_label(title).lower().replace(' ', '-')}-summary"
    name = (
        {"aria_labelledby": named}
        if isinstance(summary, rx.Var)
        else {"aria_label": _label(summary)}
    )
    values = cast(Any, drawn)
    names, tones = zip(*series, strict=True)
    # A refresh can add a time: a new frame decides again which labels fit.
    frame = {"key": values["times"].to(list).length()} if isinstance(drawn, rx.Var) else {}
    return cast(
        rx.Component,
        rx.fragment(
            rx.el.div(
                _PlotFrame.create(_plot(values, tones), **frame),
                role="img",
                **name,
                padding=f"24px 8px 24px {values['gutter']}",
            ),
            rx.el.span(moment_text(summary), id=named, hidden=True)
            if isinstance(summary, rx.Var)
            else None,
            _data_table(_label(title), names, values["rows"]),
        ),
    )


def stacked_area(
    times: Sequence[str],
    series: Sequence[Series],
    *,
    title: str,
    subtitle: str,
    summary: str,
    peak_index: int | None = None,
) -> rx.Component:
    """Stack two (name, tone, counts) series and expose every observation."""
    if not _is_sequence(times) or len(times) < 2 or not _has_rows(series, 3) or len(series) != 2:
        raise ValueError("Expected two series and at least two observations")
    for time in times:
        _label(time)
    for _, _, counts in series:
        if (
            not _is_sequence(counts)
            or len(counts) != len(times)
            or any(type(v) is not int or v < 0 for v in counts)
        ):
            raise ValueError("Expected one nonnegative integer per observation")
    lower, upper = series[0][2], series[1][2]
    totals = [a + b for a, b in zip(lower, upper, strict=True)]
    if peak_index is not None and (
        type(peak_index) is not int
        or not 0 <= peak_index < len(times)
        or totals[peak_index] != max(totals)
    ):
        raise ValueError("Expected an index of a maximum combined count")
    pairs = [(name, tone) for name, tone, _ in series]
    keys = legend(pairs)
    return card(
        area_plot(
            area(times, lower, upper, peak_index=peak_index), pairs, title=title, summary=summary
        ),
        title=_label(title),
        subtext=_label(subtitle),
        right=keys,
    )
