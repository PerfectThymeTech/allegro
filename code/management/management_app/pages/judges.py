"""Judges page at `/judges` (v2 shell): what scores a test conversation, and the editor for it."""

from typing import Any, cast

import reflex as rx
from reflex_base.constants.compiler import MemoizationDisposition, MemoizationMode

from management_app.components.controls import chip
from management_app.components.display import (
    card,
    facts,
    page_header,
    row_group,
    section_label,
    selectable_row,
)
from management_app.components.frame import SessionProbe, page_content
from management_app.components.states import empty_state, inline_notice
from management_app.state.judges import JudgesState
from management_app.theme import var

SCORE_NOTE = "On the 1 to 5 scale, a score of 4 or more counts as passed."


class _CountProbe(SessionProbe):
    """Reads the session again, without a page view, when the number of judges changes."""

    # Its own module would have another callerSessionStore than the navigation.
    _memoization_mode = MemoizationMode(disposition=MemoizationDisposition.NEVER)


def _effect(gate: rx.Var[bool]) -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(gate, chip("Gate", variant="gating", size="sm"), chip("Advisory", size="sm")),
    )


def _row(judge: Any) -> rx.Component:
    return selectable_row(
        "i-judge",
        judge["name"].to(str),
        rx.el.span(
            judge["typeLabel"].to(str),
            _effect(judge["gate"].to(bool)),
            display="inline-flex",
            flex_wrap="wrap",
            align_items="center",
            gap=var("sp-8"),
        ),
        key=judge["id"].to(str),
        selected=JudgesState.selected,
        on_select=JudgesState.select,
    )


def _list() -> rx.Component:
    return card(
        row_group("Judges", rx.foreach(JudgesState.rows, _row)),
        title="All judges",
        subtext=cast(rx.Var[str], JudgesState.gating),
    )


def _reading() -> rx.Component:
    judge, texts = cast(Any, JudgesState.saved), cast(Any, JudgesState.texts)
    asks_a_model = judge["type"].to(str) == "model"
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(
                asks_a_model,
                rx.el.div(
                    section_label("Instructions"),
                    rx.el.p(judge["rubric"].to(str), margin="0", white_space="pre-wrap"),
                ),
                rx.el.div(section_label("Rule"), rx.el.p(texts["rule"].to(str), margin="0")),
            ),
            rx.cond(
                asks_a_model,
                facts(
                    ("Model", judge["model"].to(str)),
                    ("Scale", texts["scale"].to(str)),
                    ("Reads", texts["reads"].to(str)),
                    ("Applies to", texts["appliesTo"].to(str)),
                    ("Channels", texts["channels"].to(str)),
                ),
                facts(
                    ("Reads", texts["reads"].to(str)),
                    ("Applies to", texts["appliesTo"].to(str)),
                    ("Channels", texts["channels"].to(str)),
                ),
            ),
            rx.cond(judge["scale"].to(str) == "one_to_five", rx.el.p(SCORE_NOTE, margin="0")),
            rx.el.div(section_label("Release gate"), rx.el.p(texts["gate"].to(str), margin="0")),
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=var("sp-14"),
        ),
    )


def _detail() -> rx.Component:
    judge, texts = cast(Any, JudgesState.saved), cast(Any, JudgesState.texts)
    return cast(
        rx.Component,
        rx.el.section(
            card(
                _reading(),
                title=judge["name"].to(str),
                subtext=f"{texts['type'].to(str)} · Version {JudgesState.version}",
                right=_effect(judge["gate"].to(bool)),
            ),
            aria_label="Judge",
            min_width="0",
        ),
    )


def _library() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            _list(),
            rx.cond(
                JudgesState.selected != "",
                _detail(),
                rx.cond(
                    JudgesState.unknown_link,
                    inline_notice(
                        "info",
                        "This judge doesn't exist or was archived. Pick another one in the list.",
                    ),
                ),
            ),
            display="grid",
            align_items="start",
            gap=var("sp-14"),
            grid_template_columns="minmax(260px, 340px) minmax(0, 1fr)",
            style={"@media (max-width: 1180px)": {"grid_template_columns": "minmax(0, 1fr)"}},
        ),
    )


def _content() -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            JudgesState.status == "missing",
            empty_state(
                "i-judge",
                "Judges aren't set up here",
                "This environment has no storage for judges. Ask the people who run it.",
            ),
            rx.cond(
                cast(Any, JudgesState.rows).length() > 0,
                _library(),
                rx.cond(
                    JudgesState.status == "ready",
                    empty_state(
                        "i-judge", "No judges yet", "Judges score your test conversations."
                    ),
                ),
            ),
        ),
    )


def judges_content() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            page_header(
                "Judges",
                subtitle="A judge scores a test conversation. A gate can also block a release.",
            ),
            page_content(
                loading=cast(rx.Var[bool], JudgesState.status == "loading"),
                error=cast(rx.Var[str], JudgesState.error),
                on_retry=JudgesState.load,
                content=_content(),
            ),
            _CountProbe.create(page="", title_stem="", key=JudgesState.count),
            width="100%",
        ),
    )
