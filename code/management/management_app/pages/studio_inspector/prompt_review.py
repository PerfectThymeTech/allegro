"""The AI review below the prompt field: its button, its summary and a card per suggestion."""

from typing import Any, Final, cast

import reflex as rx
from reflex.vars.object import ObjectVar

from management_app.components import chip, inline_notice
from management_app.state.prompt_review import START, SUMMARY, PromptReviewState
from management_app.theme import var

REASON: Final = "prompt-review-reason"
STATE = cast(Any, PromptReviewState)

REVIEW_CSS = f"""
.prompt-review, .prompt-review ul, .prompt-review-card {{ display: grid;
  gap: {var("v-8")} 8px; min-width: 0; }}
.prompt-review ul {{ margin: 0; padding: 0; list-style: none; }}
.prompt-review-card {{ padding: {var("v-10")} 10px; border: 1px solid {var("line")};
  border-radius: {var("r-8")}; background: {var("surface")}; font-size: {var("fs-13")}; }}
.prompt-review p, .prompt-review h4 {{ margin: 0; font-size: {var("fs-13")};
  overflow-wrap: anywhere; }}
.prompt-review-text {{ padding: {var("v-6")} 8px; border: 1px solid {var("line")};
  border-radius: {var("r-6")}; background: {var("code-bg")}; font-family: {var("mono")};
  white-space: pre-wrap; }}
"""


def _button(label: Any, about: Any = None, *, off: Any = False, **props: Any) -> rx.Component:
    """It keeps the focus while it is off, so that its reason can be read."""
    name = {} if about is None else {"aria_label": f"{label}: {about}"}
    classes = "allegro-control allegro-button allegro-button-default allegro-size-default"
    return cast(
        rx.Component,
        rx.el.button(label, type="button", aria_disabled=off, class_name=classes, **name, **props),
    )


def _card(card: ObjectVar[dict[str, Any]]) -> rx.Component:
    identifier = card["id"].to(str)
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.div(
                rx.cond(card["important"], chip("Important", variant="warn"), chip("Optional")),
                rx.cond(card["field"] == "description", chip("Handover description")),
                rx.cond(card["applied"], chip("Applied", variant="ok")),
                class_name="prompt-layer-actions",
            ),
            rx.el.h4(card["title"], id=identifier, tab_index=-1),
            rx.el.p(card["reason"]),
            rx.el.p("Passage", class_name="prompt-layer-note"),
            rx.el.p(
                rx.cond(card["passage"] != "", card["passage"], "(nothing)"),
                class_name="prompt-review-text",
            ),
            rx.el.label("New text", html_for=identifier + "-new", class_name="prompt-layer-note"),
            rx.debounce_input(
                rx.el.textarea(
                    id=identifier + "-new",
                    value=card["newText"],
                    on_change=STATE.change_new_text(identifier),
                    read_only=card["applied"],
                    placeholder="(nothing)",
                    rows=3,
                    aria_describedby=identifier + "-off",
                ),
                debounce_timeout=500,
                force_notify_on_blur=True,
            ),
            rx.el.p(card["off"], id=identifier + "-off"),
            rx.el.div(
                # One button for both, so that it keeps the focus.
                _button(
                    rx.cond(card["applied"], "Undo", "Apply"),
                    card["title"],
                    off=card["off"] != "",
                    aria_describedby=identifier + "-off",
                    on_click=STATE.take_suggestion(identifier, card["applied"]),
                ),
                _button("Dismiss", card["title"], on_click=STATE.dismiss_suggestion(identifier)),
                class_name="prompt-layer-actions",
            ),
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
            rx.cond(
                review["summary"] != "",
                rx.el.p(rx.el.strong(review["summary"]), id=SUMMARY, tab_index=-1),
            ),
            rx.cond(review["applicable"], _button("Apply all", on_click=STATE.apply_all)),
            rx.cond(
                review["applied"],
                rx.el.p("Try the changed draft in Test Lab, and check it in Quality."),
            ),
            rx.cond(
                review["cards"].length() > 0,
                rx.el.ul(rx.foreach(review["cards"], _card), aria_label="Suggestions"),
            ),
            role="group",
            aria_label="Review of the prompt",
            class_name="prompt-review",
        ),
    )
