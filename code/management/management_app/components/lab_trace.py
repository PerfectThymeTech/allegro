"""Trace tab of the Test Lab side panel."""

from typing import cast

import reflex as rx

from management_app.components.charts import Tone, WaterfallStep, sequence_bar, waterfall
from management_app.components.controls import chip
from management_app.components.display import MeterSegment, meter
from management_app.components.lab_trace_js import SPLIT, STEPS
from management_app.components.states import empty_state
from management_app.theme import var

_TONES: dict[str, Tone] = {
    "agents": "agent",
    "agent": "agent",
    "tool": "tool",
    "speech_starts": "voice",
    "reply": "text",
}


def _samples() -> rx.Component:
    """The browser clones these charts. Timings never enter Reflex state."""
    return cast(
        rx.Component,
        rx.el.div(
            waterfall(
                [
                    WaterfallStep(label, 0, 1, _TONES.get(kind, "muted"), nested=kind == "tool")
                    for kind, label in STEPS.items()
                ],
                total_label="Steps of the turn",
                elapsed=1,
                unit="ms",
            ),
            sequence_bar(
                [(STEPS[kind], 1, _TONES.get(kind, "muted")) for kind in SPLIT],
                total_label="Time to first audio",
                unit="ms",
            ),
            meter("Limit", [MeterSegment(100)]),
            id="test-trace-samples",
            hidden=True,
        ),
    )


def turn_trace() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(
                empty_state(
                    "i-branch",
                    "No trace yet",
                    "After a turn, its agents, steps, times and limits show here.",
                ),
                id="test-trace-empty",
            ),
            rx.el.div(
                rx.el.div(
                    rx.el.h3("Turn", id="test-trace-title", margin="0", font_size=var("fs-14-5")),
                    rx.el.span(chip("Text", variant="text"), id="test-trace-text"),
                    rx.el.span(chip("Voice", variant="voice"), id="test-trace-voice"),
                    display="flex",
                    flex_wrap="wrap",
                    align_items="center",
                    gap=var("sp-8"),
                ),
                rx.el.p(
                    "Timing isn't available for this turn.",
                    id="test-trace-missing",
                    margin="0",
                    color=var("fg-muted"),
                ),
                rx.el.div(
                    id="test-trace-timing",
                    display="grid",
                    gap=var("sp-14"),
                    overflow_wrap="anywhere",
                    style={"& > *": {"min_width": "0"}, "& > p": {"margin": "0"}},
                ),
                id="test-trace-turn",
                hidden=True,
                style={"& > * + *": {"margin_top": var("sp-12")}},
            ),
            _samples(),
            id="test-trace",
            padding_top=var("sp-14"),
        ),
    )
