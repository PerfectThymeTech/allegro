"""Named choice and numeric controls with owner-managed values."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, cast

import reflex as rx
from reflex_base.event import EventType, passthrough_event_spec
from reflex_base.utils.imports import ImportDict, ImportVar

from .controls import (
    _DRAFT_CODE,
    UNANSWERED_CODE,
    ChipVariant,
    EditId,
    Flag,
    _require_text,
    _validate_order,
    chip,
)
from .icons import IconName, icon

type Selection = str | rx.Var[str]


@dataclass(frozen=True)
class Choice:
    key: str
    label: str
    disabled: bool = False
    icon: IconName | None = None
    chip_variant: ChipVariant | None = None


def _validate_choices(name: str, choices: Sequence[Choice], value: Selection) -> None:
    _require_text(name)
    available = set()
    keys = set()
    for choice in choices:
        _require_text(choice.key)
        _require_text(choice.label)
        if choice.key in keys:
            raise ValueError("Choice keys must be unique")
        keys.add(choice.key)
        if not choice.disabled:
            available.add(choice.key)
    if not available or (not isinstance(value, rx.Var) and value not in available):
        raise ValueError("Select an available choice")


def segmented(
    name: str, choices: Sequence[Choice], value: Selection, *, on_change: Callable[[str], Any]
) -> rx.Component:
    _validate_choices(name, choices, value)
    buttons = []
    for choice in choices:
        icons = [icon(choice.icon, size=14)] if choice.icon else []
        buttons.append(
            rx.el.button(
                *icons,
                choice.label,
                key=choice.key,
                type="button",
                aria_pressed=value == choice.key,
                disabled=choice.disabled,
                on_click=on_change(choice.key),
                class_name="allegro-control allegro-segment",
            )
        )
    group = rx.el.div(
        *buttons, role="group", aria_label=name, class_name="allegro-control allegro-segments"
    )
    return cast(rx.Component, group)


def tabs(
    name: str,
    choices: Sequence[Choice],
    value: Selection,
    *,
    panels: Mapping[str, rx.Component],
    on_change: EventType[str],
    keep_mounted: bool = False,
) -> rx.Component:
    """With `keep_mounted`, a closed tab is only hidden, so input typed there survives."""
    _validate_choices(name, choices, value)
    if panels.keys() != {choice.key for choice in choices}:
        raise ValueError("Each tab needs exactly one matching panel")
    triggers = [
        rx.tabs.trigger(
            choice.label,
            value=choice.key,
            disabled=choice.disabled,
            class_name="allegro-control allegro-tab",
        )
        for choice in choices
    ]
    mounted = {"force_mount": True} if keep_mounted else {}
    root = rx.tabs.root(
        rx.tabs.list(*triggers, loop=True, aria_label=name, class_name="allegro-tab-list"),
        *(rx.tabs.content(panels[choice.key], value=choice.key, **mounted) for choice in choices),
        value=value,
        on_change=on_change,
        activation_mode="automatic",
        class_name="allegro-tabs",
    )
    return cast(rx.Component, root)


_NUMBER_CODE = """
function useAllegroNumber({initialValue, editId, resetId, minimum, maximum, disabled, guarded,
                           onValue}) {
    const [value, edit] = useAllegroDraft(initialValue, editId, resetId, onValue, guarded);
    function commit(candidate) {
        const next = Math.max(minimum, Math.min(maximum, candidate));
        if (disabled || !Number.isFinite(next) || next === value) return;
        edit(next);
    }
    return [value, commit];
}
"""

_SLIDER_CODE = """
function AllegroSlider(props) {
    const {label, minimum, maximum, stepSize, disabled, fill, unit, spokenUnit} = props;
    const [value, commit] = useAllegroNumber(props);
    function move(event) {
        const q = (value - minimum) / stepSize;
        let next;
        switch (event.key) {
            case "Home": next = minimum; break;
            case "End": next = maximum; break;
            case "ArrowRight": case "ArrowUp": case "PageUp":
                next = minimum + (Math.floor(q) + (event.key === "PageUp" ? 10 : 1)) * stepSize;
                break;
            case "ArrowLeft": case "ArrowDown": case "PageDown":
                next = minimum + (Math.ceil(q) - (event.key === "PageDown" ? 10 : 1)) * stepSize;
                break;
            default: return;
        }
        event.preventDefault();
        commit(next);
    }
    function snap(event) {
        const raw = event.currentTarget.valueAsNumber;
        const grid = minimum + Math.round((raw - minimum) / stepSize) * stepSize;
        commit(maximum - raw < Math.abs(grid - raw) ? maximum : grid);
    }
    return createElement("label", {className: "allegro-slider-row"}, label,
        createElement("input", {
            className: "allegro-control allegro-slider allegro-slider-" + fill,
            type: "range", min: minimum, max: maximum, step: "any", value, disabled,
            "aria-label": label, "aria-valuetext": (value + " " + spokenUnit).trim(),
            "aria-describedby": props.describedBy || undefined,
            style: {"--allegro-fill": (value - minimum) / (maximum - minimum) * 100 + "%"},
            onKeyDown: move, onChange: snap
        }),
        createElement("span", {"aria-hidden": true}, value + unit)
    );
}
"""


_STEPPER_CODE = """
function AllegroStepper(props) {
    const {label, minimum, maximum, stepSize, disabled, decrease, increase} = props;
    const [value, commit] = useAllegroNumber(props);
    const less = useRef(null);
    const more = useRef(null);
    const focused = useRef(null);
    useLayoutEffect(() => {
        const button = focused.current;
        if (!button?.disabled) return;
        focused.current = null;
        const active = document.activeElement;
        if (!disabled && (active === document.body || active === button)) {
            (button === less.current ? more : less).current.focus();
        }
    }, [value, disabled, minimum, maximum]);
    function action(ref, name, sign, atLimit, delta) {
        return createElement("button", {
            ref, type: "button", className: "allegro-control allegro-step",
            "aria-label": name, disabled: disabled || atLimit,
            onFocus: () => { focused.current = ref.current; },
            onBlur: event => {
                // Disabling a focused native button can blur it before the layout effect.
                if (!event.currentTarget.disabled) focused.current = null;
            },
            onClick: () => commit(value + delta)
        }, sign);
    }
    return createElement("div", {
        className: "allegro-control allegro-stepper", role: "group", "aria-label": label
    },
        action(less, decrease, props.children[0], value <= minimum, -stepSize),
        createElement("span", {"aria-live": "polite", "aria-atomic": true}, value),
        action(more, increase, props.children[1], value >= maximum, stepSize)
    );
}
"""


class _NumericControl(rx.Component):
    label: rx.Var[str]
    minimum: rx.Var[int]
    maximum: rx.Var[int]
    step_size: rx.Var[int]
    initial_value: rx.Var[int]
    edit_id: rx.Var[int]
    reset_id: rx.Var[int]
    disabled: rx.Var[bool]
    guarded: rx.Var[bool]
    on_value: rx.EventHandler

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {"on_value": passthrough_event_spec(int, int, int)}

    def add_imports(self) -> ImportDict:
        return {
            "react": [
                ImportVar(tag=name) for name in ("createElement", "useLayoutEffect", "useState")
            ]
        }

    def add_custom_code(self) -> list[str]:
        return [UNANSWERED_CODE, _DRAFT_CODE, _NUMBER_CODE]


class _Slider(_NumericControl):
    tag = "AllegroSlider"
    described_by: rx.Var[str]
    fill: rx.Var[str]
    unit: rx.Var[str]
    spoken_unit: rx.Var[str]

    def add_custom_code(self) -> list[str]:
        return [_SLIDER_CODE]


class _Stepper(_NumericControl):
    tag = "AllegroStepper"
    decrease: rx.Var[str]
    increase: rx.Var[str]

    def add_imports(self) -> ImportDict:
        return {"react": [ImportVar(tag="useRef")]}

    def add_custom_code(self) -> list[str]:
        return [_STEPPER_CODE]


def _validate_number(
    name: str, minimum: int, maximum: int, step: int, value: int | rx.Var[int]
) -> None:
    _require_text(name)
    if not all(type(n) is int for n in (minimum, maximum, step)) or minimum >= maximum or step < 1:
        raise ValueError("Expected increasing integer bounds and a positive step")
    if not isinstance(value, rx.Var) and (
        type(value) is not int or not minimum <= value <= maximum
    ):
        raise ValueError("Expected an integer within the bounds")


def slider(
    name: str,
    value: int | rx.Var[int],
    *,
    minimum: int,
    maximum: int,
    step: int,
    on_change: EventType[int, int, int],
    edit_id: EditId = 0,
    reset_id: EditId = 0,
    unit: str = "",
    spoken_unit: str = "",
    described_by: str = "",
    fill: Literal["voice", "ok"] = "voice",
    disabled: Flag = False,
) -> rx.Component:
    _validate_number(name, minimum, maximum, step, value)
    _validate_order(edit_id, reset_id)
    if fill not in ("voice", "ok"):
        raise ValueError("Expected a voice or ok slider fill")
    return _Slider.create(
        label=name,
        described_by=described_by,
        minimum=minimum,
        maximum=maximum,
        step_size=step,
        initial_value=value,
        edit_id=edit_id,
        reset_id=reset_id,
        on_value=on_change,
        unit=unit,
        spoken_unit=spoken_unit or unit,
        fill=fill,
        disabled=disabled,
        guarded=True,
    )


def stepper(
    name: str,
    value: int | rx.Var[int],
    *,
    minimum: int,
    maximum: int,
    decrease: str,
    increase: str,
    on_change: EventType[int, int, int],
    edit_id: EditId = 0,
    reset_id: EditId = 0,
    step: int = 1,
    disabled: Flag = False,
    guarded: bool = True,
) -> rx.Component:
    """Set `guarded=False` if the number isn't an unsaved change that the page asks about."""
    _validate_number(name, minimum, maximum, step, value)
    _validate_order(edit_id, reset_id)
    _require_text(decrease)
    _require_text(increase)
    return _Stepper.create(
        icon("i-minus", size=14),
        icon("i-plus", size=14),
        label=name,
        minimum=minimum,
        maximum=maximum,
        step_size=step,
        initial_value=value,
        edit_id=edit_id,
        reset_id=reset_id,
        on_value=on_change,
        decrease=decrease,
        increase=increase,
        disabled=disabled,
        guarded=guarded,
    )


def switch(
    name: str,
    checked: Flag,
    *,
    on_change: EventType[bool],
    show_state: bool = False,
    disabled: Flag = False,
    described_by: str | rx.Var[str | None] | None = None,
) -> rx.Component:
    _require_text(name)
    if not isinstance(checked, (bool, rx.Var)):
        raise ValueError("Expected a boolean switch state")
    control = rx.switch(
        aria_label=name,
        aria_describedby=described_by,
        checked=checked,
        on_change=on_change,
        disabled=disabled,
        class_name="allegro-control allegro-switch",
    )
    state = [rx.el.span(rx.cond(checked, "On", "Off"), aria_hidden="true")] if show_state else []
    return cast(rx.Component, rx.el.label(control, name, *state, class_name="allegro-switch-label"))


def select_trigger(
    name: str,
    choices: Sequence[Choice],
    value: Selection,
    *,
    on_change: EventType[str],
    disabled: Flag = False,
) -> rx.Component:
    _validate_choices(name, choices, value)
    selected = []
    options = []
    for choice in choices:
        label = (
            chip(choice.label, variant=choice.chip_variant, size="sm")
            if choice.chip_variant is not None
            else rx.el.span(choice.label)
        )
        selected.append(rx.cond(value == choice.key, label))
        options.append(
            rx.select.item(
                choice.label,
                rx.cond(value == choice.key, icon("i-check", size=14)),
                value=choice.key,
                disabled=choice.disabled,
                class_name="allegro-control allegro-option",
            )
        )
    root = rx.select.root(
        rx.select.trigger(
            *selected,
            icon("i-chev-d", size=14),
            aria_label=name,
            class_name="allegro-control allegro-select",
        ),
        rx.select.content(*options, position="popper", align="start", class_name="allegro-popup"),
        value=value,
        on_change=on_change,
        disabled=disabled,
    )
    return cast(rx.Component, root)
