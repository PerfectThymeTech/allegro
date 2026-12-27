"""The Coverage card of the Datasets page, and the scenario field that suggests its names."""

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
    gaps = shown["gaps"].to(str)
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
                right=rx.cond(gaps, chip(gaps, variant="warn", size="sm")),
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
            gap=f"{var('v-10')} {var('sp-10')}",
            font_size=var("fs-12"),
        ),
    )


def _empty() -> rx.Component:
    return empty_state(
        "i-dataset", "No cases to count yet", "Cases in datasets for judges aren't counted."
    )


def scenario_field(problem: rx.Var[str]) -> rx.Component:
    """A text field that suggests the known scenarios and also accepts a new one."""
    form = cast(Any, DatasetsState.form)
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(
                rx.el.label("Scenario", html_for="dataset-scenario"),
                class_name="allegro-label-row",
            ),
            # The browser keeps the text, so an answer never replaces newer typing.
            rx.el.input(
                id="dataset-scenario",
                list="dataset-scenarios",
                default_value=rx.cond(form.contains("scenario"), form["scenario"], "").to(str),
                on_change=cast(Any, DatasetsState.fill_in)("scenario"),
                read_only=DatasetsState.unclear,
                auto_complete="off",
                aria_invalid=problem != "",
                aria_describedby="dataset-scenario-problem",
                class_name="allegro-control allegro-editor allegro-input",
            ),
            rx.el.datalist(
                rx.foreach(
                    DatasetsState.scenario_suggestions, lambda name: rx.el.option(value=name)
                ),
                id="dataset-scenarios",
            ),
            rx.el.span(problem, id="dataset-scenario-problem", class_name="allegro-error"),
            class_name="allegro-field",
        ),
    )
