"""One review dialog for the two personal draft slots in the synthetic shell."""

from typing import cast

import reflex as rx
from reflex.event import EventHandler
from reflex.vars.object import ObjectVar

from management_app.state.drafts import DraftState
from management_app.theme import var

CSS = f"""
.caller-topbar:not(:has(#draft-pill)) .caller-separator {{ display: none; }}
#draft-pill, #draft-action {{ min-height: 32px; white-space: nowrap; cursor: pointer;
  border-radius: {var("r-6")}; padding-inline: 10px; font-size: {var("fs-13")}; }}
#draft-pill {{ border-radius: {var("r-pill")}; }}
#draft-action {{ gap: 0; display: inline-block; }}
.draft-choice[aria-pressed=true] {{ outline: 2px solid {var("focus")}; }}
@media (max-width: 940px) {{
  .draft-long {{ display: none; }}
}}
@media (max-width: 600px) {{
  .caller-topbar:has(#draft-pill) .caller-breadcrumb,
  .caller-topbar:has(#draft-pill) .caller-separator {{ display: none; }}
  .caller-shell .caller-topbar:has(#draft-pill) {{ gap: 4px; padding: 0 6px 0 4px;
    flex-wrap: wrap; }}
  #draft-pill, #draft-action {{ padding-inline: 5px; }}
}}
"""


def triggers(page: str) -> tuple[rx.Component, rx.Component]:
    def trigger(
        opener: str,
        label: rx.Var[str] | str,
        short: rx.Var[str] | str,
        suffix: rx.Var[str] | str,
        style: str,
    ) -> rx.Component:
        return cast(
            rx.Component,
            rx.cond(
                DraftState.revision != "",
                rx.el.button(
                    short,
                    rx.el.span(suffix, class_name="draft-long"),
                    aria_label=label,
                    aria_haspopup="dialog",
                    id="draft-" + opener,
                    class_name=style,
                    on_click=cast(EventHandler, DraftState.review)(page, opener),
                ),
            ),
        )

    revision = "Draft " + DraftState.revision
    return (
        trigger(
            "pill",
            revision + DraftState.count_label,
            revision,
            DraftState.count_label,
            "allegro-family-draft",
        ),
        trigger(
            "action",
            "Review and publish",
            "Review",
            " and publish",
            "caller-button caller-button-primary",
        ),
    )


def _conflict(row: ObjectVar[dict[str, str]]) -> rx.Component:
    def option(side: str) -> rx.Component:
        chosen = row["choice"] == side
        return cast(
            rx.Component,
            rx.box(
                rx.text(side.capitalize() + ": " + row[side], white_space="pre-wrap"),
                rx.button(
                    rx.cond(chosen, "✓ ", ""),
                    "Use " + side,
                    aria_pressed=chosen,
                    variant="soft",
                    class_name="draft-choice",
                    on_click=cast(EventHandler, DraftState.choose)(row["key"], side),
                ),
            ),
        )

    return cast(
        rx.Component,
        rx.vstack(
            rx.text(row["key"], weight="bold"),
            option("mine"),
            option("live"),
            role="group",
            aria_label=row["key"],
            align="start",
        ),
    )


def _change(row: ObjectVar[dict[str, str]]) -> rx.Component:
    return cast(rx.Component, rx.box(rx.text(row["label"]), rx.text(row["byline"], size="1")))


def review_panel(page: str) -> rx.Component:
    state = DraftState
    return cast(
        rx.Component,
        rx.fragment(
            rx.el.style(CSS),
            rx.el.div(
                rx.cond(
                    state.revision != "",
                    rx.el.span(
                        "Draft " + state.revision + state.count_label, class_name="rx-sr-only"
                    ),
                ),
                rx.el.h2(
                    state.result,
                    id="draft-result",
                    data_testid="draft-result",
                    tab_index=-1,
                    font_size=var("fs-13"),
                ),
                role="status",
                on_mount=state.refresh if page not in ("channels", "studio") else None,
            ),
            rx.dialog.root(
                rx.dialog.content(
                    rx.dialog.title("Review and publish"),
                    rx.dialog.description(
                        "Provisional draft " + state.revision + state.count_label
                    ),
                    rx.vstack(
                        rx.foreach(state.markers, _change),
                        rx.el.div(
                            rx.foreach(state.warnings, lambda text: rx.text(text)), role="status"
                        ),
                        rx.el.div(
                            rx.foreach(state.blockers, lambda text: rx.text(text)), role="alert"
                        ),
                        rx.cond(
                            state.outdated,
                            rx.fragment(
                                rx.text(
                                    "Update required. Independent edits merge automatically.",
                                    role="status",
                                ),
                                rx.foreach(state.conflicts, _conflict),
                            ),
                        ),
                        rx.cond(
                            state.confirmations,
                            rx.checkbox(
                                "Confirm changes to voice instructions or platform rules: "
                                + state.confirmations,
                                checked=state.confirmed,
                                on_change=state.confirm,
                            ),
                        ),
                        rx.hstack(
                            rx.dialog.close(rx.button("Cancel", variant="soft")),
                            rx.button(
                                rx.cond(state.outdated, "Update draft", "Publish draft"),
                                on_click=state.apply_review,
                                disabled=~state.ready,
                            ),
                            wrap="wrap",
                        ),
                        align="start",
                        margin_top="12px",
                    ),
                    max_width="520px",
                    overflow_wrap="anywhere",
                    on_close_auto_focus=state.restore_focus,
                ),
                open=state.reviewing,
                on_open_change=state.close_review,
            ),
        ),
    )
