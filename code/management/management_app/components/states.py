"""Presentation for one data area. Its owner supplies reviewed copy, content and actions."""

from typing import Any, Final, Literal, cast

import reflex as rx

from management_app.components.controls import button
from management_app.components.display import Text
from management_app.components.icons import IconName, icon, icon_tile
from management_app.theme import var

NoticeKind = Literal["info", "warning", "danger"]
_NOTICES: Final[dict[NoticeKind, tuple[IconName, str]]] = {
    "info": ("i-help", "voice"),
    "warning": ("i-warn", "warn"),
    "danger": ("i-x", "danger"),
}


def loading_state(*, card_sized: bool = False) -> rx.Component:
    """The visible part of a delayed status, with a compact variant for cards."""
    return cast(
        rx.Component,
        rx.el.div(
            rx.spinner(size="1" if card_sized else "2", aria_hidden="true"),
            "Loading",
            role="status",
            data_testid="page-loading",
            display="flex",
            align_items="center",
            gap=f"{var('v-8')} {var('sp-8')}",
            padding_block=var("v-6" if card_sized else "v-16"),
            color=var("fg-muted"),
        ),
    )


def error_state(message: Text, *, on_retry: Any) -> rx.Component:
    """Show only owner-reviewed failure copy, never an exception or response body."""
    return cast(
        rx.Component,
        rx.el.div(
            icon("i-warn"),
            rx.el.span(message, overflow_wrap="anywhere"),
            button("Retry", size="sm", on_click=on_retry),
            role="alert",
            data_testid="page-error",
            display="flex",
            align_items="center",
            flex_wrap="wrap",
            gap=f"{var('v-8')} {var('sp-8')}",
            padding=f"{var('v-12')} {var('sp-12')}",
            background=var("danger-soft"),
            color=var("danger-ink"),
            border_radius=var("r-10"),
        ),
    )


def empty_state(
    symbol: IconName, title: Text, detail: Text, *, action: rx.Component | None = None
) -> rx.Component:
    """An explicit empty result, with an optional next step from the owner."""
    return cast(
        rx.Component,
        rx.el.div(
            icon_tile(symbol, size=42),
            rx.el.strong(title, font_weight=var("fw-650")),
            rx.el.p(detail, margin="0", color=var("fg-muted")),
            *(() if action is None else (action,)),
            role="group",
            aria_label=title,
            display="grid",
            justify_items="center",
            text_align="center",
            overflow_wrap="anywhere",
            gap=f"{var('v-8')} {var('sp-8')}",
            padding=f"{var('v-16')} {var('sp-16')}",
        ),
    )


def records_off(title: Text) -> rx.Component:
    """What needs conversation records says calmly that this environment keeps none."""
    return empty_state(
        "i-conv", title, "This environment doesn't record conversations. Ask the people who run it."
    )


def inline_notice(kind: NoticeKind, message: Text) -> rx.Component:
    """Name the severity without turning a persistent note into a live alert."""
    symbol, family = _NOTICES[kind]
    return cast(
        rx.Component,
        rx.el.div(
            icon(symbol),
            rx.el.span(message, overflow_wrap="anywhere"),
            role="note",
            aria_label=kind.title(),
            display="grid",
            grid_template_columns="auto minmax(0, 1fr)",
            align_items="center",
            gap=f"{var('v-8')} {var('sp-8')}",
            padding=f"{var('v-10')} 12px",
            color=var(f"{family}-ink"),
            background=var(f"{family}-ghost"),
            border=f"1px solid {var(f'{family}-line')}",
            border_radius=var("r-10"),
        ),
    )
