"""One fixture page and theme switch for all component galleries."""

import reflex as rx

from management_app.components import button, page_container, shared_control_styles
from management_app.components.configuration_graph import Interval
from tests.gallery_controls import controls_section
from tests.gallery_display import display_header, display_section
from tests.gallery_visuals import visuals_section


def checks_section() -> rx.Component:
    """Two repeating checks that note which render of this section they saw."""
    seconds, render = rx.client_state(0), rx.client_state(0)
    always, visible = rx.client_state("none"), rx.client_state("none")
    return rx.el.section(
        rx.heading("Repeating checks", as_="h2", id="checks-title", size="4"),
        button("Start checks", on_click=rx.call_function(seconds.set(60))),
        button("Render again", on_click=rx.call_function(render.set(render.value + 1))),
        rx.el.p("Render: ", render.value),
        rx.el.p("Always: ", always.value),
        rx.el.p("While visible: ", visible.value),
        Interval.create(seconds=seconds.value, on_tick=rx.call_function(always.set(render.value))),
        Interval.create(
            seconds=seconds.value,
            visible_only=True,
            on_tick=rx.call_function(visible.set(render.value)),
        ),
        aria_labelledby="checks-title",
    )


def gallery() -> rx.Component:
    return rx.el.main(
        shared_control_styles(),
        page_container(
            display_header(),
            controls_section(),
            display_section(),
            visuals_section(),
            checks_section(),
        ),
    )
