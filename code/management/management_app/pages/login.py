"""Login page: the full Allegro logo and one sign-in button, nothing else.

The button starts the organization's single sign-on with `returnTo` set to the page that was
requested, so a deep link returns there after sign-in. A failed or cancelled sign-in, or an
ended session, shows a short notice; no management content renders before sign-in.
"""

from typing import cast

import reflex as rx

from management_app.components.brand import brand_logo
from management_app.components.frame import LoginNotice, SignIn
from management_app.theme import var


def login_view(route: str = "/", *, personal: bool = False) -> rx.Component:
    return cast(
        rx.Component,
        rx.center(
            rx.vstack(
                brand_logo(),
                rx.text(
                    "Sign in with your organization account to manage Allegro.",
                    color=var("fg-muted"),
                    text_align="center",
                ),
                LoginNotice.create(
                    expired_message="Your session ended. Only saved draft changes are kept."
                )
                if personal
                else LoginNotice.create(),
                SignIn.create(label="Sign in", route=route),
                spacing="5",
                align="center",
                max_width="420px",
                width="100%",
                padding="32px 24px",
                border=f"1px solid {var('line')}",
                border_radius=var("r-12"),
                background=var("surface"),
            ),
            class_name="caller-login",
            role="main",
            min_height="100vh",
            padding="16px",
        ),
    )


def login_page(*, personal: bool = False) -> rx.Component:
    from management_app.components.frame import (
        FRAME_CSS,
        Redirect,
        SessionProbe,
        gate,
        message_page,
    )

    return cast(
        rx.Component,
        rx.box(
            rx.el.style(FRAME_CSS),
            SessionProbe.create(page=""),
            gate("loading", login_view(personal=personal)),
            gate("anonymous", login_view(personal=personal)),
            gate(
                "no_access",
                rx.center(
                    message_page(
                        "No access",
                        "Your account holds neither the editor nor the tester role.",
                    ),
                    min_height="100vh",
                ),
            ),
            gate("allowed", Redirect.create(to="/")),
            color=var("fg"),
        ),
    )
