"""The parts of the Quality page: the answer, the two sources, the failed conversations."""

from typing import Any, cast

import reflex as rx

from management_app.components.answer_limits import next_limits
from management_app.components.answer_times import run_answers
from management_app.components.caller_try import NOTE, STACK, record_choice
from management_app.components.charts import sparkline
from management_app.components.control_selection import Choice, segmented
from management_app.components.controls import button
from management_app.components.display import (
    MeterSegment,
    card,
    card_grid,
    facts,
    meter,
    section_label,
)
from management_app.components.icons import IconName, icon_tile
from management_app.components.lab_recordings import delete_recordings
from management_app.components.run_view import (
    LIST,
    cancel_question,
    conversation_dialog,
    failure_list,
    follow_run,
    judge_list,
    recorded_list,
    refusal,
    target_choice,
    unread_notice,
    verdict_chip,
)
from management_app.components.states import inline_notice
from management_app.components.time_display import time_display
from management_app.state.quality import (
    AT_ONCE,
    FAILED_LIST,
    RESPONSE_TIME,
    RUN_BUTTON,
    QualityState,
)
from management_app.theme import var

_ROW = {
    "display": "flex",
    "flex_wrap": "wrap",
    "align_items": "center",
    "gap": f"{var('v-10')} {var('sp-10')}",
}


def _measured(shown: Any, name: str) -> rx.Component:
    """A number of the run with the difference to the live version and the line of the last runs."""
    change, line = shown[f"{name}_change"].to(dict[str, str]), shown[f"{name}_line"]
    inks = ("better", var("ok-ink")), ("worse", var("danger-ink"))
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(
                rx.el.span(shown[name].to(str)),
                rx.cond(
                    shown[f"{name}_change"],
                    rx.el.span(
                        rx.el.span(change["arrow"], aria_hidden="true"),
                        change["text"],
                        color=rx.match(change["judgement"], *inks, var("fg-muted")),
                    ),
                ),
                display="flex",
                flex_wrap="wrap",
                gap=f"0 {var('sp-8')}",
            ),
            rx.cond(
                line,
                rx.el.div(
                    sparkline(
                        line.to(dict[str, str])["line"],
                        tone="agent",
                        summary=line.to(dict[str, str])["line_text"],
                    ),
                    max_width="160px",
                    padding_block=var("v-8"),
                ),
            ),
        ),
    )


def _numbers(shown: Any) -> rx.Component:
    live, called = shown["live"].to(str), shown["response"]
    rate = "Pass rate", _measured(shown, "rate")
    explained = rx.el.p(RESPONSE_TIME, **NOTE)
    response = "Response time", rx.fragment(_measured(shown, "response"), explained)
    own = [
        ("Judges below threshold", shown["below"].to(str)),
        ("Last run", time_display(shown["ended"].to(str), mode="stamp")),
    ]
    beside = [
        (f"Pass rate of {live}", shown["live_rate"].to(str)),
        (f"Last run of {live}", time_display(shown["live_ended"].to(str), mode="stamp")),
    ]
    live_response = f"Response time of {live}", shown["live_response"].to(str)
    return cast(
        rx.Component,
        rx.cond(
            shown["rate"],
            rx.fragment(
                rx.cond(
                    shown["live"],
                    rx.cond(
                        called,
                        facts(rate, response, *own, beside[0], live_response, beside[1]),
                        facts(rate, *own, *beside),
                    ),
                    rx.cond(called, facts(rate, response, *own), facts(rate, *own)),
                ),
                rx.cond(shown["beside"], rx.el.p(shown["beside"].to(str), margin="0")),
            ),
        ),
    )


def _run_button() -> rx.Component:
    going_on = QualityState.run_action == "cancel"
    off = cast(Any, QualityState.off)
    return cast(
        rx.Component,
        rx.cond(
            QualityState.can_edit,
            rx.el.div(
                button(
                    cast(Any, QualityState.run_label),
                    on_click=cast(Any, QualityState.act_on_run)(QualityState.run_action),
                    disabled=cast(Any, ~going_on & (off != "")),
                    busy=cast(Any, QualityState.run_busy),
                    element_id=RUN_BUTTON,
                ),
                rx.cond(off, rx.el.p(off, style=NOTE)),
                style=STACK,
                justify_items="start",
            ),
        ),
    )


def _banner() -> rx.Component:
    shown = cast(Any, QualityState.banner)
    running = shown["state"].to(str) == "running"
    return cast(
        rx.Component,
        rx.el.section(
            card(
                rx.el.div(
                    rx.el.div(
                        icon_tile("i-shield", size=42),
                        rx.el.div(
                            rx.el.h2(
                                shown["title"].to(str),
                                margin="0",
                                font_size=var("fs-18"),
                                font_weight=var("fw-650"),
                            ),
                            rx.el.p(shown["detail"].to(str), margin="0"),
                            role="status",
                            flex="1 1 200px",
                            min_width="0",
                            overflow_wrap="anywhere",
                        ),
                        rx.cond(
                            ~running & (shown["label"].to(str) != ""),
                            verdict_chip(shown["state"].to(str), shown["label"].to(str)),
                        ),
                        style=_ROW,
                    ),
                    rx.cond(
                        running,
                        meter(shown["done"].to(str), [MeterSegment(shown["percent"].to(float))]),
                    ),
                    _numbers(shown),
                    run_answers(QualityState),
                    next_limits(cast(Any, QualityState.answers_verdict)["rule"]),
                    target_choice(QualityState),
                    _run_button(),
                    rx.cond(~QualityState.asks_to_start, refusal(QualityState)),
                    unread_notice(QualityState, QualityState.unread),
                    follow_run(QualityState),
                    style=STACK,
                ),
            ),
            aria_label="Result",
            min_width="0",
        ),
    )


def _source(name: str, title: str, symbol: IconName, empty: str, page: str) -> rx.Component:
    shown = cast(Any, QualityState.sources)[name]
    text = shown["text"].to(str)
    return cast(
        rx.Component,
        rx.el.section(
            card(
                rx.el.div(
                    rx.cond(text, meter(text, [MeterSegment(shown["percent"].to(float))])),
                    rx.el.p(
                        rx.cond(shown["ready"], shown["ready"].to(str), empty),
                        style=NOTE,
                    ),
                    button(f"Open {title}", href=page, size="sm", variant="ghost"),
                    style=STACK,
                    justify_items="start",
                ),
                title=title,
                tile=icon_tile(symbol),
            ),
            aria_label=title,
            min_width="0",
        ),
    )


def _failed() -> rx.Component:
    others = cast(Any, QualityState.failed_others)
    failures = cast(Any, QualityState.failures)
    note = cast(Any, QualityState.comparison_note)
    return cast(
        rx.Component,
        rx.cond(
            QualityState.has_result,
            rx.el.section(
                card(
                    rx.el.div(
                        judge_list(QualityState),
                        rx.cond(note, rx.el.p(note, margin="0")),
                        rx.cond(
                            failures.length() > 0,
                            failure_list(QualityState),
                            rx.el.p("No judge failed a conversation.", margin="0"),
                        ),
                        rx.cond(
                            others,
                            button(others, on_click=cast(Any, QualityState.show_all), size="sm"),
                        ),
                        style=STACK,
                        justify_items="stretch",
                    ),
                    title="Failed conversations",
                ),
                id=FAILED_LIST,
                tab_index=-1,
                aria_label="Failed conversations",
                min_width="0",
            ),
        ),
    )


def _recorded() -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            QualityState.has_calls,
            rx.el.section(
                card(
                    rx.el.div(
                        recorded_list(QualityState),
                        rx.cond(
                            QualityState.deletable,
                            delete_recordings(cast(Any, QualityState.deletable)),
                        ),
                        style=STACK,
                    ),
                    title="Recorded calls",
                ),
                aria_label="Recorded calls",
                min_width="0",
            ),
        ),
    )


def _origin() -> rx.Component:
    """What the case expects, and the way to its dataset or to the caller."""
    shown = cast(Any, QualityState.dialog)
    expected = ("Expected outcome", shown["expected"].to(str))
    agent = ("Expected agent", shown["expected_agent"].to(str))
    return cast(
        rx.Component,
        rx.fragment(
            rx.cond(
                shown["expected"],
                rx.cond(shown["expected_agent"], facts(expected, agent), facts(expected)),
            ),
            *(
                rx.cond(
                    shown[f"{kind}_id"],
                    button(
                        f"Open {kind}",
                        href=f"/{kind}s?{kind}={shown[f'{kind}_id'].to(str)}",
                        size="sm",
                        variant="ghost",
                    ),
                )
                for kind in ("dataset", "caller")
            ),
        ),
    )


def _calls_at_once() -> rx.Component:
    name = "Calls at the same time"
    return cast(
        rx.Component,
        rx.el.div(
            section_label(name),
            segmented(
                name,
                [Choice(number, number) for number in AT_ONCE],
                cast(Any, QualityState.at_once).to_string(),
                on_change=lambda number: cast(Any, QualityState.choose_at_once)(number),
            ),
            rx.el.p(
                "Two calls take four of the five places, so one is left for a person.", style=NOTE
            ),
            style=STACK,
            justify_items="start",
        ),
    )


def _start_question() -> rx.Component:
    shown = cast(Any, QualityState.start)
    off = shown["off"].to(str)
    lines = [
        rx.cond(shown[name], rx.el.li(shown[name].to(str)))
        for name in ("left_out", "limited", "unjudged")
    ]
    return cast(
        rx.Component,
        rx.alert_dialog.root(
            rx.alert_dialog.content(
                rx.alert_dialog.title(shown["title"].to(str)),
                rx.alert_dialog.description(
                    shown["total"].to(str),
                    rx.cond(shown["calls"], rx.el.span(shown["calls"].to(str), display="block")),
                ),
                rx.el.div(
                    rx.el.ul(*lines, style=LIST),
                    rx.el.p(
                        "A run uses the test slots. While it goes on, trying a caller or a "
                        "version can be refused.",
                        style=NOTE,
                    ),
                    rx.cond(off, inline_notice("warning", off)),
                    refusal(QualityState),
                    rx.cond(shown["calls"], _calls_at_once()),
                    rx.cond(
                        QualityState.offers_recording,
                        record_choice(QualityState, "quality-record"),
                    ),
                    rx.el.div(
                        rx.alert_dialog.cancel(rx.button("Not now", variant="soft")),
                        button(
                            "Start run",
                            on_click=cast(Any, QualityState.start_run),
                            disabled=cast(Any, off != ""),
                            busy=cast(Any, QualityState.run_busy),
                        ),
                        style=_ROW,
                        justify_content="flex-end",
                    ),
                    style=STACK,
                    margin_top=var("v-14"),
                ),
                on_close_auto_focus=QualityState.focus_run_button,
            ),
            open=QualityState.asks_to_start,
            on_open_change=QualityState.keep_waiting,
        ),
    )


def quality_board() -> rx.Component:
    """Everything that the page shows once it has read the runs."""
    return cast(
        rx.Component,
        rx.el.div(
            _banner(),
            card_grid(
                _source(
                    "datasets",
                    "Datasets",
                    "i-dataset",
                    "Nothing to run. No dataset for the quality gate has a text case.",
                    "/datasets",
                ),
                _source(
                    "callers",
                    "Simulated callers",
                    "i-sim",
                    "Nothing to run. There is no simulated caller.",
                    "/callers",
                ),
                columns=2,
            ),
            _failed(),
            _recorded(),
            _start_question(),
            cancel_question(
                QualityState,
                "Conversations that wait never start. A call ends at once, and written "
                "conversations end after their current turn. What has finished stays.",
            ),
            conversation_dialog(QualityState, above=_origin()),
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=f"{var('v-14')} {var('sp-14')}",
        ),
    )
