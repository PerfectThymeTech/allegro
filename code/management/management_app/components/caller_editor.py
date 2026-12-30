"""The editor of a simulated caller, and the same caller as text for testers."""

from typing import Any, cast

import reflex as rx

from management_app.components.control_fields import field, text_input, textarea
from management_app.components.control_selection import Choice, segmented, stepper
from management_app.components.controls import button, chip
from management_app.components.display import card, facts, section_label
from management_app.components.evaluation_page import archive_menu, refused
from management_app.components.icons import icon
from management_app.components.states import inline_notice
from management_app.models.evaluation import PERSONA_SUGGESTIONS
from management_app.services.caller_background import NAMES
from management_app.state.callers import (
    CHANNELS,
    CURRENT_BUTTON,
    MENU_LABEL,
    MOST_CRITERIA,
    WRITTEN_NOTICE,
    CallersState,
)
from management_app.theme import var

STACK = {
    "display": "grid",
    "grid_template_columns": "minmax(0, 1fr)",
    "gap": f"{var('v-14')} {var('sp-14')}",
}
GROUP = {
    "display": "grid",
    "justify_items": "start",
    "gap": f"{var('v-8')} {var('sp-8')}",
    "min_width": "0",
}
COLUMNS = {
    "display": "grid",
    "grid_template_columns": "repeat(auto-fit, minmax(min(100%, 220px), 1fr))",
    "align_items": "start",
    "gap": f"{var('v-14')} {var('sp-14')}",
}
MUTED = {"margin": "0", "font_size": var("fs-12"), "color": var("fg-muted")}
INPUT = "allegro-control allegro-editor allegro-input"
PERSONA = {
    "languageAccent": "Language and accent",
    "background": "Background",
    "mood": "Mood",
    "interruptions": "Interruptions",
}
HINTS = {"background": f"Only these add a sound to a voice call: {'; '.join(NAMES)}."}
BY_WORKFLOW = "As in the workflow"
NOTICE = (
    "A model wrote this text from your test. Check that no real names, numbers or addresses "
    "stay in it. Nothing is stored until you choose Save."
)


def _marks(judge: Any) -> rx.Component:
    """What blocks a release and what has to be removed, in words."""
    problem = judge["problem"].to(str)
    return cast(
        rx.Component,
        rx.fragment(
            rx.cond(judge["gate"].to(bool), chip("Blocks a release", variant="gating", size="sm")),
            rx.cond(problem != "", chip(problem, variant="warn", size="sm", icon="i-warn")),
        ),
    )


def _reading() -> rx.Component:
    caller = cast(Any, CallersState.saved)
    persona, limits = caller["persona"].to(dict), caller["limits"].to(dict)
    items = {"margin": "0", "padding_left": var("sp-20")}
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.p(caller["summary"].to(str), margin="0"),
            rx.el.div(
                section_label("Instructions"),
                rx.el.p(caller["instructions"].to(str), margin="0", white_space="pre-wrap"),
            ),
            facts(
                *((label, persona[key].to(str)) for key, label in PERSONA.items()),
                (
                    "Expected language",
                    rx.cond(persona.contains("language"), persona["language"], BY_WORKFLOW).to(str),
                ),
                ("Longest call", f"{limits['minutes'].to(int)} min"),
                ("Most turns", f"{limits['turns'].to(int)}"),
            ),
            rx.el.div(
                section_label("Success criteria"),
                rx.el.ul(
                    rx.foreach(caller["successCriteria"].to(list[str]), rx.el.li), style=items
                ),
            ),
            rx.el.div(
                section_label("Scored by"),
                rx.el.ul(
                    rx.foreach(
                        CallersState.scoring,
                        lambda judge: rx.el.li(judge["name"].to(str), " ", _marks(judge)),
                    ),
                    style=items,
                ),
            ),
            style=STACK,
        ),
    )


def _problem(key: str | rx.Var[str]) -> rx.Var[str]:
    """What is wrong with a field. A new caller doesn't start with complaints."""
    problems = cast(Any, CallersState.problems)
    shown = CallersState.dirty & problems.contains(key)
    return cast(rx.Var[str], rx.cond(shown, problems[key], "").to(str))


def _text(name: str, label: str) -> rx.Component:
    return field(
        f"caller-{name}",
        label,
        text_input(
            cast(Any, CallersState.draft)[name].to(str),
            on_change=cast(Any, CallersState.write)(name),
            reset_id=cast(rx.Var[int], CallersState.reset_id),
        ),
        error=_problem(name),
    )


def _trait(key: str, label: str) -> rx.Component:
    """A text field that suggests common answers and also accepts any other."""
    control, problem = f"caller-{key}", _problem(key)
    text = cast(Any, CallersState.draft)["persona"].to(dict)[key].to(str)
    hint = (
        [rx.el.span(HINTS[key], id=f"{control}-hint", class_name="allegro-hint")]
        if key in HINTS
        else []
    )
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(rx.el.label(label, html_for=control), class_name="allegro-label-row"),
            # The browser keeps the text, so an answer never replaces newer typing.
            rx.el.input(
                id=control,
                key=f"{key}-{CallersState.reset_id}",
                list=f"{control}-options",
                default_value=text,
                data_server_text=text,
                on_change=cast(Any, CallersState.describe)(key, CallersState.reset_id),
                auto_complete="off",
                aria_invalid=problem != "",
                aria_describedby=f"{control}-hint {control}-problem"
                if hint
                else f"{control}-problem",
                class_name=INPUT,
            ),
            rx.el.datalist(
                *(rx.el.option(value=answer) for answer in PERSONA_SUGGESTIONS[key]),
                id=f"{control}-options",
            ),
            *hint,
            rx.el.span(problem, id=f"{control}-problem", class_name="allegro-error"),
            class_name="allegro-field",
        ),
    )


def _language() -> rx.Component:
    persona = cast(Any, CallersState.draft)["persona"].to(dict)
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(
                rx.el.label("Expected language", html_for="caller-language"),
                class_name="allegro-label-row",
            ),
            rx.el.select(
                rx.el.option(BY_WORKFLOW, value=""),
                rx.foreach(CallersState.languages, lambda name: rx.el.option(name, value=name)),
                id="caller-language",
                value=rx.cond(persona.contains("language"), persona["language"], "").to(str),
                on_change=cast(Any, CallersState.pick_language),
                aria_describedby="caller-language-hint caller-language-problem",
                class_name="allegro-control allegro-select",
                width="100%",
            ),
            rx.el.span(
                "Only for voice calls: the call starts in this language and with its voice. ",
                CallersState.languages_note,
                id="caller-language-hint",
                class_name="allegro-hint",
            ),
            rx.el.span(
                _problem("language"), id="caller-language-problem", class_name="allegro-error"
            ),
            class_name="allegro-field",
            on_mount=CallersState.read_languages,
        ),
    )


def _limit(name: str, label: str, maximum: int, unit: str) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            section_label(label),
            stepper(
                label,
                cast(Any, CallersState.draft)["limits"].to(dict)[name].to(int),
                minimum=1,
                maximum=maximum,
                decrease=f"One {unit} less",
                increase=f"One {unit} more",
                on_change=cast(Any, CallersState.limit)(name),
                reset_id=cast(rx.Var[int], CallersState.reset_id),
            ),
            style=GROUP,
        ),
    )


def _criterion(text: Any, index: Any) -> rx.Component:
    problem = _problem(f"successCriteria.{index}")
    control = f"caller-criterion-{index}"
    criteria = cast(Any, CallersState.draft)["successCriteria"].to(list[str])
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.div(
                rx.el.input(
                    id=control,
                    default_value=text,
                    data_server_text=text,
                    on_change=cast(Any, CallersState.write_criterion)(
                        index, CallersState.criteria_id
                    ),
                    auto_focus=index == CallersState.focused,
                    auto_complete="off",
                    aria_label=f"Criterion {index + 1}",
                    aria_invalid=problem != "",
                    aria_describedby=f"{control}-problem",
                    class_name=INPUT,
                ),
                rx.icon_button(
                    icon("i-x", size=14),
                    type="button",
                    aria_label=f"Remove criterion {index + 1}",
                    on_click=cast(Any, CallersState.remove_criterion)(index),
                    disabled=criteria.length() == 1,
                    variant="ghost",
                    color_scheme="gray",
                ),
                display="grid",
                grid_template_columns="minmax(0, 1fr) auto",
                align_items="center",
                gap=f"{var('v-10')} {var('sp-10')}",
            ),
            rx.el.span(problem, id=f"{control}-problem", class_name="allegro-error"),
            key=f"{CallersState.criteria_id}-{index}",
        ),
    )


def _criteria() -> rx.Component:
    criteria = cast(Any, CallersState.draft)["successCriteria"].to(list[str])
    return cast(
        rx.Component,
        rx.el.div(
            section_label("Success criteria"),
            rx.el.ol(
                rx.foreach(criteria, _criterion),
                aria_label="Success criteria",
                margin="0",
                padding="0",
                list_style="none",
                display="grid",
                width="100%",
                gap=f"{var('v-8')} {var('sp-8')}",
            ),
            button(
                "Add criterion",
                icon="i-plus",
                size="sm",
                on_click=cast(Any, CallersState.add_criterion),
                disabled=criteria.length() >= MOST_CRITERIA,
            ),
            style=GROUP | {"justify_items": "stretch"},
        ),
    )


def _scoring() -> rx.Component:
    """More than one judge can be on, so every button is a toggle."""
    return cast(
        rx.Component,
        rx.el.div(
            section_label("Scored by"),
            rx.el.div(
                rx.foreach(
                    CallersState.scoring,
                    lambda judge: rx.el.button(
                        judge["name"].to(str),
                        " ",
                        _marks(judge),
                        key=judge["id"].to(str),
                        type="button",
                        aria_pressed=judge["chosen"].to(bool),
                        on_click=cast(Any, CallersState.score_with)(
                            judge["id"].to(str), ~judge["chosen"].to(bool)
                        ),
                        class_name="allegro-control allegro-segment",
                        flex_wrap="wrap",
                    ),
                ),
                role="group",
                aria_label="Scored by",
                aria_describedby="caller-judges-problem",
                class_name="allegro-control allegro-segments",
            ),
            rx.el.span(_problem("judges"), id="caller-judges-problem", class_name="allegro-error"),
            rx.el.p(
                "Only judges that fit the channel are offered. ",
                rx.link("Open Judges", href="/judges", underline="always"),
                style=MUTED,
            ),
            style=GROUP,
        ),
    )


def _editing() -> rx.Component:
    dirty = cast(rx.Var[bool], CallersState.dirty)
    problems = cast(Any, CallersState.problems)
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(
                CallersState.written,
                rx.el.div(
                    inline_notice("warning", NOTICE),
                    id=WRITTEN_NOTICE,
                    role="group",
                    aria_label=NOTICE,
                    tab_index=-1,
                    on_mount=rx.call_script(
                        f"document.getElementById('{WRITTEN_NOTICE}')?.focus()"
                    ),
                ),
            ),
            _text("name", "Name"),
            rx.el.div(
                section_label("Channel"),
                segmented(
                    "Channel",
                    [Choice(key, label) for key, label in CHANNELS.items()],
                    cast(Any, CallersState.draft)["channel"].to(str),
                    on_change=lambda key: cast(Any, CallersState.pick_channel)(key),
                ),
                rx.el.span(_problem("channel"), class_name="allegro-error"),
                style=GROUP,
            ),
            _text("summary", "Summary"),
            field(
                "caller-instructions",
                "Instructions",
                textarea(
                    cast(Any, CallersState.draft)["instructions"].to(str),
                    mode="prose",
                    max_height=360,
                    on_change=cast(Any, CallersState.write)("instructions"),
                    reset_id=cast(rx.Var[int], CallersState.reset_id),
                ),
                hint="Say what the caller wants and how they behave. "
                "Don't enter secrets or personal data.",
                error=_problem("instructions"),
                byte_limit=4096,
            ),
            rx.el.div(
                *(_trait(key, label) for key, label in PERSONA.items()), _language(), style=COLUMNS
            ),
            rx.el.div(
                _limit("minutes", "Longest call in minutes", 10, "minute"),
                _limit("turns", "Most turns", 50, "turn"),
                style=COLUMNS,
            ),
            _criteria(),
            _scoring(),
            refused(
                cast(rx.Var[str], CallersState.refusal),
                cast(rx.Var[bool], CallersState.outdated),
                on_load=CallersState.load_current,
                button_id=CURRENT_BUTTON,
            ),
            rx.el.div(
                button(
                    "Save",
                    variant="primary",
                    on_click=cast(Any, CallersState.save),
                    disabled=~dirty | (problems.length() > 0),
                    busy=cast(rx.Var[bool], CallersState.saving),
                ),
                rx.cond(dirty, chip("Unsaved changes", variant="draft", size="sm")),
                rx.el.span(f"Saving stores version {CallersState.version + 1}.", style=MUTED),
                display="flex",
                flex_wrap="wrap",
                align_items="center",
                gap=f"{var('v-10')} {var('sp-10')}",
            ),
            style=STACK,
        ),
    )


def caller_editor() -> rx.Component:
    stored = cast(rx.Var[bool], CallersState.version > 0)
    name = cast(Any, CallersState.saved)["name"].to(str)
    return cast(
        rx.Component,
        rx.el.section(
            card(
                rx.cond(CallersState.can_edit, _editing(), _reading()),
                title=cast(rx.Var[str], rx.cond(stored, name, "New simulated caller")),
                subtext=cast(
                    rx.Var[str],
                    rx.cond(
                        stored,
                        f"{CallersState.channel} · Version {CallersState.version}",
                        "Not stored yet",
                    ),
                ),
                right=rx.cond(
                    CallersState.can_edit & stored,
                    archive_menu(MENU_LABEL, cast(Any, CallersState.ask_archive)),
                ),
            ),
            aria_label="Simulated caller",
            min_width="0",
        ),
    )
