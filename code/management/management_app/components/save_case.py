"""The dialog that saves a test case, and the link to its dataset after a save."""

from typing import Any, cast

import reflex as rx

from management_app.components.case_form import FormFields
from management_app.components.controls import button
from management_app.components.display import facts
from management_app.components.states import error_state, inline_notice
from management_app.state.save_case import NEW_DATASET, TEST_LAB_SAVES, SaveCaseState
from management_app.theme import var

_FORM = FormFields(SaveCaseState, "save-case")
_GAP = f"{var('v-14')} {var('sp-14')}"


def _is(source: str) -> rx.Var[bool]:
    return cast(rx.Var[bool], SaveCaseState.source == source)


def _origin() -> rx.Component:
    """What the record of a conversation says; it has no words of the caller."""
    flow = cast(Any, SaveCaseState.flow)
    return cast(
        rx.Component,
        rx.cond(
            _is("conversation"),
            rx.el.div(
                facts(
                    ("Agents", flow["agents"].to(str)),
                    ("Tools", flow["tools"].to(str)),
                    ("Outcome", flow["outcome"].to(str)),
                ),
                inline_notice(
                    "info",
                    "The words of this conversation weren't stored in its record. "
                    "Write what the caller says yourself.",
                ),
                display="grid",
                gap=_GAP,
            ),
        ),
    )


def _agent() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            _FORM.agent(),
            rx.cond(
                SaveCaseState.last_agent != "",
                rx.el.p(
                    rx.cond(_is("conversation"), "Last agent: ", "Answered last: "),
                    SaveCaseState.last_agent,
                    margin=f"{var('v-6')} 0 0",
                    color=var("fg-subtle"),
                    font_size=var("fs-12"),
                    overflow_wrap="anywhere",
                ),
            ),
        ),
    )


def _dataset() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            _FORM.select(
                "dataset",
                "Dataset",
                rx.el.option(NEW_DATASET["name"], value=TEST_LAB_SAVES),
                rx.foreach(
                    SaveCaseState.datasets, lambda row: rx.el.option(row["name"], value=row["id"])
                ),
            ),
            rx.cond(
                SaveCaseState.loading,
                rx.el.p("Datasets and agents are being read.", role="status", margin="0"),
            ),
            rx.cond(
                SaveCaseState.read_failed,
                error_state(
                    "Datasets and agents can't be read right now.", on_retry=SaveCaseState.read
                ),
            ),
            display="grid",
            gap=f"{var('v-8')} {var('sp-8')}",
        ),
    )


def _confirmation() -> rx.Component:
    problem = _FORM.problem("confirmed")
    return cast(
        rx.Component,
        rx.el.div(
            inline_notice("warning", "Everyone who can read datasets will see this case."),
            rx.el.label(
                rx.el.input(
                    type="checkbox",
                    id="save-case-confirmed",
                    checked=SaveCaseState.confirmed,
                    on_change=SaveCaseState.confirm,
                    disabled=SaveCaseState.unclear,
                    aria_invalid=problem != "",
                    aria_describedby="save-case-confirmed-problem",
                ),
                "This case contains no real personal data.",
                display="flex",
                align_items="center",
                gap=f"{var('v-8')} 8px",
            ),
            rx.el.span(problem, id="save-case-confirmed-problem", class_name="allegro-error"),
            display="grid",
            gap=f"{var('v-8')} {var('sp-8')}",
        ),
    )


def save_case_dialog(opener: str) -> rx.Component:
    """The dialog; closing it returns the focus to the button with the ID `opener`."""
    return cast(
        rx.Component,
        rx.dialog.root(
            rx.dialog.content(
                rx.dialog.title(
                    rx.cond(_is("conversation"), "Turn into test case", "Save to dataset")
                ),
                rx.dialog.description(
                    rx.cond(
                        _is("conversation"),
                        "This conversation becomes a text case.",
                        "This test session becomes a text case. Only the caller's turns are taken.",
                    )
                ),
                rx.el.div(
                    _origin(),
                    _FORM.paragraph("turns", "Caller turns", "One turn per line, in order."),
                    _FORM.text("name", "Name"),
                    _FORM.scenario(),
                    _agent(),
                    _FORM.paragraph("outcome", "Expected outcome"),
                    _dataset(),
                    _confirmation(),
                    rx.cond(
                        SaveCaseState.notice != "",
                        rx.el.div(
                            inline_notice("warning", cast(rx.Var[str], SaveCaseState.notice)),
                            role="alert",
                        ),
                    ),
                    rx.el.div(
                        button("Cancel", on_click=cast(Any, SaveCaseState.close)),
                        button(
                            "Save",
                            on_click=cast(Any, SaveCaseState.save),
                            variant="primary",
                            busy=cast(rx.Var[bool], SaveCaseState.saving),
                        ),
                        display="flex",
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
                    f"() => document.getElementById('{opener}')?.focus()"
                ),
            ),
            open=SaveCaseState.source != "",
            on_open_change=SaveCaseState.close,
        ),
    )


def save_case_result() -> rx.Component:
    """Mount it before a save, so that a screen reader announces the result."""
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(
                SaveCaseState.saved_in != "",
                rx.fragment(
                    f"Saved “{SaveCaseState.saved_case}” in {SaveCaseState.saved_name}. ",
                    rx.link(
                        "Open dataset",
                        href=f"/datasets?dataset={SaveCaseState.saved_in}",
                        underline="always",
                    ),
                ),
                rx.cond(SaveCaseState.source == "", SaveCaseState.notice, ""),
            ),
            id="save-case-result",
            role="status",
            overflow_wrap="anywhere",
        ),
    )
