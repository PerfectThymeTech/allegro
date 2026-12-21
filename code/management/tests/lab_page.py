"""Test Lab page for the disposable v2 editor fixture only."""

from dataclasses import replace

import reflex as rx

from management_app.components.control_selection import Choice, tabs
from management_app.components.controls import button, icon_button, status_dot
from management_app.components.display import card, page_header
from management_app.components.live_audio import LiveAudio
from management_app.components.states import empty_state, inline_notice
from management_app.page_registry import Binding, Registry
from management_app.pages.test_console import TEXT_RETENTION_NOTICE
from management_app.state.test_console import TestConsoleState as Console
from management_app.theme import var
from tests.lab_audio_js import LAB_CODE


class LabAudio(LiveAudio):
    tag = "CallerLabAudio"

    def add_custom_code(self) -> list[str]:
        return [LAB_CODE]


def _bind_lab(registry: Registry) -> Binding:
    return lab_content, Console.enter_view


def lab_registry(registry: Registry) -> Registry:
    if not registry.v2:
        raise ValueError("test_lab_requires_v2")
    return replace(
        registry,
        pages=tuple(
            replace(page, bind=_bind_lab) if page.id == "test" else page for page in registry.pages
        ),
    )


def _conversation() -> rx.Component:
    return card(
        rx.el.div(status_dot("Not started"), id="test-status", role="status"),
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
        ),
        rx.el.div(id="test-error", role="alert", color=var("danger-ink")),
        rx.el.div(id="test-error-hint", role="status", color=var("fg-muted")),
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
            rx.el.span(
                icon_button(
                    "Start voice", "i-mic", on_click=rx.noop(), variant="primary", disabled=True
                ),
                id="test-voice-action",
            ),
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
            on_control=Console.update_control,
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
                "session": empty_state("i-list", "No session yet", "No session details to show."),
            },
            on_change=panel.set,
        ),
        title="Behind the scenes",
    )


def lab_content() -> rx.Component:
    return rx.cond(
        Console.authorized,
        rx.fragment(
            page_header(
                "Test Lab",
                subtitle="Start a voice or text session. See what happens behind every turn.",
                actions=[
                    button(
                        "New session",
                        icon="i-plus",
                        variant="primary",
                        on_click=rx.noop(),
                        disabled=True,
                    )
                ],
            ),
            rx.el.div(
                _conversation(),
                _side_panel(),
                display="grid",
                align_items="start",
                gap=var("sp-14"),
                grid_template_columns="minmax(0, 1fr) minmax(280px, 32%)",
                style={"@media (max-width: 1180px)": {"grid_template_columns": "minmax(0, 1fr)"}},
            ),
        ),
        rx.el.p("Unavailable", role="status"),
    )
