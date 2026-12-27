"""The Coverage card of the Datasets page: cases per scenario and source, with the gaps marked."""

from typing import Any, cast

import reflex as rx

from management_app.components.charts import heatmap
from management_app.components.controls import chip
from management_app.components.display import card
from management_app.components.frame import page_content
from management_app.components.states import empty_state
from management_app.state.datasets import SOURCES, DatasetsState
from management_app.theme import var


def coverage_card() -> rx.Component:
    shown = cast(Any, DatasetsState.coverage)
    ready = shown.contains("scenarios")
    waiting = cast(Any, DatasetsState.coverage_loading) | (DatasetsState.coverage_error != "")
    return cast(
        rx.Component,
        rx.el.section(
            card(
                page_content(
                    loading=cast(rx.Var[bool], DatasetsState.coverage_loading),
                    error=cast(rx.Var[str], DatasetsState.coverage_error),
                    on_retry=DatasetsState.load_coverage,
                    content=rx.cond(ready, _grid(shown), rx.cond(waiting, None, _empty())),
                    card_sized=True,
                ),
                title="Coverage",
                subtext="Cases per scenario and source, in the latest versions",
                right=rx.cond(ready, chip(shown["gaps"].to(str), variant="warn", size="sm")),
            ),
            aria_label="Coverage",
            min_width="0",
            style={"@media (min-width: 1181px)": {"grid_column": "1", "grid_row": "2"}},
        ),
    )


def _grid(shown: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            heatmap(
                shown["scenarios"].to(list[str]),
                [
                    (SOURCES["synthetic"], "voice"),
                    (SOURCES["simulated_callers"], "agent"),
                    (SOURCES["chats"], "text"),
                ],
                shown["counts"].to(list[list[int]]),
                name="Cases by scenario and source",
            ),
            rx.cond(
                shown["more"].to(int) > 0,
                rx.el.p(
                    f"{shown['more'].to(int)} more with fewer or equally many gaps "
                    "aren't in the table.",
                    margin="0",
                    color=var("fg-subtle"),
                ),
            ),
            rx.el.p(
                shown["sentence"].to(str),
                margin="0",
                color=var("fg-subtle"),
                overflow_wrap="anywhere",
            ),
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=var("sp-10"),
            font_size=var("fs-12"),
        ),
    )


def _empty() -> rx.Component:
    return empty_state(
        "i-dataset", "No cases to count yet", "Cases in datasets for judges aren't counted."
    )
