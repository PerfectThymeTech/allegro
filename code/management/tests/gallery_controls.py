"""Actions and form controls section of the fixture gallery."""

import reflex as rx

from management_app.components import (
    button,
    chip,
    count_badge,
    icon_button,
    shared_control_styles,
    status_dot,
)
from management_app.theme import var


def _group(title: str, *examples: rx.Component) -> rx.Component:
    return rx.el.div(
        rx.el.h3(title, width="100%", font_size=var("fs-15"), font_weight=var("fw-600")),
        *examples,
        role="group",
        aria_label=title,
        display="flex",
        flex_wrap="wrap",
        align_items="center",
        gap=var("sp-12"),
        margin_top=var("sp-20"),
        padding=var("sp-16"),
        border_radius=var("r-10"),
        background=var("surface"),
    )


def _buttons() -> rx.Component:
    count = rx.client_state(0)
    busy = rx.client_state(False)
    increment = count.set(count.value + 1)
    activate = rx.call_function(increment)
    run = rx.call_function(
        f"() => {{ {increment}(); {busy.set(True)}(); setTimeout({busy.set(False)}, 1500); }}"
    )
    return _group(
        "Buttons",
        button("Default", on_click=activate),
        button("Primary", variant="primary", on_click=activate),
        button("Ghost", variant="ghost", on_click=activate),
        button("Small", size="sm", on_click=activate),
        button("End", variant="danger", icon="square", on_click=activate),
        icon_button("Copy conversation id", "copy", on_click=activate),
        icon_button("Mute replies", "volume-x", size="sm", on_click=activate),
        button("Dashboard", href="/"),
        rx.el.div(button("Wide", variant="primary", size="wide", on_click=activate), width="100%"),
        button("Disabled", variant="primary", icon="save", disabled=True, on_click=activate),
        button("Disabled link", href="/", disabled=True),
        button("Busy", icon="play", busy=True, on_click=activate),
        button("Run checks", icon="play", variant="primary", busy=busy.value, on_click=run),
        rx.el.span("Activations: ", count.value, data_testid="activations"),
        button("Preview the full prompt and all handover instructions", on_click=activate),
    )


def _indicators() -> rx.Component:
    return _group(
        "Chips, badges and dots",
        chip("Default"),
        chip("Voice", variant="voice", icon="mic"),
        chip("Text", variant="text"),
        chip("Agent", variant="agent"),
        chip("Warn", variant="warn"),
        chip("Danger", variant="danger"),
        chip("Ok", variant="ok"),
        chip("Tool", variant="tool"),
        chip("Draft", variant="draft"),
        chip("Gating", variant="gating"),
        chip("Small chip", size="sm"),
        chip("Changed in draft", variant="text", dot=True),
        chip("Waiting for confirmation from the delegated agent", variant="warn"),
        count_badge("8"),
        count_badge("3 live", variant="live"),
        count_badge("2 warnings", variant="warn"),
        count_badge("5 passed", variant="ok"),
        count_badge("1 draft", variant="draft"),
        status_dot("Idle"),
        status_dot("Live", variant="live"),
    )


def controls_section() -> rx.Component:
    return rx.el.section(
        shared_control_styles(),
        rx.el.h2(
            "Actions and form controls",
            id="controls-heading",
            font_size=var("fs-18"),
            font_weight=var("fw-600"),
        ),
        _buttons(),
        _indicators(),
        aria_labelledby="controls-heading",
        min_width="0",
    )
