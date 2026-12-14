"""Actions and form controls section of the fixture gallery."""

import reflex as rx

from management_app.components import shared_control_styles
from management_app.theme import var


def controls_section() -> rx.Component:
    return rx.el.section(
        shared_control_styles(),
        rx.el.h2(
            "Actions and form controls",
            id="controls-heading",
            font_size=var("fs-18"),
            font_weight=var("fw-600"),
        ),
        aria_labelledby="controls-heading",
    )
