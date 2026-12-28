"""Labelled text controls with local editing and independent owner errors."""

from dataclasses import dataclass
from typing import Any, Literal, cast

import reflex as rx
from reflex_base.event import EventType, passthrough_event_spec
from reflex_base.utils.imports import ImportDict, ImportVar

from .controls import _DRAFT_CODE, UNANSWERED_CODE, EditId, Flag, _validate_order
from .icons import IconName, icon

type Text = str | rx.Var[str]

_COUNTER_CODE = """
function allegroByteFeedback(value, limit, warning) {
    const count = new TextEncoder().encode(value).length;
    const state = count > limit ? "overflow" : count >= warning ? "warning" : "normal";
    const text = count.toLocaleString("en-US") + " of " + limit.toLocaleString("en-US") + " bytes";
    return {state, text, error: count > limit ? `Too long by ${count - limit} bytes.` : ""};
}
function AllegroByteCounter({id, feedback, value, limit, warning}) {
    const {state, text} = feedback || allegroByteFeedback(value, limit, warning);
    return createElement("span", {id, className: "allegro-counter", "data-state": state}, text);
}
"""

_EDITOR_CODE = r"""
function AllegroTextEditor({controlId, descriptionIds, ownerError, initialValue, editId, resetId,
                            onValue, disabled, readOnly, guarded, mode, maxHeight, limit,
                            warning, children}) {
    const multiline = mode !== "input";
    const initial = initialValue.replace(/\r\n?|\n/g, multiline ? "\n" : "");
    const [value, edit] = useAllegroDraft(initial, editId, resetId, onValue, guarded);
    const feedback = limit ? allegroByteFeedback(value, limit, warning) : null;
    const overflow = feedback?.error || "";
    const [announcement, setAnnouncement] = useState("");
    // Keep the first message stable while the visible excess continues to change.
    useEffect(() => setAnnouncement(overflow), [Boolean(overflow)]);
    const counterId = controlId + "-counter";
    const overflowId = controlId + "-overflow";
    const errorId = controlId + "-error";
    const descriptions = [descriptionIds, feedback && counterId, overflow && overflowId,
                          ownerError && errorId].filter(Boolean);
    const input = createElement(multiline ? "textarea" : "input", {
        id: controlId, value, disabled, readOnly,
        className: "allegro-control allegro-editor allegro-" + mode,
        "aria-describedby": descriptions.join(" ") || undefined,
        "aria-invalid": ownerError || overflow ? true : undefined,
        style: multiline ? {maxHeight} : undefined,
        onChange(event) {
            if (disabled || readOnly) return;
            edit(event.currentTarget.value);
        }
    });
    return createElement(Fragment, null,
        createElement("div", {className: "allegro-input-wrap"}, children, input),
        feedback && createElement(AllegroByteCounter, {id: counterId, feedback}),
        overflow && createElement("span", {id: overflowId, className: "allegro-error"}, overflow),
        feedback && createElement("span", {
            id: controlId + "-announcement", className: "allegro-sr-only", "aria-live": "polite"
        }, announcement),
        ownerError && createElement("span", {id: errorId, className: "allegro-error"}, ownerError)
    );
}
"""


class _ByteCounter(rx.Component):
    tag = "AllegroByteCounter"
    value: rx.Var[str]
    limit: rx.Var[int]
    warning: rx.Var[int]

    def add_imports(self) -> ImportDict:
        return {"react": [ImportVar(tag="createElement")]}

    def add_custom_code(self) -> list[str]:
        return [_COUNTER_CODE]


def _warning_threshold(limit: int) -> int:
    if type(limit) is not int or limit <= 0:
        raise ValueError("Expected a positive integer byte limit")
    return (9 * limit + 9) // 10


def byte_counter(value: Text, limit: int) -> rx.Component:
    """Display a non-live count beside a heading, without sending static text to the client."""
    warning = _warning_threshold(limit)
    if isinstance(value, rx.Var):
        return _ByteCounter.create(value=value, limit=limit, warning=warning)
    count = len(value.encode("utf-8"))
    state = "overflow" if count > limit else "warning" if count >= warning else "normal"
    result = rx.el.span(
        f"{count:,} of {limit:,} bytes", class_name="allegro-counter", data_state=state
    )
    return cast(rx.Component, result)


class _TextEditor(rx.Component):
    tag = "AllegroTextEditor"
    control_id: rx.Var[str]
    description_ids: rx.Var[str]
    owner_error: rx.Var[str]
    initial_value: rx.Var[str]
    edit_id: rx.Var[int]
    reset_id: rx.Var[int]
    mode: rx.Var[str]
    max_height: rx.Var[int]
    limit: rx.Var[int]
    warning: rx.Var[int]
    disabled: rx.Var[bool]
    read_only: rx.Var[bool]
    guarded: rx.Var[bool]
    on_value: rx.EventHandler

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {"on_value": passthrough_event_spec(str, int, int)}

    def add_imports(self) -> ImportDict:
        return {
            "react": [
                ImportVar(tag=name)
                for name in (
                    "createElement",
                    "Fragment",
                    "useEffect",
                    "useLayoutEffect",
                    "useState",
                )
            ]
        }

    def add_custom_code(self) -> list[str]:
        return [UNANSWERED_CODE, _DRAFT_CODE, _COUNTER_CODE, _EDITOR_CODE]


@dataclass(frozen=True)
class TextControl:
    """Editor options bound to their label and description IDs by `field`."""

    value: Text
    on_change: EventType[str, int, int] | None
    disabled: Flag
    read_only: Flag
    mode: Literal["input", "mono", "prose"]
    icon: IconName | None = None
    max_height: int = 240
    edit_id: EditId = 0
    reset_id: EditId = 0
    guarded: bool = True

    def __post_init__(self) -> None:
        _validate_order(self.edit_id, self.reset_id)


def text_input(
    value: Text = "",
    *,
    icon: IconName | None = None,
    on_change: EventType[str, int, int] | None = None,
    edit_id: EditId = 0,
    reset_id: EditId = 0,
    disabled: Flag = False,
    read_only: Flag = False,
    guarded: bool = True,
) -> TextControl:
    """Set `guarded=False` if the text isn't an unsaved change that the page asks about."""
    return TextControl(
        value,
        on_change,
        disabled,
        read_only,
        "input",
        icon=icon,
        edit_id=edit_id,
        reset_id=reset_id,
        guarded=guarded,
    )


def textarea(
    value: Text = "",
    *,
    mode: Literal["mono", "prose"] = "mono",
    max_height: int = 240,
    on_change: EventType[str, int, int] | None = None,
    edit_id: EditId = 0,
    reset_id: EditId = 0,
    disabled: Flag = False,
    read_only: Flag = False,
) -> TextControl:
    if mode not in ("mono", "prose") or type(max_height) is not int or max_height <= 0:
        raise ValueError("Expected a mono or prose textarea with a positive maximum height")
    return TextControl(
        value,
        on_change,
        disabled,
        read_only,
        mode,
        max_height=max_height,
        edit_id=edit_id,
        reset_id=reset_id,
    )


def field(
    control_id: str,
    label: Text,
    control: TextControl,
    *,
    chip: rx.Component | None = None,
    note: str = "",
    hint: Text = "",
    hint_icon: IconName | None = None,
    error: Text = "",
    byte_limit: int | None = None,
) -> rx.Component:
    """Bind a visible label and only the descriptions present on this field."""
    if not control_id or any(c.isspace() for c in control_id):
        raise ValueError("Expected a single control ID")
    if isinstance(label, str) and not label.strip():
        raise ValueError("Expected a non-blank label")
    row = [rx.el.label(label, html_for=control_id, id=f"{control_id}-label")]
    if chip is not None:
        row.append(chip)
    descriptions = []
    if note:
        descriptions.append(f"{control_id}-note")
        row.append(rx.el.span(note, id=descriptions[-1], class_name="allegro-note"))
    below = []
    if isinstance(hint, rx.Var) or hint:
        descriptions.append(f"{control_id}-hint")
        icons = [icon(hint_icon, size=14)] if hint_icon else []
        below.append(rx.el.span(*icons, hint, id=descriptions[-1], class_name="allegro-hint"))
    leading = [icon(control.icon, size=14)] if control.icon else []
    editor = _TextEditor.create(
        *leading,
        control_id=control_id,
        description_ids=" ".join(descriptions),
        owner_error=error,
        initial_value=control.value,
        edit_id=control.edit_id,
        reset_id=control.reset_id,
        mode=control.mode,
        max_height=control.max_height,
        limit=byte_limit,
        warning=_warning_threshold(byte_limit) if byte_limit is not None else None,
        disabled=control.disabled,
        read_only=control.read_only,
        guarded=control.guarded,
        on_value=control.on_change,
    )
    result = rx.el.div(
        rx.el.div(*row, class_name="allegro-label-row"),
        editor,
        *below,
        class_name="allegro-field",
    )
    return cast(rx.Component, result)
