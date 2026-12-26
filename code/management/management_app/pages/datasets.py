"""Datasets page at `/datasets` (v2 shell, editors and testers): made-up cases to compare with."""

from typing import Any, cast

import reflex as rx
from reflex_base.constants import MemoizationDisposition, MemoizationMode
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.control_selection import Choice, segmented
from management_app.components.controls import chip
from management_app.components.display import card, facts, page_header, section_label
from management_app.components.frame import page_content
from management_app.components.states import empty_state, inline_notice
from management_app.components.table import TableColumn, TableRow, data_table
from management_app.components.time_display import time_display
from management_app.state.datasets import ALL, SOURCES, DatasetsState
from management_app.theme import var

# Sign-in returns to `/datasets` without its query, so this tab remembers the linked ID until
# the signed-in page is shown. It runs before the router reads the address.
_LINK_CODE = r"""
const CALLER_DATASET_LINK = "caller-linked-dataset";
function callerShowDataset(id) {
    const address = new URL(window.location.href);
    address.searchParams.set("dataset", id);
    window.history.replaceState(window.history.state, "", address);
}
if (typeof window !== "undefined" && /^\/datasets\/?$/.test(window.location.pathname)) {
    try {
        const linked = new URLSearchParams(window.location.search).get("dataset");
        const remembered = window.sessionStorage.getItem(CALLER_DATASET_LINK);
        if (/^dataset-[0-9a-f]{32}$/.test(linked ?? "")) {
            window.sessionStorage.setItem(CALLER_DATASET_LINK, linked);
        } else if (linked === null && remembered) {
            callerShowDataset(remembered);
        }
    } catch (error) {}
}
function CallerDatasetLink({selected, count}) {
    useEffect(() => {
        try { window.sessionStorage.removeItem(CALLER_DATASET_LINK); } catch (error) {}
    }, []);
    useEffect(() => { if (selected) callerShowDataset(selected); }, [selected]);
    useEffect(() => { if (count >= 0) callerLoadSession(); }, [count]);
    return null;
}
"""


class _DatasetLink(rx.Component):
    """Keep the address and the count in the navigation in step with the page."""

    # It uses the frame's callerLoadSession, so it has to stay in the page's own module.
    _memoization_mode = MemoizationMode(disposition=MemoizationDisposition.NEVER)
    tag = "CallerDatasetLink"
    selected: rx.Var[str]
    count: rx.Var[int]

    def add_imports(self) -> ImportDict:
        return {"react": [ImportVar(tag="useEffect")]}

    def add_custom_code(self) -> list[str]:
        return [_LINK_CODE]


def _row(row: Any) -> TableRow:
    return TableRow(
        row["id"].to(str),
        (
            row["name"].to(str),
            row["sourceLabel"].to(str),
            row["cases"].to(int),
            row["version"].to(int),
            row["use"].to(str),
            time_display(row["changedAt"].to(str), mode="date"),
        ),
    )


def _list() -> rx.Component:
    return card(
        rx.el.div(
            segmented(
                "Source",
                [Choice(ALL, "All"), *(Choice(key, label) for key, label in SOURCES.items())],
                cast(rx.Var[str], DatasetsState.source),
                on_change=cast(Any, DatasetsState.choose_source),
            ),
            rx.el.span(
                DatasetsState.total,
                role="status",
                font_size=var("fs-12"),
                color=var("fg-subtle"),
            ),
            display="flex",
            flex_wrap="wrap",
            align_items="center",
            justify_content="space-between",
            gap=var("sp-10"),
            margin_bottom=var("sp-12"),
        ),
        data_table(
            "Datasets",
            [
                TableColumn("Dataset"),
                TableColumn("Source"),
                TableColumn("Cases", numeric=True),
                TableColumn("Version", numeric=True),
                TableColumn("Use"),
                TableColumn("Last change"),
            ],
            cast(rx.Var[list[dict[str, Any]]], DatasetsState.rows),
            empty="No dataset has this source.",
            render_row=_row,
            selected=cast(rx.Var[str], DatasetsState.selected),
            on_select=cast(Any, DatasetsState.select),
        ),
    )


def _agent(case: Any) -> rx.Component:
    agent = case["expectedAgent"].to(str)
    return cast(
        rx.Component,
        rx.el.span(
            rx.cond(agent != "", agent, "Any agent"),
            rx.cond(
                case["agentMissing"].to(bool),
                rx.el.span(" · Not in the live revision", color=var("fg-subtle")),
            ),
        ),
    )


def _case(case: Any) -> rx.Component:
    turns = case["turns"].to(list[str])
    return cast(
        rx.Component,
        rx.el.details(
            rx.el.summary(
                rx.el.strong(case["name"].to(str)),
                rx.el.span(" · ", case["turnCount"].to(str), color=var("fg-subtle")),
                rx.el.div(turns[0], margin_top=var("sp-6")),
                rx.el.div(
                    "Expected: ",
                    case["expectedOutcome"].to(str),
                    margin_top=var("sp-6"),
                    color=var("fg-muted"),
                ),
                cursor="pointer",
            ),
            rx.el.div(
                facts(
                    ("Scenario", case["scenario"].to(str)),
                    ("Channel", case["channel"].to(str)),
                    ("Expected agent", _agent(case)),
                ),
                section_label("Caller turns"),
                rx.el.ol(
                    rx.foreach(turns, lambda turn: rx.el.li(turn, white_space="pre-wrap")),
                    margin="0",
                    padding_inline_start=var("sp-20"),
                    list_style="decimal",
                ),
                display="grid",
                gap=var("sp-10"),
                margin_top=var("sp-10"),
            ),
            # Another dataset's case starts closed.
            key=cast(Any, DatasetsState.selected).to(str) + ":" + case["key"].to(str),
            padding=var("sp-12"),
            border=f"1px solid {var('line')}",
            border_radius=var("r-6"),
            font_size=var("fs-13"),
            overflow_wrap="anywhere",
        ),
    )


def _loaded_details() -> rx.Component:
    shown = cast(Any, DatasetsState.details)
    cases = shown["cases"].to(list[dict[str, Any]])
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(chip("Made-up data", size="sm")),
            facts(
                ("Source", shown["source"].to(str)),
                ("Used for", shown["use"].to(str)),
                ("Version", shown["version"].to(str)),
            ),
            section_label("Cases"),
            rx.cond(
                cases.length() > 0,
                rx.foreach(cases, _case),
                rx.el.p("This dataset has no cases yet.", margin="0"),
            ),
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=var("sp-12"),
        ),
    )


def _details() -> rx.Component:
    shown = cast(Any, DatasetsState.details)
    loaded = shown.contains("name")
    return cast(
        rx.Component,
        rx.el.section(
            card(
                page_content(
                    loading=cast(rx.Var[bool], DatasetsState.detail_loading),
                    error=cast(rx.Var[str], DatasetsState.detail_error),
                    on_retry=DatasetsState.load_details,
                    content=rx.cond(loaded, _loaded_details()),
                    card_sized=True,
                ),
                title=rx.cond(loaded, shown["name"].to(str), "Dataset"),
            ),
            aria_label="Dataset details",
            min_width="0",
        ),
    )


def _datasets() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(
                DatasetsState.unknown_link,
                inline_notice(
                    "warning", "The linked dataset doesn't exist. Pick one from the list."
                ),
            ),
            rx.el.div(
                _list(),
                rx.cond(DatasetsState.selected != "", _details()),
                display="grid",
                align_items="start",
                gap=var("sp-14"),
                grid_template_columns="minmax(0, 3fr) minmax(0, 2fr)",
                style={
                    "@media (max-width: 1180px)": {"grid_template_columns": "minmax(0, 1fr)"},
                },
            ),
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=var("sp-14"),
        ),
    )


def datasets_content() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            _DatasetLink.create(selected=DatasetsState.selected, count=DatasetsState.count),
            page_header(
                "Datasets", subtitle="Fixed sets of made-up test cases to compare versions with."
            ),
            page_content(
                loading=cast(rx.Var[bool], DatasetsState.loading),
                error=cast(rx.Var[str], DatasetsState.error),
                on_retry=DatasetsState.load,
                content=rx.cond(
                    DatasetsState.loading | (DatasetsState.error != ""),
                    rx.fragment(),
                    rx.cond(
                        ~cast(Any, DatasetsState.available),
                        empty_state(
                            "i-dataset",
                            "Datasets aren't set up here",
                            "Ask an administrator to set up the evaluation storage.",
                        ),
                        rx.cond(
                            DatasetsState.count == 0,
                            empty_state(
                                "i-dataset",
                                "No datasets yet",
                                "They appear here as soon as an editor creates one.",
                            ),
                            _datasets(),
                        ),
                    ),
                ),
            ),
            width="100%",
        ),
    )
