"""Test Lab conversation page of Console v2."""

from typing import cast

import reflex as rx

from management_app.components.audio_visuals import clip_waveform
from management_app.components.control_selection import Choice, tabs
from management_app.components.control_toast import toast_region
from management_app.components.controls import button, chip, icon_button, status_dot
from management_app.components.display import card, page_header
from management_app.components.icons import icon
from management_app.components.lab_audio_js import LAB_CODE
from management_app.components.lab_session import session_facts
from management_app.components.lab_voice import restart_dialog, voice_picker
from management_app.components.live_audio import LiveAudio, recording_controls
from management_app.components.states import empty_state, inline_notice
from management_app.pages.test_console import TEXT_RETENTION_NOTICE, device_control, icon_control
from management_app.state.test_console import TestConsoleState as Console
from management_app.state.test_session import AgentNames
from management_app.state.test_session import TestSessionState as Session
from management_app.theme import var


class LabAudio(LiveAudio):
    tag = "CallerLabAudio"
    voice: rx.Var[str]
    restarts: rx.Var[int]
    names: rx.Var[AgentNames]

    def add_custom_code(self) -> list[str]:
        return [LAB_CODE]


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
                    padding_block="3px",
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
                gap=var("sp-8"),
            ),
            rx.el.span(
                button("End", icon="i-stop", size="sm", variant="danger", on_click=rx.noop()),
                id="test-end-action",
                hidden=True,
            ),
            display="flex",
            align_items="center",
            flex_wrap="wrap",
            gap=var("sp-8"),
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
                padding=var("sp-14"),
                width="min(18rem, 90vw)",
                margin="auto",
                style={
                    "@supports (position-area: top)": {
                        "position_anchor": "--lab-devices",
                        "position_area": "top span-left",
                        "position_try_fallbacks": "flip-block, flip-inline",
                        "inset": "auto",
                        "margin": var("sp-6"),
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
                gap=var("sp-14"),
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
                gap=var("sp-8"),
                margin_top=var("sp-14"),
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


def _conversation() -> rx.Component:
    return card(
        _session_bar(),
        _channel_dialog(),
        # Clone the shared clip styling in the browser; levels never enter Reflex state.
        rx.el.div(clip_waveform([1], "0.0 s"), id="test-clip", hidden=True),
        rx.foreach(Console.rule_notices, lambda notice: inline_notice("warning", notice)),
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
            margin_block=var("sp-14"),
            border_block=f"1px solid {var('line')}",
            style={
                "& article, & header": {
                    "display": "flex",
                    "align_items": "center",
                    "gap": var("sp-8"),
                },
                "& article": {"padding": var("sp-8"), "align_items": "start"},
                "& article[data-turn='user']": {"flex_direction": "row-reverse"},
                "& article > span": {
                    "background": var("surface-2"),
                    "padding": var("sp-6"),
                    "border_radius": var("r-10"),
                    "font_weight": var("fw-600"),
                },
                "& article > div": {
                    "max_width": "85%",
                    "min_width": "0",
                    "padding": var("sp-8"),
                    "border_radius": var("r-10"),
                    "background": var("surface-2"),
                },
                "& article[data-turn='user'] > div": {"background": var("sel-bg")},
                "& header": {"flex_wrap": "wrap", "margin_bottom": var("sp-6")},
                "& header, & [data-kind='status']": {
                    "font_size": var("fs-13"),
                    "color": var("fg-muted"),
                },
                "& [data-kind='status']": {"text_align": "center", "padding": var("sp-8")},
                "& time": {"font_family": var("mono")},
                "& [data-formatted]": {"overflow_x": "auto"},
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
        rx.el.div(id="test-error", role="alert", color=var("danger-ink")),
        rx.el.div(id="test-error-hint", role="status", color=var("fg-muted")),
        # Scope the existing availability probe to the voice action, not a mode picker.
        rx.el.input(type="hidden", id="test-mode", value="speech"),
        recording_controls(),
        rx.el.label("Message", html_for="test-text", font_weight=var("fw-600")),
        rx.el.div(
            rx.el.textarea(
                id="test-text",
                aria_label="Message",
                aria_describedby="test-text-notice",
                auto_complete="off",
                rows=2,
                class_name="allegro-control allegro-editor allegro-prose",
                flex="1 1 14rem",
                min_width="0",
                max_height="12rem",
            ),
            rx.el.span(
                icon_button("Send text", "i-send", on_click=rx.noop(), disabled=True),
                id="test-send-action",
            ),
            rx.el.button(
                icon("i-mic", size=22),
                id="test-voice-action",
                aria_label="Start voice",
                type="button",
                class_name="allegro-control allegro-button allegro-button-primary",
                disabled=True,
                style={"&[aria-pressed=false]": {"background": var("surface"), "color": var("fg")}},
            ),
            _audio_devices(),
            rx.el.span(id="test-capture", role="status"),
            display="flex",
            flex_wrap="wrap",
            align_items="start",
            gap=var("sp-8"),
            margin_block=var("sp-8"),
        ),
        rx.el.p(
            TEXT_RETENTION_NOTICE,
            id="test-text-notice",
            color=var("fg-muted"),
            font_size=var("fs-13"),
            margin="0",
        ),
        LabAudio.create(
            authorized=Console.authorized,
            on_begin=Console.begin,
            on_control=lambda encoded: [Console.update_control(encoded), Session.follow()],
            voice=Session.picked,
            restarts=Session.restarts,
            names=Session.names,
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
                "trace": empty_state("i-branch", "No trace yet", "No turn details to show."),
                "session": session_facts(),
            },
            on_change=panel.set,
        ),
        title="Behind the scenes",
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
                        voice_picker(),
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
                    ],
                ),
                restart_dialog(),
                toast_region(Session.copies, Session.copy_message),
                rx.el.div(
                    _conversation(),
                    _side_panel(),
                    display="grid",
                    align_items="start",
                    gap=var("sp-14"),
                    grid_template_columns="minmax(0, 1fr) minmax(280px, 32%)",
                    style={
                        "@media (max-width: 1180px)": {"grid_template_columns": "minmax(0, 1fr)"}
                    },
                ),
            ),
            rx.el.p("Unavailable", role="status"),
        ),
    )
