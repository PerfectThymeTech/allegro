"""The top-bar theme button: switches between the light and the dark theme in this browser.

Reflex's colour mode keeps the choice in `localStorage["theme"]` and applies it before the first
paint; `toggleColorMode` runs in the browser and sends no event to the server. The button names
the action, not the state: the sun and "Switch to light theme" in the dark theme, the moon and
"Switch to dark theme" in the light theme. Colours come from `management_app.theme`.
"""

from typing import Any, cast

import reflex as rx

from management_app import theme

TO_DARK = "Switch to dark theme"
TO_LIGHT = "Switch to light theme"


def theme_toggle(**style: Any) -> rx.Component:
    name = rx.color_mode_cond(light=TO_DARK, dark=TO_LIGHT)
    return cast(
        rx.Component,
        rx.icon_button(
            rx.color_mode_cond(
                light=rx.icon("moon", size=18, aria_hidden="true"),
                dark=rx.icon("sun", size=18, aria_hidden="true"),
            ),
            aria_label=name,
            title=name,
            on_click=rx.toggle_color_mode,
            variant="ghost",
            width="34px",
            height="34px",
            color=theme.var("fg-2"),
            data_testid="theme-toggle",
            **style,
        ),
    )
