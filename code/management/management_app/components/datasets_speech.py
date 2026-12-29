"""The buttons, the dialogs and the progress of generated speech on the Datasets page."""

from typing import Any, cast

import reflex as rx

from management_app.components.case_form import FormFields
from management_app.components.configuration_graph import Interval
from management_app.components.control_selection import stepper
from management_app.components.controls import button
from management_app.components.display import MeterSegment, meter, section_label
from management_app.components.run_view import SECONDS_BETWEEN_READS
from management_app.models.evaluation_speech import JOB_CASES
from management_app.state.datasets import DatasetsState
from management_app.state.datasets_speech import OPTIONS, SPEECH_DIALOGS
from management_app.theme import var

_LABELS = {"speech": "Generate speech", "variants": "Make synthetic variants"}
_GROUPS = {"voices": "Voices", "speeds": "Speeds", "noises": "Background noise"}
_ROW = {
    "display": "flex",
    "flex_wrap": "wrap",
    "align_items": "center",
    "gap": f"{var('v-8')} {var('sp-12')}",
}


def _job() -> tuple[Any, Any]:
    """The last job, and whether it belongs to the dataset that is open."""
    job = cast(Any, DatasetsState.speech_job)
    return job, job["dataset"] == DatasetsState.selected


def speech_buttons() -> rx.Component:
    """Start one of the two. `speech_state` says why one is off: no model, or no fitting case."""
    job, here = _job()
    missing = cast(Any, DatasetsState.speech_missing)
    return cast(
        rx.Component,
        rx.cond(
            here & job["open"].to(bool),
            None,
            rx.fragment(
                *(
                    button(
                        _LABELS[kind],
                        on_click=cast(Any, DatasetsState.open_speech)(kind),
                        size="sm",
                        disabled=(DatasetsState.speech_model != "ready")
                        | (missing[kind].to(str) != ""),
                        element_id=opener,
                    )
                    for kind, opener in SPEECH_DIALOGS.items()
                )
            ),
        ),
    )


def speech_state() -> rx.Component:
    """The progress for everyone, why nothing was added, or why the buttons are off."""
    job, here = _job()
    model = cast(Any, DatasetsState.speech_model)
    missing = cast(Any, DatasetsState.speech_missing)
    offered = ~cast(Any, DatasetsState.read_only) & ~(here & job["open"].to(bool))
    return cast(
        rx.Component,
        rx.fragment(
            rx.cond(
                here & job["open"].to(bool),
                rx.el.div(
                    rx.el.span("Generating speech", id="speech-progress"),
                    rx.el.div(
                        meter(job["progress"].to(str), [MeterSegment(job["percent"].to(float))]),
                        role="status",
                        aria_labelledby="speech-progress",
                        flex="1 1 120px",
                    ),
                    rx.cond(
                        DatasetsState.can_create,
                        button(
                            "Cancel",
                            on_click=cast(Any, DatasetsState.cancel_speech),
                            size="sm",
                            busy=cast(rx.Var[bool], DatasetsState.speech_cancelling),
                            accessible_name="Cancel generating speech",
                        ),
                    ),
                    font_size=var("fs-13"),
                    **_ROW,
                ),
            ),
            rx.el.p(
                rx.cond(here, job["sentence"].to(str), ""),
                role="status",
                margin="0",
                font_size=var("fs-13"),
            ),
            rx.cond(
                ~cast(Any, DatasetsState.read_only) & (model != "") & (model != "ready"),
                rx.el.p(model, margin="0", font_size=var("fs-13"), color=var("fg-muted")),
            ),
            *(
                rx.cond(
                    offered & (model == "ready") & (missing[kind].to(str) != ""),
                    rx.el.p(
                        missing[kind], margin="0", font_size=var("fs-13"), color=var("fg-muted")
                    ),
                )
                for kind in SPEECH_DIALOGS
            ),
            rx.cond(
                here & job["follows"].to(bool),
                Interval.create(
                    seconds=SECONDS_BETWEEN_READS,
                    visible_only=True,
                    on_tick=cast(Any, DatasetsState.load_speech),
                ),
            ),
        ),
    )


def _options(group: str) -> rx.Component:
    chosen = cast(Any, DatasetsState.speech_chosen)[group].to(list[str])
    return cast(
        rx.Component,
        rx.el.fieldset(
            rx.el.legend(_GROUPS[group], font_size=var("fs-13"), font_weight=var("fw-650")),
            rx.el.div(
                *(
                    rx.el.label(
                        rx.el.input(
                            type="checkbox",
                            checked=chosen.contains(option),
                            on_change=cast(Any, DatasetsState.choose_speech)(group, option),
                        ),
                        option.capitalize() if group == "speeds" else option,
                        display="flex",
                        align_items="center",
                        gap="8px",
                    )
                    for option in OPTIONS[group]
                ),
                margin_top=var("v-6"),
                **_ROW,
            ),
            border="0",
            margin="0",
            padding="0",
            min_width="0",
        ),
    )


def _count() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            section_label("Variants per case"),
            stepper(
                "Variants per case",
                cast(rx.Var[int], DatasetsState.speech_per_case),
                minimum=1,
                maximum=JOB_CASES,
                decrease="One variant less",
                increase="One variant more",
                on_change=cast(Any, DatasetsState.count_variants),
                reset_id=cast(rx.Var[int], DatasetsState.speech_reset),
                guarded=False,
            ),
            style=_ROW,
        ),
    )


def speech_dialogs(form: FormFields, notice: rx.Component, return_focus: Any) -> rx.Component:
    """One dialog for each button. Both show how many cases a start makes."""
    variants = cast(Any, DatasetsState.dialog == "variants")
    offer = cast(Any, DatasetsState.speech_offer)
    return cast(
        rx.Component,
        rx.dialog.root(
            rx.dialog.content(
                rx.dialog.title(rx.cond(variants, _LABELS["variants"], _LABELS["speech"])),
                rx.dialog.description(
                    rx.cond(
                        variants,
                        "Speak the made-up cases with audio again. "
                        "The scenario and the expected outcome stay the same.",
                        "Turn each made-up case without audio into a spoken one. "
                        "The voices take turns.",
                    )
                ),
                rx.el.div(
                    _options("voices"),
                    rx.cond(variants, rx.fragment(_options("speeds"), _options("noises"))),
                    form.text("accent", "Accent", "Optional, for example Scottish."),
                    rx.cond(variants, _count()),
                    rx.el.p(offer["text"].to(str), role="status", margin="0"),
                    notice,
                    rx.el.div(
                        button(
                            "Start",
                            on_click=cast(Any, DatasetsState.start_speech),
                            variant="primary",
                            disabled=~offer["ready"].to(bool),
                            busy=cast(rx.Var[bool], DatasetsState.saving),
                        ),
                        button("Close", on_click=cast(Any, DatasetsState.close_dialog)),
                        display="flex",
                        justify_content="flex-end",
                        gap=f"{var('v-10')} {var('sp-10')}",
                    ),
                    display="grid",
                    grid_template_columns="minmax(0, 1fr)",
                    gap=f"{var('v-14')} {var('sp-14')}",
                    margin_top=var("v-14"),
                ),
                max_width="520px",
                on_interact_outside=rx.prevent_default,
                on_close_auto_focus=return_focus,
            ),
            open=variants | (DatasetsState.dialog == "speech"),
            on_open_change=DatasetsState.close_dialog,
        ),
    )
