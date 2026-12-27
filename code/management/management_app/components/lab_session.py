"""Session tab of the Test Lab: the facts of the running or ended test, and its two ids to copy."""

from typing import cast

import reflex as rx

from management_app.components.controls import chip, icon_button
from management_app.components.display import facts
from management_app.state.test_session import TestSessionState as Session
from management_app.theme import var

# Clipboard access can be missing or refused; the reader then selects the id by hand.
COPY = """async () => {
    try {
        await navigator.clipboard.writeText(
            document.getElementById("test-session-%(name)s").textContent);
        return "%(name)s";
    } catch { return ""; }
}"""


def _identifier(name: str, label: str, value: rx.Var[str]) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.code(
                value,
                id=f"test-session-{name}",
                font_family=var("mono"),
                overflow_wrap="anywhere",
                min_width="0",
                user_select="all",
            ),
            icon_button(
                f"Copy {label}",
                "i-copy",
                size="sm",
                on_click=rx.call_function(COPY % {"name": name}, callback=Session.copied),
            ),
            display="flex",
            align_items="center",
            justify_content="space-between",
            gap=f"{var('v-8')} {var('sp-8')}",
        ),
    )


def session_facts() -> rx.Component:
    values = Session.facts
    # Only an editor receives a timeout, so the row is missing for everyone else.
    rows = [
        (
            "Revision",
            rx.el.div(
                values["revision"],
                rx.cond(
                    values["earlier"],
                    rx.el.span(
                        chip("Earlier revision", size="sm"), margin_inline_start=var("sp-8")
                    ),
                ),
                rx.cond(
                    values["changed"],
                    rx.el.p("The draft has changed since this test started.", margin="0"),
                ),
                rx.cond(
                    values["revision_id"] != "",
                    _identifier("revision", "revision id", values["revision_id"].to(str)),
                ),
            ),
        ),
        (
            "Conversation",
            rx.cond(
                values["conversation_id"] != "",
                _identifier("conversation", "conversation id", values["conversation_id"].to(str)),
                rx.el.span("Starts with the first message"),
            ),
        ),
        ("Entry agent", rx.el.span(values["agent"])),
        (
            "Voice",
            rx.el.div(
                values["voice"],
                rx.cond(values["test_only"], chip("test only", size="sm")),
                display="flex",
                flex_wrap="wrap",
                align_items="center",
                gap=f"{var('v-8')} {var('sp-8')}",
            ),
        ),
    ]
    retention = ("Retention", rx.el.span(values["retention"]))
    return cast(
        rx.Component,
        rx.cond(
            values["idle"] != "",
            facts(*rows, ("Idle timeout", rx.el.span(values["idle"])), retention),
            facts(*rows, retention),
        ),
    )
