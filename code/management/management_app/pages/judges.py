"""Judges page at `/judges` (v2 shell): what scores a test conversation, and the editor for it."""

from functools import partial
from typing import Any, cast

import reflex as rx

from management_app.components.configuration_graph import ConfigurationLeaveGuard
from management_app.components.control_fields import field, text_input, textarea
from management_app.components.control_selection import Choice, segmented, slider, stepper, switch
from management_app.components.control_toast import toast_region
from management_app.components.controls import button, chip
from management_app.components.display import (
    card,
    facts,
    page_header,
    row_group,
    section_label,
    selectable_row,
)
from management_app.components.evaluation_page import (
    CountProbe,
    LeaveQuestion,
    archive_menu,
    ask,
    refused,
)
from management_app.components.frame import page_content
from management_app.components.icons import icon_tile
from management_app.components.judge_try import judge_try
from management_app.components.states import empty_state, inline_notice
from management_app.state.judges import (
    APPLIES_TO,
    CHANNELS,
    CURRENT_BUTTON,
    GATE_LABEL,
    LIMITS,
    MENU_LABEL,
    NEW_BUTTON,
    NEW_TYPES,
    OVERLAP_RULE,
    READS,
    RESTART_RULE,
    SCALES,
    TOOL_USE_RULE,
    UNCHECKED,
    JudgesState,
)
from management_app.theme import var

MUTED = {"margin": "0", "font_size": var("fs-12"), "color": var("fg-muted")}
GROUP = {
    "display": "grid",
    "justify_items": "start",
    "gap": f"{var('v-8')} {var('sp-8')}",
    "min_width": "0",
}
GONE = "This judge doesn't exist or was archived."
SCORE_NOTE = "On the 1 to 5 scale, a score of 4 or more counts as passed."
SOUND_NOTE = (
    "This judge hears a call only while a run makes it. It never uses a recording, so you can't "
    "try the judge on an earlier call."
)
RUN_NOTE = (
    "This judge checks the voice calls of a run with simulated callers, so it can't be tried here."
)
ARCHIVE_NOTE = "This can't be undone. Simulated callers may still use this judge."


def _effect(judge: Any) -> rx.Component:
    unchecked = chip("Not checked against people", variant="warn", size="sm", icon="i-warn")
    return cast(
        rx.Component,
        rx.cond(
            judge["gate"].to(bool),
            rx.fragment(
                chip("Gate", variant="gating", size="sm"),
                rx.cond(judge["type"].to(str) == "model", unchecked),
            ),
            chip("Advisory", size="sm"),
        ),
    )


def _listens(judge: Any) -> rx.Var[bool]:
    return cast(rx.Var[bool], judge["type"].to(str) == "speech_tone")


def _times(judge: Any) -> rx.Var[bool]:
    return cast(rx.Var[bool], judge["type"].to(str) == "turn_taking")


def _row(judge: Any) -> rx.Component:
    return selectable_row(
        cast(
            rx.Component,
            rx.match(
                judge["type"].to(str),
                ("speech_tone", icon_tile("i-mic")),
                ("turn_taking", icon_tile("i-clock")),
                icon_tile("i-judge"),
            ),
        ),
        judge["name"].to(str),
        rx.el.span(
            judge["typeLabel"].to(str),
            _effect(judge),
            display="inline-flex",
            flex_wrap="wrap",
            align_items="center",
            gap=f"{var('v-8')} {var('sp-8')}",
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


def _sound_settings() -> rx.Component:
    """What is fixed for a judge that listens. There is nothing to choose."""
    texts = cast(Any, JudgesState.texts)
    return cast(
        rx.Component,
        rx.fragment(
            facts(
                ("Scale", texts["scale"].to(str)),
                ("Applies to", texts["appliesTo"].to(str)),
                ("Channels", texts["channels"].to(str)),
                ("Hears", "The agent, in calls of up to 10 minutes"),
            ),
            rx.el.p(SCORE_NOTE, style=MUTED),
            rx.el.p(SOUND_NOTE, style=MUTED),
        ),
    )


def _reading() -> rx.Component:
    judge, texts = cast(Any, JudgesState.saved), cast(Any, JudgesState.texts)
    asks_a_model = judge["type"].to(str) == "model"
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(
                asks_a_model | _listens(judge),
                rx.el.div(
                    section_label("Instructions"),
                    rx.el.p(judge["rubric"].to(str), margin="0", white_space="pre-wrap"),
                ),
                rx.el.div(section_label("Rule"), rx.el.p(texts["rule"].to(str), margin="0")),
            ),
            rx.match(
                judge["type"].to(str),
                ("speech_tone", _sound_settings()),
                (
                    "model",
                    rx.fragment(
                        facts(
                            ("Model", judge["model"].to(str)),
                            ("Scale", texts["scale"].to(str)),
                            ("Reads", texts["reads"].to(str)),
                            ("Applies to", texts["appliesTo"].to(str)),
                            ("Channels", texts["channels"].to(str)),
                        ),
                        rx.cond(
                            judge["scale"].to(str) == "one_to_five",
                            rx.el.p(SCORE_NOTE, style=MUTED),
                        ),
                    ),
                ),
                rx.cond(
                    _times(judge),
                    _fixed(),
                    facts(
                        ("Reads", texts["reads"].to(str)),
                        ("Applies to", texts["appliesTo"].to(str)),
                        ("Channels", texts["channels"].to(str)),
                    ),
                ),
            ),
            rx.el.div(section_label("Release gate"), rx.el.p(texts["gate"].to(str), margin="0")),
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=f"{var('v-14')} {var('sp-14')}",
        ),
    )


def _choice(label: str, name: str, labels: dict[str, str]) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            section_label(label),
            segmented(
                label,
                [Choice(key, text) for key, text in labels.items()],
                cast(Any, JudgesState.draft)[name].to(str),
                on_change=lambda key: cast(Any, JudgesState.choose)(name, key),
            ),
            style=GROUP,
        ),
    )


def _sources() -> rx.Component:
    """What the judge reads. More than one can be on, so every button is a toggle."""
    chosen = cast(Any, JudgesState.draft)["reads"].to(list[str])
    return cast(
        rx.Component,
        rx.el.div(
            section_label("Reads"),
            rx.el.div(
                *(
                    rx.el.button(
                        label,
                        type="button",
                        aria_pressed=chosen.contains(key),
                        on_click=cast(Any, JudgesState.read_from)(key, ~chosen.contains(key)),
                        class_name="allegro-control allegro-segment",
                    )
                    for key, label in READS.items()
                ),
                role="group",
                aria_label="Reads",
                class_name="allegro-control allegro-segments",
            ),
            style=GROUP,
        ),
    )


def _fixed() -> rx.Component:
    """What a judge for turn-taking checks. Nobody can choose it."""
    return facts(
        ("Applies to", APPLIES_TO["callers"]),
        ("Channels", CHANNELS["voice"]),
    )


def _turn_taking() -> rx.Component:
    seconds = cast(Any, JudgesState.seconds)
    return cast(
        rx.Component,
        rx.el.div(
            *(
                field(
                    f"judge-{name}",
                    label,
                    text_input(
                        seconds[name].to(str),
                        on_change=cast(Any, JudgesState.set_limit)(name),
                        reset_id=cast(rx.Var[int], JudgesState.reset_id),
                    ),
                    hint="Seconds, from 0.1 to 30.0",
                )
                for name, label in LIMITS.items()
            ),
            rx.el.p(OVERLAP_RULE, style=MUTED),
            switch(
                "Starting the whole sentence again fails",
                cast(Any, JudgesState.draft)["restartFails"].to(bool),
                on_change=cast(Any, JudgesState.fail_restart),
                show_state=True,
                described_by="judge-restart-rule",
            ),
            rx.el.p(RESTART_RULE, id="judge-restart-rule", style=MUTED),
            _fixed(),
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            justify_items="start",
            gap=f"{var('v-14')} {var('sp-14')}",
        ),
    )


def _rule() -> rx.Component:
    draft = cast(Any, JudgesState.draft)
    return cast(
        rx.Component,
        rx.el.div(
            section_label("Rule"),
            rx.cond(
                draft["type"].to(str) == "correct_handover",
                rx.el.div(
                    "Passes with at most this many handovers:",
                    stepper(
                        "Most handovers",
                        draft["maxHandovers"].to(int),
                        minimum=0,
                        maximum=10,
                        decrease="One handover less",
                        increase="One handover more",
                        on_change=cast(Any, JudgesState.count_handovers),
                        reset_id=cast(rx.Var[int], JudgesState.reset_id),
                    ),
                    display="flex",
                    flex_wrap="wrap",
                    align_items="center",
                    gap=f"{var('v-10')} {var('sp-10')}",
                ),
                rx.el.div(
                    rx.el.p(f"{TOOL_USE_RULE}.", margin="0"),
                    switch(
                        "Failed calls count as a fail",
                        draft["failedCallsFail"] != False,  # noqa: E712
                        on_change=cast(Any, JudgesState.count_failed_calls),
                        show_state=True,
                    ),
                    style=GROUP,
                ),
            ),
        ),
    )


def _gate_switch() -> rx.Component:
    draft = cast(Any, JudgesState.draft)
    asks_a_model, gate = draft["type"].to(str) == "model", draft["gate"].to(bool)
    reason_id = "judge-gate-reason"
    return cast(
        rx.Component,
        rx.el.div(
            switch(
                GATE_LABEL,
                gate,
                on_change=cast(Any, JudgesState.set_gate),
                show_state=True,
                described_by=rx.cond(asks_a_model, reason_id, None),
            ),
            rx.cond(asks_a_model, rx.el.p(UNCHECKED, id=reason_id, style=MUTED)),
            style=GROUP,
        ),
    )


def _threshold() -> rx.Component:
    draft = cast(Any, JudgesState.draft)
    return cast(
        rx.Component,
        rx.el.div(
            section_label("Release gate"),
            rx.cond(
                draft["gate"].to(bool),
                slider(
                    "Pass rate",
                    draft["gateThreshold"].to(int),
                    minimum=80,
                    maximum=100,
                    step=1,
                    on_change=cast(Any, JudgesState.set_threshold),
                    reset_id=cast(rx.Var[int], JudgesState.reset_id),
                    unit="%",
                    spoken_unit="percent",
                    described_by="judge-gate-effect",
                ),
            ),
            rx.el.p(JudgesState.effect, id="judge-gate-effect", margin="0", font_size=var("fs-13")),
            display="grid",
            gap=f"{var('v-8')} {var('sp-8')}",
            min_width="0",
        ),
    )


def _editing() -> rx.Component:
    draft, dirty = cast(Any, JudgesState.draft), cast(rx.Var[bool], JudgesState.dirty)
    asks_a_model = draft["type"].to(str) == "model"
    listens, times = _listens(draft), _times(draft)
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(
                listens,
                rx.el.p(JudgesState.effect, margin="0", font_size=var("fs-13")),
                _gate_switch(),
            ),
            rx.cond(
                asks_a_model | listens,
                field(
                    "judge-rubric",
                    "Instructions",
                    textarea(
                        draft["rubric"].to(str),
                        mode="prose",
                        max_height=360,
                        on_change=cast(Any, JudgesState.write),
                        reset_id=cast(rx.Var[int], JudgesState.reset_id),
                    ),
                    hint=cast(
                        rx.Var[str],
                        rx.cond(
                            listens,
                            "Say what to listen for and which accent you expect. Don't enter "
                            "secrets or personal data.",
                            "Say what passes and what fails. Don't enter secrets or personal data.",
                        ),
                    ),
                    byte_limit=8192,
                ),
                rx.cond(times, _turn_taking(), _rule()),
            ),
            rx.cond(
                listens,
                _sound_settings(),
                rx.fragment(
                    rx.cond(
                        asks_a_model,
                        rx.fragment(
                            facts(("Model", draft["model"].to(str))),
                            _choice("Scale", "scale", SCALES),
                            rx.cond(
                                draft["scale"].to(str) == "one_to_five",
                                rx.el.p(SCORE_NOTE, style=MUTED),
                            ),
                            _sources(),
                        ),
                        rx.cond(
                            ~times, facts(("Reads", cast(Any, JudgesState.texts)["reads"].to(str)))
                        ),
                    ),
                    rx.cond(
                        ~times,
                        rx.fragment(
                            _choice("Applies to", "appliesTo", APPLIES_TO),
                            _choice("Channels", "channels", CHANNELS),
                        ),
                    ),
                    _threshold(),
                ),
            ),
            refused(
                cast(rx.Var[str], JudgesState.refusal),
                cast(rx.Var[bool], JudgesState.outdated),
                on_load=JudgesState.load_current,
                button_id=CURRENT_BUTTON,
            ),
            rx.el.div(
                button(
                    "Save",
                    variant="primary",
                    on_click=cast(Any, JudgesState.save),
                    disabled=~dirty,
                    busy=cast(rx.Var[bool], JudgesState.saving),
                ),
                rx.cond(dirty, chip("Unsaved changes", variant="draft", size="sm")),
                rx.el.span(f"Saving stores version {JudgesState.version + 1}.", style=MUTED),
                display="flex",
                flex_wrap="wrap",
                align_items="center",
                gap=f"{var('v-10')} {var('sp-10')}",
            ),
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=f"{var('v-14')} {var('sp-14')}",
        ),
    )


def _questions() -> rx.Component:
    dialog = partial(ask, on_keep=JudgesState.keep, on_closed=JudgesState.restore_focus)
    question = cast(rx.Var[str], JudgesState.question)
    name = cast(Any, JudgesState.saved)["name"].to(str)
    return cast(
        rx.Component,
        rx.fragment(
            dialog(
                "Discard your unsaved changes?",
                "What you typed for this judge isn't stored yet.",
                "Keep editing",
                "Discard changes",
                on_go=cast(Any, JudgesState.discard),
                is_open=(question == "select")
                | (question == "current")
                | (question == "discard_new"),
            ),
            dialog(
                f"Archive {name}?",
                cast(
                    rx.Var[str],
                    rx.cond(
                        JudgesState.dirty,
                        f"{ARCHIVE_NOTE} Your unsaved changes are lost.",
                        ARCHIVE_NOTE,
                    ),
                ),
                "Keep judge",
                "Archive judge",
                on_go=cast(Any, JudgesState.archive),
                is_open=question == "archive",
            ),
            dialog(
                "Let this judge block a release?",
                "Nobody has compared this judge with people, so it can be wrong and stop a good "
                "version.",
                "Keep advisory",
                "Let it block",
                on_go=cast(Any, JudgesState.allow_gate),
                is_open=question == "gate",
                loses=False,
            ),
        ),
    )


def _trouble() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(
                JudgesState.trouble != "",
                inline_notice("danger", cast(rx.Var[str], JudgesState.trouble)),
            ),
            role="alert",
        ),
    )


def _new_judge() -> rx.Component:
    return cast(
        rx.Component,
        rx.dialog.root(
            rx.dialog.content(
                rx.dialog.title("New judge"),
                rx.dialog.description(
                    rx.cond(
                        JudgesState.new_type == "speech_tone",
                        "It is advisory, so it never blocks a release.",
                        "It starts as advisory, so it doesn't block a release until you allow it.",
                    )
                ),
                rx.el.div(
                    rx.el.div(
                        section_label("Type"),
                        segmented(
                            "Type",
                            [Choice(key, text) for key, text in NEW_TYPES.items()],
                            cast(rx.Var[str], JudgesState.new_type),
                            on_change=cast(Any, JudgesState.pick_type),
                        ),
                        style=GROUP,
                    ),
                    field(
                        "judge-new-name",
                        "Name",
                        text_input(
                            cast(rx.Var[str], JudgesState.new_name),
                            on_change=cast(Any, JudgesState.name_new),
                            reset_id=cast(rx.Var[int], JudgesState.reset_id),
                            guarded=False,
                        ),
                    ),
                    _trouble(),
                    rx.el.div(
                        button("Cancel", on_click=cast(Any, JudgesState.close_new)(False)),
                        button(
                            "Add judge",
                            variant="primary",
                            on_click=cast(Any, JudgesState.create),
                            busy=cast(rx.Var[bool], JudgesState.saving),
                        ),
                        display="flex",
                        flex_wrap="wrap",
                        justify_content="end",
                        gap=f"{var('v-10')} {var('sp-10')}",
                    ),
                    display="grid",
                    grid_template_columns="minmax(0, 1fr)",
                    gap=f"{var('v-14')} {var('sp-14')}",
                    margin_top=var("v-14"),
                ),
                max_width="520px",
                on_close_auto_focus=JudgesState.restore_focus,
            ),
            open=JudgesState.question == "new",
            on_open_change=cast(Any, JudgesState.close_new),
        ),
    )


def _starting(label: str) -> rx.Component:
    return button(
        label,
        on_click=cast(Any, JudgesState.add_starters),
        busy=cast(rx.Var[bool], JudgesState.saving),
    )


def _adding() -> rx.Component:
    """What wasn't added, and the way to add the rest of the starter set."""
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(JudgesState.question != "new", _trouble()),
            rx.cond(
                JudgesState.can_edit
                & (cast(Any, JudgesState.missing).length() > 0)
                & (cast(Any, JudgesState.rows).length() > 0),
                rx.el.div(
                    inline_notice(
                        "warning",
                        cast(
                            rx.Var[str],
                            f"Still missing from the starter set: {JudgesState.missing_names}.",
                        ),
                    ),
                    _starting("Add the missing ones"),
                    style=GROUP,
                ),
            ),
            display="grid",
            gap=f"{var('v-10')} {var('sp-10')}",
            style={"&:not(:has(> *:not(:empty)))": {"display": "none"}},
        ),
    )


def _detail() -> rx.Component:
    judge, texts = cast(Any, JudgesState.saved), cast(Any, JudgesState.texts)
    return cast(
        rx.Component,
        rx.el.section(
            card(
                rx.cond(
                    _listens(judge) & (JudgesState.speech_model != ""),
                    rx.el.div(
                        inline_notice("info", cast(rx.Var[str], JudgesState.speech_model)),
                        margin_bottom=var("v-14"),
                    ),
                ),
                rx.cond(JudgesState.can_edit, _editing(), _reading()),
                title=judge["name"].to(str),
                subtext=f"{texts['type'].to(str)} · Version {JudgesState.version}",
                wraps=True,
                right=rx.el.div(
                    _effect(judge),
                    rx.cond(
                        JudgesState.can_edit,
                        archive_menu(MENU_LABEL, cast(Any, JudgesState.ask_archive)),
                    ),
                    display="flex",
                    flex_wrap="wrap",
                    align_items="center",
                    gap=f"{var('v-8')} {var('sp-14')}",
                ),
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
                rx.el.div(
                    _detail(),
                    rx.cond(
                        JudgesState.can_edit & ~_listens(JudgesState.saved),
                        rx.cond(
                            _times(JudgesState.saved), inline_notice("info", RUN_NOTE), judge_try()
                        ),
                    ),
                    display="grid",
                    align_items="start",
                    gap=f"{var('v-14')} {var('sp-14')}",
                    grid_template_columns="minmax(0, 1fr)",
                    style={
                        "@media (min-width: 1440px)": {
                            "&:has(> :nth-child(2))": {
                                "grid_template_columns": "minmax(0, 1fr) minmax(300px, 360px)"
                            }
                        }
                    },
                ),
                rx.cond(
                    JudgesState.unknown_link,
                    inline_notice("info", f"{GONE} Pick another one in the list."),
                ),
            ),
            display="grid",
            align_items="start",
            gap=f"{var('v-14')} {var('sp-14')}",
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
                    rx.el.div(
                        rx.cond(JudgesState.unknown_link, inline_notice("info", GONE)),
                        empty_state(
                            "i-judge",
                            "No judges yet",
                            "Judges score your test conversations.",
                            action=cast(
                                rx.Component,
                                rx.cond(JudgesState.can_edit, _starting("Add starter set")),
                            ),
                        ),
                        display="grid",
                        gap=f"{var('v-14')} {var('sp-14')}",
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
                actions=(
                    cast(
                        rx.Component,
                        rx.cond(
                            # It stays while the list loads, because it can have the focus.
                            JudgesState.can_edit
                            & ((JudgesState.status == "ready") | (JudgesState.status == "loading")),
                            button(
                                "New judge",
                                icon="i-plus",
                                on_click=cast(Any, JudgesState.ask_new),
                                element_id=NEW_BUTTON,
                            ),
                        ),
                    ),
                ),
            ),
            _adding(),
            page_content(
                loading=cast(rx.Var[bool], JudgesState.status == "loading"),
                error=cast(rx.Var[str], JudgesState.error),
                on_retry=JudgesState.load,
                content=_content(),
            ),
            _questions(),
            _new_judge(),
            toast_region(
                cast(rx.Var[int], JudgesState.message_id), cast(rx.Var[str], JudgesState.message)
            ),
            ConfigurationLeaveGuard.create(dirty=JudgesState.dirty),
            LeaveQuestion.create(dirty=JudgesState.dirty, on_leave=cast(Any, JudgesState.leave)),
            CountProbe.create(page="", title_stem="", key=JudgesState.count),
            width="100%",
        ),
    )
