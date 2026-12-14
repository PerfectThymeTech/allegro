"""Shared Console layout and data-display components."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import isfinite
from sys import float_info
from typing import Literal, cast

import reflex as rx

from management_app.theme import METER_MIN_OPACITY, var

Percent = float | rx.Var[float] | rx.Var[int]
_FORCED = "@media (forced-colors: active)"


@dataclass(frozen=True)
class MeterSegment:
    """One owner's share of the track, in percentage points."""

    percent: Percent
    tone: Literal["agent", "voice", "text", "tool", "muted", "warn"] = "agent"
    opacity: float = 1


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
