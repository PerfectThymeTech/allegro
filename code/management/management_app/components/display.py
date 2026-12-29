"""Shared Console layout and data-display components."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from math import isfinite
from sys import float_info
from typing import Any, Final, Literal, cast

import reflex as rx
from reflex_components_core.react_router import ReactRouterLink  # type: ignore[import-untyped]

from management_app.components.icons import IconName, TileTone, icon, icon_tile
from management_app.components.time_display import time_display
from management_app.theme import METER_MIN_OPACITY, var

Text = str | rx.Var[str]
Percent = float | rx.Var[float] | rx.Var[int]
TileKind = Literal["persona", "estimate", "key-value", "metric"]
CheckState = Literal["warning", "done", "pending"]
EventTone = Literal["voice", "text", "agent", "tool", "ok", "warn", "danger", "neutral"]
_FORCED = "@media (forced-colors: active)"
_TRUNCATE: Final = {"white_space": "nowrap", "overflow": "hidden", "text_overflow": "ellipsis"}
_CARD_STYLE: Final = {
    "background": var("surface"),
    "color": var("fg"),
    "border": f"1px solid {var('line')}",
    "border_radius": var("r-14"),
    "box_shadow": var("shadow"),
    "min_width": "0",
    "overflow_wrap": "anywhere",
}


def page_container(*children: rx.Component, flush: bool = False) -> rx.Component:
    """Apply the page inset, or let full-bleed content use the entire area."""
    return cast(
        rx.Component,
        rx.el.div(
            *children,
            padding="0" if flush else f"{var('v-18')} 24px {var('v-20')}",
            min_width="0",
        ),
    )


def page_header(
    title: Text,
    *,
    inline: rx.Component | None = None,
    subtitle: Text | None = None,
    actions: Sequence[rx.Component] = (),
    compact: bool | rx.Var[bool] = False,
) -> rx.Component:
    """The page's only h1; inline items and actions do not change its accessible name."""
    heading = rx.el.h1(
        title,
        margin="0",
        font_family=var("font-d"),
        font_size=var("fs-24"),
        data_compact=compact,
        style={'&[data-compact="true"]': {"font_size": var("fs-18")}},
        font_weight=var("fw-650"),
        line_height="1.2",
    )
    titles = rx.el.div(
        heading,
        inline,
        display="flex",
        align_items="center",
        flex_wrap="wrap",
        gap=f"{var('v-8')} {var('sp-8')}",
    )
    description = (
        rx.el.p(subtitle, margin=f"{var('v-4')} 0 0", color=var("fg-muted"))
        if subtitle is not None
        else None
    )
    controls = (
        rx.el.div(
            *actions,
            display="flex",
            flex_wrap="wrap",
            align_items="center",
            justify_content="flex-end",
            gap=f"{var('v-8')} {var('sp-8')}",
            margin_left="auto",
        )
        if actions
        else None
    )
    return cast(
        rx.Component,
        rx.el.header(
            rx.el.div(titles, description, min_width="0", overflow_wrap="anywhere"),
            controls,
            display="flex",
            flex_wrap="wrap",
            align_items="flex-end",
            gap=f"{var('v-8')} {var('sp-8')}",
            margin_bottom=var("v-14"),
        ),
    )


def card(
    *body: rx.Component,
    title: Text | rx.Component | None = None,
    tile: rx.Component | None = None,
    subtext: Text | rx.Component | None = None,
    right: rx.Component | None = None,
    span: Literal[1, 2] = 1,
    wraps: bool = False,
) -> rx.Component:
    """A card with an optional heading row and a separately padded body.

    With `wraps`, a wide `right` moves below the title instead of squeezing it.
    """
    parts = []
    if any(slot is not None for slot in (tile, title, subtext, right)):
        heading = (
            rx.el.h2(title, margin="0", font_size=var("fs-14-5"), font_weight=var("fw-650"))
            if title is not None
            else None
        )
        detail = (
            rx.el.div(subtext, font_size=var("fs-12"), color=var("fg-subtle"))
            if subtext is not None
            else None
        )
        parts.append(
            rx.el.div(
                tile,
                rx.el.div(heading, detail, flex="1 1 120px" if wraps else "1", min_width="0"),
                right,
                padding=f"{var('v-14')} 16px 0",
                display="flex",
                flex_wrap="wrap" if wraps else "nowrap",
                align_items="center",
                gap=f"{var('v-10')} {var('sp-10')}",
            )
        )
    parts.append(rx.el.div(*body, padding=f"{var('v-14')} 16px {var('v-16')}"))
    return cast(
        rx.Component,
        rx.el.div(
            *parts,
            style=_CARD_STYLE,
            grid_column="span var(--card-span, 1)" if span == 2 else "auto",
        ),
    )


def card_grid(*cards: rx.Component, columns: Literal[2, 3, 4] = 4) -> rx.Component:
    """Cap wide cards at the number of available columns after the grid collapses."""
    single = {"grid_template_columns": "minmax(0, 1fr)", "--card-span": "1"}
    pair = {"grid_template_columns": "repeat(2, minmax(0, 1fr))", "--card-span": "2"}
    return cast(
        rx.Component,
        rx.el.div(
            *cards,
            display="grid",
            gap=f"{var('v-14')} {var('sp-14')}",
            grid_template_columns=f"repeat({columns}, minmax(0, 1fr))",
            style={
                "--card-span": "2",
                "@media (max-width: 1180px)": pair if columns == 4 else single,
                "@media (max-width: 768px)": single,
            },
        ),
    )


@dataclass(frozen=True)
class KpiDelta:
    """A change and its meaning, supplied separately by the metric owner.

    Without a direction the amount is plain text, such as "No change". It can be empty when
    the comparison alone says why there is nothing to compare.
    """

    direction: Literal["up", "down", ""] | rx.Var[str]
    amount: Text
    judgement: Literal["better", "worse", "neutral"] | rx.Var[str]
    comparison: Text


def _pick(value: Text, options: dict[str, str], default: str) -> Text:
    """Choose now for a literal, and in the browser for a value that is known only there."""
    if isinstance(value, rx.Var):
        return cast(rx.Var[str], rx.match(value, *options.items(), default))
    return options.get(value, default)


def _spoken(text: Text) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.span(
            text,
            position="absolute",
            width="1px",
            height="1px",
            overflow="hidden",
            clip_path="inset(50%)",
            white_space="nowrap",
        ),
    )


def _delta_row(delta: KpiDelta) -> rx.Component:
    arrow = _pick(delta.direction, {"up": "▲ ", "down": "▼ "}, "")
    direction = _pick(delta.direction, {"up": "up ", "down": "down "}, "")
    judgement = _pick(delta.judgement, {"better": ", better", "worse": ", worse"}, "")
    inks = {"better": var("ok-ink"), "worse": var("danger-ink")}
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.span(
                f"{arrow}{delta.amount}{judgement}",
                aria_hidden="true",
                font_weight=var("fw-700"),
                color=_pick(delta.judgement, inks, var("fg-muted")),
                style={"&:empty": {"display": "none"}},
            ),
            _spoken(f"{direction}{delta.amount}{judgement}"),
            rx.el.span(delta.comparison, color=var("fg-subtle")),
            display="flex",
            flex_wrap="wrap",
            gap=f"{var('v-6')} {var('sp-6')}",
            font_size=var("fs-12"),
        ),
    )


def _number(value: Text, size: Literal[30, 54]) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            value,
            font_family=var("font-d"),
            font_weight=var("fw-650"),
            font_size=var("fs-30") if size == 30 else var("fs-54"),
            font_variant_numeric="tabular-nums",
            line_height="1.2",
        ),
    )


def kpi_card(
    label: Text,
    value: Text,
    symbol: IconName,
    *,
    delta: KpiDelta | None = None,
    sparkline: rx.Component | None = None,
    line: rx.Component | None = None,
) -> rx.Component:
    """Display a metric without inferring its trend or drawing a chart.

    A `sparkline` sits beside the value; a `line` spans the card below the change.
    """
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(
                icon(symbol, size=14),
                rx.el.span(label),
                display="flex",
                align_items="center",
                flex_wrap="wrap",
                gap=f"{var('v-6')} {var('sp-6')}",
                font_size=var("fs-12-5"),
                color=var("fg-muted"),
            ),
            rx.el.div(
                _number(value, 30),
                rx.el.div(sparkline, min_width="0"),
                display="flex",
                justify_content="space-between",
                align_items="center",
                margin=f"{var('v-6')} 0",
            ),
            _delta_row(delta) if delta is not None else None,
            rx.el.div(line, margin_top=var("v-10")) if line is not None else None,
            padding=f"{var('v-16')} {var('sp-16')}",
            style=_CARD_STYLE,
        ),
    )


def large_number(value: Text) -> rx.Component:
    """A prominent tabular count."""
    return _number(value, 54)


def section_label(label: Text) -> rx.Component:
    """A small caption that does not introduce a heading level."""
    return cast(
        rx.Component,
        rx.el.div(
            label,
            text_transform="uppercase",
            font_weight=var("fw-700"),
            font_size=var("fs-10-5"),
            color=var("fg-subtle"),
        ),
    )


def separator() -> rx.Component:
    """A semantic rule between sections."""
    return cast(
        rx.Component,
        rx.el.hr(height="1px", background=var("line"), border="0", margin="0", width="100%"),
    )


def _tile(kind: TileKind, label: Text, value: Text | rx.Component) -> rx.Component:
    if kind == "persona":
        content = rx.el.div(
            value, style=_TRUNCATE, font_size=var("fs-13"), font_weight=var("fw-600")
        )
    elif kind == "estimate":
        content = rx.el.div(
            value, white_space="nowrap", font_size=var("fs-15"), font_variant_numeric="tabular-nums"
        )
    else:
        content = rx.el.div(value, font_size=var("fs-13"), font_variant_numeric="tabular-nums")
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(label, color=var("fg-subtle"), font_size=var("fs-11-5")),
            content,
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            align_content="start",
            gap=f"{var('v-4')} {var('sp-4')}",
            padding=f"{var('v-10')} {var('sp-10')}",
            background=var("surface-2"),
            border=f"1px solid {var('line')}",
            border_radius=var("r-9") if kind == "persona" else var("r-10"),
            overflow_wrap="anywhere",
        ),
    )


def tile_group(
    name: Text, kind: TileKind, *items: tuple[Text, Text | rx.Component]
) -> rx.Component:
    """Cap columns by variant and reduce the count as the containing card narrows."""
    columns = {"persona": 3, "estimate": 3, "key-value": 4, "metric": 2}[kind]
    share = f"(100% - {8 * (columns - 1)}px) / {columns}"
    return cast(
        rx.Component,
        rx.el.div(
            *(_tile(kind, label, value) for label, value in items),
            role="group",
            aria_label=name,
            display="grid",
            grid_template_columns=f"repeat(auto-fill, minmax(min(100%, max(132px, {share})), 1fr))",
            gap=f"{var('v-8')} {var('sp-8')}",
        ),
    )


def facts(*items: tuple[Text | rx.Component, Text | rx.Component]) -> rx.Component:
    """Keep term/value pairs in reading order, including controls supplied by the owner."""
    pairs: list[rx.Component] = []
    for term, value in items:
        pairs.extend(
            (
                rx.el.dt(term, color=var("fg-subtle")),
                rx.el.dd(value, margin="0", font_size=var("fs-12-5")),
            )
        )
    return cast(
        rx.Component,
        rx.el.dl(
            *pairs,
            margin="0",
            display="grid",
            grid_template_columns="96px minmax(0, 1fr)",
            gap=f"{var('v-8')} {var('sp-8')}",
            align_items="center",
            font_size=var("fs-12"),
            overflow_wrap="anywhere",
        ),
    )


_CHECKS: Final[dict[CheckState, tuple[IconName, str]]] = {
    "warning": ("i-warn", "warn-ink"),
    "done": ("i-check", "ok-ink"),
    "pending": ("i-clock", "fg-muted"),
}


def check_row(state: CheckState, text: Text, *, detail: Text | None = None) -> rx.Component:
    """Add an accessible state to a check or a named checklist entry."""
    symbol, ink = _CHECKS[state]
    content = (
        rx.el.div(
            rx.el.strong(text, font_weight=var("fw-700")),
            rx.el.div(detail, color=var("fg-subtle"), font_size=var("fs-12")),
        )
        if detail is not None
        else text
    )
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.span(icon(symbol, size=14), display="flex", color=var(ink)),
            _spoken(f"{state.title()}: "),
            content,
            display="flex",
            align_items="center",
            gap=f"{var('v-8')} {var('sp-8')}",
            font_size=var("fs-13"),
            overflow_wrap="anywhere",
        ),
    )


def row_group(
    name: Text,
    *rows: rx.Component,
    variant: Literal["bordered", "divided", "plain"] = "plain",
) -> rx.Component:
    """Group list items, including rows produced by rx.foreach."""
    style = {}
    if variant == "bordered":
        style["& > li"] = {
            "padding": f"{var('v-9')} 10px",
            "border_radius": var("r-10"),
            "background": var("surface-2"),
            "border": f"1px solid {var('line')}",
        }
    elif variant == "divided":
        style["& > li:not(:last-child)"] = {
            "padding_bottom": var("v-8"),
            "border_bottom": f"1px solid {var('line-soft')}",
        }
    return cast(
        rx.Component,
        rx.el.ul(
            *rows,
            role="list",
            aria_label=name,
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            list_style="none",
            padding="0",
            margin="0",
            row_gap=var("v-11" if variant == "plain" else "v-8"),
            column_gap="11px" if variant == "plain" else var("sp-8"),
            style=style,
        ),
    )


_ROW: Final = {
    "display": "grid",
    "grid_template_columns": "30px minmax(0, 1fr) auto",
    "align_items": "center",
    "gap": f"{var('v-10')} {var('sp-10')}",
    "font_size": var("fs-13"),
}
_ROW_BUTTON: Final = {
    **_ROW,
    "width": "100%",
    "padding": f"{var('v-8')} {var('sp-8')}",
    "border_radius": var("r-10"),
    "background": "none",
    "cursor": "pointer",
    "text_align": "start",
    "&:hover": {"background": var("hover")},
}


def _row_text(title: Text | rx.Component, detail: Text | rx.Component) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.span(
            rx.el.strong(title, display="block", style=_TRUNCATE, font_weight=var("fw-700")),
            rx.el.span(
                detail,
                display="block",
                style=_TRUNCATE,
                font_size=var("fs-12"),
                color=var("fg-subtle"),
            ),
            min_width="0",
        ),
    )


def list_row(
    symbol: IconName,
    title: Text,
    detail: Text | rx.Component,
    *,
    tone: TileTone = "neutral",
    right: rx.Component | None = None,
) -> rx.Component:
    """An informational list item with an optional trailing slot for text or actions."""
    return cast(
        rx.Component,
        rx.el.li(icon_tile(symbol, tone=tone), _row_text(title, detail), right, style=_ROW),
    )


def link_row(
    symbol: IconName | rx.Component,
    title: Text | rx.Component,
    detail: Text | rx.Component,
    *,
    key: Text,
    href: Text,
    on_click: Any,
    before: rx.Component | None = None,
    right: rx.Component | None = None,
) -> rx.Component:
    """A list item that is one link of the router. `before` is read first and takes no space."""
    link = ReactRouterLink.create(
        before,
        symbol if isinstance(symbol, rx.Component) else icon_tile(symbol),
        _row_text(title, detail),
        right,
        to=href,
        on_click=on_click,
        style={
            **_ROW_BUTTON,
            "position": "relative",
            "color": var("fg"),
            "text_decoration": "none",
        },
    )
    return cast(rx.Component, rx.el.li(link, key=key))


def selectable_row(
    symbol: IconName | rx.Component,
    title: Text,
    detail: Text | rx.Component,
    *,
    key: Text,
    selected: Text | None,
    on_select: Callable[[Text], Any],
    tone: TileTone = "neutral",
    auto_focus: bool | rx.Var[bool] = False,
) -> rx.Component:
    """One native Tab stop per row. Only the owner changes the selected key.

    Pass a component instead of an icon name for another leading mark, such as a number. A row
    with `auto_focus` takes the focus when it first appears, for rows that the user asked for.
    """
    pressed = selected is not None and key == selected
    own_mark = isinstance(symbol, rx.Component)
    button = rx.el.button(
        symbol if isinstance(symbol, rx.Component) else icon_tile(symbol, tone=tone),
        _row_text(title, detail),
        rx.cond(pressed, icon("i-check", size=14)),
        type="button",
        aria_pressed=pressed,
        on_click=on_select(key),
        auto_focus=auto_focus,
        style={
            **_ROW_BUTTON,
            **({"grid_template_columns": "auto minmax(0, 1fr) auto"} if own_mark else {}),
            "color": var("fg"),
            "border": f"1px solid {var('surface')}",
            '&[aria-pressed="true"]': {
                "background": var("sel-bg"),
                "border_color": var("voice-line"),
            },
        },
    )
    return cast(rx.Component, rx.el.li(button, key=key))


def new_row(title: Text, *, on_click: Any) -> rx.Component:
    """An action rather than a pressed choice."""
    button = rx.el.button(
        icon_tile("i-plus"),
        title,
        type="button",
        on_click=on_click,
        style={
            **_ROW_BUTTON,
            "color": var("fg-2"),
            "border": f"1px dashed {var('line-strong')}",
        },
    )
    return cast(rx.Component, rx.el.li(button))


_EVENT_LIST: Final = {
    "list_style": "none",
    "padding": "0",
    "margin": "0",
    "font_size": var("fs-13"),
    "overflow_wrap": "anywhere",
}
_EVENT_TIME: Final = {
    "font_size": var("fs-12"),
    "font_variant_numeric": "tabular-nums",
    "text_align": "end",
    "color": var("fg-subtle"),
}


def timeline(*events: rx.Component, name: Text = "Timeline") -> rx.Component:
    """Connect successive events in the owner's order, even when details wrap."""
    return cast(
        rx.Component,
        rx.el.ol(
            *events,
            role="list",
            aria_label=name,
            style={
                **_EVENT_LIST,
                "& > li:not(:last-child)": {
                    "padding_bottom": var("v-12"),
                    "&::before": {
                        "content": '""',
                        "position": "absolute",
                        "inset_inline_start": f"calc(56px + {var('sp-10')} + 5px)",
                        "top": "9px",
                        "height": "100%",
                        "border_inline_start": f"1px solid {var('line-strong')}",
                    },
                },
            },
        ),
    )


def timeline_event(
    time: Text, title: Text, detail: Text, *, tone: EventTone = "neutral", relative: bool = False
) -> rx.Component:
    """Show an absolute instant to the second or an owner-supplied elapsed label."""
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.span(time if relative else time_display(time, mode="second"), style=_EVENT_TIME),
            rx.el.span(
                aria_hidden="true",
                position="relative",
                width="11px",
                height="11px",
                margin_top=var("v-4"),
                border_radius=var("r-pill"),
                background=var("fg-muted" if tone == "neutral" else tone),
                outline=f"2px solid {var('surface')}",
                style={_FORCED: {"outline": "1px solid CanvasText"}},
            ),
            rx.el.div(
                rx.el.strong(title, font_weight=var("fw-700")),
                rx.el.div(detail, font_size=var("fs-12"), color=var("fg-subtle")),
            ),
            position="relative",
            display="grid",
            grid_template_columns="56px 11px minmax(0, 1fr)",
            align_items="start",
            gap=f"{var('v-10')} {var('sp-10')}",
        ),
    )


def audit_log(*rows: rx.Component) -> rx.Component:
    """Group audit entries under a named list and a soft rule."""
    return cast(
        rx.Component,
        rx.el.ul(
            *rows,
            role="list",
            aria_label="Audit log",
            style={**_EVENT_LIST, "border_top": f"1px solid {var('line-soft')}"},
        ),
    )


def audit_row(instant: Text, symbol: IconName, sentence: Text) -> rx.Component:
    """Keep the local time and full sentence readable without the icon."""
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.span(time_display(instant), style=_EVENT_TIME),
            icon(symbol, size=14),
            rx.el.span(sentence),
            display="grid",
            grid_template_columns="44px 14px minmax(0, 1fr)",
            gap=f"{var('v-8')} {var('sp-8')}",
            padding_top=var("v-10"),
            align_items="start",
            style={"& > svg": {"color": var("fg-subtle"), "margin_top": "2px"}},
        ),
    )


@dataclass(frozen=True)
class MeterSegment:
    """One owner's share of the track, in percentage points."""

    percent: Percent
    tone: Literal["agent", "voice", "text", "tool", "muted", "warn"] = "agent"
    opacity: float = 1


def metric_value(value: Text, total: Text, segments: Sequence[MeterSegment]) -> rx.Component:
    """Pair the metric tile's actual value and total with its decorative meter."""
    return meter(f"{value} of {total}", segments)


def _segments(segments: Sequence[MeterSegment]) -> list[rx.Component]:
    fills: list[rx.Component] = []
    remaining: Percent = 100
    for segment in segments:
        requested = segment.percent
        if not isinstance(requested, rx.Var) and (not isfinite(requested) or requested <= 0):
            continue
        if isinstance(requested, rx.Var) or isinstance(remaining, rx.Var):
            number = rx.Var.create(requested).to(float)
            available = rx.Var.create(remaining).to(float)
            valid = (number > 0) & (number <= float_info.max)
            amount = rx.cond(valid, number, 0).to(float)
            width = rx.cond(amount < available, amount, available).to(float)
            display = rx.cond(width > 0, "block", "none")
            percent = f"{rx.cond(width > 0, width, 0)}%"
            # Subtract the request, not the clipped expression, to avoid recursive growth.
            remaining = available - amount
        else:
            if remaining <= 0:
                break
            share = min(requested, remaining)
            remaining -= share
            percent = f"{share:g}%"
            display = "block"
        token = "fg-muted" if segment.tone == "muted" else segment.tone
        opacity = segment.opacity
        fills.append(
            rx.el.span(
                display=display,
                width=percent,
                background=var(token),
                opacity=opacity if METER_MIN_OPACITY[token] <= opacity <= 1 else 1,
                style={_FORCED: {"background": "CanvasText", "opacity": 1}},
            )
        )
    return fills


def _target(target: Percent) -> rx.Component:
    if isinstance(target, rx.Var):
        number = target.to(float)
        valid = number.is_not_none() & (number >= -float_info.max) & (number <= float_info.max)
        display = rx.cond(valid, "block", "none")
        percent = f"{rx.cond(valid, number, 0)}%"
    else:
        display = "block"
        percent = f"{min(100, max(0, target)):g}%"
    return cast(
        rx.Component,
        rx.el.span(
            position="absolute",
            display=display,
            left=f"clamp(0px, {percent} - 1px, 100% - 2px)",
            width="2px",
            top="-3px",
            bottom="-3px",
            background=var("fg-muted"),
            box_shadow=f"0 0 0 1px {var('surface-3')}",
            style={_FORCED: {"background": "Highlight", "outline": "1px solid Canvas"}},
        ),
    )


def meter(
    value: str | rx.Var[str] | None,
    segments: Sequence[MeterSegment],
    *,
    height: Literal[6, 7, 8] = 6,
    target: Percent | None = None,
    missing_label: str = "No value",
) -> rx.Component:
    """Show the actual text once; only the decorative drawing is bounded to the track."""
    if height not in (6, 7, 8):
        raise ValueError("Unsupported meter height")
    markers = []
    if target is not None and (isinstance(target, rx.Var) or isfinite(target)):
        markers.append(_target(target))
    if isinstance(value, rx.Var):
        label = rx.cond(value, value, missing_label)
        fills = [rx.cond(value, fill) for fill in _segments(segments)]
        markers = [rx.cond(value, marker) for marker in markers]
    else:
        label = value or missing_label
        fills = _segments(segments) if value else []
        if not value:
            markers = []
    track = rx.el.span(
        *fills,
        display="flex",
        height="100%",
        gap="2px",
        overflow="hidden",
        border_radius=var("r-pill"),
        background=var("surface-3"),
        style={_FORCED: {"background": "Canvas", "outline": "1px solid CanvasText"}},
    )
    return cast(
        rx.Component,
        rx.el.span(
            rx.el.span(label),
            rx.el.span(
                track,
                *markers,
                aria_hidden="true",
                position="relative",
                display="block",
                height=f"{height}px",
                style={_FORCED: {"forced_color_adjust": "none"}},
            ),
            display="block",
            width="100%",
        ),
    )
