"""The column of the Conversations page that says how long callers waited for an answer."""

from typing import Any

import reflex as rx

from management_app.components.table import TableColumn
from management_app.theme import var

AUDIBLE = TableColumn("Audible p95", numeric=True)


def audible(row: Any) -> Any:
    """The waiting time of one conversation; one above the target also says so in words."""
    return rx.cond(
        row.slow,
        rx.el.span(
            row.audible,
            rx.el.span(" above target", font_size=var("fs-12")),
            color=var("warn-ink"),
            white_space="nowrap",
        ),
        row.audible,
    )
