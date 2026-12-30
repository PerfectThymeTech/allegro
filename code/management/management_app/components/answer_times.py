"""The time to the answer on a page: of one call, and of both groups of a run."""

from typing import Any, cast

import reflex as rx

from management_app.components.caller_try import NOTE, STACK
from management_app.components.controls import button
from management_app.components.display import facts
from management_app.components.table import TableColumn, TableRow, data_table
from management_app.theme import var

_NAME = "Time to the answer"
_EXPLAINED = (
    "From the end of the caller's words to the first word of the real answer. A remark such as "
    "“One moment” doesn't end this time."
)
_HALF, _MOST, _COUNT = "Half within", "90 % within", "Answers"
_WIDE = {"@media (max-width: 640px)": {"display": "none"}}
_NARROW = {"@media (min-width: 641px)": {"display": "none"}}


def _value(row: Any, name: str) -> rx.Component:
    """A time, and below it in words how it differs from the run before."""
    change = row[f"{name}_change"].to(str)
    return cast(
        rx.Component,
        rx.fragment(
            row[name].to(str),
            rx.cond(change != "", rx.el.div(change, style=NOTE, white_space="normal")),
        ),
    )


def _row(row: Any) -> TableRow:
    name, count = row["name"].to(str), row["count"].to(str)
    return TableRow(row["listed"].to(str), [name, _value(row, "half"), _value(row, "most"), count])


def _entry(row: Any) -> rx.Component:
    """The same row for a narrow page."""
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.strong(row["name"].to(str)),
            facts(
                (_HALF, _value(row, "half")),
                (_MOST, _value(row, "most")),
                (_COUNT, row["count"].to(str)),
            ),
            key=row["listed"].to(str),
        ),
    )


def _slowest(state: Any, row: Any) -> rx.Component:
    position, listed = row["position"].to(str), row["listed"].to(str)
    return cast(
        rx.Component,
        rx.cond(
            row["slowest"],
            rx.el.div(
                rx.el.p(row["slowest"].to(str), margin="0", overflow_wrap="anywhere"),
                button(
                    "Open conversation",
                    size="sm",
                    accessible_name=f"Open conversation with {row['caller'].to(str)}, slowest "
                    f"{row['group'].to(str)}",
                    on_click=state.open_conversation(position, listed),
                    element_id=f"run-{listed}-{position}",
                ),
                key=listed,
                style=STACK,
                justify_items="start",
            ),
        ),
    )


def _slowest_of(state: Any, *, missed: bool) -> rx.Component:
    """The links of the groups that missed a limit, or of the other ones."""
    return cast(
        rx.Component,
        rx.foreach(
            state.answer_rows,
            lambda row: rx.cond(
                row["missed"] if missed else ~row["missed"].bool(), _slowest(state, row)
            ),
        ),
    )


def run_answers(state: Any) -> rx.Component:
    """Whether the run keeps its limits, and its times below. A run without calls has nothing."""
    verdict = state.answers_verdict
    columns = [TableColumn("Answers of a call")]
    columns += [TableColumn(name, numeric=True) for name in (_HALF, _MOST, _COUNT)]
    plain = {**STACK, "margin": "0", "padding": "0", "list_style": "none"}
    table = data_table(_NAME, columns, state.answer_rows, empty="", render_row=_row)
    measured = rx.fragment(
        rx.el.div(table, style=_WIDE),
        rx.el.ul(
            rx.foreach(state.answer_rows, _entry), aria_label=_NAME, style={**plain, **_NARROW}
        ),
        rx.el.p(state.answers_compared, style=NOTE),
        _slowest_of(state, missed=False),
        rx.foreach(state.answer_notes, lambda note: rx.el.p(note, style=NOTE)),
    )
    return cast(
        rx.Component,
        rx.cond(
            state.answers_state,
            rx.el.section(
                rx.el.h3(_NAME, margin="0", font_size=var("fs-13")),
                rx.el.p(verdict["text"].to(str), margin="0", overflow_wrap="anywhere"),
                _slowest_of(state, missed=True),
                rx.cond(state.answers_state == "measured", measured),
                rx.cond(
                    verdict["rule"],
                    rx.el.p("Limits of this run: ", verdict["rule"].to(str), style=NOTE),
                ),
                rx.el.p(_EXPLAINED, style=NOTE),
                aria_label=_NAME,
                style=STACK,
                justify_items="stretch",
                min_width="0",
            ),
        ),
    )
