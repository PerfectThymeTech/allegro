"""The History tab: the published revisions that changed the selected agent."""

from typing import Any, cast

import reflex as rx
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.controls import button, chip
from management_app.components.display import list_row, row_group
from management_app.components.states import empty_state, error_state, loading_state
from management_app.components.time_display import time_display, zone_name
from management_app.state.agent_history import AgentHistoryState as History
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.theme import var

HISTORY_CODE = """
function CallerAgentHistory({source, added, onLoad, children}) {
    const root = useRef(null), before = useRef(added);
    useEffect(() => { onLoad(); }, [source]);
    useEffect(() => {
        const row = added > 0 && added !== before.current &&
            root.current.querySelectorAll("li")[added];
        before.current = added;
        if (row) { row.tabIndex = -1; row.focus(); }
    }, [added]);
    return createElement("div", {ref: root}, children);
}
"""


class _History(rx.Component):
    """Load when `source` changes, and move the focus to the row at a new `added` index."""

    tag = "CallerAgentHistory"
    source: rx.Var[str]
    added: rx.Var[int]
    on_load: rx.EventHandler

    def add_imports(self) -> ImportDict:
        return {
            "react": [ImportVar(tag=symbol) for symbol in ("createElement", "useEffect", "useRef")]
        }

    def add_custom_code(self) -> list[str]:
        return [HISTORY_CODE]

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {"on_load": lambda: []}


def _agent_id() -> Any:
    return Editor.selected_agent_row["agentId"].to(str)


def _row(entry: Any) -> rx.Component:
    return list_row(
        "i-history",
        entry["revision"].to(str),
        # Wraps, so that the narrow panel never cuts off the editor's name.
        rx.el.span(
            time_display(entry["publishedAt"].to(str), mode="datetime"),
            " · ",
            entry["author"].to(str),
            white_space="normal",
            overflow_wrap="anywhere",
        ),
        right=cast(
            rx.Component, rx.cond(entry["created"].to(bool), chip("Created agent", size="sm"))
        ),
    )


def _rows() -> rx.Component:
    older = cast(Any, History.show_older)
    return cast(
        rx.Component,
        rx.fragment(
            rx.el.p(
                "Times in ",
                zone_name(),
                margin=f"0 0 {var('sp-8')}",
                font_size=var("fs-12"),
                color=var("fg-muted"),
            ),
            row_group("Published revisions", rx.foreach(History.rows, _row), variant="divided"),
            rx.cond(
                History.more_failed,
                error_state("Older revisions couldn't be loaded", on_retry=older),
                rx.cond(
                    History.more,
                    rx.el.div(
                        button(
                            "Show older",
                            on_click=older,
                            size="sm",
                            busy=cast(rx.Var[bool], History.more_loading),
                        ),
                        margin_top=var("sp-12"),
                    ),
                ),
            ),
        ),
    )


def history_tab() -> rx.Component:
    load = cast(Any, History.load)(_agent_id())
    return cast(
        rx.Component,
        _History.create(
            rx.cond(
                History.loading | (History.agent_id != _agent_id()),
                loading_state(card_sized=True),
                rx.cond(
                    History.failed,
                    error_state("History unavailable", on_retry=load),
                    rx.cond(
                        cast(Any, History.rows).length() > 0,
                        _rows(),
                        empty_state(
                            "i-history",
                            "Not published yet",
                            "The first revision with this agent will be listed here.",
                        ),
                    ),
                ),
            ),
            source=rx.Var.create(f"{_agent_id()}/{Editor.loaded_revision}"),
            added=History.added,
            on_load=load,
        ),
    )


def last_published() -> rx.Component:
    """One line under the tabs, from the newest history entry."""
    latest = History.rows[0]
    published = latest["publishedAt"].to(str)
    return cast(
        rx.Component,
        rx.text(
            rx.cond(
                History.loading | (History.agent_id != _agent_id()),
                "Last published: loading",
                rx.cond(
                    History.failed,
                    "Last published: unavailable",
                    rx.cond(
                        cast(Any, History.rows).length() > 0,
                        rx.fragment(
                            "Last published ",
                            time_display(published, mode="datetime"),
                            " ",
                            time_display(published, mode="zone"),
                            " · ",
                            latest["author"].to(str),
                            " · ",
                            latest["revision"].to(str),
                        ),
                        "Not published yet",
                    ),
                ),
            ),
            size="1",
            color=var("fg-muted"),
            data_testid="agent-last-published",
        ),
    )
