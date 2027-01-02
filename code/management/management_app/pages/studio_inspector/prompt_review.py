"""The AI review below the prompt field: its button, its summary and a card per suggestion."""

from typing import Any, Final, cast

import reflex as rx
from reflex.vars.object import ObjectVar

from management_app.components import chip, inline_notice
from management_app.state.prompt_review import START, Card, PromptReviewState
from management_app.theme import var

REASON: Final = "prompt-review-reason"
STATE = cast(Any, PromptReviewState)

REVIEW_CSS = f"""
.prompt-review, .prompt-review-card {{ display: grid; gap: {var("v-8")} 8px; min-width: 0; }}
.prompt-review ul {{ display: grid; gap: {var("v-8")} 8px; margin: 0; padding: 0;
  list-style: none; }}
.prompt-review-card {{ padding: {var("v-10")} 10px; border: 1px solid {var("line")};
  border-radius: {var("r-8")}; background: {var("surface")}; font-size: {var("fs-13")}; }}
.prompt-review p, .prompt-review h4 {{ margin: 0; font-size: {var("fs-13")};
  overflow-wrap: anywhere; }}
.prompt-review-text {{ padding: {var("v-6")} 8px; border: 1px solid {var("line")};
  border-radius: {var("r-6")}; background: {var("code-bg")}; font-family: {var("mono")};
  white-space: pre-wrap; }}
"""


def _button(label: str, *, off: Any = False, **props: Any) -> rx.Component:
    """It keeps the focus while it is off, so that its reason can be read."""
    classes = "allegro-control allegro-button allegro-button-default allegro-size-default"
    return cast(
        rx.Component,
        rx.el.button(label, type="button", aria_disabled=off, class_name=classes, **props),
    )


def _text(label: str, text: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.fragment(
            rx.el.p(label, class_name="prompt-layer-note"),
            rx.el.p(rx.cond(text != "", text, "(nothing)"), class_name="prompt-review-text"),
        ),
    )


def _card(card: ObjectVar[Card]) -> rx.Component:
    identifier = card["id"].to(str)
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.div(
                rx.cond(card["important"], chip("Important", variant="warn"), chip("Optional")),
                rx.cond(card["description"], chip("Handover description")),
                class_name="prompt-layer-actions",
            ),
            rx.el.h4(card["title"], id=identifier, tab_index=-1),
            rx.el.p(card["reason"]),
            _text("Passage", card["passage"]),
            _text("New text", card["new_text"]),
            key=identifier,
            aria_labelledby=identifier,
            class_name="prompt-review-card",
        ),
    )


def prompt_review() -> rx.Component:
    review = STATE.review
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(
                _button(
                    "Review prompt",
                    off=review["running"] | (review["off"] != ""),
                    id=START,
                    aria_busy=review["running"],
                    aria_describedby=REASON,
                    on_click=STATE.review_prompt,
                ),
                rx.cond(review["running"], _button("Cancel review", on_click=STATE.cancel_review)),
                class_name="prompt-layer-actions",
            ),
            rx.el.p(review["off"], id=REASON, class_name="prompt-layer-note"),
            rx.el.p(review["message"], role="status", class_name="prompt-layer-note"),
            rx.el.div(
                rx.cond(review["problem"] != "", inline_notice("danger", review["problem"])),
                role="alert",
            ),
            rx.cond(review["summary"] != "", rx.el.p(rx.el.strong(review["summary"]))),
            rx.cond(
                review["cards"].length() > 0,
                rx.el.ul(rx.foreach(review["cards"], _card), aria_label="Suggestions"),
            ),
            role="group",
            aria_label="Review of the prompt",
            class_name="prompt-review",
        ),
    )
