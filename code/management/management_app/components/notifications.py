"""The bell in the top bar of Console v2 and its panel with recent events.

Opening the panel reads the list at once. For the timer and new pages, Reflex runs a request only
when `NotificationsState` finds the last one a minute old. The timer asks more often than that, so
the dot shows a new event about a minute after it happened.
"""

from typing import Any, cast

import reflex as rx
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.configuration_graph import Interval
from management_app.components.controls import button
from management_app.components.display import link_row, row_group
from management_app.components.icons import IconName, icon, icon_tile
from management_app.components.states import empty_state, error_state, loading_state
from management_app.components.time_display import time_display, zone_name
from management_app.state.notifications import NotificationsState
from management_app.theme import NARROW_BREAKPOINT_PX, var

CHECK_SECONDS = 15
ROW_ICONS: tuple[IconName, ...] = ("i-release", "i-quality")

BELL_CODE = """
function CallerNotificationBell({unread, symbol, onAsk, onOpen, children}) {
    const [open, setOpen] = useState(false);
    const opened = useRef(false);
    useEffect(() => { if (!document.hidden) onAsk(); }, []);
    // A link that opens here closes the panel and moves the focus as the sidebar links do.
    const select = event => {
        const link = event.target.closest("a");
        if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        opened.current = true;
        if (link.pathname.replace(/\\/$/, "") !== location.pathname.replace(/\\/$/, ""))
            window.__callerFocusContent = true;
        setOpen(false);
    };
    const leave = event => {
        if (!opened.current) return;
        opened.current = false;
        event.preventDefault();
        document.getElementById("caller-content")?.focus();
    };
    const change = next => { setOpen(next); if (next) onOpen(); };
    return createElement(BellPopover.Root, {open, onOpenChange: change},
        createElement(BellPopover.Trigger, null,
            createElement("button", {
                type: "button", className: "caller-help caller-bell", title: "Notifications",
                "aria-label": "Notifications" + (unread ? `, ${unread} new` : "")
            }, symbol, unread > 0 && createElement("span", {
                className: "caller-bell-dot", "aria-hidden": true
            }))),
        createElement(BellPopover.Content, {
            className: "caller-help-panel caller-bell-panel", align: "end", width: "360px",
            maxWidth: "calc(100vw - 24px)", "aria-labelledby": "caller-bell-title",
            onClick: select, onCloseAutoFocus: leave
        }, children));
}
"""

BELL_CSS = f"""
.caller-bell {{ position: relative; }}
.caller-bell-dot {{ width: 8px; height: 8px; border-radius: {var("r-pill")};
  background: {var("danger")}; }}
.caller-bell > .caller-bell-dot {{ position: absolute; top: 6px; right: 7px;
  box-shadow: 0 0 0 2px {var("surface")}; }}
.rt-PopoverContent.caller-bell-panel {{ padding: {var("v-14")} 8px {var("v-8")};
  max-height: min(480px, var(--radix-popover-content-available-height)); }}
@media (width < {NARROW_BREAKPOINT_PX}px) {{
  .caller-shell .caller-topbar:has(.caller-bell) {{ gap: {var("v-4")} 4px; }}
  .caller-topbar:has(.caller-bell) > .caller-separator {{ display: none; }}
  .caller-topbar:has(.caller-bell) .caller-breadcrumb [aria-current] {{ flex: 0 1 auto;
    overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }}
}}
@media (forced-colors: active) {{
  .caller-bell-dot {{ forced-color-adjust: none; background: Highlight; }}
}}
"""


class NotificationBell(rx.Component):
    tag = "CallerNotificationBell"
    unread: rx.Var[int]
    symbol: rx.Var[rx.Component]
    on_ask: rx.EventHandler
    on_open: rx.EventHandler

    def add_imports(self) -> ImportDict:
        react = ("createElement", "useEffect", "useRef", "useState")
        return {
            "react": [ImportVar(tag=name) for name in react],
            "@radix-ui/themes": [ImportVar(tag="Popover", alias="BellPopover", install=False)],
        }

    def add_custom_code(self) -> list[str]:
        return [BELL_CODE]

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {"on_ask": lambda: [], "on_open": lambda: []}


def _row(row: Any) -> rx.Component:
    return link_row(
        cast(
            rx.Component,
            rx.match(row["icon"], *((n, icon_tile(n)) for n in ROW_ICONS), icon_tile("i-bell")),
        ),
        row["title"],
        row["detail"],
        key=row["id"],
        href=row["href"],
        on_click=NotificationsState.open_row(row["id"]),
        before=rx.cond(row["unread"], rx.el.span("Unread ", class_name="allegro-sr-only")),
        right=rx.el.span(
            time_display(row["at"], mode="recent"),
            rx.cond(row["unread"], rx.el.span(class_name="caller-bell-dot", aria_hidden="true")),
            display="inline-flex",
            align_items="center",
            gap=f"{var('v-6')} {var('sp-6')}",
            font_size=var("fs-12"),
            color=var("fg-muted"),
        ),
    )


def _panel() -> tuple[rx.Component, ...]:
    state = NotificationsState
    return (
        rx.el.div(
            rx.el.h2("Notifications", id="caller-bell-title"),
            button(
                "Mark all read",
                size="sm",
                on_click=cast(Any, state.mark_all),
                disabled=state.unread == 0,
            ),
            display="flex",
            align_items="center",
            justify_content="space-between",
            gap=f"{var('v-8')} {var('sp-8')}",
            padding=f"0 {var('sp-8')} {var('v-8')}",
        ),
        rx.cond(state.error != "", error_state(state.error, on_retry=state.retry)),
        rx.cond(
            state.loaded,
            rx.cond(
                state.rows,
                rx.fragment(
                    rx.el.p(
                        "Times in ",
                        zone_name(),
                        margin="0",
                        padding=f"0 {var('sp-8')} {var('v-8')}",
                        font_size=var("fs-12"),
                        color=var("fg-muted"),
                    ),
                    row_group("Notifications", rx.foreach(state.rows, _row)),
                ),
                empty_state(
                    "i-bell", "No notifications", "What happens in the console shows up here."
                ),
            ),
            rx.cond(state.error == "", loading_state(card_sized=True)),
        ),
    )


def notification_bell() -> rx.Component:
    """The bell and its panel. The frame shows it only where notifications are on."""
    ask = NotificationsState.refresh
    return cast(
        rx.Component,
        rx.fragment(
            rx.el.style(BELL_CSS),
            Interval.create(seconds=CHECK_SECONDS, visible_only=True, on_tick=ask),
            NotificationBell.create(
                *_panel(),
                unread=NotificationsState.unread,
                symbol=icon("i-bell"),
                on_ask=ask,
                on_open=NotificationsState.retry,
            ),
        ),
    )
