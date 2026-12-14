"""One fixture page and theme switch for all component galleries."""

import reflex as rx

from management_app.components.theme_toggle import theme_toggle
from tests.gallery_display import display_section


def gallery() -> rx.Component:
    return rx.el.main(
        rx.hstack(
            rx.heading("Component gallery", as_="h1", size="6"),
            theme_toggle(),
            align="center",
            justify="between",
        ),
        display_section(),
        padding="24px",
    )
