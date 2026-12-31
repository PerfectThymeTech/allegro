"""The two personal draft slots of the synthetic shell. Both open the draft on Releases."""

from typing import cast

import reflex as rx
from reflex.event import EventHandler

from management_app.state.drafts import DraftState
from management_app.theme import var

CSS = f"""
.caller-topbar:not(:has(#draft-pill)) .caller-separator {{ display: none; }}
#draft-pill, #draft-action {{ min-height: 32px; white-space: nowrap; cursor: pointer;
  border-radius: {var("r-6")}; padding-inline: 10px; font-size: {var("fs-13")}; }}
#draft-pill {{ border-radius: {var("r-pill")}; }}
#draft-action {{ gap: 0; display: inline-block; }}
@media (max-width: 940px) {{
  .draft-long {{ display: none; }}
}}
@media (max-width: 600px) {{
  .caller-topbar:has(#draft-pill) .caller-breadcrumb,
  .caller-topbar:has(#draft-pill) .caller-separator {{ display: none; }}
  .caller-shell .caller-topbar:has(#draft-pill) {{ gap: {var("v-4")} 4px; padding: 0 6px 0 4px;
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
                    id="draft-" + opener,
                    class_name=style,
                    on_click=cast(EventHandler, DraftState.open_review)(page),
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


def draft_status(page: str) -> rx.Component:
    state = DraftState
    return cast(
        rx.Component,
        rx.fragment(
            rx.el.style(CSS),
            rx.el.div(
                rx.cond(
                    state.revision != "",
                    rx.el.span(
                        "Draft " + state.revision + state.count_label, class_name="allegro-sr-only"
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
        ),
    )
