"""The drafts above the revisions on the Releases page of the disposable editor host."""

from typing import Any, cast

import reflex as rx

from management_app.components.controls import chip
from management_app.components.display import row_group, section_label, selectable_row
from management_app.components.states import error_state
from management_app.components.time_display import time_display
from management_app.state.draft_review import DraftReviewState
from management_app.state.releases import ReleasesState
from management_app.state.version_transfer import VersionTransferState
from management_app.theme import var


def draft_open() -> rx.Var[bool]:
    """The card shows the draft until the user picks a revision or a comparison."""
    return cast(
        rx.Var[bool],
        (DraftReviewState.selected != "")
        & (ReleasesState.selected == "")
        & ~cast(rx.Var[bool], ReleasesState.comparing)
        & ~cast(rx.Var[bool], VersionTransferState.importing),
    )


def _row(draft: Any) -> rx.Component:
    return selectable_row(
        chip("Draft", variant="draft", size="sm"),
        draft["name"].to(str),
        rx.el.span(
            rx.cond(draft["mine"].to(bool), "", "Read-only · "),
            draft["count"].to(str),
            " · saved ",
            time_display(draft["savedAt"].to(str)),
            white_space="normal",
            overflow_wrap="anywhere",
        ),
        key=draft["id"].to(str),
        selected=cast(rx.Var[str], rx.cond(draft_open(), DraftReviewState.selected, "")),
        on_select=DraftReviewState.open,
    )


def draft_rows() -> rx.Component:
    rows = cast(Any, DraftReviewState.rows)
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(
                DraftReviewState.error != "",
                error_state(
                    cast(rx.Var[str], DraftReviewState.error), on_retry=DraftReviewState.refresh
                ),
                rx.el.div(
                    section_label("Drafts"),
                    rx.cond(
                        DraftReviewState.list_loading | (rows.length() == 0),
                        rx.el.p(
                            rx.cond(DraftReviewState.list_loading, "Loading drafts", "No drafts"),
                            role="status",
                            margin="0",
                            color=var("fg-muted"),
                        ),
                        row_group("Drafts", rx.foreach(rows, _row)),
                    ),
                    section_label("Published"),
                    display="grid",
                    grid_template_columns="minmax(0, 1fr)",
                    gap=f"{var('v-8')} {var('sp-8')}",
                ),
            ),
            on_mount=DraftReviewState.load,
            style={"&:not(:empty)": {"margin_bottom": var("v-10")}},
        ),
    )
