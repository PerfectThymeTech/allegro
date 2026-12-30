"""The limits for the time to the answer: what applies to the next run, and the form to set them."""

from typing import Any, cast

import reflex as rx

from management_app.components.caller_try import NOTE, STACK
from management_app.components.case_form import FormFields
from management_app.components.control_selection import switch
from management_app.components.controls import button
from management_app.components.states import error_state, inline_notice
from management_app.state.answer_limits import AnswerLimitsState
from management_app.theme import var

_FORM = FormFields(AnswerLimitsState, "answer-limits")
_OPENER = "set-answer-limits"
_GAP = f"{var('v-14')} {var('sp-14')}"
_HINT = "Seconds, from 0.5 to 60."


def _group(legend: str, half: str, most: str) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.fieldset(
            rx.el.legend(legend, font_weight=var("fw-600"), padding="0"),
            _FORM.text(half, "Half of the answers within", _HINT),
            _FORM.text(most, "90 % of the answers within", _HINT),
            border="0",
            margin="0",
            padding="0",
            min_width="0",
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=_GAP,
        ),
    )


def _dialog() -> rx.Component:
    """Closing it returns the focus to its button."""
    blocks_hint = "answer-limits-blocks-hint"
    return cast(
        rx.Component,
        rx.dialog.root(
            rx.dialog.content(
                rx.dialog.title("Set limits"),
                rx.dialog.description(
                    "How long callers may wait for the first word of the real answer. "
                    "The limits apply from the next run, for everybody."
                ),
                rx.el.div(
                    _group("With a handover", "handoverHalfMs", "handoverMostMs"),
                    _group("Without a handover", "directHalfMs", "directMostMs"),
                    rx.el.div(
                        switch(
                            "A missed limit blocks a release",
                            cast(rx.Var[bool], AnswerLimitsState.blocks),
                            on_change=cast(Any, AnswerLimitsState.choose_blocks),
                            disabled=cast(rx.Var[bool], AnswerLimitsState.unclear),
                            described_by=blocks_hint,
                        ),
                        rx.el.p("When this is off, a limit is only advice.", id=blocks_hint),
                        style={"& p": NOTE},
                    ),
                    rx.cond(
                        AnswerLimitsState.notice != "",
                        rx.el.div(
                            inline_notice("warning", cast(rx.Var[str], AnswerLimitsState.notice)),
                            role="alert",
                        ),
                    ),
                    rx.el.div(
                        button("Cancel", on_click=cast(Any, AnswerLimitsState.close)),
                        button(
                            "Save",
                            on_click=cast(Any, AnswerLimitsState.save),
                            variant="primary",
                            busy=cast(rx.Var[bool], AnswerLimitsState.unclear),
                        ),
                        display="flex",
                        flex_wrap="wrap",
                        justify_content="flex-end",
                        gap=f"{var('v-10')} {var('sp-10')}",
                    ),
                    display="grid",
                    grid_template_columns="minmax(0, 1fr)",
                    gap=_GAP,
                    margin_top=var("v-14"),
                ),
                max_width="520px",
                # A stray click must not discard what was typed.
                on_interact_outside=rx.prevent_default,
                on_close_auto_focus=rx.call_function(
                    f"() => document.getElementById('{_OPENER}')?.focus()"
                ),
            ),
            open=AnswerLimitsState.editing,
            on_open_change=AnswerLimitsState.close,
        ),
    )


def next_limits(applied: Any) -> rx.Component:
    """The limits of the next run. `applied` says those of the shown run, which can be the same."""
    known = rx.fragment(
        rx.el.p(
            rx.cond(
                AnswerLimitsState.rule == applied,
                "The same limits apply to the next run.",
                f"Limits for the next run: {AnswerLimitsState.rule}",
            ),
            style=NOTE,
        ),
        rx.cond(
            AnswerLimitsState.can_edit,
            button(
                "Set limits",
                size="sm",
                on_click=cast(Any, AnswerLimitsState.edit),
                element_id=_OPENER,
            ),
        ),
        _dialog(),
    )
    return cast(
        rx.Component,
        rx.cond(
            AnswerLimitsState.status != "missing",
            rx.el.section(
                rx.cond(AnswerLimitsState.status == "ready", known),
                rx.cond(
                    AnswerLimitsState.status == "failed",
                    error_state(
                        "The limits for the time to the answer can't be read right now.",
                        on_retry=cast(Any, AnswerLimitsState.read),
                    ),
                ),
                # It is there before a save, so that a screen reader announces the result. The only
                # status of the card is the one of the run.
                rx.el.div(AnswerLimitsState.saved, aria_live="polite", id="answer-limits-saved"),
                aria_label="Limits for the time to the answer",
                style=STACK,
                justify_items="start",
                min_width="0",
            ),
        ),
    )
