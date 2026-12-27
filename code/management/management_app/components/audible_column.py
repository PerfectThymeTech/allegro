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
            rx.el.span(row.audible, white_space="nowrap"),
            " ",
            rx.el.span("above target", font_size=var("fs-12"), white_space="nowrap"),
            color=var("warn-ink"),
        ),
        row.audible,
    )
