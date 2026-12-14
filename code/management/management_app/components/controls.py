"""Console actions with owner-supplied names, event handlers and local destinations."""

from typing import Literal, cast, get_args

import reflex as rx
from reflex_base.event import EventHandler, EventSpec

type Activation = EventHandler | EventSpec
type Flag = bool | rx.Var[bool]
ButtonVariant = Literal["default", "primary", "ghost", "danger"]
ButtonSize = Literal["default", "sm", "wide"]


def _require_text(text: str) -> None:
    if not text.strip():
        raise ValueError("A non-blank name or label is required")


def button(
    label: str,
    *,
    on_click: Activation | None = None,
    href: str | None = None,
    variant: ButtonVariant = "default",
    size: ButtonSize = "default",
    icon: str | None = None,
    disabled: Flag = False,
    busy: Flag = False,
) -> rx.Component:
    """Render a non-submit action or a link to an owner-provided local path."""
    return _action(label, on_click, href, variant, size, icon, disabled, busy, icon_only=False)


def icon_button(
    name: str,
    icon: str,
    *,
    on_click: Activation | None = None,
    href: str | None = None,
    variant: ButtonVariant = "default",
    size: Literal["default", "sm"] = "default",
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
    icon: str | None,
    disabled: Flag,
    busy: Flag,
    *,
    icon_only: bool,
) -> rx.Component:
    _require_text(name)
    if (on_click is None) == (href is None):
        raise ValueError("Supply exactly one of on_click and href")
    if variant not in get_args(ButtonVariant) or size not in get_args(ButtonSize):
        raise ValueError("Unknown button variant or size")
    if icon_only and (size == "wide" or icon is None):
        raise ValueError("Icon buttons require an icon and a square size")
    classes = f"allegro-control allegro-button allegro-button-{variant} allegro-size-{size}"
    children = []
    if icon is not None:
        _require_text(icon)
        children.append(rx.icon(icon, size=14, aria_hidden="true"))
    if icon_only:
        classes += " allegro-icon-button"
    else:
        children.append(rx.el.span(name, class_name="allegro-label"))
    if busy is not False:
        spinner = rx.icon("loader-circle", size=14, aria_hidden="true", class_name="allegro-spin")
        if icon is not None:
            children[0] = rx.cond(busy, spinner, children[0])
        else:
            classes += " allegro-text-button"
            children.append(rx.cond(busy, spinner))

    unavailable = (disabled or busy) if isinstance(disabled, bool) else disabled | busy
    props = {
        "class_name": classes,
        "aria_label": name,
        "aria_disabled": unavailable,
        "aria_busy": busy,
        "tab_index": rx.cond(unavailable, -1, 0),
    }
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
        # Native disabled would drop focus when the action becomes busy.
        handler = on_click if busy is False else rx.cond(busy, rx.noop(), on_click)
        control = rx.el.button(
            *children, type="button", disabled=disabled, on_click=handler, **props
        )
    if icon_only:
        control = rx.tooltip(control, content=name, class_name="allegro-tooltip")
    if busy is False:
        return cast(rx.Component, control)
    result = rx.fragment(
        control,
        rx.el.span(rx.cond(busy, "Working", ""), aria_live="polite", class_name="allegro-sr-only"),
    )
    return cast(rx.Component, result)
