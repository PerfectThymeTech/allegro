"""Shared gallery page for the browser-test fixture only."""

import reflex as rx

from management_app.components.theme_toggle import theme_toggle
from management_app.theme import var
from tests.gallery_controls import controls_section


def gallery() -> rx.Component:
    return rx.el.main(
        rx.el.header(
            rx.el.h1(
                "Component gallery",
                font_family=var("font-d"),
                font_size=var("fs-24"),
                font_weight=var("fw-700"),
            ),
            theme_toggle(),
            display="flex",
            align_items="center",
            justify_content="space-between",
            gap=var("sp-12"),
            padding_bottom=var("sp-16"),
            border_bottom=f"1px solid {var('line')}",
        ),
        controls_section(),
        display="grid",
        gap=var("sp-24"),
        color=var("fg"),
        max_width="1120px",
        margin="0 auto",
        padding=var("sp-24"),
    )
