"""Voice choice of the Test Lab header and the question before a choice restarts the session."""

from typing import cast

import reflex as rx

from management_app.components.controls import chip
from management_app.components.icons import icon
from management_app.state.test_session import PUBLISHED, Voice, VoiceGroup
from management_app.state.test_session import TestSessionState as Session
from management_app.theme import var

# Radix knows no trigger for this dialog. After a confirmed restart the running session is over,
# so the focus goes to the message field in a text session. In a voice session it goes to the
# microphone once that can start the next one, and waits in the thread. The next text session can
# be live before the dialog has closed; the message field then has the focus and keeps it.
RETURN_FOCUS = """() => {
    const find = name => document.getElementById("test-" + name);
    if (document.activeElement === find("text")) return;
    const asked = find("revision-choice")?.dataset.asked;
    const target = !find("end-action")?.hidden ? find(asked || "voice-choice") :
        !find("text-chip")?.hidden ? find("text") :
        find("voice-action")?.disabled ? find("messages") : find("voice-action");
    target?.focus();
}"""


def _option(voice: Voice) -> rx.Component:
    return cast(
        rx.Component,
        rx.select.item(
            voice["name"],
            rx.cond(
                voice["details"] != "",
                rx.el.span(
                    voice["details"], color=var("fg-muted"), margin_inline_start=var("sp-8")
                ),
            ),
            rx.cond(
                voice["default"],
                rx.el.span(chip("Published voice", size="sm"), margin_inline_start=var("sp-8")),
            ),
            rx.cond(Session.voice_value == voice["id"], icon("i-check", size=14)),
            value=voice["id"],
            text_value=voice["name"],
            class_name="allegro-control allegro-option",
        ),
    )


def _group(group: VoiceGroup) -> rx.Component:
    return cast(
        rx.Component,
        rx.select.group(
            rx.select.label(group["language"]),
            rx.foreach(group["voices"], _option),
        ),
    )


# Radix puts the label of a choice in one inner span.
TRIGGER_STYLE = {
    "& .rt-SelectTriggerInner > span": {
        "display": "flex",
        "align_items": "center",
        "gap": f"{var('v-8')} {var('sp-8')}",
    }
}


def _language(name: rx.Var[str]) -> rx.Component:
    return cast(
        rx.Component,
        rx.select.item(
            name,
            rx.cond(Session.language_value == name, icon("i-check", size=14)),
            value=name,
            text_value=name,
            class_name="allegro-control allegro-option",
        ),
    )


def language_picker() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.select.root(
                rx.select.trigger(
                    rx.el.span("Expected language", color=var("fg-muted")),
                    rx.el.span(Session.language_name),
                    icon("i-chev-d", size=14),
                    id="test-language-choice",
                    aria_label="Expected language: " + Session.language_name,
                    aria_describedby="test-language-reason",
                    class_name="allegro-control allegro-select",
                    style=TRIGGER_STYLE,
                ),
                rx.select.content(
                    rx.select.item(
                        "Published language",
                        rx.cond(Session.language_value == PUBLISHED, icon("i-check", size=14)),
                        value=PUBLISHED,
                        class_name="allegro-control allegro-option",
                    ),
                    rx.foreach(Session.languages, _language),
                    position="popper",
                    align="start",
                    class_name="allegro-popup",
                ),
                value=Session.language_value,
                on_change=Session.pick_language,
                disabled=Session.language_disabled != "",
            ),
            rx.el.span(
                Session.language_note,
                id="test-language-reason",
                color=var("fg-muted"),
                font_size=var("fs-12"),
            ),
            display="flex",
            flex_wrap="wrap",
            align_items="center",
            gap=f"{var('v-8')} {var('sp-8')}",
            min_width="0",
        ),
    )


def voice_picker() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.select.root(
                rx.select.trigger(
                    rx.el.span("Voice", color=var("fg-muted")),
                    rx.el.span(Session.voice_name),
                    icon("i-chev-d", size=14),
                    id="test-voice-choice",
                    aria_label="Voice: " + Session.voice_name,
                    aria_describedby="test-voice-reason",
                    class_name="allegro-control allegro-select",
                    style=TRIGGER_STYLE,
                ),
                rx.select.content(
                    rx.cond(
                        Session.own_voice == "",
                        rx.select.item(
                            "Published voice",
                            rx.cond(Session.voice_value == PUBLISHED, icon("i-check", size=14)),
                            value=PUBLISHED,
                            class_name="allegro-control allegro-option",
                        ),
                    ),
                    rx.foreach(Session.voices, _group),
                    position="popper",
                    align="start",
                    class_name="allegro-popup",
                ),
                value=Session.voice_value,
                on_change=Session.pick,
                disabled=Session.voice_disabled != "",
            ),
            rx.el.span(
                Session.voice_note,
                id="test-voice-reason",
                color=var("fg-muted"),
                font_size=var("fs-12"),
            ),
            display="flex",
            flex_wrap="wrap",
            align_items="center",
            gap=f"{var('v-8')} {var('sp-8')}",
            min_width="0",
        ),
    )


def restart_dialog() -> rx.Component:
    return cast(
        rx.Component,
        rx.alert_dialog.root(
            rx.alert_dialog.content(
                rx.alert_dialog.title("Restart the session?"),
                rx.alert_dialog.description(
                    "This session ends, and a new one starts with ",
                    rx.cond(
                        Session.restart_revision != "",
                        Session.restart_revision,
                        "the other voice",
                    ),
                    rx.cond(
                        Session.mode == "speech", " once you press the microphone.", " right away."
                    ),
                ),
                rx.flex(
                    # A handler of its own would hide this button from Radix, which focuses it.
                    rx.alert_dialog.cancel(rx.button("Cancel", variant="soft")),
                    rx.alert_dialog.action(
                        rx.button("Restart", on_click=Session.confirm_restart),
                    ),
                    justify="end",
                    gap=f"{var('v-10')} {var('sp-10')}",
                    margin_top=var("v-20"),
                ),
                on_close_auto_focus=rx.call_function(RETURN_FOCUS),
            ),
            open=Session.restart_open,
            on_open_change=Session.cancel_restart,
        ),
    )
