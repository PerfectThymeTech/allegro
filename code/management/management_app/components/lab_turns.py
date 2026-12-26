"""Chips of the turns in the Test Lab conversation."""

from typing import cast

import reflex as rx

from management_app.components.controls import ChipVariant, chip
from management_app.theme import var

_VARIANTS: tuple[ChipVariant, ...] = ("agent", "tool", "text", "voice", "warn", "danger", "default")

TURN_ROW_STYLE = {
    "& [data-kind='turn']": {"padding": f"0 {var('sp-8')}"},
    "& [data-kind='turn'] ul": {
        "display": "flex",
        "flex_wrap": "wrap",
        "justify_content": "center",
        "gap": var("sp-6"),
        "margin": "0",
        "padding": "0",
        "list_style": "none",
    },
    "& [data-kind='turn'] li": {"min_width": "0", "max_width": "100%"},
    # A long name wraps instead of being cut off.
    "& [data-kind='turn'] .allegro-chip": {
        "height": "auto",
        "min_height": "22px",
        "padding_block": "3px",
        "line_height": "1.3",
        "white_space": "normal",
        "overflow_wrap": "anywhere",
    },
}


def turn_samples() -> rx.Component:
    """The browser clones these chips. Timings never enter Reflex state."""
    return cast(
        rx.Component,
        rx.el.div(
            *(chip("Turn", variant=variant) for variant in _VARIANTS),
            id="test-turn-samples",
            hidden=True,
        ),
    )
