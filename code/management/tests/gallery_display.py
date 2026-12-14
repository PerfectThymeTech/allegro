"""Synthetic layout and data-display examples for the fixture gallery."""

import reflex as rx


def display_section() -> rx.Component:
    return rx.el.section(
        rx.heading("Layout and data display", as_="h2", id="display-title", size="4"),
        rx.text("Sample dataset: GPT-Live samples"),
        aria_labelledby="display-title",
    )
