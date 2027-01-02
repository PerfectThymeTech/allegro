"""Buttons, confirmation and comparison of a Test Lab replay."""

from typing import Any, cast

import reflex as rx

from management_app.components.controls import button
from management_app.components.display import card
from management_app.components.icons import icon
from management_app.components.lab_revision import revision_option
from management_app.components.lab_voice import TRIGGER_STYLE
from management_app.components.states import inline_notice
from management_app.components.time_display import zone_name
from management_app.state.test_replay import TestReplayState as Replays
from management_app.state.test_revision import MORE
from management_app.theme import var

LIMIT = 20
# The dialog gives the focus back to the button that opened it, unless a comparison is shown.
START_FOCUS = """() => {
    const find = name => document.getElementById("test-" + name);
    const opener = find("replay-" + find("replay").dataset.asked);
    (find("comparison").hidden ? opener : find("comparison-title"))?.focus();
}"""
_MUTED = {"color": var("fg-muted"), "font_size": var("fs-13"), "margin": "0"}


def _part(name: str, element: Any = rx.el.p, **props: Any) -> rx.Component:
    """An empty place that the page's script fills in its copy of the sample."""
    return cast(
        rx.Component,
        element(custom_attrs={"data-part": name}, overflow_wrap="anywhere", margin="0", **props),
    )


def _action(kind: str, label: str) -> rx.Component:
    # The page's script switches the button and writes the reason.
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.button(
                label,
                type="button",
                id=f"test-replay-{kind}",
                aria_describedby=f"test-replay-{kind}-reason",
                class_name="allegro-control allegro-button",
                disabled=True,
            ),
            rx.el.p(id=f"test-replay-{kind}-reason", **_MUTED),
        ),
    )


def replay_actions() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            _action("compare", "Compare with…"),
            rx.el.div(_action("text", "Replay as text"), id="test-replay-voice", hidden=True),
            id="test-replay",
            hidden=True,
            margin_top=var("v-14"),
            padding_top=var("v-14"),
            border_top=f"1px solid {var('line')}",
            style={"&:not([hidden])": {"display": "grid", "gap": var("v-10")}},
        ),
    )


def _version_choice() -> rx.Component:
    return cast(
        rx.Component,
        rx.select.root(
            rx.select.trigger(
                rx.el.span("Version", color=var("fg-muted")),
                rx.el.span(Replays.version_name),
                icon("i-chev-d", size=14),
                id="test-replay-version",
                aria_label="Version: " + Replays.version_name,
                class_name="allegro-control allegro-select",
                style=TRIGGER_STYLE,
            ),
            rx.select.content(
                rx.select.group(
                    rx.select.label("Times in ", zone_name()),
                    rx.foreach(
                        Replays.offered,
                        lambda row: revision_option(row, cast(rx.Var[str], Replays.version)),
                    ),
                ),
                rx.cond(
                    Replays.more_offered,
                    rx.select.item(
                        "Show more", value=MORE, class_name="allegro-control allegro-option"
                    ),
                ),
                position="popper",
                align="start",
                class_name="allegro-popup",
            ),
            value=Replays.version,
            on_change=Replays.choose_version,
        ),
    )


def replayed_turns(count: int) -> rx.Var[str]:
    """How many of the caller turns the replay sends, as the confirmation says it."""
    turns = cast(rx.Var[int], count)
    return cast(
        rx.Var[str],
        rx.cond(
            count > LIMIT,
            f"The first {LIMIT} of " + turns.to_string() + " caller turns are",
            rx.cond(turns == 1, "1 caller turn is", turns.to_string() + " caller turns are"),
        ),
    )


def replay_dialog() -> rx.Component:
    voice = Replays.kind == "text"
    return cast(
        rx.Component,
        rx.alert_dialog.root(
            rx.alert_dialog.content(
                rx.alert_dialog.title(
                    rx.cond(voice, "Replay as text?", "Compare with another version?")
                ),
                rx.alert_dialog.description(
                    replayed_turns(Replays.turns),
                    " replayed as a text test on ",
                    rx.cond(Replays.version_name != "", Replays.version_name, "this version"),
                    ". Only you can see it, and it is deleted automatically. "
                    "If summaries are on, editors can see a short summary for 30 days.",
                ),
                rx.el.div(
                    rx.cond(voice, None, _version_choice()),
                    rx.cond(
                        Replays.replaces_voice,
                        inline_notice(
                            "info",
                            "The words of a voice session aren't kept. This replay stores the "
                            "caller's words as they were understood.",
                        ),
                    ),
                    rx.el.div(
                        rx.cond(
                            Replays.version_problem != "",
                            rx.fragment(
                                inline_notice("warning", Replays.version_problem),
                                rx.el.ul(rx.foreach(Replays.version_issues, rx.el.li)),
                            ),
                        ),
                        rx.foreach(Replays.version_notes, lambda note: inline_notice("info", note)),
                        rx.cond(
                            Replays.version_limits != "",
                            inline_notice("info", Replays.version_limits),
                        ),
                        role="status",
                    ),
                    display="grid",
                    justify_items="start",
                    gap=f"{var('v-10')} {var('sp-10')}",
                    margin_top=var("v-14"),
                ),
                rx.flex(
                    # A handler of its own would hide this button from Radix, which focuses it.
                    rx.alert_dialog.cancel(rx.button("Cancel", variant="soft")),
                    button(
                        "Start replay",
                        variant="primary",
                        on_click=cast(Any, Replays.check_version(True)),
                        disabled=Replays.checking
                        | (Replays.version == "")
                        | (Replays.version_problem != ""),
                    ),
                    justify="end",
                    gap=f"{var('v-10')} {var('sp-10')}",
                    margin_top=var("v-20"),
                ),
                on_close_auto_focus=rx.call_function(START_FOCUS),
            ),
            open=Replays.asking,
            on_open_change=Replays.close_replay,
        ),
    )


def _side(name: str) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            _part("side", rx.el.h4, font_size=var("fs-13"), color=var("fg-muted")),
            _part("agents", font_size=var("fs-13")),
            _part("tools", font_size=var("fs-13")),
            _part("answers", rx.el.div),
            _part("note", color=var("fg-muted")),
            custom_attrs={"data-part": name},
            min_width="0",
            padding=f"{var('v-10')} {var('sp-14')}",
            border=f"1px solid {var('line')}",
            border_radius=var("r-10"),
            style={"&& > * + *": {"margin_top": var("v-6")}},
        ),
    )


def _turn_sample() -> rx.Component:
    """One caller turn. The browser clones it, so no words enter Reflex state."""
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(
                rx.el.div(
                    _part("number", rx.el.h3, font_size=var("fs-14-5")),
                    _part(
                        "differs",
                        rx.el.span,
                        class_name="allegro-chip allegro-chip-default allegro-family-warn",
                    ),
                    display="flex",
                    flex_wrap="wrap",
                    align_items="center",
                    gap=f"{var('v-8')} {var('sp-8')}",
                ),
                rx.el.p(
                    rx.el.strong("Caller: "),
                    _part("words", rx.el.span, white_space="pre-wrap"),
                    margin="0",
                ),
                rx.el.div(
                    _side("original"),
                    _side("replay"),
                    display="grid",
                    gap=f"{var('v-10')} {var('sp-10')}",
                    grid_template_columns="repeat(auto-fit, minmax(min(100%, 260px), 1fr))",
                ),
                _part("uncompared", color=var("fg-muted"), font_size=var("fs-13")),
                role="group",
                display="grid",
                gap=f"{var('v-8')} {var('sp-8')}",
                padding_block=var("v-14"),
                border_top=f"1px solid {var('line')}",
                style={"& [data-part][hidden]": {"display": "none"}},
            ),
            id="test-comparison-sample",
            hidden=True,
        ),
    )


def comparison_card() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            card(
                rx.el.h2(
                    id="test-comparison-title",
                    tab_index=-1,
                    margin="0",
                    font_size=var("fs-14-5"),
                    overflow_wrap="anywhere",
                ),
                rx.el.p(id="test-comparison-note", **_MUTED),
                rx.el.div(
                    rx.el.span(id="test-comparison-status", role="status"),
                    rx.el.button(
                        "Stop",
                        type="button",
                        id="test-comparison-stop",
                        class_name="allegro-control allegro-button allegro-button-danger",
                    ),
                    rx.el.button(
                        "Back to session",
                        type="button",
                        id="test-comparison-back",
                        class_name="allegro-control allegro-button",
                        hidden=True,
                    ),
                    display="flex",
                    flex_wrap="wrap",
                    align_items="center",
                    gap=f"{var('v-10')} {var('sp-10')}",
                    margin_block=var("v-10"),
                    style={"& > [hidden]": {"display": "none"}},
                ),
                rx.el.div(id="test-comparison-rows"),
                _turn_sample(),
            ),
            id="test-comparison",
            hidden=True,
        ),
    )


def held_actions(*actions: rx.Component) -> rx.Component:
    """Header actions that would end the session behind a comparison. The script holds them."""
    return cast(
        rx.Component,
        rx.el.fieldset(
            *actions,
            rx.el.span(
                "Off until you go back to the session.",
                id="test-header-reason",
                hidden=True,
                color=var("fg-muted"),
                font_size=var("fs-12"),
            ),
            id="test-header-actions",
            aria_label="Session actions",
            aria_describedby="test-header-reason",
            display="flex",
            flex_wrap="wrap",
            align_items="center",
            gap=f"{var('v-10')} {var('sp-10')}",
            min_width="0",
            margin="0",
            padding="0",
            border="none",
            # The choices open on pointer down, which a disabled fieldset doesn't stop.
            style={"&:disabled": {"pointer_events": "none"}},
        ),
    )
