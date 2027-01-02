"""Channels page of the Console v2 shell (editor role): settings by section.

A section menu, the settings of the open section and, for Voice and Text, how a turn is built.
It shares the draft, the checks and the publishing of the legacy Settings page (`SettingsState`).
Service shows live health instead of settings (`StatusState`).
"""

from typing import Any, cast

import reflex as rx
from reflex.event import EventHandler

from management_app.components.configuration_graph import Interval
from management_app.components.control_fields import field as text_field
from management_app.components.control_fields import text_input, textarea
from management_app.components.control_selection import slider, switch
from management_app.components.controls import button, chip
from management_app.components.display import card, page_container, page_header
from management_app.components.frame import page_content, saved_changes
from management_app.components.icons import IconName, icon
from management_app.components.service_health import service_health
from management_app.components.states import inline_notice
from management_app.components.voice_sample import voice_sample
from management_app.pages.community_agent import NOTICE_SECONDS
from management_app.services.brand_voice import STYLE_EXAMPLES, STYLE_LIMIT
from management_app.services.default_prompts import TEXT_LIMITS
from management_app.state.settings import (
    ADD_WORD,
    ALL_LANGUAGES,
    IDLE_HELP,
    INTRODUCTION_DEFAULTS,
    INTRODUCTION_FIXED,
    INTRODUCTION_HELP,
    INTRODUCTION_HONEST,
    INTRODUCTION_OWN,
    SECTION_LABELS,
    SETTING_LABELS,
    SettingsState,
)
from management_app.state.status import StatusState
from management_app.theme import var

STATE = cast(Any, SettingsState)
SET_TEXT = cast(EventHandler, SettingsState.set_text)
RESTORE_TEXT = cast(EventHandler, SettingsState.restore_text)
STACKED = "@media (max-width: 1180px)"
EXPLAINED = '&:is([data-section="voice"], [data-section="text"])'
MUTED = {"margin": "0", "font_size": var("fs-12"), "color": var("fg-muted")}
# The play button of a voice and the text below it, in the row that holds them.
SAMPLE = {
    # Above the clickable area of the voice choice.
    "& > button": {"z_index": "1", "flex": "none", "border_radius": var("r-pill")},
    "& > button:enabled": {"background": var("voice-soft"), "color": var("voice-ink")},
    "& .allegro-voice-note": {"font_size": var("fs-12"), "color": var("fg-muted")},
}
ROW = {
    "display": "flex",
    "flex_wrap": "wrap",
    "align_items": "center",
    "gap": f"{var('v-8')} {var('sp-8')}",
}
# In a narrow card, the language and Remove stand below the two texts.
WORD_ROW = {
    "display": "grid",
    "grid_template_columns": "minmax(0, 1fr) minmax(0, 1fr) minmax(0, 150px) 76px",
    "align_items": "center",
    "gap": f"{var('v-8')} {var('sp-8')}",
    "@container words (max-width: 560px)": {
        "grid_template_columns": "minmax(0, 1fr) minmax(0, 1fr)",
        "& > span:nth-of-type(3)": {"display": "none"},
    },
}


def _marks(name: str, default: Any = None) -> rx.Component:
    """Whether the setting is the shipped default and whether it differs from live."""
    return cast(
        rx.Component,
        rx.fragment(
            rx.fragment() if default is None else rx.cond(default, chip("Default", size="sm")),
            rx.cond(STATE.changed[name], chip("Changed", variant="draft", size="sm")),
        ),
    )


def _error_text(name: str) -> rx.Var[str]:
    return cast(
        rx.Var[str],
        rx.cond(STATE.field_errors.contains(name), STATE.field_errors[name], "").to(str),
    )


def _error(name: str) -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            STATE.field_errors.contains(name),
            rx.el.span(
                STATE.field_errors[name], id=f"channels-{name}-error", class_name="allegro-error"
            ),
        ),
    )


def _setting(name: str, help_text: Any, *children: Any) -> rx.Component:
    """One setting as a named group, described by its visible help and any error."""
    return cast(
        rx.Component,
        rx.el.div(
            *children,
            rx.el.p(help_text, id=f"channels-{name}-help", style=MUTED),
            _error(name),
            role="group",
            aria_label=SETTING_LABELS[name],
            aria_describedby=f"channels-{name}-help channels-{name}-error",
            display="grid",
            align_content="start",
            gap=f"{var('v-8')} {var('sp-8')}",
            min_width="0",
        ),
    )


def _restore(on_click: Any, default: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            button(
                "Restore default",
                variant="ghost",
                size="sm",
                on_click=on_click,
                disabled=STATE.read_only | default,
            ),
            margin_left="auto",
        ),
    )


def _text(name: str, help_text: str) -> rx.Component:
    default = STATE.defaulted[name].to(bool)
    label = SETTING_LABELS[name]
    return card(
        rx.el.div(
            text_field(
                f"channels-{name}",
                label,
                textarea(
                    rx.cond(STATE.texts.contains(name), STATE.texts[name], "").to(str),
                    on_change=lambda value, _edit, _reset: SET_TEXT(name, value),
                    reset_id=STATE.reset_id,
                    read_only=STATE.read_only,
                ),
                chip=rx.fragment(_marks(name, default), _restore(RESTORE_TEXT(name), default)),
                hint=help_text,
                error=_error_text(name),
                byte_limit=TEXT_LIMITS[name][1],
            ),
            role="group",
            aria_label=label,
        )
    )


def _switch(name: str, help_text: str, checked: Any, on_change: Any, *extra: Any) -> rx.Component:
    return _setting(
        name,
        help_text,
        rx.el.div(
            switch(
                SETTING_LABELS[name],
                checked,
                on_change=on_change,
                disabled=STATE.read_only,
            ),
            *extra,
            style=ROW,
        ),
    )


def _language(language: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.button(
            language,
            type="button",
            aria_pressed=STATE.voice_language == language,
            on_click=STATE.set_voice_language(language),
            class_name="allegro-control allegro-segment",
        ),
    )


def _voice(voice: Any) -> rx.Component:
    """The play button beside the voice choice, whose clickable area covers the rest of the card."""
    chosen = STATE.voice == voice["id"]
    choice = rx.el.label(
        rx.el.input(
            type="radio",
            name="channels-voice",
            value=voice["id"],
            checked=chosen,
            on_change=STATE.set_voice(voice["id"]),
            class_name="allegro-sr-only",
        ),
        rx.el.span(
            rx.el.span(voice["name"], font_weight=var("fw-600")),
            rx.cond(voice["default"].to(bool), chip("Default", variant="voice", size="sm")),
            style=ROW,
        ),
        rx.el.span(
            voice["language"],
            rx.cond(voice["details"] != "", " · " + voice["details"].to(str), ""),
            font_size=var("fs-12"),
            color=var("fg-muted"),
        ),
        display="grid",
        gap="2px",
        cursor="pointer",
        _after={"content": "''", "position": "absolute", "inset": "0"},
    )
    return cast(
        rx.Component,
        rx.cond(
            (STATE.voice_language == ALL_LANGUAGES) | (STATE.voice_language == voice["language"]),
            rx.el.div(
                voice_sample(
                    choice,
                    voice=voice["id"].to(str),
                    name=voice["name"].to(str),
                    available=voice["sample"].to(bool),
                ),
                rx.cond(chosen, rx.el.span(icon("i-check", size=18), color=var("voice-ink"))),
                class_name="allegro-voice",
                style={
                    "position": "relative",
                    "display": "flex",
                    "align_items": "center",
                    "gap": f"{var('v-10')} {var('sp-10')}",
                    "padding": f"{var('v-10')} {var('sp-10')}",
                    "border": f"1px solid {var('control-line')}",
                    "border_radius": var("r-10"),
                    "background": var("surface-2"),
                    "&:has(:checked)": {
                        "border_color": var("voice-ink"),
                        "box_shadow": f"0 0 0 1px {var('voice-ink')}",
                    },
                    "&:has(input:focus-visible)": {
                        "outline": f"2px solid {var('focus')}",
                        "outline_offset": "3px",
                    },
                    **SAMPLE,
                    "& > .allegro-voice-choice": {"flex": "1", "min_width": "0"},
                },
            ),
        ),
    )


def _voices() -> rx.Component:
    return card(
        _setting(
            "voice",
            "The voice spoken replies use in voice conversations.",
            rx.el.div(
                rx.el.p(
                    "Selected: ",
                    rx.el.strong(STATE.voice_name),
                    margin="0",
                    data_testid="channels-voice-name",
                ),
                _marks("voice"),
                rx.cond(
                    ~STATE.read_only,
                    rx.el.div(
                        rx.foreach(STATE.voice_languages, _language),
                        role="group",
                        aria_label="Filter voices by language",
                        class_name="allegro-control allegro-segments",
                        margin_left="auto",
                    ),
                ),
                style=ROW,
            ),
            _missing(STATE.voice_notice),
            rx.cond(
                ~STATE.read_only,
                rx.el.div(
                    rx.foreach(STATE.voices, _voice),
                    role="radiogroup",
                    aria_label="Voices",
                    display="grid",
                    grid_template_columns="repeat(auto-fill, minmax(min(100%, 210px), 1fr))",
                    gap=f"{var('v-10')} {var('sp-10')}",
                ),
            ),
        ),
        title="Voice",
        subtext=rx.cond(STATE.read_only, "", STATE.voice_summary),
    )


def _select(label: Any, value: Any, on_change: Any, *options: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.select(
            *options,
            value=value,
            on_change=on_change,
            disabled=STATE.read_only,
            aria_label=label,
            class_name="allegro-control allegro-select",
            width="min(100%, 280px)",
        ),
    )


def _missing(message: Any) -> rx.Component:
    """What calls do instead of a choice that the catalog no longer has, next to its control."""
    return cast(
        rx.Component,
        rx.cond(message != "", rx.el.div(inline_notice("warning", message), flex="1 0 100%")),
    )


def _language_voice(row: Any) -> rx.Component:
    """One language: its name, its voice and the play button of that voice."""
    language, choice = row["language"].to(str), row["choice"].to(str)
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.span(language, flex="0 0 110px", overflow_wrap="anywhere"),
            _select(
                f"Voice for {language}",
                choice,
                lambda value: STATE.set_language_voice(language, value),
                rx.el.option("Same as otherwise", value=""),
                rx.foreach(
                    row["voices"].to(list[dict[str, str]]),
                    lambda voice: rx.el.option(voice["label"], value=voice["id"]),
                ),
            ),
            rx.cond(
                row["offered"].to(bool),
                # The key makes a new button for each voice, so that the last one stops.
                rx.el.div(
                    voice_sample(
                        rx.fragment(),
                        voice=choice,
                        name=row["name"].to(str),
                        available=row["sample"].to(bool),
                    ),
                    key=choice,
                    style=ROW | SAMPLE,
                ),
            ),
            _missing(row["notice"].to(str)),
            style=ROW,
        ),
    )


def _word(row: Any, index: Any) -> Any:
    """One entry: two text fields, a language and Remove, each named after the word."""
    key = row["key"].to(str)
    name = rx.cond(row["word"] != "", row["word"], f"word {index + 1}").to(str)

    def text(field: str, label: Any, **options: Any) -> Any:
        return rx.el.input(
            default_value=row[field],
            data_server_text=row[field],
            on_change=lambda value: STATE.set_word(key, field, value),
            read_only=STATE.read_only,
            auto_complete="off",
            aria_label=label,
            aria_describedby="channels-pronunciations-error",
            class_name="allegro-control allegro-editor allegro-input",
            **options,
        )

    return rx.el.li(
        text("word", f"Word {index + 1}", auto_focus=key == STATE.focused_word),
        text("sayAs", f"How to say {name}"),
        _select(
            f"Language for {name}",
            row["language"].to(str),
            lambda value: STATE.set_word(key, "language", value),
            rx.el.option(ALL_LANGUAGES, value=""),
            rx.foreach(
                STATE.word_languages, lambda language: rx.el.option(language, value=language)
            ),
        ),
        button(
            "Remove",
            variant="ghost",
            size="sm",
            on_click=STATE.remove_word(key),
            disabled=STATE.read_only,
            accessible_name=f"Remove {name}",
        ),
        key=key,
        style=WORD_ROW,
    )


def _pronunciation() -> rx.Component:
    words = STATE.pronunciations
    return card(
        _setting(
            "pronunciations",
            'How names are said, in simple letters: "Allegro" is "a-LEG-roh". The voice uses the '
            "words for the language in which a call starts, and those for all languages. Agents "
            "and text conversations don't change.",
            rx.cond(
                words.length() > 0,
                rx.el.div(
                    *(rx.el.span(title) for title in ("Word", "How to say it", "Language")),
                    aria_hidden="true",
                    style=MUTED | WORD_ROW,
                ),
            ),
            rx.el.ul(
                rx.foreach(words, _word),
                style={"display": "grid", "gap": var("v-10"), "padding": "0", "list_style": "none"},
            ),
            rx.el.div(
                button(
                    "Add a word",
                    icon="i-plus",
                    size="sm",
                    on_click=STATE.add_word,
                    disabled=STATE.read_only | (words.length() >= STATE.word_limit),
                    element_id=ADD_WORD,
                ),
                rx.el.span(
                    f"{words.length()} of {STATE.word_limit} words", role="status", style=MUTED
                ),
                _marks("pronunciations"),
                style=ROW,
            ),
        ),
        title=SETTING_LABELS["pronunciations"],
    )


def _languages() -> rx.Component:
    return card(
        rx.el.div(
            _setting(
                "expectedLanguage",
                "The language a call starts in, unless whoever starts it names another one. The "
                "shipped texts greet in this language. If the workflow has its own voice texts, "
                "change the start language there too.",
                rx.el.div(
                    rx.el.strong(SETTING_LABELS["expectedLanguage"]),
                    _select(
                        SETTING_LABELS["expectedLanguage"],
                        STATE.shown_language,
                        STATE.set_expected_language,
                        rx.foreach(STATE.languages, lambda name: rx.el.option(name, value=name)),
                    ),
                    _marks("expectedLanguage"),
                    _missing(STATE.language_notice),
                    style=ROW,
                ),
            ),
            _setting(
                "languageVoices",
                "A call that starts in one of these languages uses its voice and keeps it until "
                "the end. The other languages use the voice chosen above.",
                rx.el.div(
                    rx.el.strong(SETTING_LABELS["languageVoices"]),
                    _marks("languageVoices"),
                    style=ROW,
                ),
                rx.el.ul(
                    rx.foreach(STATE.language_rows, _language_voice),
                    display="grid",
                    gap=f"{var('v-10')} {var('sp-10')}",
                    margin="0",
                    padding="0",
                    list_style="none",
                ),
            ),
            display="grid",
            gap=f"{var('v-24')} {var('sp-24')}",
        ),
        title="Languages",
    )


def _timing() -> rx.Component:
    return card(
        rx.el.div(
            _setting(
                "idleTimeoutSeconds",
                f"30 to 120 seconds. {IDLE_HELP}",
                rx.cond(
                    STATE.idle_seconds > 0,
                    slider(
                        SETTING_LABELS["idleTimeoutSeconds"],
                        STATE.idle_seconds,
                        minimum=30,
                        maximum=120,
                        step=1,
                        unit=" s",
                        spoken_unit="seconds",
                        on_change=lambda value, _edit, _reset: STATE.set_idle(value.to_string()),
                        reset_id=STATE.reset_id,
                        disabled=STATE.read_only,
                    ),
                    rx.el.span(SETTING_LABELS["idleTimeoutSeconds"] + ": unknown"),
                ),
                rx.el.div(_marks("idleTimeoutSeconds")),
            ),
            _switch(
                "quietHandover",
                "When on, the speaking model gets a short silent note that the work started each "
                "time it hands a request to the agents.",
                STATE.quiet_handover,
                STATE.set_quiet_handover,
                _marks("quietHandover", STATE.quiet_default),
                _restore(STATE.restore_quiet_handover, STATE.quiet_default),
            ),
            display="grid",
            grid_template_columns="repeat(auto-fit, minmax(min(100%, 280px), 1fr))",
            gap=f"{var('v-24')} {var('sp-24')}",
        ),
        title="Conversation timing",
    )


def _layer(mark: str, label: str, place: str) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.strong(mark, color=var("fg-muted"), min_width=var("sp-14")),
            rx.el.span(label, flex="1", min_width="0"),
            rx.el.span(place, font_size=var("fs-12"), color=var("fg-muted")),
            display="flex",
            align_items="baseline",
            gap=f"{var('v-8')} {var('sp-8')}",
            padding=f"{var('v-6')} {var('sp-10')}",
            background=var("surface"),
            border=f"1px solid {var('line')}",
            border_radius=var("r-8"),
        ),
    )


def _receiver(symbol: IconName, name: str, family: str, note: str, *layers: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.section(
            rx.el.h3(
                icon(symbol, size=18),
                name,
                style=ROW | {"margin": "0", "font_size": var("fs-13")},
            ),
            rx.el.ol(
                *layers,
                display="grid",
                gap=f"{var('v-6')} {var('sp-6')}",
                margin="0",
                padding="0",
                list_style="none",
            ),
            rx.el.p(note, style=MUTED),
            aria_label=name,
            display="grid",
            gap=f"{var('v-8')} {var('sp-8')}",
            padding=f"{var('v-12')} {var('sp-12')}",
            background=var("surface-2"),
            border=f"1px solid {var(f'{family}-line')}",
            border_radius=var("r-10"),
        ),
    )


def _speaking_style() -> rx.Component:
    return card(
        rx.el.div(
            text_field(
                "channels-speakingStyle",
                "How the brand speaks",
                textarea(
                    STATE.speaking_style,
                    mode="prose",
                    on_change=lambda value, _edit, _reset: STATE.set_speaking_style(value),
                    reset_id=STATE.reset_id,
                    read_only=STATE.read_only,
                ),
                chip=_marks("speakingStyle"),
                hint="The tone of the voice in every call. It can't change the voice's rules.",
                error=_error_text("speakingStyle"),
            ),
            rx.el.p(f"{STATE.style_length} of {STYLE_LIMIT} characters", style=MUTED),
            rx.el.div(
                *(
                    button(
                        text,
                        size="sm",
                        on_click=STATE.set_speaking_style(text, True),
                        disabled=STATE.read_only,
                    )
                    for text in STYLE_EXAMPLES
                ),
                role="group",
                aria_label="Examples",
                style=ROW
                | {
                    "& button": {"height": "auto", "white_space": "normal", "line_height": "1.4"},
                    "& button .allegro-label": {"flex": "0 1 auto", "padding_block": var("sp-4")},
                },
            ),
            style={"display": "grid", "gap": var("v-10")},
        ),
        title=SETTING_LABELS["speakingStyle"],
    )


def _voice_explainer() -> rx.Component:
    return card(
        rx.el.div(
            _receiver(
                "i-mic",
                "Frontend model",
                "voice",
                "Listens, speaks and manages turn-taking. It never sees the agents' instructions.",
                _layer("A", SETTING_LABELS["voiceInstructions"], "this page"),
                _layer("B", "Speaking style and pronunciation", "this page"),
                _layer("C", "What each community handles", "Studio"),
            ),
            rx.el.p(
                icon("i-handover", size=14),
                "hands over the request, gets back text to say",
                style=MUTED | ROW | {"justify_content": "center"},
            ),
            _receiver(
                "i-bot",
                "Backend agent",
                "agent",
                "Does the work. Parts that are empty are left out.",
                _layer("1", SETTING_LABELS["voicePlatformRules"], "this page"),
                _layer("2", SETTING_LABELS["voiceGlobalPrompt"], "this page"),
                _layer("3", "Agent prompt", "Studio"),
                _layer("4", "Voice addition", "Studio"),
            ),
            rx.el.p(
                "In text conversations there is no frontend model: the same agents answer "
                "directly, with the text platform rules, global prompt and addition.",
                style=MUTED,
            ),
            display="grid",
            gap=f"{var('v-10')} {var('sp-10')}",
        ),
        title="How a voice turn is built",
    )


def _text_explainer() -> rx.Component:
    return card(
        _receiver(
            "i-bot",
            "Agent",
            "agent",
            "Answers directly, without a frontend model. Parts that are empty are left out.",
            _layer("1", "Text platform rules", "this page"),
            _layer("2", "Text global prompt", "this page"),
            _layer("3", "Agent prompt", "Studio"),
            _layer("4", "Text addition", "Studio"),
        ),
        title="How a text turn is built",
    )


def _voice_section() -> rx.Component:
    return cast(
        rx.Component,
        rx.fragment(
            _voices(),
            rx.el.div(_pronunciation(), container="words / inline-size", min_width="0"),
            _speaking_style(),
            _languages(),
            _timing(),
            _text(
                "voiceInstructions",
                "Guide the model that speaks with the caller. It never sees the agents' "
                "instructions.",
            ),
            _text(
                "voicePlatformRules",
                "Added first to every agent's instructions in voice conversations.",
            ),
            _text(
                "voiceGlobalPrompt",
                "Added after the platform rules for every agent in voice conversations.",
            ),
        ),
    )


def _reply_limit() -> rx.Component:
    name = "maxOutputTokens"
    return card(
        rx.el.div(
            text_field(
                f"channels-{name}",
                f"{SETTING_LABELS[name]} (tokens)",
                text_input(
                    SettingsState.reply_limit,
                    on_change=lambda value, _edit, _reset: STATE.set_max_tokens(value),
                    reset_id=STATE.reset_id,
                    read_only=STATE.read_only,
                ),
                chip=_marks(name),
                error=_error_text(name),
            ),
            rx.el.p(STATE.tokens_note, style=MUTED),
            role="group",
            aria_label=SETTING_LABELS[name],
            display="grid",
            gap=f"{var('v-8')} {var('sp-8')}",
        ),
        title="Text replies",
    )


def _text_section() -> rx.Component:
    return cast(
        rx.Component,
        rx.fragment(
            _reply_limit(),
            _text(
                "textPlatformRules",
                "Added first to every agent's instructions in text conversations.",
            ),
            _text(
                "textGlobalPrompt",
                "Added after the platform rules for every agent in text conversations.",
            ),
        ),
    )


def _handovers_section() -> rx.Component:
    return card(
        _switch(
            "announceAgentChanges",
            "When off, agents hand over to each other without saying so.",
            STATE.announce_changes,
            STATE.set_announce_changes,
            _marks("announceAgentChanges"),
        ),
        title=SECTION_LABELS["handovers"],
    )


def _introduction_section() -> rx.Component:
    name = "aiIntroduction"
    default = STATE.introduction_default
    return card(
        rx.el.div(
            rx.el.p(INTRODUCTION_FIXED, style=MUTED),
            rx.el.p(INTRODUCTION_HONEST, style=MUTED),
            text_field(
                f"channels-{name}",
                SETTING_LABELS[name],
                text_input(
                    STATE.introduction,
                    on_change=lambda value, _edit, _reset: STATE.set_introduction(value),
                    reset_id=STATE.reset_id,
                    read_only=STATE.read_only,
                ),
                hint=INTRODUCTION_HELP,
                error=_error_text(name),
            ),
            rx.el.div(
                _marks(name, default),
                rx.el.span(
                    rx.cond(default, INTRODUCTION_DEFAULTS, INTRODUCTION_OWN), min_width="0"
                ),
                _restore(STATE.restore_introduction, default),
                style=ROW,
            ),
            role="group",
            aria_label=SETTING_LABELS[name],
            display="grid",
            gap=f"{var('v-10')} {var('sp-10')}",
        ),
        title=SECTION_LABELS["introduction"],
    )


def _menu_item(key: str, label: str, symbol: IconName) -> rx.Component:
    planned = key == "telephony"
    props: dict[str, Any] = (
        {
            "aria_disabled": True,
            "aria_describedby": "channels-telephony-help",
            "tab_index": -1,
        }
        if planned
        else {
            "aria_current": rx.cond(STATE.section == key, "true", "false"),
            "on_click": [STATE.set_section(key), StatusState.load]
            if key == "service"
            else STATE.set_section(key),
        }
    )
    return cast(
        rx.Component,
        rx.el.button(
            icon(symbol, size=18),
            rx.el.span(label, flex="1", text_align="start", overflow_wrap="normal"),
            chip("Planned", size="sm")
            if planned
            else rx.cond(STATE.changed_sections[key], chip("Changed", variant="draft", size="sm")),
            type="button",
            style={
                "font": "inherit",
                "display": "flex",
                "flex_wrap": "wrap",
                "align_items": "center",
                "gap": f"{var('v-4')} {var('sp-10')}",
                "min_height": "36px",
                "padding": f"{var('v-4')} {var('sp-10')}",
                "border": "none",
                "border_radius": var("r-8"),
                "background": "none",
                "color": var("fg-muted" if planned else "fg-2"),
                "cursor": "default" if planned else "pointer",
                '&[aria-current="true"]': {
                    "background": var("active-bg"),
                    "color": var("fg"),
                    "font_weight": var("fw-600"),
                    "box_shadow": f"inset 3px 0 0 {var('voice-ink')}",
                },
            },
            **props,
        ),
    )


def _menu() -> rx.Component:
    return card(
        rx.el.nav(
            _menu_item("voice", SECTION_LABELS["voice"], "i-mic"),
            _menu_item("text", SECTION_LABELS["text"], "i-chat"),
            _menu_item("telephony", "Telephony", "i-phone"),
            _menu_item("handovers", SECTION_LABELS["handovers"], "i-handover"),
            _menu_item("introduction", SECTION_LABELS["introduction"], "i-bot"),
            _menu_item("service", SECTION_LABELS["service"], "i-status"),
            aria_label="Channel sections",
            display="grid",
            grid_template_columns="repeat(auto-fit, minmax(min(100%, 210px), 1fr))",
            gap=f"{var('v-4')} {var('sp-4')}",
        ),
        rx.el.p(
            "Telephony is planned and not available yet.",
            id="channels-telephony-help",
            style=MUTED | {"margin_top": var("v-10")},
        ),
    )


def _reload_notice(message: Any, on_click: Any, role: str, test_id: str) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.span(message),
            button("Reload", size="sm", on_click=on_click),
            role=role,
            data_testid=test_id,
            style=ROW,
            padding=f"{var('v-10')} {var('sp-12')}",
            color=var("warn-ink"),
            background=var("warn-soft"),
            border=f"1px solid {var('warn-line')}",
            border_radius=var("r-10"),
        ),
    )


def _notices(personal: bool) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(
                STATE.read_only,
                rx.el.div(
                    inline_notice(
                        "warning",
                        "The conversation service cannot be reached, so the voices and limits it "
                        "supports are unknown. Settings are read-only until it is reachable "
                        "again.",
                    ),
                    role="status",
                    data_testid="settings-read-only",
                ),
            ),
            rx.cond(
                STATE.notice_revision > 0,
                _reload_notice(
                    "Another manager published revision "
                    + STATE.notice_revision.to(str)
                    + ". Your settings are unchanged.",
                    STATE.reload,
                    "status",
                    "settings-revision-notice",
                ),
            ),
            rx.cond(
                STATE.conflict != "",
                _reload_notice(
                    STATE.conflict,
                    STATE.reload if personal else STATE.rebase,
                    "alert",
                    "settings-conflict",
                ),
            ),
            rx.cond(
                STATE.field_errors.length() > 0,
                rx.el.p(
                    f"Not {'saved' if personal else 'published'}. "
                    "Correct the settings marked with an error.",
                    role="alert",
                    margin="0",
                    color=var("danger-ink"),
                ),
            ),
            rx.el.p(STATE.message, role="status", margin="0", data_testid="settings-status"),
            display="grid",
            gap=f"{var('v-8')} {var('sp-8')}",
            margin_bottom=var("v-14"),
        ),
    )


def _confirmation() -> rx.Component:
    return cast(
        rx.Component,
        rx.alert_dialog.root(
            rx.alert_dialog.content(
                rx.alert_dialog.title("Publish changed platform rules?"),
                rx.alert_dialog.description(
                    "This can break voice or text behavior. Publish anyway?"
                ),
                rx.flex(
                    # A handler of its own would hide this button from Radix, which focuses it.
                    rx.alert_dialog.cancel(rx.button("Cancel", variant="soft")),
                    rx.alert_dialog.action(
                        rx.button(
                            "Publish anyway", color_scheme="red", on_click=STATE.publish_confirmed
                        )
                    ),
                    justify="end",
                    gap=f"{var('v-10')} {var('sp-10')}",
                    margin_top=var("v-20"),
                ),
                # The state opens the dialog, so Radix knows no trigger to focus again.
                on_close_auto_focus=rx.call_function(
                    "() => document.querySelector('[aria-label=\"Publish settings\"]')?.focus()"
                ),
            ),
            open=STATE.confirm_open,
            on_open_change=STATE.cancel_confirmation,
        ),
    )


def _sections() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            _menu(),
            rx.el.div(
                rx.match(
                    STATE.section,
                    ("text", _text_section()),
                    ("handovers", _handovers_section()),
                    ("introduction", _introduction_section()),
                    ("service", service_health(details=True)),
                    _voice_section(),
                ),
                display="grid",
                grid_template_columns="minmax(0, 1fr)",
                gap=f"{var('v-14')} {var('sp-14')}",
                min_width="0",
            ),
            rx.match(
                STATE.section,
                ("voice", _voice_explainer()),
                ("text", _text_explainer()),
                rx.fragment(),
            ),
            data_section=STATE.section,
            style={
                "display": "grid",
                "font_size": var("fs-13"),
                "align_items": "start",
                "gap": f"{var('v-14')} {var('sp-14')}",
                "grid_template_columns": "220px minmax(0, 1fr)",
                EXPLAINED: {
                    "grid_template_columns": "220px minmax(0, 1fr) 320px",
                },
                STACKED: {f"&, {EXPLAINED}": {"grid_template_columns": "minmax(0, 1fr)"}},
            },
        ),
    )


def channels_content(*, personal: bool = False) -> rx.Component:
    unavailable = STATE.read_only | STATE.loading | (STATE.error != "")
    saved = saved_changes("settings", STATE.busy | STATE.dirty) if personal else None
    return page_container(
        page_header(
            "Channels",
            subtitle="How Allegro sounds and writes. "
            + (
                "Save settings to your personal draft. Other editors can read it. "
                "Live stays unchanged."
                if personal
                else "Published changes apply to new conversations; running ones keep their values."
            ),
            actions=[
                button(
                    "Save draft" if personal else "Publish settings",
                    variant="primary",
                    on_click=STATE.publish,
                    disabled=unavailable | ~STATE.dirty if personal else unavailable,
                    busy=STATE.busy,
                )
            ],
        ),
        *(
            ()
            if personal
            else (Interval.create(seconds=NOTICE_SECONDS, on_tick=STATE.check_revision),)
        ),
        page_content(
            loading=STATE.loading,
            error=STATE.error,
            on_retry=STATE.load,
            content=rx.cond(
                STATE.error == "",
                rx.fragment(saved, _notices(personal), _sections())
                if personal
                else rx.fragment(_notices(personal), _sections(), _confirmation()),
            ),
        ),
    )
