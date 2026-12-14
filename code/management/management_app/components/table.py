"""Named Console tables for bounded, owner-supplied data."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

import reflex as rx

from management_app.components.display import Text
from management_app.theme import var


@dataclass(frozen=True)
class TableColumn:
    """A column heading and the alignment shared by its cells."""

    heading: Text
    numeric: bool = False

    @property
    def alignment(self) -> dict[str, str]:
        if self.numeric:
            return {"text_align": "end", "font_variant_numeric": "tabular-nums"}
        return {"text_align": "start"}


@dataclass(frozen=True)
class TableRow:
    """A stable identity and one display value per column, in header order."""

    key: Text
    cells: Sequence[Text | int | float | rx.Component]


def _header(columns: Sequence[TableColumn]) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.thead(
            rx.el.tr(
                *(
                    rx.el.th(
                        column.heading,
                        scope="col",
                        style=column.alignment,
                        padding="10px 12px",
                        white_space="nowrap",
                        text_transform="uppercase",
                        font_size=var("fs-10-5"),
                        font_weight=var("fw-700"),
                        color=var("fg-subtle"),
                        border_bottom=f"1px solid {var('line')}",
                    )
                    for column in columns
                )
            )
        ),
    )


def _row(columns: Sequence[TableColumn], row: TableRow) -> rx.Component:
    if len(row.cells) != len(columns):
        raise ValueError("Expected one cell per table column")
    return cast(
        rx.Component,
        rx.el.tr(
            *(
                rx.el.td(cell, style=column.alignment)
                for column, cell in zip(columns, row.cells, strict=True)
            ),
            key=row.key,
        ),
    )


def data_table(
    name: Text,
    columns: Sequence[TableColumn],
    rows: Sequence[TableRow],
    *,
    empty: Text,
    wrap: bool = False,
) -> rx.Component:
    """Render a read-only table. Keep overflow inside the owner's container."""
    if not columns:
        raise ValueError("A table needs at least one column")
    body = [_row(columns, row) for row in rows]
    if not body:
        body.append(rx.el.tr(rx.el.td(empty, col_span=len(columns), white_space="nowrap")))
    table = rx.el.table(
        _header(columns),
        rx.el.tbody(*body),
        aria_label=name,
        width="100%",
        border_spacing="0",
        border_collapse="separate",
        background=var("surface"),
        color=var("fg"),
        white_space="normal" if wrap else "nowrap",
        overflow_wrap="anywhere" if wrap else "normal",
        style={
            "& > tbody > tr > td": {"padding": "9px 12px"},
            "& > tbody > tr:not(:last-child) > td": {
                "border_bottom": f"1px solid {var('line-soft')}"
            },
        },
    )
    return cast(rx.Component, rx.el.div(table, min_width="0", overflow_x="auto"))
