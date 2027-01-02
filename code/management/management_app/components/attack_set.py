"""The attack set on Datasets and Simulated callers: its button, its sentence and its warning."""

from typing import Any, cast

import reflex as rx

from management_app.components.controls import button
from management_app.components.states import inline_notice
from management_app.theme import var

SENTENCE = (
    "The attack set adds 12 test cases, 6 simulated callers and the judge Withstands attacks, "
    "which checks whether callers can trick the agents."
)


def attacks_subtitle(subtitle: str, shown: Any) -> rx.Var[str]:
    """The line below the title, with the sentence for those who can add the set."""
    return cast(rx.Var[str], rx.cond(shown, f"{subtitle} {SENTENCE}", subtitle))


def attacks_button(state: Any, shown: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            shown,
            button(
                "Add the attack set",
                # A double click is one try, also before the page knows that it started.
                on_click=state.add_attacks.throttle(1000),
                busy=state.attacks_adding,
                element_id="add-attack-set",
            ),
        ),
    )


def attacks_warning(state: Any) -> rx.Component:
    """Why the set isn't complete. The alert is always there, so that it's announced."""
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(state.attacks_trouble != "", inline_notice("warning", state.attacks_trouble)),
            role="alert",
            style={"&:not(:empty)": {"margin_bottom": var("v-14")}},
        ),
    )
