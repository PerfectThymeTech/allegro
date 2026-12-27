"""Rows and lines that show what differs between two configurations.

Both take the changes of `services/revision_changes.py`. The page owns the selection and loads the
lines of one change at a time.
"""

from collections.abc import Callable
from typing import Any, cast

import reflex as rx

from management_app.components.controls import chip
from management_app.components.display import Text, selectable_row
from management_app.theme import var

_SIGNS = {"added": ("+", "ok"), "removed": ("\u2212", "danger")}


def _spoken(text: Text) -> rx.Component:
    return cast(rx.Component, rx.el.span(text, class_name="allegro-sr-only"))


def _count(kind: str, count: rx.Var[int]) -> rx.Component:
    sign, family = _SIGNS[kind]
    return cast(
        rx.Component,
        rx.el.span(
            rx.el.span(f"{sign}{count}", aria_hidden="true"),
            _spoken(f", {count} {kind}"),
            color=var(f"{family}-ink"),
            font_family=var("mono"),
            margin_left=var("sp-8"),
        ),
    )


def change_row(
    change: Any, *, key: Text, selected: Text, on_select: Callable[[Text], Any]
) -> rx.Component:
    """A change's kind, title and counts of added and removed lines; press it to see the lines."""
    kind = change["kind"].to(str)
    return selectable_row(
        rx.match(
            kind,
            ("Agent", chip("Agent", variant="agent", size="sm")),
            ("Tool", chip("Tool", variant="tool", size="sm")),
            chip(kind, size="sm"),
        ),
        change["title"].to(str),
        rx.el.span(
            change["summary"].to(str),
            _count("added", change["added"].to(int)),
            _count("removed", change["removed"].to(int)),
        ),
        key=key,
        selected=selected,
        on_select=on_select,
    )


def _line(line: Any) -> rx.Component:
    kind = line["kind"].to(str)

    def number(side: str) -> rx.Component:
        return cast(
            rx.Component,
            rx.el.span(
                line[side].to(str), aria_hidden="true", text_align="end", color=var("fg-muted")
            ),
        )

    def row(sign: str, word: Text, **style: str) -> rx.Component:
        return cast(
            rx.Component,
            rx.el.li(
                number("old"),
                number("new"),
                rx.el.span(sign, aria_hidden="true"),
                rx.el.span(
                    _spoken(word), line["text"].to(str), white_space="pre-wrap", min_width="0"
                ),
                display="grid",
                grid_template_columns="3ch 3ch 1ch minmax(0, 1fr)",
                gap=f"{var('v-8')} {var('sp-8')}",
                padding="1px 10px",
                position="relative",
                **style,
            ),
        )

    changed = [
        (
            name,
            row(
                sign,
                f"{name.capitalize()}: ",
                background=var(f"{family}-soft"),
                color=var(f"{family}-ink"),
            ),
        )
        for name, (sign, family) in _SIGNS.items()
    ]
    return cast(
        rx.Component,
        rx.match(
            kind,
            *changed,
            ("gap", row("\u22ef", "", color=var("fg-muted"))),
            row("", "Unchanged: ", color=var("fg-2")),
        ),
    )


def line_comparison(name: Text, lines: Any) -> rx.Component:
    """Numbered lines before and after; a sign and spoken words mark added and removed ones."""
    return cast(
        rx.Component,
        rx.el.ol(
            rx.foreach(lines, _line),
            role="list",
            aria_label=name,
            list_style="none",
            margin="0",
            padding=f"{var('v-8')} 0",
            font_family=var("mono"),
            font_size=var("fs-12-5"),
            line_height="1.6",
            background=var("code-bg"),
            border=f"1px solid {var('line')}",
            border_radius=var("r-10"),
            overflow_wrap="anywhere",
        ),
    )
