"""Approval: where the draft's review stands, for the publish card and the approver's card."""

from typing import Any, cast

import reflex as rx

from management_app.components.controls import chip
from management_app.components.display import section_label
from management_app.components.icons import icon
from management_app.components.time_display import time_display
from management_app.state.draft_review import DraftReviewState
from management_app.theme import var


def approval_status() -> rx.Component:
    approval = cast(Any, DraftReviewState.approval)
    title = approval["title"].to(str)
    muted = {"margin": "0", "font_size": var("fs-12"), "color": var("fg-muted")}
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(
                rx.match(
                    approval["state"],
                    ("requested", chip(title, variant="warn", icon="i-clock")),
                    ("approved", chip(title, variant="ok", icon="i-check")),
                    ("rejected", chip(title, variant="danger", icon="i-x")),
                    ("ended", chip(title, variant="warn", icon="i-warn")),
                    chip(title, icon="i-minus"),
                ),
                rx.cond(
                    approval["who"] != "",
                    rx.el.span(
                        rx.cond(approval["state"] == "ended", "Approved by ", ""),
                        approval["who"],
                        overflow_wrap="anywhere",
                    ),
                    # Only the owner can ask, so an open request is the author's.
                    rx.cond(
                        (approval["state"] == "requested") & ~cast(Any, DraftReviewState.own),
                        rx.el.span(
                            "Asked by ",
                            cast(Any, DraftReviewState.draft)["author"].to(str),
                            overflow_wrap="anywhere",
                        ),
                    ),
                ),
                rx.cond(approval["at"] != "", time_display(approval["at"].to(str))),
                display="flex",
                flex_wrap="wrap",
                align_items="center",
                gap=var("sp-8"),
                font_size=var("fs-13"),
            ),
            rx.cond(
                approval["reason"] != "",
                rx.el.p(
                    rx.el.strong("Reason: "),
                    approval["reason"],
                    margin="0",
                    white_space="pre-wrap",
                    overflow_wrap="anywhere",
                    font_size=var("fs-13"),
                ),
            ),
            rx.el.p(approval["text"], **muted),
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=var("sp-8"),
        ),
    )


def approval_section(request: rx.Component) -> rx.Component:
    """Between the checks and the release note; without the setting only one sentence."""
    state = cast(Any, DraftReviewState.approval)["state"]
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(
                rx.el.span(icon("i-shield", size=14), color=var("fg-muted"), display="flex"),
                section_label("Approval"),
                rx.cond(state != "free", chip("1 required", size="sm")),
                display="flex",
                align_items="center",
                gap=var("sp-8"),
            ),
            approval_status(),
            rx.cond(state != "free", request),
            role="group",
            aria_label="Approval",
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=var("sp-8"),
        ),
    )
