"""Dashboard: the landing page after sign-in.

It shows a welcome heading and one card per page the roles allow. The cards sit in a responsive
grid so widgets can be added later without changing the frame.
"""

from typing import cast

import reflex as rx

from management_app.components.frame import gate
from management_app.components.icons import IconName, icon
from management_app.page_registry import RELEASE, Registry
from management_app.theme import var


def dashboard_content(registry: Registry = RELEASE) -> rx.Component:
    cards = [
        gate(
            "has_page",
            rx.link(
                rx.vstack(
                    rx.hstack(
                        icon(cast(IconName, page.icon))
                        if registry.v2
                        else rx.icon(page.icon, size=20, color=var("fg-2"), aria_hidden="true"),
                        rx.text(page.label, weight="bold", size="4"),
                        align="center",
                    ),
                    rx.text(page.description, color=var("fg-muted"), size="2"),
                    spacing="2",
                    align="start",
                ),
                href=page.route,
                display="block",
                padding="16px",
                border=f"1px solid {var('control-line')}",
                border_radius=var("r-8"),
                color=var("fg"),
                text_decoration="none",
                data_testid="dashboard-" + page.id,
            ),
            page=page.id,
        )
        for page in registry.pages
        if page.route != "/"
    ]
    return cast(
        rx.Component,
        rx.vstack(
            rx.heading("Welcome to Allegro", size="7"),
            rx.text("Choose where to start.", color=var("fg-muted")),
            rx.grid(
                *cards,
                columns=rx.breakpoints(initial="1", sm="2", lg="3"),
                spacing="4",
                width="100%",
                data_testid="dashboard-widgets",
            ),
            spacing="5",
            align="start",
            width="100%",
        ),
    )
