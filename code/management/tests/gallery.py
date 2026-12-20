"""One fixture page and theme switch for all component galleries."""

import reflex as rx

from management_app.components import page_container, shared_control_styles
from tests.gallery_controls import controls_section
from tests.gallery_display import display_header, display_section
from tests.gallery_visuals import visuals_section


def gallery() -> rx.Component:
    return rx.el.main(
        shared_control_styles(),
        page_container(display_header(), controls_section(), display_section(), visuals_section()),
    )
