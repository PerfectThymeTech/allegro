"""One fixture page and theme switch for all component galleries."""

import reflex as rx

from management_app.components import page_container
from tests.gallery_display import display_header, display_section


def gallery() -> rx.Component:
    return rx.el.main(page_container(display_header(), display_section()))
