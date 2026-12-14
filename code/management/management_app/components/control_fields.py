"""Labelled text controls with local editing and independent owner errors."""

from dataclasses import dataclass
from typing import Any, Literal, cast

import reflex as rx
from reflex_base.event import EventType, passthrough_event_spec
from reflex_base.utils.imports import ImportDict, ImportVar

from .controls import Flag

type Text = str | rx.Var[str]

_EDITOR_CODE = """
function AllegroTextEditor({controlId, descriptionIds, ownerError, initialValue, onValue,
                            disabled, readOnly, mode, maxHeight, children}) {
    const [value, setValue] = useState(initialValue);
    useEffect(() => setValue(initialValue), [initialValue]);
    const multiline = mode !== "input";
    const errorId = controlId + "-error";
    const descriptions = [descriptionIds, ownerError && errorId].filter(Boolean);
    const input = createElement(multiline ? "textarea" : "input", {
        id: controlId, value, disabled, readOnly,
        className: "allegro-control allegro-editor allegro-" + mode,
        "aria-describedby": descriptions.join(" ") || undefined,
        "aria-invalid": ownerError ? true : undefined,
        style: multiline ? {maxHeight} : undefined,
        onChange(event) {
            if (disabled || readOnly) return;
            const next = event.currentTarget.value;
            setValue(next);
            onValue?.(next);
        }
    });
    return createElement(Fragment, null,
        createElement("div", {className: "allegro-input-wrap"}, children, input),
        ownerError && createElement("span", {id: errorId, className: "allegro-error"}, ownerError)
    );
}
"""


class _TextEditor(rx.Component):
    tag = "AllegroTextEditor"
    control_id: rx.Var[str]
    description_ids: rx.Var[str]
    owner_error: rx.Var[str]
    initial_value: rx.Var[str]
    mode: rx.Var[str]
    max_height: rx.Var[int]
    disabled: rx.Var[bool]
    read_only: rx.Var[bool]
    on_value: rx.EventHandler

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {"on_value": passthrough_event_spec(str)}

    def add_imports(self) -> ImportDict:
        return {
            "react": [
                ImportVar(tag=name)
                for name in ("createElement", "Fragment", "useEffect", "useState")
            ]
        }

    def add_custom_code(self) -> list[str]:
        return [_EDITOR_CODE]


@dataclass(frozen=True)
class TextControl:
    """Editor options bound to their label and description IDs by `field`."""

    value: Text
    on_change: EventType[str] | None
    disabled: Flag
    read_only: Flag
    mode: Literal["input", "mono", "prose"]
    icon: str | None = None
    max_height: int = 240


def text_input(
    value: Text = "",
    *,
    icon: str | None = None,
    on_change: EventType[str] | None = None,
    disabled: Flag = False,
    read_only: Flag = False,
) -> TextControl:
    return TextControl(value, on_change, disabled, read_only, "input", icon=icon)


def textarea(
    value: Text = "",
    *,
    mode: Literal["mono", "prose"] = "mono",
    max_height: int = 240,
    on_change: EventType[str] | None = None,
    disabled: Flag = False,
    read_only: Flag = False,
) -> TextControl:
    if mode not in ("mono", "prose") or type(max_height) is not int or max_height <= 0:
        raise ValueError("Expected a mono or prose textarea with a positive maximum height")
    return TextControl(value, on_change, disabled, read_only, mode, max_height=max_height)


def field(
    control_id: str,
    label: str,
    control: TextControl,
    *,
    chip: rx.Component | None = None,
    note: str = "",
    hint: str = "",
    hint_icon: str | None = None,
    error: Text = "",
) -> rx.Component:
    """Bind a visible label and only the descriptions present on this field."""
    if not control_id or any(c.isspace() for c in control_id) or not label.strip():
        raise ValueError("Expected a single control ID and a non-blank label")
    row = [rx.el.label(label, html_for=control_id, id=f"{control_id}-label")]
    if chip is not None:
        row.append(chip)
    descriptions = []
    if note:
        descriptions.append(f"{control_id}-note")
        row.append(rx.el.span(note, id=descriptions[-1], class_name="allegro-note"))
    below = []
    if hint:
        descriptions.append(f"{control_id}-hint")
        icons = [rx.icon(hint_icon, size=14, aria_hidden="true")] if hint_icon else []
        below.append(rx.el.span(*icons, hint, id=descriptions[-1], class_name="allegro-hint"))
    leading = [rx.icon(control.icon, size=14, aria_hidden="true")] if control.icon else []
    editor = _TextEditor.create(
        *leading,
        control_id=control_id,
        description_ids=" ".join(descriptions),
        owner_error=error,
        initial_value=control.value,
        mode=control.mode,
        max_height=control.max_height,
        disabled=control.disabled,
        read_only=control.read_only,
        on_value=control.on_change,
    )
    result = rx.el.div(
        rx.el.div(*row, class_name="allegro-label-row"),
        editor,
        *below,
        class_name="allegro-field",
    )
    return cast(rx.Component, result)
