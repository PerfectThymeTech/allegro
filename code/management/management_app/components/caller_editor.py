"""The editor of a simulated caller, and the same caller as text for testers."""

from typing import Any, cast

import reflex as rx

from management_app.components.controls import chip
from management_app.components.display import card, facts, section_label
from management_app.state.callers import CallersState
from management_app.theme import var

STACK = {"display": "grid", "grid_template_columns": "minmax(0, 1fr)", "gap": var("sp-14")}
PERSONA = {
    "languageAccent": "Language and accent",
    "background": "Background",
    "mood": "Mood",
    "interruptions": "Interruptions",
}


def _marks(judge: Any) -> rx.Component:
    """What blocks a release and what has to be removed, in words."""
    problem = judge["problem"].to(str)
    return cast(
        rx.Component,
        rx.fragment(
            rx.cond(judge["gate"].to(bool), chip("Blocks a release", variant="gating", size="sm")),
            rx.cond(problem != "", chip(problem, variant="warn", size="sm", icon="i-warn")),
        ),
    )


def _reading() -> rx.Component:
    caller = cast(Any, CallersState.saved)
    persona, limits = caller["persona"].to(dict), caller["limits"].to(dict)
    items = {"margin": "0", "padding_left": var("sp-20")}
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.p(caller["summary"].to(str), margin="0"),
            rx.el.div(
                section_label("Instructions"),
                rx.el.p(caller["instructions"].to(str), margin="0", white_space="pre-wrap"),
            ),
            facts(
                *((label, persona[key].to(str)) for key, label in PERSONA.items()),
                ("Longest call", f"{limits['minutes'].to(int)} min"),
                ("Most turns", f"{limits['turns'].to(int)}"),
            ),
            rx.el.div(
                section_label("Success criteria"),
                rx.el.ul(
                    rx.foreach(caller["successCriteria"].to(list[str]), rx.el.li), style=items
                ),
            ),
            rx.el.div(
                section_label("Scored by"),
                rx.el.ul(
                    rx.foreach(
                        CallersState.scoring,
                        lambda judge: rx.el.li(judge["name"].to(str), " ", _marks(judge)),
                    ),
                    style=items,
                ),
            ),
            style=STACK,
        ),
    )


def caller_editor() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.section(
            card(
                _reading(),
                title=cast(Any, CallersState.saved)["name"].to(str),
                subtext=f"{CallersState.channel} · Version {CallersState.version}",
            ),
            aria_label="Simulated caller",
            min_width="0",
        ),
    )
