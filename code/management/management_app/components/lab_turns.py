"""Chips and trace buttons of the turns in the Test Lab conversation."""

from typing import cast

import reflex as rx

from management_app.components.controls import ChipVariant, button, chip
from management_app.theme import var

_VARIANTS: tuple[ChipVariant, ...] = ("agent", "tool", "text", "voice", "warn", "danger", "default")

TURN_ROW_STYLE = {
    "& [data-kind='turn']": {
        "display": "flex",
        "flex_wrap": "wrap",
        "align_items": "center",
        "gap": f"{var('v-6')} {var('sp-6')}",
        # With its padding and border, the row starts where the reply starts after its avatar.
        "margin_inline_start": "35px",
        "padding": f"{var('v-4')} {var('sp-8')}",
        "border": f"1px solid {var('surface')}",
        "border_radius": var("r-9"),
    },
    "& [data-kind='turn']:has([aria-pressed='true'])": {
        "background": var("sel-bg"),
        "border_color": var("voice-line"),
    },
    "& [data-kind='turn'] strong": {"font_size": var("fs-12")},
    "& [data-kind='turn'] ul:empty": {"display": "none"},
    "& [data-kind='turn'] ul": {
        "display": "flex",
        "flex_wrap": "wrap",
        "gap": f"{var('v-6')} {var('sp-6')}",
        "margin": "0",
        "padding": "0",
        "list_style": "none",
    },
    "& [data-kind='turn'] li": {"min_width": "0", "max_width": "100%"},
    # A long name wraps instead of being cut off.
    "& [data-kind='turn'] .allegro-chip": {
        "height": "auto",
        "min_height": "22px",
        "padding_block": var("v-3"),
        "line_height": "1.3",
        "white_space": "normal",
        "overflow_wrap": "anywhere",
    },
}


def turn_samples() -> rx.Component:
    """The browser clones these parts. Timings never enter Reflex state."""
    return cast(
        rx.Component,
        rx.el.div(
            *(chip("Turn", variant=variant) for variant in _VARIANTS),
            button("Show trace", size="sm", on_click=rx.noop()),
            id="test-turn-samples",
            hidden=True,
        ),
    )
