"""Judges page at `/judges` (v2 shell): what scores a test conversation, and the editor for it."""

from typing import Any, cast

import reflex as rx
from reflex_base.constants.compiler import MemoizationDisposition, MemoizationMode
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.configuration_graph import ConfigurationLeaveGuard
from management_app.components.control_fields import field, textarea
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
from management_app.components.frame import SessionProbe, page_content
from management_app.components.states import empty_state, inline_notice
from management_app.state.judges import (
    APPLIES_TO,
    CHANNELS,
    READS,
    SCALES,
    UNCHECKED,
    JudgesState,
)
from management_app.theme import var

MUTED = {"margin": "0", "font_size": var("fs-12"), "color": var("fg-muted")}
GROUP = {"display": "grid", "justify_items": "start", "gap": var("sp-8"), "min_width": "0"}
SCORE_NOTE = "On the 1 to 5 scale, a score of 4 or more counts as passed."

LEAVE_CODE = """
function AllegroJudgesLeave({dirty, onLeave}) {
    const blocker = useBlocker(({currentLocation, nextLocation}) =>
        dirty && currentLocation.pathname !== nextLocation.pathname);
    useEffect(() => {
        if (blocker.state !== "blocked") return;
        if (window.confirm("Discard your unsaved changes?")) {
            onLeave();
            blocker.proceed();
        } else {
            blocker.reset();
        }
    }, [blocker]);
    return null;
}
"""


class _LeaveQuestion(rx.Component):
    """Asks before another console page replaces this one with unsaved changes."""

    tag = "AllegroJudgesLeave"
    dirty: rx.Var[bool]
    on_leave: rx.EventHandler

    def add_imports(self) -> ImportDict:
        return {
            "react": [ImportVar(tag="useEffect")],
            "react-router": [ImportVar(tag="useBlocker", install=False)],
        }

    def add_custom_code(self) -> list[str]:
        return [LEAVE_CODE]

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {"on_leave": lambda: []}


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
            rx.cond(judge["scale"].to(str) == "one_to_five", rx.el.p(SCORE_NOTE, style=MUTED)),
            rx.el.div(section_label("Release gate"), rx.el.p(texts["gate"].to(str), margin="0")),
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=var("sp-14"),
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
                    gap=var("sp-10"),
                ),
                rx.el.p(cast(Any, JudgesState.texts)["rule"].to(str), margin="0"),
            ),
        ),
    )


def _gate_switch() -> rx.Component:
    draft = cast(Any, JudgesState.draft)
    asks_a_model, gate = draft["type"].to(str) == "model", draft["gate"].to(bool)
    return cast(
        rx.Component,
        rx.el.div(
            switch(
                "Can block a release",
                gate,
                on_change=cast(Any, JudgesState.set_gate),
                show_state=True,
                # A gate that is on already can still be switched off.
                disabled=asks_a_model & ~gate,
            ),
            rx.cond(asks_a_model, rx.el.p(UNCHECKED, style=MUTED)),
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
            gap=var("sp-8"),
            min_width="0",
        ),
    )


def _refused() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(
                JudgesState.refusal != "",
                rx.el.div(
                    inline_notice("danger", cast(rx.Var[str], JudgesState.refusal)),
                    rx.cond(
                        JudgesState.outdated,
                        button(
                            "Load current version",
                            on_click=cast(Any, JudgesState.load_current),
                            size="sm",
                        ),
                    ),
                    display="grid",
                    justify_items="start",
                    gap=var("sp-10"),
                ),
            ),
            role="alert",
        ),
    )


def _editing() -> rx.Component:
    draft, dirty = cast(Any, JudgesState.draft), cast(rx.Var[bool], JudgesState.dirty)
    asks_a_model = draft["type"].to(str) == "model"
    return cast(
        rx.Component,
        rx.el.div(
            _gate_switch(),
            rx.cond(
                asks_a_model,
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
                    hint="Say what passes and what fails. Don't enter secrets or personal data.",
                    byte_limit=8192,
                ),
                _rule(),
            ),
            rx.cond(
                asks_a_model,
                rx.fragment(
                    facts(("Model", draft["model"].to(str))),
                    _choice("Scale", "scale", SCALES),
                    rx.cond(
                        draft["scale"].to(str) == "one_to_five", rx.el.p(SCORE_NOTE, style=MUTED)
                    ),
                ),
            ),
            _sources(),
            _choice("Applies to", "appliesTo", APPLIES_TO),
            _choice("Channels", "channels", CHANNELS),
            _threshold(),
            _refused(),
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
                gap=var("sp-10"),
            ),
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=var("sp-14"),
        ),
    )


def _question() -> rx.Component:
    return cast(
        rx.Component,
        rx.alert_dialog.root(
            rx.alert_dialog.content(
                rx.alert_dialog.title("Discard your unsaved changes?"),
                rx.alert_dialog.description("What you typed for this judge isn't stored yet."),
                rx.flex(
                    rx.alert_dialog.cancel(rx.button("Keep editing", variant="soft")),
                    rx.alert_dialog.action(
                        rx.button(
                            "Discard changes",
                            color_scheme="red",
                            on_click=cast(Any, JudgesState.discard),
                        )
                    ),
                    justify="end",
                    wrap="wrap",
                    gap=var("sp-10"),
                    margin_top=var("sp-20"),
                ),
            ),
            open=JudgesState.question != "",
            on_open_change=cast(Any, JudgesState.keep),
        ),
    )


def _detail() -> rx.Component:
    judge, texts = cast(Any, JudgesState.saved), cast(Any, JudgesState.texts)
    return cast(
        rx.Component,
        rx.el.section(
            card(
                rx.cond(JudgesState.can_edit, _editing(), _reading()),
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
            _question(),
            toast_region(
                cast(rx.Var[int], JudgesState.message_id), cast(rx.Var[str], JudgesState.message)
            ),
            ConfigurationLeaveGuard.create(dirty=JudgesState.dirty),
            _LeaveQuestion.create(dirty=JudgesState.dirty, on_leave=cast(Any, JudgesState.leave)),
            _CountProbe.create(page="", title_stem="", key=JudgesState.count),
            width="100%",
        ),
    )
