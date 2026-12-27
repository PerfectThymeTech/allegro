"""The Service health card: the conversation service and both models, with Refresh."""

from typing import Any, Final, cast

import reflex as rx

from management_app.components.controls import ChipVariant, button, chip
from management_app.components.display import card, list_row, row_group
from management_app.components.frame import page_content
from management_app.components.icons import IconName, TileTone
from management_app.components.time_display import time_display, zone_name
from management_app.state.status import StatusState
from management_app.theme import var

_RESULT: Final = "service-health-result"
_LOOKS: Final[dict[str, tuple[IconName, TileTone, ChipVariant]]] = {
    "Healthy": ("i-check", "ok", "ok"),
    "Last call failed": ("i-warn", "warn", "warn"),
    "Unreachable": ("i-x", "danger", "danger"),
    "Not checked": ("i-clock", "neutral", "default"),
}
_IDLE: Final[tuple[IconName, TileTone, ChipVariant]] = ("i-warn", "warn", "warn")


def _details(index: Any) -> rx.Component:
    """The Status page's facts for one service, on a line of their own below its row."""
    cards = cast(Any, StatusState.cards)
    return cast(
        rx.Component,
        rx.cond(
            cards.length() > index,
            rx.el.dl(
                rx.foreach(
                    cards[index]["fields"].to(list[dict[str, str]]),
                    lambda field: rx.fragment(
                        rx.el.dt(field["label"], color=var("fg-muted")),
                        rx.el.dd(
                            field["value"],
                            rx.cond(
                                field["instant"] != "",
                                time_display(field["instant"], mode="stamp"),
                            ),
                            margin="0",
                            overflow_wrap="anywhere",
                        ),
                    ),
                ),
                grid_column="2 / -1",
                display="grid",
                grid_template_columns="max-content minmax(0, 1fr)",
                gap=f"{var('v-4')} {var('sp-12')}",
                margin="0",
                font_size=var("fs-12"),
            ),
        ),
    )


def _row(row: Any, details: rx.Component | None = None) -> rx.Component:
    def look(symbol: IconName, tone: TileTone, variant: ChipVariant) -> rx.Component:
        return list_row(
            symbol,
            row["title"],
            rx.cond(
                row["detail"].contains(" · "),
                rx.el.span(row["detail"], font_family=var("mono")),
                row["detail"],
            ),
            tone=tone,
            right=rx.fragment(
                rx.flex(
                    rx.el.span(
                        row["prefix"],
                        rx.cond(
                            row["instant"] != "",
                            rx.fragment(" ", time_display(row["instant"], mode="recent")),
                        ),
                        color=var("fg-subtle"),
                        font_size=var("fs-12"),
                    ),
                    chip(row["state"], variant=variant, size="sm"),
                    align="center",
                    gap=f"{var('v-8')} {var('sp-8')}",
                    style={
                        "@media (max-width: 560px)": {
                            "flex_direction": "column",
                            "align_items": "end",
                        }
                    },
                ),
                details,
            ),
        )

    return cast(
        rx.Component,
        rx.match(
            row["state"],
            *((state, look(*appearance)) for state, appearance in _LOOKS.items()),
            look(*_IDLE),
        ),
    )


def service_health(*, details: bool = False) -> rx.Component:
    """Load it with `StatusState.load`; it never refreshes by itself.

    With `details`, each row also lists the facts of the Status page.
    """
    health = cast(rx.Var[list[dict[str, str]]], StatusState.health)
    checked_at = cast(rx.Var[str], StatusState.checked_at)
    loading = cast(rx.Var[bool], StatusState.loading)
    return card(
        rx.el.div(
            rx.el.div(
                # Cleared while loading, so that an unchanged result is announced again.
                rx.cond(
                    loading,
                    "",
                    rx.fragment(
                        rx.foreach(health, lambda row: f"{row['title']}: {row['state']}. ")
                    ),
                ),
                role="status",
                class_name="allegro-sr-only",
            ),
            page_content(
                loading=loading,
                error=cast(rx.Var[str], StatusState.health_error),
                # Retry disappears when pressed, so focus moves to the result first.
                on_retry=[rx.set_focus(_RESULT), StatusState.refresh],
                content=rx.cond(
                    checked_at != "",
                    row_group(
                        "Services",
                        rx.foreach(
                            health,
                            lambda row, index: _row(row, _details(index) if details else None),
                        ),
                        variant="divided",
                    ),
                ),
                card_sized=True,
            ),
            id=_RESULT,
            role="group",
            aria_label="Service health",
            tab_index=-1,
            # A name that is cut off would not say which service is affected.
            style={
                "@media (max-width: 560px)": {
                    "& li *": {"white_space": "normal", "overflow_wrap": "anywhere"}
                }
            },
        ),
        title="Service health",
        subtext=rx.cond(
            checked_at != "",
            rx.el.span(
                "Times in ",
                zone_name(),
                " · checked ",
                time_display(checked_at),
            ),
        ),
        right=button(
            "Refresh",
            icon="i-refresh",
            variant="ghost",
            size="sm",
            busy=loading,
            on_click=cast(rx.EventHandler, StatusState.refresh),
        ),
        span=2,
    )
