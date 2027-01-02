"""One draft against live: steps, changes, lines and history, for the Releases page."""

from typing import Any, cast

import reflex as rx

from management_app.components.changes import change_row, line_comparison
from management_app.components.controls import button
from management_app.components.display import card, row_group, section_label
from management_app.components.frame import page_content
from management_app.components.states import error_state, inline_notice
from management_app.components.time_display import time_display, zone_name
from management_app.state.draft_review import DRAFT, LOAD, STATUS, DraftReviewState
from management_app.state.release_card import ReleaseCardState
from management_app.state.releases import ReleasesState
from management_app.theme import var

STEPS = (
    ("Changes", "Read each change below."),
    (
        "Validation",
        rx.cond(
            DraftReviewState.own,
            "See Ready to publish? on this page.",
            "Only the author can check this draft.",
        ),
    ),
    (
        "Quality",
        rx.cond(
            DraftReviewState.own,
            rx.cond(
                cast(Any, ReleaseCardState.quality)["state"] != "",
                "See Ready to publish? on this page.",
                "Not available yet.",
            ),
            "Only the author can check this draft.",
        ),
    ),
    ("Approval", cast(Any, DraftReviewState.approval)["title"].to(str)),
    (
        "Publish",
        rx.cond(
            DraftReviewState.own,
            "Use Ready to publish? on this page.",
            "Only the author can publish this draft.",
        ),
    ),
)


def _discard(label: str, target: Any, question: str) -> rx.Component:
    return cast(
        rx.Component,
        rx.alert_dialog.root(
            rx.alert_dialog.trigger(
                rx.button(
                    label,
                    variant="outline",
                    radius="large",
                    size="2",
                    font_size=var("fs-12-5"),
                    font_weight=var("fw-600"),
                    disabled=DraftReviewState.busy,
                )
            ),
            rx.alert_dialog.content(
                rx.alert_dialog.title(f"{label}?"),
                rx.alert_dialog.description(question),
                rx.flex(
                    rx.alert_dialog.cancel(rx.button("Cancel", variant="soft")),
                    rx.alert_dialog.action(
                        rx.button(
                            "Confirm discard",
                            on_click=cast(Any, DraftReviewState.discard)(target),
                        )
                    ),
                    justify="end",
                    gap=f"{var('v-10')} 10px",
                    margin_top=var("v-20"),
                ),
            ),
        ),
    )


def _steps() -> rx.Component:
    def step(number: int, name: str, state: Any) -> rx.Component:
        return cast(
            rx.Component,
            rx.el.li(
                rx.el.strong(f"{number}. {name}", display="block", font_weight=var("fw-650")),
                rx.el.span(state, color=var("fg-muted")),
                font_size=var("fs-12"),
                line_height="1.5",
                padding=f"{var('v-9')} 10px",
                background=var("surface-2"),
                border=f"1px solid {var('line')}",
                border_radius=var("r-10"),
                overflow_wrap="anywhere",
            ),
        )

    return cast(
        rx.Component,
        rx.el.ol(
            *(step(number, name, state) for number, (name, state) in enumerate(STEPS, 1)),
            role="list",
            aria_label="Steps",
            display="grid",
            grid_template_columns="repeat(auto-fit, minmax(min(110px, 100%), 1fr))",
            gap=f"{var('v-8')} {var('sp-8')}",
            list_style="none",
            padding="0",
            margin="0",
        ),
    )


def _change(change: Any) -> rx.Component:
    return change_row(
        change,
        key=change["key"].to(str),
        selected=DraftReviewState.selected_change,
        on_select=DraftReviewState.select_change,
    )


def _changes() -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            cast(Any, DraftReviewState.changes).length() > 0,
            rx.fragment(
                section_label(f"Changes against live {DraftReviewState.live}"),
                rx.el.div(
                    row_group("Draft changes", rx.foreach(DraftReviewState.changes, _change)),
                    # Wrap a row's details, so that a marked item stays readable when narrow.
                    style={"& button > span > span": {"white_space": "normal"}},
                ),
                section_label("Lines"),
                line_comparison("Draft lines", DraftReviewState.lines),
                rx.cond(
                    DraftReviewState.own,
                    rx.el.div(
                        _discard(
                            "Discard this change",
                            DraftReviewState.selected_change,
                            "This item goes back to the revision that the draft is based on. "
                            "Live stays unchanged.",
                        )
                    ),
                ),
            ),
            rx.el.p("Nothing in this draft differs from live.", margin="0"),
        ),
    )


def _entry(entry: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.span(entry["action"].to(str)),
            rx.el.span(time_display(entry["at"].to(str)), color=var("fg-muted")),
            display="flex",
            flex_wrap="wrap",
            gap=f"{var('v-8')} {var('sp-8')}",
            justify_content="space-between",
            font_size=var("fs-13"),
        ),
    )


def _history() -> rx.Component:
    return cast(
        rx.Component,
        rx.fragment(
            section_label("History"),
            row_group(
                "Draft history", rx.foreach(DraftReviewState.history, _entry), variant="divided"
            ),
            rx.cond(
                DraftReviewState.history_error != "",
                error_state(
                    cast(rx.Var[str], DraftReviewState.history_error),
                    on_retry=DraftReviewState.show_more,
                ),
                rx.cond(
                    DraftReviewState.more,
                    rx.el.div(
                        button(
                            "Show more",
                            on_click=cast(Any, DraftReviewState.show_more),
                            size="sm",
                            busy=cast(rx.Var[bool], DraftReviewState.busy),
                        )
                    ),
                ),
            ),
        ),
    )


def _notice(message: Any) -> rx.Component:
    return cast(rx.Component, rx.cond(message != "", inline_notice("warning", message)))


def load_button(label: str, content: Any, shown: Any, on_click: Any) -> rx.Component:
    """Load an earlier revision or a file, with the question before it replaces a draft."""
    return cast(
        rx.Component,
        rx.cond(
            shown,
            rx.fragment(
                button(
                    label,
                    on_click=on_click,
                    size="sm",
                    busy=cast(rx.Var[bool], DraftReviewState.busy),
                    element_id=LOAD,
                ),
                rx.alert_dialog.root(
                    rx.alert_dialog.content(
                        rx.alert_dialog.title("Replace your draft?"),
                        rx.alert_dialog.description(
                            "Your current draft is replaced with the content of "
                            f"{content} and can't be brought "
                            "back. Live stays unchanged."
                        ),
                        rx.flex(
                            rx.alert_dialog.cancel(rx.button("Cancel", variant="soft")),
                            rx.alert_dialog.action(
                                rx.button(
                                    "Replace draft",
                                    on_click=cast(Any, DraftReviewState.confirm_load),
                                )
                            ),
                            justify="end",
                            gap=f"{var('v-10')} 10px",
                            margin_top=var("v-20"),
                        ),
                        # The state opens the dialog, so Radix knows no trigger to focus again.
                        on_close_auto_focus=rx.call_function(
                            f"() => document.getElementById('{LOAD}')?.focus()"
                        ),
                    ),
                    open=DraftReviewState.asking,
                    on_open_change=DraftReviewState.cancel_load,
                ),
            ),
        ),
    )


def load_revision() -> rx.Component:
    return load_button(
        "Load into my draft",
        f"R{ReleasesState.revision['number'].to(int)}",
        ~ReleasesState.revision["live"].to(bool),
        cast(Any, DraftReviewState.ask_load)(ReleasesState.selected),
    )


def revision_result() -> rx.Component:
    """On a revision's card: why it wasn't loaded, or what became of the user's draft."""
    return cast(
        rx.Component,
        rx.el.p(
            rx.cond(
                DraftReviewState.refused == ReleasesState.selected, DraftReviewState.refusal, ""
            ),
            rx.cond(
                (DraftReviewState.discarded != "")
                & (DraftReviewState.discarded == ReleasesState.selected),
                "Draft discarded.",
                "",
            ),
            rx.cond(
                (DraftReviewState.published != "")
                & (DraftReviewState.published == ReleasesState.selected),
                DraftReviewState.outcome,
                "",
            ),
            # The draft's card has the same id: only one of the two cards is on the page.
            id=STATUS,
            role="status",
            tab_index=-1,
            margin="0",
            overflow_wrap="anywhere",
            style={"&:not(:empty)": {"margin_bottom": var("v-14")}},
        ),
    )


def draft_card() -> rx.Component:
    draft = cast(Any, DraftReviewState.draft)
    # Not from `draft`: a missing key is undefined in the browser, which isn't "".
    is_open = DraftReviewState.live != ""
    return cast(
        rx.Component,
        rx.el.section(
            card(
                rx.el.p(
                    DraftReviewState.ended,
                    rx.cond(
                        (DraftReviewState.ended != "") & (DraftReviewState.status != ""), " ", ""
                    ),
                    DraftReviewState.status,
                    id=STATUS,
                    role="status",
                    tab_index=-1,
                    margin="0",
                    style={"&:not(:empty)": {"margin_bottom": var("v-14")}},
                ),
                rx.cond(
                    DraftReviewState.ended != "",
                    rx.cond(
                        DraftReviewState.unread != "",
                        error_state(
                            cast(rx.Var[str], DraftReviewState.unread),
                            on_retry=DraftReviewState.select_live,
                        ),
                        button(
                            "Show live revision", on_click=cast(Any, DraftReviewState.show_live)
                        ),
                    ),
                ),
                page_content(
                    loading=cast(rx.Var[bool], DraftReviewState.loading),
                    error=cast(rx.Var[str], DraftReviewState.detail_error),
                    on_retry=DraftReviewState.refresh,
                    content=rx.cond(
                        is_open,
                        rx.fragment(
                            rx.el.div(
                                _notice(DraftReviewState.moved),
                                _notice(DraftReviewState.overlap),
                                role="status",
                                display="grid",
                                grid_template_columns="minmax(0, 1fr)",
                                gap=f"{var('v-10')} {var('sp-10')}",
                                style={"&:not(:empty)": {"margin_bottom": var("v-10")}},
                            ),
                            rx.el.div(
                                _steps(),
                                _changes(),
                                _history(),
                                display="grid",
                                grid_template_columns="minmax(0, 1fr)",
                                gap=f"{var('v-10')} {var('sp-10')}",
                            ),
                        ),
                    ),
                    card_sized=True,
                ),
                title=rx.cond(DraftReviewState.own, "My draft", "Colleague's draft"),
                subtext=rx.cond(
                    is_open,
                    rx.el.span(
                        draft["author"].to(str),
                        rx.cond(DraftReviewState.own, "", " · read-only"),
                        " · times in ",
                        zone_name(),
                        " · saved ",
                        time_display(draft["savedAt"].to(str)),
                    ),
                ),
                right=rx.el.div(
                    button(
                        "Refresh",
                        on_click=cast(Any, DraftReviewState.refresh),
                        size="sm",
                        busy=cast(rx.Var[bool], DraftReviewState.busy),
                    ),
                    rx.cond(
                        is_open & cast(rx.Var[bool], DraftReviewState.own),
                        _discard(
                            "Discard whole draft",
                            "all",
                            "Every saved change in this draft is removed. Live stays unchanged.",
                        ),
                    ),
                    display="flex",
                    flex_wrap="wrap",
                    justify_content="flex-end",
                    align_items="center",
                    gap=f"{var('v-8')} {var('sp-8')}",
                ),
            ),
            id=DRAFT,
            tab_index=-1,
            aria_label="Draft details",
            min_width="0",
        ),
    )
