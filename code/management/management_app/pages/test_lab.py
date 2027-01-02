"""Test Lab conversation page of Console v2."""

from typing import Any, cast

import reflex as rx

from management_app.components.audio_visuals import clip_waveform, dots, level_bars
from management_app.components.configuration_graph import Interval
from management_app.components.control_selection import Choice, tabs
from management_app.components.control_toast import toast_region
from management_app.components.controls import button, chip, icon_button, key_hint, status_dot
from management_app.components.display import card, page_header
from management_app.components.icons import icon
from management_app.components.lab_audio_js import LAB_CODE
from management_app.components.lab_recordings import lab_recordings, recordings_status
from management_app.components.lab_replay import (
    comparison_card,
    held_actions,
    replay_actions,
    replay_dialog,
)
from management_app.components.lab_revision import revision_notes, revision_picker
from management_app.components.lab_session import session_facts
from management_app.components.lab_trace import turn_trace
from management_app.components.lab_turns import TURN_ROW_STYLE, turn_samples
from management_app.components.lab_voice import language_picker, restart_dialog, voice_picker
from management_app.components.live_audio import LiveAudio, recording_controls
from management_app.components.save_case import save_case_dialog, save_case_result
from management_app.components.session_caller import session_caller
from management_app.components.states import empty_state, inline_notice
from management_app.components.turn_judging import turn_judging
from management_app.pages.test_console import TEXT_RETENTION_NOTICE, device_control, icon_control
from management_app.state.save_case import SaveCaseState
from management_app.state.session_caller import SessionCallerState
from management_app.state.test_console import TestConsoleState as Console
from management_app.state.test_replay import Replay
from management_app.state.test_replay import TestReplayState as Replays
from management_app.state.test_session import AgentNames
from management_app.state.test_session import TestSessionState as Session
from management_app.state.turn_judging import TurnJudgingState
from management_app.theme import var

# How often a test on a draft looks whether the draft has changed.
DRAFT_SECONDS = 15


def save_case_args(
    turns: rx.Var[list[str]], agent: rx.Var[str]
) -> tuple[rx.Var[list[str]], rx.Var[str]]:
    return (turns, agent)


def _replay_args(kind: rx.Var[str], turns: rx.Var[int]) -> tuple[rx.Var[str], rx.Var[int]]:
    return kind, turns


def _shown_args(turn: rx.Var[int], answered: rx.Var[bool]) -> tuple[rx.Var[int], rx.Var[bool]]:
    return turn, answered


def _judge_args(
    turn: rx.Var[int],
    judge: rx.Var[str],
    transcript: rx.Var[list[list[str]]],
    timing: rx.Var[str],
) -> tuple[rx.Var[int], rx.Var[str], rx.Var[list[list[str]]], rx.Var[str]]:
    return turn, judge, transcript, timing


def _conversation_args(answered: rx.Var[bool]) -> tuple[rx.Var[bool]]:
    return (answered,)


def _write_args(transcript: rx.Var[list[list[str]]]) -> tuple[rx.Var[list[list[str]]]]:
    return (transcript,)


class LabAudio(LiveAudio):
    tag = "CallerLabAudio"
    voice: rx.Var[str]
    language: rx.Var[str]
    revision: rx.Var[str]
    restarts: rx.Var[int]
    names: rx.Var[AgentNames]
    savable: rx.Var[bool]
    on_save_case: rx.EventHandler
    replays: rx.Var[int]
    replay: rx.Var[Replay]
    blocked: rx.Var[dict[str, str]]

    def add_custom_code(self) -> list[str]:
        return [LAB_CODE]

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {
            "on_conversation": _conversation_args,
            "on_judge_turn": _judge_args,
            "on_replay": _replay_args,
            "on_save_case": save_case_args,
            "on_turn": _shown_args,
            "on_write_caller": _write_args,
        }


SWITCH_NOTICE = (
    "From the moment you choose Switch to text, the words of this call and the results of its "
    "tools are kept, even if the call then ends. They are deleted automatically."
)


def _session_bar() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(status_dot("Not started"), id="test-status", role="status"),
            rx.el.div(
                rx.el.span(id="test-elapsed", font_family=var("mono"), aria_live="off"),
                rx.el.span("·", aria_hidden="true"),
                rx.el.span(chip("Text", variant="text"), id="test-text-chip"),
                rx.el.span(chip("Voice", variant="voice"), id="test-voice-chip", hidden=True),
                rx.el.span("Now with", margin_inline_start="auto", color=var("fg-muted")),
                # The engine owns this label. A static chip caption could keep a stale name.
                rx.el.span(
                    "Agent",
                    id="test-agent-label",
                    class_name="allegro-chip allegro-chip-default allegro-family-agent",
                    height="auto",
                    min_height="22px",
                    padding_block=var("v-3"),
                    line_height="1.3",
                    white_space="normal",
                    overflow_wrap="anywhere",
                ),
                rx.el.div(
                    icon_control("mic-off", "Mute microphone", "test-mute", disabled=True),
                    icon_control("volume-2", "Mute replies", "test-mute-output", disabled=True),
                    id="test-mutes",
                    hidden=True,
                    style={"& button[aria-pressed=true]": {"background": var("sel-bg")}},
                ),
                id="test-session",
                hidden=True,
                flex="1 1 auto",
                style={"&:not([hidden])": {"display": "flex"}},
                align_items="center",
                flex_wrap="wrap",
                gap=f"{var('v-8')} {var('sp-8')}",
            ),
            rx.el.span(
                button("End", icon="i-stop", size="sm", variant="danger", on_click=rx.noop()),
                id="test-end-action",
                hidden=True,
            ),
            display="flex",
            align_items="center",
            flex_wrap="wrap",
            gap=f"{var('v-8')} {var('sp-8')}",
        ),
    )


def _audio_devices() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.button(
                icon("i-chev-d", size=14),
                type="button",
                id="test-device-menu",
                aria_label="Audio devices",
                aria_controls="test-devices",
                aria_expanded="false",
                aria_haspopup="dialog",
                class_name="allegro-control allegro-button allegro-icon-button",
                style={"anchor_name": "--lab-devices"},
            ),
            rx.el.div(
                device_control("Microphone", "test-input-device"),
                device_control("Output", "test-output-device"),
                rx.el.span("System default", role="status", id="test-device-status"),
                id="test-devices",
                role="dialog",
                aria_label="Audio devices",
                custom_attrs={"popover": "auto"},
                padding=f"{var('v-14')} {var('sp-14')}",
                width="min(18rem, 90vw)",
                margin="auto",
                style={
                    "@supports (position-area: top)": {
                        "position_anchor": "--lab-devices",
                        "position_area": "top span-left",
                        "position_try_fallbacks": "flip-block, flip-inline",
                        "inset": "auto",
                        "margin": f"{var('v-6')} {var('sp-6')}",
                    },
                },
                background=var("surface"),
                color=var("fg"),
                border=f"1px solid {var('control-line')}",
                border_radius=var("r-10"),
            ),
        ),
    )


def _channel_dialog() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.dialog(
            rx.el.h2("New session", id="test-dialog-title", font_size=var("fs-14")),
            rx.el.div(
                rx.el.label(
                    rx.el.input(type="radio", name="channel", id="test-choose-text"), " Text"
                ),
                rx.el.label(
                    rx.el.input(type="radio", name="channel", id="test-choose-voice"), " Voice"
                ),
                display="flex",
                gap=f"{var('v-14')} {var('sp-14')}",
            ),
            rx.el.div(
                rx.el.span(button("Cancel", on_click=rx.noop()), id="test-cancel"),
                rx.el.button(
                    "Start",
                    type="button",
                    id="test-confirm",
                    class_name="allegro-control allegro-button allegro-button-primary",
                ),
                display="flex",
                flex_wrap="wrap",
                gap=f"{var('v-8')} {var('sp-8')}",
                margin_top=var("v-14"),
            ),
            id="test-channel-dialog",
            aria_labelledby="test-dialog-title",
            background=var("surface"),
            color=var("fg"),
            border=f"1px solid {var('control-line')}",
            border_radius=var("r-10"),
            max_width="min(90vw, 28rem)",
        ),
    )


def _composer() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.button(
                icon("i-mic", size=22),
                id="test-voice-action",
                aria_label="Start voice",
                type="button",
                class_name="allegro-control allegro-button",
                disabled=True,
                grid_area="mic",
                # Doubled selectors outrank the shared control classes.
                style={
                    "&&": {
                        "width": "52px",
                        "height": "52px",
                        "margin_block": "-5px",
                        "padding": "0",
                        "border": "none",
                        "border_radius": var("r-pill"),
                    },
                    "&&:enabled": {
                        "background": var("mic"),
                        "color": var("on-btn"),
                        "box_shadow": f"0 0 0 5px {var('voice-soft')}",
                    },
                    "&&[data-microphone=off]": {
                        "background": var("surface-2"),
                        "color": var("fg"),
                    },
                    "@media (forced-colors: active)": {
                        "&&[data-microphone=on]": {"outline": "2px solid Highlight"},
                    },
                },
            ),
            rx.el.button(
                icon("i-chat", size=18),
                rx.el.span("Switch to text", id="test-switch-label"),
                id="test-switch-action",
                type="button",
                aria_describedby="test-switch-notice",
                class_name="allegro-control allegro-button allegro-button-default",
                hidden=True,
                grid_area="switch",
                min_height="42px",
                style={"&&[hidden]": {"display": "none"}},
            ),
            rx.el.div(_audio_devices(), grid_area="devices"),
            rx.el.span(
                level_bars("test-voice-bars"),
                rx.el.span(id="test-voice-status"),
                id="test-capture",
                grid_area="capture",
                align_items="center",
                gap=var("sp-6"),
                min_width="0",
                min_height="1.5em",
                color=var("voice-ink"),
                font_size=var("fs-12"),
                font_weight=var("fw-600"),
                font_variant_numeric="tabular-nums",
                white_space="nowrap",
                style={"&:not([hidden])": {"display": "flex"}},
            ),
            rx.el.textarea(
                id="test-text",
                aria_label="Message",
                aria_describedby="test-keys test-text-notice",
                placeholder="Type a message, or press Space to talk",
                auto_complete="off",
                rows=1,
                class_name="allegro-control allegro-editor allegro-prose",
                grid_area="field",
                width="100%",
                min_width="0",
                min_height="42px",
                max_height="12rem",
                style={"field_sizing": "content"},
            ),
            rx.el.span(
                icon_button(
                    "Send text", "i-send", on_click=rx.noop(), variant="primary", disabled=True
                ),
                id="test-send-action",
                grid_area="send",
                style={"&& .allegro-button": {"width": "42px", "height": "42px"}},
            ),
            rx.el.div(
                rx.el.span(
                    key_hint("Enter"),
                    " send ",
                    key_hint("Shift"),
                    " + ",
                    key_hint("Enter"),
                    " new line ",
                    key_hint("Space"),
                    " talk",
                    id="test-keys",
                    line_height="2",
                ),
                rx.el.span("Replies are spoken in voice turns"),
                grid_area="hints",
                display="flex",
                flex_wrap="wrap",
                justify_content="space-between",
                align_items="center",
                column_gap=var("sp-14"),
                color=var("fg-muted"),
                font_size=var("fs-12"),
            ),
            display="grid",
            grid_template_areas=("'. capture capture' 'mic field send' 'devices hints hints'"),
            grid_template_columns="auto minmax(0, 1fr) auto",
            # Top alignment keeps Send in place when a long message shrinks after sending.
            align_items="start",
            justify_items="center",
            column_gap=var("sp-14"),
            row_gap=var("v-10"),
            margin_block=var("v-8"),
            style={
                "& > :nth-child(n+4)": {"justify_self": "stretch"},
                # The switch takes a place only while it is there.
                "&:has(> #test-switch-action:not([hidden]))": {
                    "grid_template_areas": (
                        "'. capture capture capture' 'mic switch field send' "
                        "'devices hints hints hints'"
                    ),
                    "grid_template_columns": "auto auto minmax(0, 1fr) auto",
                    "@media (max-width: 640px)": {
                        "grid_template_areas": (
                            "'. capture capture capture' 'mic switch . .' "
                            "'field field field send' 'devices hints hints hints'"
                        ),
                    },
                },
            },
        ),
    )


def _cue() -> rx.Component:
    """The cue at the end of a text conversation: dots, names and seconds."""
    return cast(
        rx.Component,
        rx.el.div(
            dots(),
            rx.el.span(
                min_width="0", overflow="hidden", text_overflow="ellipsis", white_space="nowrap"
            ),
            rx.el.span(flex_shrink="0", font_variant_numeric="tabular-nums"),
            aria_hidden="true",
            display="flex",
            align_items="center",
            gap=var("sp-8"),
            min_height="2em",
            padding_inline=var("sp-8"),
            font_size=var("fs-13"),
            color=var("fg-muted"),
        ),
    )


def _conversation() -> rx.Component:
    return card(
        _session_bar(),
        _channel_dialog(),
        # Clone the shared clip styling in the browser; levels never enter Reflex state.
        rx.el.div(clip_waveform([1], "0.0 s"), id="test-clip", hidden=True),
        rx.el.div(_cue(), id="test-cue", hidden=True),
        turn_samples(),
        rx.foreach(Console.rule_notices, lambda notice: inline_notice("warning", notice)),
        rx.el.p(
            SWITCH_NOTICE,
            id="test-switch-notice",
            hidden=True,
            color=var("fg-muted"),
            font_size=var("fs-13"),
            margin=f"{var('v-14')} 0 0",
        ),
        rx.el.div(
            empty_state(
                "i-chat", "No messages yet", "Type a message or press the mic to start a session."
            ),
            id="test-messages",
            role="region",
            aria_label="Conversation",
            aria_live="off",
            tab_index=0,
            class_name="allegro-control",
            height="clamp(220px, 40vh, 480px)",
            overflow_y="auto",
            margin_block=var("v-14"),
            style={
                "&&": {"border": "none"},
                "& article, & header": {
                    "display": "flex",
                    "align_items": "center",
                    "gap": f"{var('v-8')} {var('sp-8')}",
                },
                "& article": {"padding_block": var("v-8"), "align_items": "start"},
                "& article[data-turn='user']": {"flex_direction": "row-reverse"},
                "& article > span": {
                    "display": "grid",
                    "place_items": "center",
                    "flex": "none",
                    "width": "36px",
                    "height": "36px",
                    "border_radius": var("r-pill"),
                    "background": var("bot"),
                    "color": var("on-btn"),
                    "font_size": var("fs-12"),
                    "font_weight": var("fw-600"),
                },
                "& article[data-turn='user'] > span": {
                    "background": var("surface-2"),
                    "color": var("fg-2"),
                },
                "& article > div": {
                    "max_width": "85%",
                    "min_width": "0",
                    "padding": f"{var('v-10')} {var('sp-14')}",
                    "border": f"1px solid {var('line')}",
                    "border_radius": f"0 {var('r-14')} {var('r-14')} {var('r-14')}",
                },
                "& article[data-turn='user'] > div": {
                    "border_radius": f"{var('r-14')} 0 {var('r-14')} {var('r-14')}",
                },
                **{
                    key: value
                    for channel in ("voice", "text")
                    for key, value in {
                        f"& article[data-channel='{channel}'] > div": {
                            "background": var(f"bubble-{channel}"),
                        },
                        f"& article[data-channel='{channel}'][data-turn='user'] > div": {
                            "border_color": var(f"{channel}-line"),
                        },
                    }.items()
                },
                "& header": {"flex_wrap": "wrap", "margin_bottom": var("v-6")},
                "& header, & [data-kind='status']": {
                    "font_size": var("fs-13"),
                    "color": var("fg-muted"),
                },
                "& [data-kind='status']": {
                    "text_align": "center",
                    "padding": f"{var('v-8')} {var('sp-8')}",
                },
                "& time": {"font_family": var("mono")},
                "& [data-formatted]": {"overflow_x": "auto"},
                **TURN_ROW_STYLE,
            },
        ),
        rx.el.div(
            id="test-completion",
            aria_live="polite",
            aria_relevant="additions",
            position="absolute",
            width="1px",
            height="1px",
            overflow="hidden",
            clip_path="inset(50%)",
        ),
        # The visible status counts and changes too often to be read out.
        rx.el.div(id="test-voice-announcement", aria_live="polite", class_name="allegro-sr-only"),
        rx.el.div(id="test-error", role="alert", color=var("danger-ink")),
        rx.el.div(id="test-error-hint", role="status", color=var("fg-muted")),
        # Scope the existing availability probe to the voice action, not a mode picker.
        rx.el.input(type="hidden", id="test-mode", value="speech"),
        recording_controls(),
        _composer(),
        rx.el.p(
            TEXT_RETENTION_NOTICE,
            id="test-text-notice",
            color=var("fg-muted"),
            font_size=var("fs-13"),
            margin="0",
        ),
        LabAudio.create(
            authorized=Console.authorized,
            on_begin=lambda mode: [Console.begin(mode), Session.load()],
            on_control=lambda encoded: [Console.update_control(encoded), Session.follow()],
            voice=Session.choice,
            language=Session.language_choice,
            revision=Session.tested,
            restarts=Session.restarts,
            names=Session.names,
            savable=SaveCaseState.offered,
            on_save_case=SaveCaseState.open_session,
            replays=Replays.replays,
            replay=Replays.replay,
            blocked=Replays.blocked,
            on_replay=Replays.ask_replay,
            on_turn=TurnJudgingState.select_turn,
            on_judge_turn=TurnJudgingState.judge_turn,
            on_conversation=SessionCallerState.follow_conversation,
            on_write_caller=SessionCallerState.write_caller,
        ),
    )


def _side_panel() -> rx.Component:
    panel = rx.client_state("trace")
    return card(
        tabs(
            "Behind the scenes",
            [Choice("trace", "Trace"), Choice("session", "Session")],
            panel.value,
            panels={
                "trace": rx.fragment(
                    turn_trace(on_open=panel.set("trace")), turn_judging(), replay_actions()
                ),
                "session": rx.el.div(
                    lab_recordings(panel.value == "session"),
                    session_facts(),
                    padding_top=var("v-14"),
                ),
            },
            on_change=panel.set,
            # A turn fills the Trace tab also while the other one is open.
            keep_mounted=True,
        ),
        recordings_status(),
        title="Behind the scenes",
    )


def _save_case_action() -> rx.Component:
    """The engine turns it on with the first caller turn; its reason is text, as it has no focus."""
    return cast(
        rx.Component,
        rx.cond(
            SaveCaseState.offered,
            rx.el.div(
                rx.el.span(
                    "No caller turn to save yet.",
                    id="test-save-case-reason",
                    color=var("fg-muted"),
                    font_size=var("fs-12"),
                ),
                button(
                    "Save to dataset",
                    icon="i-dataset",
                    element_id="test-save-case",
                    on_click=rx.noop(),
                    disabled=True,
                ),
                display="flex",
                flex_wrap="wrap",
                align_items="center",
                gap=f"{var('v-8')} {var('sp-8')}",
            ),
        ),
    )


def lab_content() -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            Console.authorized,
            rx.fragment(
                page_header(
                    "Test Lab",
                    subtitle="Start a voice or text session. See what happens behind every turn.",
                    actions=[
                        held_actions(
                            revision_picker(),
                            language_picker(),
                            voice_picker(),
                            _save_case_action(),
                            session_caller(),
                            rx.el.span(
                                button(
                                    "New session",
                                    icon="i-plus",
                                    variant="primary",
                                    on_click=rx.noop(),
                                    disabled=True,
                                ),
                                id="test-new-action",
                            ),
                        ),
                    ],
                ),
                save_case_result(),
                revision_notes(),
                rx.cond(
                    Session.draft_running | Replays.draft_kept,
                    Interval.create(seconds=DRAFT_SECONDS, on_tick=Session.load),
                ),
                rx.fragment(restart_dialog(), replay_dialog()),
                save_case_dialog("test-save-case"),
                toast_region(Session.copies, Session.copy_message),
                rx.el.div(
                    rx.el.div(
                        rx.el.div(_conversation(), id="test-conversation"),
                        comparison_card(),
                        min_width="0",
                    ),
                    _side_panel(),
                    display="grid",
                    align_items="start",
                    gap=f"{var('v-14')} {var('sp-14')}",
                    grid_template_columns="minmax(0, 1fr) minmax(280px, 32%)",
                    style={
                        "@media (max-width: 1180px)": {"grid_template_columns": "minmax(0, 1fr)"}
                    },
                ),
            ),
            rx.el.p("Unavailable", role="status"),
        ),
    )
