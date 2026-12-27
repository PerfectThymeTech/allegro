"""The Overview's Release and Needs attention cards."""

from typing import Any, cast

import reflex as rx

from management_app.components.configuration_graph import Interval
from management_app.components.controls import button, chip
from management_app.components.display import card, list_row, row_group
from management_app.components.frame import page_content
from management_app.components.icons import IconName, icon
from management_app.components.states import inline_notice
from management_app.components.time_display import time_display
from management_app.services.attention import RULES, Rule
from management_app.state.overview import ATTENTION_CARD, NO_DRAFT, RELEASE_CARD, OverviewState
from management_app.theme import var


def _line(symbol: IconName, text: Any, color: str) -> rx.Component:
    return cast(
        rx.Component,
        rx.flex(
            rx.el.span(icon(symbol, size=14), color=var(color), flex="none", display="inline-flex"),
            rx.el.span(text, min_width="0"),
            align="center",
            gap=var("sp-8"),
        ),
    )


def _draft() -> rx.Component:
    draft = cast(rx.Var[str], OverviewState.draft)
    result = cast(Any, OverviewState.result)
    colleagues = cast(rx.Var[str], OverviewState.colleagues)
    return cast(
        rx.Component,
        rx.flex(
            rx.cond(
                draft != "",
                rx.fragment(
                    rx.flex(
                        chip(draft, variant="draft", size="sm"),
                        rx.el.strong(OverviewState.changes),
                        align="center",
                        wrap="wrap",
                        gap=var("sp-8"),
                    ),
                    rx.cond(
                        result == "Passed",
                        _line("i-check", "Checks passed", "ok-ink"),
                        rx.cond(
                            result.contains("problem"),
                            _line("i-x", result, "danger-ink"),
                            _line("i-warn", result, "warn-ink"),
                        ),
                    ),
                ),
                rx.cond(
                    ~cast(Any, OverviewState.draft_loading) & (OverviewState.draft_error == ""),
                    rx.el.span(NO_DRAFT, color=var("fg-muted")),
                ),
            ),
            rx.cond(colleagues != "", _line("i-user", colleagues, "fg-muted")),
            direction="column",
            gap=var("sp-8"),
        ),
    )


def release() -> rx.Component:
    """One column. Load it with `OverviewState.load`; a visible page refreshes it."""
    live = cast(rx.Var[str], OverviewState.live)
    # Retry disappears when pressed, so focus moves to the card first.
    retry = [rx.set_focus(RELEASE_CARD), OverviewState.load]
    return cast(
        rx.Component,
        rx.el.div(
            card(
                rx.el.div(
                    cast(rx.Var[str], OverviewState.announcement),
                    role="status",
                    class_name="allegro-sr-only",
                ),
                Interval.create(seconds=60, on_tick=OverviewState.refresh, visible_only=True),
                page_content(
                    loading=cast(rx.Var[bool], OverviewState.live_loading),
                    error=cast(rx.Var[str], OverviewState.live_error),
                    on_retry=retry,
                    content=rx.fragment(),
                    card_sized=True,
                ),
                rx.cond(
                    OverviewState.has_drafts,
                    page_content(
                        loading=cast(rx.Var[bool], OverviewState.draft_loading),
                        error=cast(rx.Var[str], OverviewState.draft_error),
                        on_retry=retry,
                        content=_draft(),
                        card_sized=True,
                    ),
                ),
                rx.cond(
                    cast(Any, OverviewState.can_release) & ~cast(Any, OverviewState.draft_loading),
                    rx.box(
                        rx.cond(
                            OverviewState.draft != "",
                            button(
                                "Review release",
                                variant="primary",
                                on_click=cast(rx.EventHandler, OverviewState.review),
                            ),
                            button("Open Releases", href="/releases"),
                        ),
                        margin_top=var("sp-12"),
                    ),
                ),
                title="Release",
                right=rx.cond(
                    live != "",
                    rx.cond(
                        live == "Nothing live",
                        chip(live, size="sm"),
                        chip(live, variant="ok", size="sm", dot=True),
                    ),
                ),
            ),
            id=RELEASE_CARD,
            role="group",
            aria_label="Release",
            tab_index=-1,
            align_self="start",
            min_width="0",
        ),
    )


def _item(item: Any, rule: Rule) -> rx.Component:
    return list_row(
        "i-warn",
        item["title"],
        rx.fragment(
            item["detail"],
            rx.cond(
                item["instant"] != "",
                rx.fragment(" ", time_display(item["instant"], mode="recent")),
            ),
        ),
        tone="warn",
        right=button(
            rule.action,
            href=rule.href,
            variant="ghost",
            size="sm",
            accessible_name=f"{rule.action}: open {rule.title}",
        ),
    )


def needs_attention() -> rx.Component:
    """One column. `OverviewState` and `StatusState` answer its checks."""
    items = cast(Any, OverviewState.attention_items)
    loading = cast(Any, OverviewState.attention_loading)
    error = cast(rx.Var[str], OverviewState.attention_error)
    incomplete = cast(Any, OverviewState.attention_incomplete)
    # Retry disappears when pressed, so focus moves to the card first.
    retry = [rx.set_focus(ATTENTION_CARD), OverviewState.retry]
    return cast(
        rx.Component,
        rx.el.div(
            card(
                rx.el.div(
                    cast(rx.Var[str], OverviewState.attention_said),
                    role="status",
                    class_name="allegro-sr-only",
                ),
                page_content(
                    loading=loading,
                    error=error,
                    on_retry=retry,
                    content=rx.flex(
                        rx.cond(
                            items.length() > 0,
                            row_group(
                                "Needs attention",
                                rx.foreach(
                                    items,
                                    lambda item: rx.match(
                                        item["key"],
                                        *((key, _item(item, rule)) for key, rule in RULES.items()),
                                        rx.fragment(),
                                    ),
                                ),
                                variant="divided",
                            ),
                            rx.cond(
                                ~loading & (error == "") & ~incomplete,
                                rx.el.span("Nothing needs attention.", color=var("fg-muted")),
                            ),
                        ),
                        rx.cond(
                            incomplete,
                            rx.flex(
                                inline_notice("warning", "Some checks are unavailable."),
                                button("Retry", size="sm", on_click=cast(Any, retry)),
                                align="center",
                                wrap="wrap",
                                gap=var("sp-8"),
                            ),
                        ),
                        direction="column",
                        gap=var("sp-12"),
                    ),
                    card_sized=True,
                ),
                title="Needs attention",
                right=rx.cond(
                    items.length() > 0, chip(items.length().to_string(), variant="warn", size="sm")
                ),
            ),
            id=ATTENTION_CARD,
            role="group",
            aria_label="Needs attention",
            tab_index=-1,
            align_self="start",
            min_width="0",
            # A name that is cut off would not say which community is affected.
            style={"& li *": {"white_space": "normal", "overflow_wrap": "anywhere"}},
        ),
    )
