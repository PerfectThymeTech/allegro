"""Named Console actions and non-interactive, text-bearing indicators."""

from typing import Literal, cast, get_args

import reflex as rx
from reflex_base.event import EventHandler, EventSpec
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.page_registry import BadgeVariant

from .icons import IconName, fallback_icon
from .icons import icon as design_icon

type Activation = EventHandler | EventSpec
type Flag = bool | rx.Var[bool]
type EditId = int | rx.Var[int]
ButtonVariant = Literal["default", "primary", "ghost", "danger"]
ButtonSize = Literal["default", "sm", "wide"]
ChipVariant = Literal[
    "default", "voice", "text", "agent", "warn", "danger", "ok", "tool", "draft", "gating"
]
StatusVariant = Literal["default", "live"]
CompactSize = Literal["default", "sm"]


def _validate_order(edit_id: EditId, reset_id: EditId) -> None:
    for name, value in (("edit_id", edit_id), ("reset_id", reset_id)):
        if not isinstance(value, rx.Var) and (type(value) is not int or value < 0):
            raise ValueError(f"Expected a nonnegative integer {name}")


# Which fields hold a change that the server hasn't answered yet. The checks live on the window,
# because each generated module has its own copy of this code.
UNANSWERED_CODE = """
function allegroMarkUnanswered(field, waits) {
    const fields = (window.allegroUnanswered ??= new Map());
    fields.set(field, waits);
    return () => fields.delete(field);
}
function allegroHasUnanswered() {
    return [...(window.allegroUnanswered?.values() ?? [])].some(waits => waits());
}
"""

_DRAFT_CODE = """
function useAllegroDraft(initial, editId, resetId, onValue, guarded) {
    const [draft, setDraft] = useState({value: initial, editId, resetId});
    // Reconcile before rendering feedback or moving focus, never in a delayed effect.
    if (resetId > draft.resetId || (resetId === draft.resetId && (
        editId > draft.editId || (editId === draft.editId && initial !== draft.value)
    ))) {
        setDraft({value: initial, editId, resetId});
    }
    const waits = guarded && draft.value !== initial;
    useLayoutEffect(() => waits ? allegroMarkUnanswered({}, () => true) : undefined, [waits]);
    function edit(value) {
        const next = draft.editId + 1;
        setDraft({value, editId: next, resetId: draft.resetId});
        onValue?.(value, next, draft.resetId);
    }
    return [draft.value, edit];
}
"""


class _LabelFrame(rx.Component):
    """Keep the native control at its design height and reveal clipped text below it."""

    tag = "AllegroLabelFrame"
    caption: rx.Var[str]

    def add_imports(self) -> ImportDict:
        return {
            "react": [
                ImportVar(tag=name)
                for name in ("createElement", "useRef", "useLayoutEffect", "useState")
            ]
        }

    def add_custom_code(self) -> list[str]:
        return [
            """
function AllegroLabelFrame({caption, children}) {
    const frame = useRef(null);
    const [clipped, setClipped] = useState(false);
    useLayoutEffect(() => {
        const control = frame.current.firstElementChild;
        const measure = () => setClipped(control.scrollWidth > control.clientWidth);
        const observer = new ResizeObserver(measure);
        observer.observe(control);
        document.fonts.addEventListener("loadingdone", measure);
        measure();
        return () => {
            observer.disconnect();
            document.fonts.removeEventListener("loadingdone", measure);
        };
    }, [caption]);
    return createElement("span", {ref: frame, className: "allegro-label-frame"}, children,
        clipped && createElement("span", {
            className: "allegro-full-label", "aria-hidden": true
        }, caption));
}
"""
        ]


def _require_text(text: str | rx.Var[str]) -> None:
    if not isinstance(text, rx.Var) and (not isinstance(text, str) or not text.strip()):
        raise ValueError("A non-blank name or label is required")


def key_hint(text: str) -> rx.Component:
    _require_text(text)
    return cast(rx.Component, rx.el.kbd(text, class_name="allegro-key"))


def button(
    label: str,
    *,
    on_click: Activation | None = None,
    href: str | None = None,
    variant: ButtonVariant = "default",
    size: ButtonSize = "default",
    icon: IconName | None = None,
    disabled: Flag = False,
    busy: Flag = False,
    pressed: Flag | None = None,
    element_id: str | None = None,
    accessible_name: str | None = None,
) -> rx.Component:
    """Render a non-submit action or a link to an owner-provided local path.

    Set `element_id` when an event handler must return the focus here with `rx.set_focus`.
    Set `accessible_name`, starting with the label, when the label alone doesn't say enough.
    """
    return _action(
        label,
        on_click,
        href,
        variant,
        size,
        icon,
        disabled,
        busy,
        icon_only=False,
        pressed=pressed,
        element_id=element_id,
        accessible_name=accessible_name,
    )


def icon_button(
    name: str,
    icon: IconName,
    *,
    on_click: Activation | None = None,
    href: str | None = None,
    variant: ButtonVariant = "default",
    size: CompactSize = "default",
    disabled: Flag = False,
    busy: Flag = False,
) -> rx.Component:
    """Use the same name for the button and its hover and keyboard tooltip."""
    return _action(name, on_click, href, variant, size, icon, disabled, busy, icon_only=True)


def _action(
    name: str,
    on_click: Activation | None,
    href: str | None,
    variant: ButtonVariant,
    size: ButtonSize,
    icon: IconName | None,
    disabled: Flag,
    busy: Flag,
    *,
    icon_only: bool,
    pressed: Flag | None = None,
    element_id: str | None = None,
    accessible_name: str | None = None,
) -> rx.Component:
    _require_text(name)
    if (on_click is None) == (href is None):
        raise ValueError("Supply exactly one of on_click and href")
    if href is not None and pressed is not None:
        raise ValueError("Only buttons can be pressed")
    if variant not in get_args(ButtonVariant) or size not in get_args(ButtonSize):
        raise ValueError("Unknown button variant or size")
    if icon_only and (size == "wide" or icon is None):
        raise ValueError("Icon buttons require an icon and a square size")
    classes = f"allegro-control allegro-button allegro-button-{variant} allegro-size-{size}"
    children = []
    if icon is not None:
        _require_text(icon)
        children.append(design_icon(icon, size=14))
    if icon_only:
        classes += " allegro-icon-button"
    else:
        children.append(rx.el.span(name, class_name="allegro-label"))
    if busy is not False:
        spinner = rx.el.span(fallback_icon("loader-circle", size=14), class_name="allegro-spin")
        if icon is not None:
            children[0] = rx.cond(busy, spinner, children[0])
        else:
            classes += " allegro-text-button"
            children.append(rx.cond(busy, spinner))

    unavailable = (disabled or busy) if isinstance(disabled, bool) else disabled | busy
    props = {
        "class_name": classes,
        "aria_label": accessible_name or name,
        "aria_disabled": unavailable,
        "aria_busy": busy,
        "tab_index": rx.cond(unavailable, -1, 0),
    }
    if element_id is not None:
        props["id"] = element_id
    if href is not None:
        if (
            not href.startswith("/")
            or href.startswith("//")
            or "\\" in href
            or not href.isprintable()
        ):
            raise ValueError("Expected a local path")
        # rx.el.a routes through React Router even without a destination.
        destination = href if unavailable is False else rx.cond(unavailable, None, href)
        control = rx.el.A.create(
            *children,
            role="link",
            custom_attrs={} if unavailable is True else {"href": destination},
            **props,
        )
    else:
        # A busy or newly unavailable action must not drop the user's current focus.
        handler = on_click if unavailable is False else rx.cond(unavailable, rx.noop(), on_click)
        control = rx.el.button(
            *children,
            type="button",
            disabled=disabled is True,
            aria_pressed=pressed,
            on_click=handler,
            **props,
        )
    if icon_only:
        control = rx.tooltip(control, content=name, class_name="allegro-tooltip")
    else:
        control = _LabelFrame.create(control, caption=name)
    if busy is False:
        return cast(rx.Component, control)
    result = rx.fragment(
        control,
        rx.el.span(rx.cond(busy, "Working", ""), aria_live="polite", class_name="allegro-sr-only"),
    )
    return cast(rx.Component, result)


def _dot() -> rx.Component:
    return cast(rx.Component, rx.el.span(class_name="allegro-dot", aria_hidden="true"))


def chip(
    text: str | rx.Var[str],
    *,
    variant: ChipVariant = "default",
    size: CompactSize = "default",
    icon: IconName | None = None,
    dot: bool = False,
) -> rx.Component:
    """Pair a label with at most one decorative mark. Gating owns its shield."""
    _require_text(text)
    if variant not in get_args(ChipVariant) or size not in get_args(CompactSize):
        raise ValueError("Unknown chip variant or size")
    if variant == "gating":
        if icon is not None:
            raise ValueError("Gating already has a shield")
        icon = "i-shield"
    marks = []
    if icon is not None:
        _require_text(icon)
        if dot:
            raise ValueError("Choose either a chip icon or a dot")
        marks.append(design_icon(icon, size=14))
    elif dot:
        marks.append(_dot())
    family = "ok" if variant == "gating" else variant
    classes = f"allegro-chip allegro-chip-{size} allegro-family-{family}"
    return _LabelFrame.create(rx.el.span(*marks, text, class_name=classes), caption=text)


def count_badge_classes(variant: BadgeVariant) -> str:
    if variant not in get_args(BadgeVariant):
        raise ValueError("Unknown badge variant")
    family = {"live": "ok", "draft": "text"}.get(variant, variant)
    return f"allegro-badge allegro-family-{family}"


def count_badge(text: str | rx.Var[str], *, variant: BadgeVariant = "default") -> rx.Component:
    """Show a count, with a decorative dot for live counts."""
    _require_text(text)
    marks = [_dot()] if variant == "live" else []
    classes = count_badge_classes(variant)
    return cast(rx.Component, rx.el.span(*marks, text, class_name=classes, tab_index=-1))


def status_dot(text: str | rx.Var[str], *, variant: StatusVariant = "default") -> rx.Component:
    """Keep the state text next to its decorative dot."""
    _require_text(text)
    if variant not in get_args(StatusVariant):
        raise ValueError("Unknown status variant")
    return cast(
        rx.Component,
        rx.el.span(_dot(), text, class_name=f"allegro-status allegro-status-{variant}"),
    )
