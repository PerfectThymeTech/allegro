"""Named choice controls with owner-managed selection."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, cast

import reflex as rx
from reflex_base.event import EventType

from .controls import ChipVariant, Flag, _require_text, chip

type Selection = str | rx.Var[str]


@dataclass(frozen=True)
class Choice:
    key: str
    label: str
    disabled: bool = False
    icon: str | None = None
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
        icons = [rx.icon(choice.icon, size=13, aria_hidden="true")] if choice.icon else []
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
) -> rx.Component:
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
    root = rx.tabs.root(
        rx.tabs.list(*triggers, loop=True, aria_label=name, class_name="allegro-tab-list"),
        *(rx.tabs.content(panels[choice.key], value=choice.key) for choice in choices),
        value=value,
        on_change=on_change,
        activation_mode="automatic",
        class_name="allegro-tabs",
    )
    return cast(rx.Component, root)


def switch(
    name: str,
    checked: Flag,
    *,
    on_change: EventType[bool],
    show_state: bool = False,
    disabled: Flag = False,
) -> rx.Component:
    _require_text(name)
    if not isinstance(checked, (bool, rx.Var)):
        raise ValueError("Expected a boolean switch state")
    control = rx.switch(
        aria_label=name,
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
                value=choice.key,
                disabled=choice.disabled,
                class_name="allegro-control allegro-option",
            )
        )
    root = rx.select.root(
        rx.select.trigger(*selected, aria_label=name, class_name="allegro-control allegro-select"),
        rx.select.content(*options, position="popper", align="start", class_name="allegro-popup"),
        value=value,
        on_change=on_change,
        disabled=disabled,
    )
    return cast(rx.Component, root)
