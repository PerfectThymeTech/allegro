"""Releases page at `/releases` (v2 shell, editors): the published revisions, live first.

It only reads: nothing here publishes a revision or changes which one is live.
"""

from typing import Any, cast

import reflex as rx

from management_app.components.changes import change_row, line_comparison
from management_app.components.controls import button, chip
from management_app.components.display import (
    card,
    page_header,
    row_group,
    section_label,
    selectable_row,
)
from management_app.components.frame import page_content
from management_app.components.states import error_state
from management_app.components.time_display import time_display
from management_app.state.releases import ReleasesState
from management_app.theme import var


def _number(revision: Any) -> rx.Component:
    text = f"R{revision['number'].to(int)}"
    return cast(
        rx.Component,
        rx.el.span(
            rx.cond(
                revision["live"].to(bool),
                chip(text, variant="ok", size="sm"),
                chip(text, size="sm"),
            ),
            font_family=var("mono"),
        ),
    )


def _author(revision: Any) -> Any:
    author = revision["author"].to(str)
    return rx.cond(author != "", author, "Author not recorded")


def _row(revision: Any) -> rx.Component:
    detail = rx.el.span(
        rx.cond(revision["live"].to(bool), rx.fragment(rx.el.span("Live now"), " · ")),
        time_display(revision["publishedAt"].to(str), mode="date"),
        " · ",
        _author(revision),
        white_space="normal",
        overflow_wrap="anywhere",
    )
    key = revision["id"].to(str)
    return selectable_row(
        _number(revision),
        revision["title"].to(str),
        detail,
        key=key,
        selected=ReleasesState.selected,
        on_select=ReleasesState.select,
        auto_focus=ReleasesState.first_loaded == key,
    )


def _history() -> rx.Component:
    return card(
        row_group("Revisions", rx.foreach(ReleasesState.revisions, _row)),
        rx.cond(
            ReleasesState.more_error != "",
            error_state(
                cast(rx.Var[str], ReleasesState.more_error), on_retry=ReleasesState.load_more
            ),
            rx.cond(
                ReleasesState.more,
                rx.el.div(
                    button(
                        "Load more",
                        on_click=cast(Any, ReleasesState.load_more),
                        size="sm",
                        busy=cast(rx.Var[bool], ReleasesState.more_loading),
                    ),
                    margin_top=var("sp-12"),
                ),
            ),
        ),
        title="Revisions",
    )


def _change(change: Any) -> rx.Component:
    return change_row(
        change,
        key=change["key"].to(str),
        selected=ReleasesState.selected_change,
        on_select=ReleasesState.select_change,
    )


def _changes() -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            cast(Any, ReleasesState.changes).length() > 0,
            rx.el.div(
                section_label(f"Changes since {ReleasesState.against}"),
                row_group("Changes", rx.foreach(ReleasesState.changes, _change)),
                section_label("Lines"),
                line_comparison("Lines", ReleasesState.lines),
                display="grid",
                grid_template_columns="minmax(0, 1fr)",
                gap=var("sp-10"),
            ),
            rx.cond(
                ReleasesState.against != "",
                rx.el.p(
                    f"Nothing changed. The content is the same as in {ReleasesState.against}.",
                    margin="0",
                ),
                rx.el.p(
                    "This is the first revision. There is no earlier one to compare with.",
                    margin="0",
                ),
            ),
        ),
    )


def _detail() -> rx.Component:
    revision = ReleasesState.revision
    return cast(
        rx.Component,
        rx.el.section(
            card(
                page_content(
                    loading=cast(rx.Var[bool], ReleasesState.detail_loading),
                    error=cast(rx.Var[str], ReleasesState.detail_error),
                    on_retry=ReleasesState.load_changes,
                    content=rx.cond(
                        ReleasesState.detail_loading | (ReleasesState.detail_error != ""),
                        rx.fragment(),
                        _changes(),
                    ),
                    card_sized=True,
                ),
                title=f"R{revision['number'].to(int)} · {revision['title'].to(str)}",
                subtext=rx.el.span(
                    "Published ",
                    time_display(revision["publishedAt"].to(str), mode="minute"),
                    " · ",
                    _author(revision),
                ),
            ),
            aria_label="Revision details",
            min_width="0",
        ),
    )


def releases_content() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            page_header(
                "Releases",
                subtitle=(
                    "Every publish creates a new revision. Running conversations keep their values."
                ),
            ),
            page_content(
                loading=cast(rx.Var[bool], ReleasesState.loading),
                error=cast(rx.Var[str], ReleasesState.error),
                on_retry=ReleasesState.load,
                content=rx.cond(
                    cast(Any, ReleasesState.revisions).length() > 0,
                    rx.el.div(
                        _history(),
                        _detail(),
                        display="grid",
                        align_items="start",
                        gap=var("sp-14"),
                        grid_template_columns="minmax(260px, 340px) minmax(0, 1fr)",
                        style={
                            "@media (max-width: 1180px)": {
                                "grid_template_columns": "minmax(0, 1fr)"
                            }
                        },
                    ),
                ),
            ),
            width="100%",
        ),
    )
