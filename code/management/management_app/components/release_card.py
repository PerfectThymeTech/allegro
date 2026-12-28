"""Ready to publish?: the check of the user's own draft, beside its review on Releases."""

from typing import Any, cast

import reflex as rx

from management_app.components.approval_card import approval_card
from management_app.components.approval_section import approval_section
from management_app.components.control_fields import field, textarea
from management_app.components.controls import button, chip
from management_app.components.display import card, section_label
from management_app.components.icons import icon
from management_app.components.states import error_state, inline_notice
from management_app.state.draft_review import DraftReviewState
from management_app.state.release_approval import ReleaseApprovalState
from management_app.state.release_card import RESULT, ReleaseCardState
from management_app.theme import var

REASON = "release-reason"
UPDATE_REASON = "release-update-reason"
REQUEST_REASON = "release-request-reason"


def _action(label: Any, *, on_click: Any, reason: Any, reason_id: str) -> rx.Component:
    """A main action that keeps the focus while it's unavailable and says why it is."""
    unavailable = (reason != "") | cast(rx.Var[bool], ReleaseCardState.busy)
    return cast(
        rx.Component,
        rx.fragment(
            rx.el.button(
                label,
                type="button",
                aria_disabled=unavailable,
                aria_busy=ReleaseCardState.busy,
                aria_describedby=reason_id,
                on_click=rx.cond(unavailable, rx.noop(), on_click),
                class_name=(
                    "allegro-control allegro-button allegro-button-primary allegro-size-default"
                ),
                justify_content="center",
            ),
            rx.el.p(
                rx.cond(ReleaseCardState.busy, "Working…", reason),
                id=reason_id,
                margin="0",
                font_size=var("fs-12"),
                color=var("fg-muted"),
                overflow_wrap="anywhere",
            ),
        ),
    )


def _notices(name: str, kind: Any, messages: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            messages.length() > 0,
            rx.fragment(
                section_label(name),
                rx.el.ul(
                    rx.foreach(messages, lambda text: rx.el.li(inline_notice(kind, text))),
                    role="list",
                    aria_label=name,
                    display="grid",
                    gap=f"{var('v-8')} {var('sp-8')}",
                    list_style="none",
                    padding="0",
                    margin="0",
                ),
            ),
        ),
    )


def _passed(name: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.span(icon("i-check", size=14), color=var("ok-ink"), aria_hidden="true"),
            rx.el.span(name),
            display="grid",
            grid_template_columns="auto minmax(0, 1fr)",
            align_items="center",
            gap=f"{var('v-8')} {var('sp-8')}",
            font_size=var("fs-13"),
        ),
    )


def _conflict(row: Any) -> rx.Component:
    def option(side: str, label: str) -> rx.Component:
        return cast(
            rx.Component,
            rx.el.div(
                rx.el.p(
                    rx.el.strong(f"{label}: "),
                    row[side].to(str),
                    margin=f"0 0 {var('v-6')}",
                    white_space="pre-wrap",
                    max_height="160px",
                    overflow_y="auto",
                    font_size=var("fs-13"),
                    tab_index=0,
                    role="group",
                    aria_label=f"{label} text",
                ),
                button(
                    f"Use {side}",
                    on_click=cast(Any, ReleaseCardState.choose)(row["key"], side),
                    size="sm",
                    pressed=row["choice"].to(str) == side,
                ),
            ),
        )

    return cast(
        rx.Component,
        rx.el.div(
            rx.el.strong(row["label"].to(str), font_size=var("fs-13")),
            option("mine", "Mine"),
            option("live", "Live"),
            rx.el.p(
                rx.cond(row["choice"] == "", "Nothing chosen yet", f"Chosen: {row['choice']}"),
                margin="0",
                font_size=var("fs-12"),
                color=var("fg-muted"),
            ),
            role="group",
            aria_label=row["label"].to(str),
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=f"{var('v-8')} {var('sp-8')}",
            padding=f"{var('v-10')} 12px",
            border=f"1px solid {var('line')}",
            border_radius=var("r-10"),
            overflow_wrap="anywhere",
        ),
    )


def _update() -> rx.Component:
    return cast(
        rx.Component,
        rx.fragment(
            inline_notice(
                "warning",
                "Live moved on since you started. Update your draft before you publish. "
                "Changes to other items are taken over by themselves.",
            ),
            rx.foreach(ReleaseCardState.conflicts, _conflict),
            _action(
                "Update draft",
                on_click=ReleaseCardState.update_draft,
                reason=ReleaseCardState.update_reason,
                reason_id=UPDATE_REASON,
            ),
        ),
    )


def _note() -> rx.Component:
    state = ReleaseCardState
    return field(
        "release-note",
        "Release note (optional)",
        textarea(
            cast(rx.Var[str], state.note),
            mode="prose",
            on_change=cast(Any, state.write_note),
            edit_id=cast(rx.Var[int], state.note_edit),
            reset_id=cast(rx.Var[int], state.note_reset),
            read_only=cast(rx.Var[bool], state.busy),
        ),
        chip=cast(
            rx.Component,
            rx.el.span(
                state.note_count,
                class_name="allegro-counter",
                data_state=rx.cond(state.note_long, "overflow", "normal"),
            ),
        ),
        hint=(
            "The first line is the title in the revision list. Every editor can read the note, "
            "and it can't be changed or removed later. Don't write personal data or secrets."
        ),
    )


def _quality() -> rx.Component:
    """The result of the Quality page for this draft, in the form of the approval's row."""
    quality = cast(Any, ReleaseCardState.quality)
    label = quality["label"].to(str)
    share = quality["share"].to(str)
    shown = quality["state"] != ""
    announcement = rx.el.div(
        rx.cond(shown, "Quality: " + label + rx.cond(share != "", ", " + share, ""), ""),
        role="status",
        aria_live="polite",
        class_name="allegro-sr-only",
    )
    row = rx.cond(
        shown,
        rx.el.div(
            rx.el.div(
                rx.el.span(icon("i-quality", size=14), color=var("fg-muted"), display="flex"),
                section_label("Quality"),
                display="flex",
                align_items="center",
                gap=var("sp-8"),
            ),
            rx.el.div(
                rx.match(
                    quality["state"],
                    ("passed", chip(label, variant="ok", icon="i-check")),
                    ("failed", chip(label, variant="danger", icon="i-x")),
                    ("going_on", chip(label, icon="i-clock")),
                    ("scoring", chip(label, icon="i-clock")),
                    ("none", chip(label, icon="i-minus")),
                    chip(label, variant="warn", icon="i-warn"),
                ),
                rx.cond(share != "", rx.el.span(share)),
                rx.link("Open Quality", href="/quality", underline="always"),
                display="flex",
                flex_wrap="wrap",
                align_items="center",
                gap=var("sp-8"),
                font_size=var("fs-13"),
            ),
            rx.cond(
                quality["text"] != "",
                rx.el.p(
                    quality["text"].to(str),
                    margin="0",
                    font_size=var("fs-12"),
                    color=var("fg-muted"),
                ),
            ),
            role="group",
            aria_label="Quality",
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=var("sp-8"),
        ),
    )
    return cast(rx.Component, rx.fragment(announcement, row))


def _result() -> rx.Component:
    state = ReleaseCardState
    problems = cast(Any, state.problems).length() > 0
    warnings = cast(Any, state.warnings).length() > 0
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(state.checking, "Checking your draft…", ""),
            rx.cond(
                state.result != "",
                rx.cond(
                    problems,
                    chip(cast(rx.Var[str], state.result), variant="danger"),
                    rx.cond(
                        warnings,
                        chip(cast(rx.Var[str], state.result), variant="warn"),
                        chip(cast(rx.Var[str], state.result), variant="ok"),
                    ),
                ),
            ),
            rx.cond(state.outdated, rx.el.span("Update needed"), ""),
            rx.cond(state.status != "", rx.el.span(state.status), ""),
            id=RESULT,
            role="status",
            tab_index=-1,
            display="flex",
            flex_wrap="wrap",
            align_items="center",
            gap=f"{var('v-8')} {var('sp-8')}",
            font_size=var("fs-13"),
        ),
    )


def _card() -> rx.Component:
    state = ReleaseCardState
    return cast(
        rx.Component,
        rx.el.section(
            card(
                rx.el.div(
                    _result(),
                    rx.el.p(
                        state.refusal,
                        role="alert",
                        margin="0",
                        font_size=var("fs-13"),
                        color=var("danger-ink"),
                        overflow_wrap="anywhere",
                    ),
                    rx.cond(
                        state.error != "",
                        error_state(cast(rx.Var[str], state.error), on_retry=state.check),
                    ),
                    rx.cond(
                        state.unsaved,
                        rx.el.div(button("Check again", on_click=cast(Any, state.check))),
                    ),
                    _notices("Problems", "danger", cast(Any, state.problems)),
                    _notices("Warnings", "warning", cast(Any, state.warnings)),
                    rx.cond(
                        cast(Any, state.passed).length() > 0,
                        rx.fragment(
                            section_label("Checked"),
                            rx.el.ul(
                                rx.foreach(state.passed, _passed),
                                role="list",
                                aria_label="Passed checks",
                                display="grid",
                                gap=f"{var('v-8')} {var('sp-8')}",
                                list_style="none",
                                padding="0",
                                margin="0",
                            ),
                        ),
                    ),
                    rx.cond(
                        state.outdated,
                        _update(),
                        rx.cond(
                            (state.confirmations != "") & ~(cast(Any, state.problems).length() > 0),
                            rx.checkbox(
                                "I confirm the changes to: " + state.confirmations,
                                checked=state.confirmed,
                                on_change=state.confirm,
                            ),
                        ),
                    ),
                    approval_section(
                        _action(
                            "Request review",
                            on_click=ReleaseApprovalState.request_review,
                            reason=state.request_reason,
                            reason_id=REQUEST_REASON,
                        )
                    ),
                    _quality(),
                    _note(),
                    _action(
                        rx.cond(state.revision != "", f"Publish {state.revision}", "Publish"),
                        on_click=state.publish,
                        reason=state.reason,
                        reason_id=REASON,
                    ),
                    display="grid",
                    grid_template_columns="minmax(0, 1fr)",
                    gap=f"{var('v-10')} {var('sp-10')}",
                    font_size=var("fs-13"),
                ),
                title="Ready to publish?",
            ),
            aria_label="Ready to publish?",
            min_width="0",
        ),
    )


def release_card(review: rx.Component) -> rx.Component:
    """The review, with the publish or approval card beside it, and below when narrow."""
    # Not from `draft`: a missing key is undefined in the browser, which isn't "".
    own = cast(rx.Var[bool], DraftReviewState.own)
    required = cast(Any, DraftReviewState.approval)["state"] != "free"
    shown = (DraftReviewState.live != "") & (own | required)
    return cast(
        rx.Component,
        rx.el.div(
            review,
            rx.cond(shown, rx.cond(own, _card(), approval_card())),
            class_name=rx.cond(shown, "release-columns", ""),
            display="grid",
            align_items="start",
            gap=f"{var('v-14')} {var('sp-14')}",
            grid_template_columns="minmax(0, 1fr)",
            min_width="0",
            style={
                "@media (min-width: 1401px)": {
                    "&.release-columns": {
                        "grid_template_columns": "minmax(0, 1fr) minmax(280px, 340px)"
                    }
                }
            },
        ),
    )
