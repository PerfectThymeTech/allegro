"""Quality page at `/quality` (v2 shell): is the draft or live version good enough to publish?"""

from typing import cast

import reflex as rx

from management_app.components.display import page_header
from management_app.components.frame import page_content
from management_app.components.quality import quality_board
from management_app.components.states import empty_state
from management_app.state.quality import QualityState


def quality_content() -> rx.Component:
    missing = empty_state(
        "i-quality",
        "Quality isn't set up here",
        "This environment has no storage for test runs. Ask the people who run it.",
    )
    return cast(
        rx.Component,
        rx.el.div(
            page_header(
                "Quality",
                subtitle="Run all test cases and simulated callers and see if they pass the gate.",
            ),
            page_content(
                loading=cast(rx.Var[bool], QualityState.loading),
                error=cast(rx.Var[str], QualityState.error),
                on_retry=QualityState.load,
                content=cast(
                    rx.Component,
                    rx.cond(
                        QualityState.status == "missing",
                        missing,
                        rx.cond(QualityState.has_overview, quality_board()),
                    ),
                ),
            ),
            width="100%",
        ),
    )
