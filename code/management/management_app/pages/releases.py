"""Releases page at `/releases` (v2 shell, editors): the published revisions, live first.

It never publishes a revision or changes which one is live. The disposable editor host adds the
user's draft, which its author can discard from or replace with an earlier revision.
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
from management_app.components.icons import icon
from management_app.components.states import error_state, inline_notice
from management_app.components.time_display import time_display, zone_name
from management_app.state.releases import COMPARE_BUTTON, ReleasesState
from management_app.theme import var

# The badge of a revision number with three digits, so that all titles start at the same place.
NUMBER_WIDTH = "44px"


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
            display="inline-block",
            min_width=NUMBER_WIDTH,
            font_family=var("mono"),
        ),
    )


def _author(revision: Any) -> Any:
    author = revision["author"].to(str)
    return rx.fragment(
        rx.cond(author != "", author, "Author not recorded"),
        # Only a version from an imported file has one.
        rx.cond(
            revision["origin"].to(bool),
            rx.fragment(" \u00b7 ", revision["origin"].to(str)),
        ),
    )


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


def _history(*drafts: rx.Component) -> rx.Component:
    return card(
        *drafts,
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
                    margin_top=var("v-12"),
                ),
            ),
        ),
        title="Revisions",
        subtext=rx.fragment("Times in ", zone_name()),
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
                gap=f"{var('v-10')} {var('sp-10')}",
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


def _loaded_changes() -> rx.Component:
    return page_content(
        loading=cast(rx.Var[bool], ReleasesState.detail_loading),
        error=cast(rx.Var[str], ReleasesState.detail_error),
        on_retry=ReleasesState.load_changes,
        content=rx.cond(
            ReleasesState.detail_loading | (ReleasesState.detail_error != ""),
            rx.fragment(),
            _changes(),
        ),
        card_sized=True,
    )


def _label(revision: Any) -> Any:
    return f"R{revision['number'].to(int)} \u00b7 {revision['title'].to(str)}"


def _picker(name: str, revision: Any, on_change: Any, *, auto_focus: bool = False) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(
                name,
                aria_hidden="true",
                font_size=var("fs-12"),
                color=var("fg-subtle"),
                margin_bottom=var("v-8"),
            ),
            rx.select.root(
                rx.select.trigger(
                    rx.el.span(
                        _label(revision),
                        icon("i-chev-d", size=14),
                        display="flex",
                        align_items="center",
                        gap=f"{var('v-8')} {var('sp-8')}",
                    ),
                    aria_label=name,
                    class_name="allegro-control allegro-select",
                    custom_attrs={"autoFocus": auto_focus},
                ),
                rx.select.content(
                    rx.foreach(
                        ReleasesState.revisions,
                        lambda row: rx.select.item(
                            _label(row),
                            value=row["id"].to(str),
                            class_name="allegro-control allegro-option",
                        ),
                    ),
                    position="popper",
                    align="start",
                    class_name="allegro-popup",
                ),
                value=revision["id"].to(str),
                on_change=on_change,
            ),
            min_width="0",
        ),
    )


def _comparison() -> rx.Component:
    older, newer = ReleasesState.older, ReleasesState.newer
    return cast(
        rx.Component,
        rx.el.section(
            card(
                rx.el.div(
                    _picker("From", older, ReleasesState.pick_older, auto_focus=True),
                    _picker("To", newer, ReleasesState.pick_newer),
                    display="grid",
                    grid_template_columns="repeat(auto-fit, minmax(min(200px, 100%), 1fr))",
                    gap=f"{var('v-14')} {var('sp-14')}",
                    margin_bottom=var("v-14"),
                ),
                rx.cond(
                    older["id"].to(str) == newer["id"].to(str),
                    inline_notice("info", "Pick two different revisions."),
                    _loaded_changes(),
                ),
                title="Compare revisions",
                subtext=rx.cond(
                    ReleasesState.more, "Load more in the list to compare older revisions.", ""
                ),
                right=button(
                    "Close",
                    on_click=cast(Any, ReleasesState.close_comparison),
                    size="sm",
                    icon="i-x",
                ),
            ),
            aria_label="Comparison",
            min_width="0",
        ),
    )


def _detail(
    *result: rx.Component, action: rx.Component | None = None, end: rx.Component | None = None
) -> rx.Component:
    """The card of a revision, or with an end that of a file to import."""
    revision = ReleasesState.revision
    title = "Import version" if end else ""
    changes = rx.cond(ReleasesState.against != "", _changes()) if end else _loaded_changes()
    return cast(
        rx.Component,
        rx.el.section(
            card(
                *result,
                rx.cond(
                    ReleasesState.note != "",
                    rx.el.div(
                        section_label("Release note"),
                        rx.el.p(
                            ReleasesState.note,
                            margin="0",
                            font_size=var("fs-13"),
                            white_space="pre-wrap",
                            overflow_wrap="anywhere",
                        ),
                        margin_bottom=var("v-14"),
                    ),
                ),
                changes,
                end or rx.fragment(),
                title=title or _label(revision),
                subtext=None
                if end
                else rx.el.span(
                    "Published ",
                    time_display(revision["publishedAt"].to(str), mode="datetime"),
                    " ",
                    time_display(revision["publishedAt"].to(str), mode="zone"),
                    " · ",
                    _author(revision),
                    rx.cond(
                        revision["run"].to(bool),
                        rx.fragment(
                            " · ",
                            rx.link(
                                "Workflow run",
                                href=revision["run"].to(str),
                                underline="always",
                                is_external=True,
                            ),
                        ),
                    ),
                ),
                right=action,
                wraps=True,
            ),
            aria_label=title or "Revision details",
            min_width="0",
        ),
    )


def releases_content(*, personal: bool = False) -> rx.Component:
    drafts: tuple[rx.Component, ...] = ()
    actions: tuple[rx.Component, ...] = ()
    details = rx.cond(ReleasesState.comparing, _comparison(), _detail())
    if personal:
        # Only the disposable editor host has drafts; other hosts must not load their state.
        from management_app.components import version_import as transfer
        from management_app.components.draft_card import draft_card, load_revision, revision_result
        from management_app.components.draft_rows import draft_open, draft_rows
        from management_app.components.release_card import release_card

        drafts, actions = (draft_rows(),), (transfer.import_button(),)
        action = transfer.version_actions(load_revision())
        revision = _detail(revision_result(), transfer.export_notes(), action=action)
        file = _detail(transfer.import_file(), end=transfer.import_end())
        details = rx.cond(
            draft_open(),
            release_card(draft_card()),
            rx.cond(ReleasesState.comparing, _comparison(), transfer.or_import(file, revision)),
        )
    return cast(
        rx.Component,
        rx.el.div(
            page_header(
                "Releases",
                subtitle=(
                    "Every publish creates a new revision. Running conversations keep their values."
                ),
                actions=(
                    *actions,
                    button(
                        "Compare revisions",
                        on_click=cast(Any, ReleasesState.compare),
                        icon="i-branch",
                        disabled=cast(Any, ReleasesState.revisions).length() < 2,
                        element_id=COMPARE_BUTTON,
                    ),
                ),
            ),
            page_content(
                loading=cast(rx.Var[bool], ReleasesState.loading),
                error=cast(rx.Var[str], ReleasesState.error),
                on_retry=ReleasesState.load,
                content=rx.cond(
                    cast(Any, ReleasesState.revisions).length() > 0,
                    rx.el.div(
                        rx.cond(
                            ReleasesState.missing != "",
                            rx.el.div(
                                inline_notice("info", cast(rx.Var[str], ReleasesState.missing)),
                                grid_column="1 / -1",
                            ),
                        ),
                        _history(*drafts),
                        details,
                        display="grid",
                        align_items="start",
                        gap=f"{var('v-14')} {var('sp-14')}",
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
