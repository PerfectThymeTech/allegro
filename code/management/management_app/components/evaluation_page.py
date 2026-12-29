"""What the pages on the evaluation service share: questions before a loss, and the count."""

from typing import Any, cast

import reflex as rx
from reflex_base.constants.compiler import MemoizationDisposition, MemoizationMode
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.controls import UNANSWERED_CODE, button
from management_app.components.frame import SessionProbe
from management_app.components.icons import icon
from management_app.components.states import inline_notice
from management_app.theme import var

LEAVE_CODE = """
function AllegroEvaluationLeave({dirty, pending, onLeave}) {
    const blocker = useBlocker(({currentLocation, nextLocation}) =>
        (dirty || pending || allegroHasUnanswered())
        && currentLocation.pathname !== nextLocation.pathname);
    // An answer can render the finished question once more before its choice shows.
    const handled = useRef(null);
    useEffect(() => {
        if (blocker.state !== "blocked" || handled.current === blocker) return;
        handled.current = blocker;
        const unsaved = dirty || allegroHasUnanswered();
        if (!unsaved || window.confirm("Discard your unsaved changes?")) {
            onLeave();
            blocker.proceed();
        } else {
            blocker.reset();
        }
    }, [blocker, dirty, onLeave]);
    return null;
}
"""


class LeaveQuestion(rx.Component):
    """Ask before discarding edits, and clear unopened content silently on departure."""

    tag = "AllegroEvaluationLeave"
    dirty: rx.Var[bool]
    pending: rx.Var[bool]
    on_leave: rx.EventHandler

    def add_imports(self) -> ImportDict:
        return {
            "react": [ImportVar(tag="useEffect"), ImportVar(tag="useRef")],
            "react-router": [ImportVar(tag="useBlocker", install=False)],
        }

    def add_custom_code(self) -> list[str]:
        return [UNANSWERED_CODE, LEAVE_CODE]

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {"on_leave": lambda: []}


@rx.memo
def reader(on_shown: rx.EventHandler) -> rx.Component:
    """Read when this shows, and again for each new `key`.

    Reflex runs `on_mount` of any other element once per page visit, also when its key changes.
    """
    return cast(rx.Component, rx.fragment(on_mount=on_shown))


class CountProbe(SessionProbe):
    """Reads the session again, without a page view, when the number of items changes."""

    # Its own module would have another callerSessionStore than the navigation.
    _memoization_mode = MemoizationMode(disposition=MemoizationDisposition.NEVER)


def refused(
    text: rx.Var[str], outdated: rx.Var[bool], *, on_load: Any, button_id: str
) -> rx.Component:
    """Why a change wasn't stored, and the way to what is stored now."""
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(
                text != "",
                rx.el.div(
                    inline_notice("danger", text),
                    rx.cond(
                        outdated,
                        button(
                            "Load current version",
                            on_click=on_load,
                            size="sm",
                            element_id=button_id,
                        ),
                    ),
                    display="grid",
                    justify_items="start",
                    gap=f"{var('v-10')} {var('sp-10')}",
                ),
            ),
            role="alert",
        ),
    )


def archive_menu(label: str, on_archive: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.dropdown_menu.root(
            rx.dropdown_menu.trigger(
                rx.icon_button(
                    icon("i-more", size=14),
                    aria_label=label,
                    variant="ghost",
                    color_scheme="gray",
                )
            ),
            rx.dropdown_menu.content(rx.dropdown_menu.item("Archive", on_select=on_archive)),
        ),
    )


def ask(
    title: str | rx.Var[str],
    detail: str | rx.Var[str],
    stay: str,
    go: str,
    *,
    on_go: Any,
    is_open: rx.Var[bool],
    on_keep: Any,
    on_closed: Any,
    loses: bool = True,
) -> rx.Component:
    """A question before something is lost, or else risked. The state opens and closes it."""
    action = rx.button(go, color_scheme="red" if loses else None, on_click=on_go)
    return cast(
        rx.Component,
        rx.alert_dialog.root(
            rx.alert_dialog.content(
                rx.alert_dialog.title(title),
                rx.alert_dialog.description(detail),
                rx.flex(
                    rx.alert_dialog.cancel(rx.button(stay, variant="soft")),
                    rx.alert_dialog.action(action),
                    justify="end",
                    wrap="wrap",
                    gap=f"{var('v-10')} {var('sp-10')}",
                    margin_top=var("v-20"),
                ),
                on_close_auto_focus=on_closed,
            ),
            open=is_open,
            on_open_change=on_keep,
        ),
    )
