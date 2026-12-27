"""Approval of a colleague's draft: every editor sees it, and approvers decide here."""

from typing import Any, cast

import reflex as rx

from management_app.components.approval_section import approval_status
from management_app.components.control_fields import field, textarea
from management_app.components.controls import button
from management_app.components.display import card
from management_app.state.draft_review import DraftReviewState
from management_app.state.release_approval import DECISION, ReleaseApprovalState
from management_app.theme import var


def _refusal() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.p(
            ReleaseApprovalState.refusal,
            role="alert",
            margin="0",
            font_size=var("fs-13"),
            color=var("danger-ink"),
            overflow_wrap="anywhere",
        ),
    )


def _reject() -> rx.Component:
    state = ReleaseApprovalState
    busy = cast(rx.Var[bool], state.busy)
    return cast(
        rx.Component,
        rx.alert_dialog.root(
            rx.alert_dialog.trigger(
                rx.button(
                    "Reject",
                    variant="outline",
                    radius="large",
                    size="2",
                    font_size=var("fs-12-5"),
                    font_weight=var("fw-600"),
                    disabled=busy,
                )
            ),
            rx.alert_dialog.content(
                rx.alert_dialog.title("Reject this draft?"),
                rx.alert_dialog.description(
                    "The author sees your name and the reason, and can ask again."
                ),
                rx.el.div(
                    field(
                        "rejection-reason",
                        "Reason (optional)",
                        textarea(
                            cast(rx.Var[str], state.reason),
                            mode="prose",
                            on_change=cast(Any, state.write_reason),
                            edit_id=cast(rx.Var[int], state.reason_edit),
                            reset_id=cast(rx.Var[int], state.reason_reset),
                            read_only=busy,
                        ),
                        chip=cast(
                            rx.Component,
                            rx.el.span(
                                state.reason_count,
                                class_name="allegro-counter",
                                data_state=rx.cond(state.reason_long, "overflow", "normal"),
                            ),
                        ),
                        hint="Every editor can read it. Don't write personal data or secrets.",
                    ),
                    _refusal(),
                    display="grid",
                    gap=var("sp-10"),
                    margin_top="14px",
                ),
                rx.flex(
                    rx.alert_dialog.cancel(rx.button("Cancel", variant="soft", disabled=busy)),
                    # Not an `action`: a refused reason keeps the dialog open.
                    rx.button(
                        "Reject draft",
                        on_click=cast(Any, state.decide)("reject"),
                        disabled=busy | cast(rx.Var[bool], state.reason_long),
                    ),
                    justify="end",
                    gap="10px",
                    margin_top="20px",
                ),
            ),
            open=state.asking,
            on_open_change=state.ask,
        ),
    )


def approval_card() -> rx.Component:
    state = ReleaseApprovalState
    return cast(
        rx.Component,
        rx.el.section(
            card(
                rx.el.div(
                    rx.el.div(
                        state.status,
                        id=DECISION,
                        role="status",
                        tab_index=-1,
                        font_size=var("fs-13"),
                    ),
                    rx.cond(state.asking, None, _refusal()),
                    approval_status(),
                    rx.cond(
                        DraftReviewState.can_decide,
                        rx.el.div(
                            button(
                                "Approve",
                                on_click=cast(Any, state.decide)("approve"),
                                variant="primary",
                                busy=cast(rx.Var[bool], state.busy),
                            ),
                            _reject(),
                            display="flex",
                            flex_wrap="wrap",
                            gap=var("sp-8"),
                        ),
                    ),
                    display="grid",
                    grid_template_columns="minmax(0, 1fr)",
                    gap=var("sp-10"),
                ),
                title="Approval",
            ),
            aria_label="Approval",
            min_width="0",
        ),
    )
