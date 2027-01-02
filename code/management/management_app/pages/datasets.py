"""Datasets page at `/datasets` (v2 shell, editors and testers): made-up cases to compare with."""

from typing import Any, cast

import reflex as rx
from reflex_base.constants import MemoizationDisposition, MemoizationMode
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.attack_set import (
    attacks_button,
    attacks_subtitle,
    attacks_warning,
)
from management_app.components.case_form import FormFields, choices
from management_app.components.control_selection import Choice, segmented
from management_app.components.control_toast import toast_region
from management_app.components.controls import button, chip
from management_app.components.datasets_audio import CLIP_STYLE, clip_case, clip_field
from management_app.components.datasets_coverage import coverage_card
from management_app.components.datasets_import import import_button, import_dialog
from management_app.components.datasets_speech import (
    speech_buttons,
    speech_dialogs,
    speech_state,
)
from management_app.components.display import card, facts, page_header, section_label
from management_app.components.frame import page_content
from management_app.components.single_run import case_row, single_run_dialog
from management_app.components.states import empty_state, inline_notice
from management_app.components.table import TableColumn, TableRow, data_table
from management_app.components.time_display import time_display, zone_name
from management_app.state.case_form import CHANNELS
from management_app.state.datasets import ALL, SOURCES, USES, DatasetsState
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

_FORM = FormFields(DatasetsState, "dataset")
_MISSING_LINK = "The linked dataset doesn't exist."

# The state opens the dialogs, so Radix knows no trigger to focus again.
_RETURN_FOCUS = rx.call_function(
    """() => document.getElementById(
        document.getElementById("dataset-dialogs")?.dataset.focus
    )?.focus()"""
)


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


def _version_row(row: Any) -> TableRow:
    return TableRow(
        row["version"].to_string(),
        (
            row["version"].to(int),
            time_display(row["createdAt"].to(str)),
            row["author"].to(str),
            row["cases"].to(int),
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
            gap=f"{var('v-10')} {var('sp-10')}",
            margin_bottom=var("v-12"),
        ),
        data_table(
            "Datasets",
            [
                TableColumn("Dataset"),
                TableColumn("Source"),
                TableColumn("Cases", numeric=True),
                TableColumn("Version", numeric=True),
                TableColumn("Use"),
                TableColumn(rx.fragment("Last change · ", zone_name())),
            ],
            cast(rx.Var[list[dict[str, Any]]], DatasetsState.rows),
            empty="No dataset has this source. Choose All.",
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


def _case(case: Any, index: Any) -> rx.Component:
    turns, length = case["turns"].to(list[str]), case["clipLength"].to(str)
    return clip_case(
        case,
        rx.el.details(
            rx.el.summary(
                rx.el.strong(case["name"].to(str)),
                rx.el.span(
                    rx.cond(length != "", f" · Audio {length}", ""),
                    " · ",
                    case["turnCount"].to(str),
                    color=var("fg-subtle"),
                ),
                rx.el.div(turns[0], margin_top=var("v-6")),
                rx.el.div(
                    "Expected: ",
                    case["expectedOutcome"].to(str),
                    margin_top=var("v-6"),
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
                section_label(rx.cond(length != "", "Transcript", "Caller turns")),
                rx.el.ol(
                    rx.foreach(turns, lambda turn: rx.el.li(turn, white_space="pre-wrap")),
                    margin="0",
                    padding_inline_start=var("sp-20"),
                    list_style="decimal",
                ),
                rx.cond(
                    ~cast(Any, DatasetsState.read_only),
                    rx.el.div(
                        button(
                            "Remove case",
                            on_click=cast(Any, DatasetsState.open_removal)(index),
                            size="sm",
                            element_id=cast(str, "remove-case-" + case["key"].to(str)),
                        )
                    ),
                ),
                display="grid",
                gap=f"{var('v-10')} {var('sp-10')}",
                margin_top=var("v-10"),
            ),
            padding=f"{var('v-12')} {var('sp-12')}",
            border=f"1px solid {var('line')}",
            border_radius=var("r-6"),
            font_size=var("fs-13"),
            overflow_wrap="anywhere",
        ),
        # The cases of another dataset or version start closed.
        rx.Var.create(
            f"{DatasetsState.selected}:{cast(Any, DatasetsState.details)['version']}:{index}"
        ),
    )


def _loaded_details() -> rx.Component:
    shown = cast(Any, DatasetsState.details)
    cases = shown["cases"].to(list[dict[str, Any]])
    note = shown["audioNote"].to(str)
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(chip("Made-up data", size="sm")),
            facts(
                ("Source", shown["source"].to(str)),
                ("Used for", shown["use"].to(str)),
                ("Version", shown["version"].to(str)),
            ),
            rx.cond(
                shown["lastResult"] != "",
                facts(("Last result", shown["lastResult"].to(str))),
            ),
            rx.el.div(
                button(
                    "Versions",
                    on_click=cast(Any, DatasetsState.open_versions),
                    size="sm",
                    element_id="dataset-versions",
                )
            ),
            rx.el.div(
                rx.el.h3(
                    "Cases",
                    id="dataset-cases",
                    tab_index=-1,
                    margin="0",
                    font_size=var("fs-13"),
                    font_weight=var("fw-650"),
                ),
                rx.cond(
                    ~cast(Any, DatasetsState.read_only),
                    rx.el.div(
                        button(
                            "Add case",
                            on_click=cast(Any, DatasetsState.open_case_form),
                            size="sm",
                            element_id="add-case",
                        ),
                        speech_buttons(),
                        display="flex",
                        flex_wrap="wrap",
                        gap=f"{var('v-8')} {var('sp-8')}",
                    ),
                ),
                display="flex",
                flex_wrap="wrap",
                align_items="center",
                justify_content="space-between",
                gap=f"{var('v-8')} {var('sp-8')}",
            ),
            speech_state(),
            rx.cond(
                note != "",
                rx.el.p(note, margin="0", font_size=var("fs-13"), color=var("fg-muted")),
            ),
            rx.cond(
                cases.length() > 0,
                rx.foreach(cases, lambda case, index: case_row(case, index, _case(case, index))),
                rx.el.p("This dataset has no cases yet.", margin="0"),
            ),
            style=CLIP_STYLE,
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=f"{var('v-12')} {var('sp-12')}",
        ),
    )


def _older_notice() -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            DatasetsState.older > 0,
            rx.el.div(
                inline_notice(
                    "info",
                    f"This is version {DatasetsState.older}, not the latest one. "
                    "It can't be changed.",
                ),
                rx.el.div(
                    button(
                        "Back to latest",
                        on_click=cast(Any, DatasetsState.show_latest),
                        size="sm",
                        element_id="dataset-latest",
                    )
                ),
                display="grid",
                gap=f"{var('v-10')} {var('sp-10')}",
            ),
        ),
    )


def _details() -> rx.Component:
    shown = cast(Any, DatasetsState.details)
    loaded = shown.contains("name")
    return cast(
        rx.Component,
        rx.el.section(
            _older_notice(),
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
            style={"@media (min-width: 1181px)": {"grid_column": "2", "grid_row": "1 / span 2"}},
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=f"{var('v-14')} {var('sp-14')}",
            min_width="0",
        ),
    )


def _datasets() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(
                DatasetsState.unknown_link,
                inline_notice("warning", f"{_MISSING_LINK} Pick one from the list."),
            ),
            rx.el.div(
                _list(),
                rx.cond(DatasetsState.selected != "", _details()),
                coverage_card(),
                display="grid",
                align_items="start",
                gap=f"{var('v-14')} {var('sp-14')}",
                grid_template_columns="minmax(0, 3fr) minmax(0, 2fr)",
                grid_template_rows="auto 1fr",
                style={
                    "@media (max-width: 1180px)": {"grid_template_columns": "minmax(0, 1fr)"},
                },
            ),
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=f"{var('v-14')} {var('sp-14')}",
        ),
    )


def _notice() -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            DatasetsState.notice != "",
            rx.el.div(
                inline_notice("warning", cast(rx.Var[str], DatasetsState.notice)), role="alert"
            ),
        ),
    )


def _dialog_body(save: str, *fields: rx.Component) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            *fields,
            _notice(),
            rx.el.div(
                button("Cancel", on_click=cast(Any, DatasetsState.close_dialog)),
                button(
                    save,
                    on_click=cast(Any, DatasetsState.save)(),
                    variant="primary",
                    busy=cast(rx.Var[bool], DatasetsState.saving),
                ),
                display="flex",
                justify_content="flex-end",
                gap=f"{var('v-10')} {var('sp-10')}",
            ),
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=f"{var('v-14')} {var('sp-14')}",
            margin_top=var("v-14"),
        ),
    )


def _form_dialog(name: str, title: str, text: str, *fields: rx.Component) -> rx.Component:
    return cast(
        rx.Component,
        rx.dialog.root(
            rx.dialog.content(
                rx.dialog.title(title),
                rx.dialog.description(text),
                _dialog_body("Save", *fields),
                max_width="520px",
                # A stray click must not discard what was typed.
                on_interact_outside=rx.prevent_default,
                on_close_auto_focus=_RETURN_FOCUS,
            ),
            open=DatasetsState.dialog == name,
            on_open_change=DatasetsState.close_dialog,
        ),
    )


def _versions_dialog() -> rx.Component:
    return cast(
        rx.Component,
        rx.dialog.root(
            rx.dialog.content(
                rx.dialog.title("Versions"),
                rx.dialog.description("Choose a version to read its cases."),
                rx.el.div(
                    page_content(
                        loading=cast(rx.Var[bool], DatasetsState.versions_loading),
                        error=cast(rx.Var[str], DatasetsState.versions_error),
                        on_retry=DatasetsState.load_versions,
                        content=rx.cond(
                            cast(Any, DatasetsState.versions).length() > 0,
                            data_table(
                                "Versions",
                                [
                                    TableColumn("Version", numeric=True),
                                    TableColumn(rx.fragment("Saved · ", zone_name())),
                                    TableColumn("Author"),
                                    TableColumn("Cases", numeric=True),
                                ],
                                cast(rx.Var[list[dict[str, Any]]], DatasetsState.versions),
                                empty="No versions.",
                                render_row=_version_row,
                                selected=cast(Any, DatasetsState.details)["version"].to_string(),
                                on_select=cast(Any, DatasetsState.open_version),
                            ),
                        ),
                        card_sized=True,
                    ),
                    rx.el.div(
                        button("Close", on_click=cast(Any, DatasetsState.close_dialog)),
                        display="flex",
                        justify_content="flex-end",
                    ),
                    display="grid",
                    grid_template_columns="minmax(0, 1fr)",
                    gap=f"{var('v-14')} {var('sp-14')}",
                    margin_top=var("v-14"),
                ),
                max_width="520px",
                on_close_auto_focus=_RETURN_FOCUS,
            ),
            open=DatasetsState.dialog == "versions",
            on_open_change=DatasetsState.close_dialog,
        ),
    )


def _dialogs() -> rx.Component:
    form = cast(Any, DatasetsState.form)
    spoken = DatasetsState.clip_length != ""
    return cast(
        rx.Component,
        rx.el.div(
            _form_dialog(
                "dataset",
                "New dataset",
                "Datasets hold made-up data only. Add its cases afterwards.",
                _FORM.text("name", "Name"),
                _FORM.select("source", "Source", *choices(SOURCES)),
                _FORM.select("use", "Used for", *choices(USES)),
            ),
            _form_dialog(
                "case",
                "Add a case",
                "Use made-up text and audio only, never recorded calls or data of real people.",
                _FORM.text("name", "Name"),
                _FORM.scenario(),
                _FORM.select(
                    "channel",
                    "Channel",
                    *choices(CHANNELS),
                    fixed=rx.cond(spoken, "voice", ""),
                ),
                clip_field(_FORM.problem("clip")),
                _FORM.paragraph(
                    "turns",
                    rx.cond(spoken, "Transcript", "Caller turns"),
                    rx.cond(
                        spoken,
                        "One line for each thing the caller says.",
                        "One turn per line, in order.",
                    ),
                ),
                _FORM.paragraph("outcome", "Expected outcome"),
                _FORM.agent(),
            ),
            rx.alert_dialog.root(
                rx.alert_dialog.content(
                    rx.alert_dialog.title("Remove this case?"),
                    rx.alert_dialog.description(
                        rx.el.strong(rx.cond(form.contains("name"), form["name"], "").to(str)),
                        " is left out of the next version. Earlier versions keep it.",
                        overflow_wrap="anywhere",
                    ),
                    # An action of Radix would close the dialog before the result is known.
                    _dialog_body("Remove"),
                    max_width="450px",
                    on_close_auto_focus=_RETURN_FOCUS,
                ),
                open=DatasetsState.dialog == "remove",
                on_open_change=DatasetsState.close_dialog,
            ),
            import_dialog(_notice(), _RETURN_FOCUS),
            speech_dialogs(_FORM, _notice(), _RETURN_FOCUS),
            _versions_dialog(),
            toast_region(
                cast(rx.Var[int], DatasetsState.result_id), cast(rx.Var[str], DatasetsState.result)
            ),
            id="dataset-dialogs",
            custom_attrs={"data-focus": DatasetsState.focus_id},
        ),
    )


def datasets_content() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            _DatasetLink.create(selected=DatasetsState.selected, count=DatasetsState.count),
            page_header(
                "Datasets",
                subtitle=attacks_subtitle(
                    "Fixed sets of made-up test cases to compare versions with.",
                    DatasetsState.can_create,
                ),
                actions=[
                    attacks_button(DatasetsState, DatasetsState.can_create),
                    import_button(),
                    rx.cond(
                        DatasetsState.can_create,
                        button(
                            "New dataset",
                            on_click=cast(Any, DatasetsState.open_dataset_form),
                            variant="primary",
                            icon="i-plus",
                            element_id="new-dataset",
                        ),
                    ),
                ],
            ),
            _dialogs(),
            single_run_dialog(),
            attacks_warning(DatasetsState),
            rx.cond(
                DatasetsState.dialog == "",
                rx.el.div(_notice(), style={"&:not(:empty)": {"margin_bottom": var("v-14")}}),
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
                            rx.el.div(
                                rx.cond(
                                    DatasetsState.unknown_link,
                                    inline_notice("warning", _MISSING_LINK),
                                ),
                                empty_state(
                                    "i-dataset",
                                    "No datasets yet",
                                    rx.cond(
                                        DatasetsState.can_create,
                                        "Create the first one with New dataset.",
                                        "They appear here as soon as an editor creates one.",
                                    ),
                                ),
                                display="grid",
                                gap=f"{var('v-14')} {var('sp-14')}",
                            ),
                            _datasets(),
                        ),
                    ),
                ),
            ),
            width="100%",
        ),
    )
