"""The Tools tab: the tools that the selected agent may use, and whether their calls work."""

from typing import Any, cast

import reflex as rx
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.controls import button, chip
from management_app.components.display import row_group
from management_app.components.icons import icon, icon_tile
from management_app.components.states import error_state, inline_notice
from management_app.pages.studio_inspector.manage_tools import manage_tools
from management_app.pages.tools import INPUT
from management_app.state.agent_tools import ADD_BUTTON, ADD_FILTER, CHECKING, PENDING
from management_app.state.agent_tools import AgentToolsState as Tools
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.theme import var

LOADER_CODE = """
function CallerToolStates({source, focus, onOpen, onLoad}) {
    const before = useRef(focus);
    useEffect(() => { onOpen(); }, []);
    useEffect(() => { onLoad(); }, [source]);
    useEffect(() => {
        if (focus !== before.current)
            document.getElementById(focus.slice(focus.indexOf(":") + 1))?.focus();
        before.current = focus;
    }, [focus]);
    return null;
}
"""


class _Loader(rx.Component):
    """Close the rows of an earlier agent, read what is blocked again when `source` changes,
    and move the focus when `focus` changes."""

    tag = "CallerToolStates"
    source: rx.Var[str]
    focus: rx.Var[str]
    on_open: rx.EventHandler
    on_load: rx.EventHandler

    def add_imports(self) -> ImportDict:
        return {"react": [ImportVar(tag=symbol) for symbol in ("useEffect", "useRef")]}

    def add_custom_code(self) -> list[str]:
        return [LOADER_CODE]

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {"on_load": lambda: [], "on_open": lambda: []}


def _agent_id() -> Any:
    return Editor.selected_agent_row["agentId"].to(str)


def _state(word: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.match(
            word,
            ("Reviewed", chip(word, variant="ok", size="sm")),
            ("Blocked", chip(word, variant="danger", size="sm")),
            ("Off", CHECKING, chip(word, size="sm")),
            chip(word, variant="warn", size="sm"),
        ),
    )


def _header(row: Any) -> rx.Component:
    connection = row["connection"].to(str)
    return cast(
        rx.Component,
        rx.el.button(
            icon_tile("i-bolt", tone="tool"),
            rx.el.span(
                rx.el.strong(row["name"].to(str), display="block", font_weight=var("fw-700")),
                rx.el.span(
                    "read only",
                    rx.cond(connection != "", " · " + connection, ""),
                    font_size=var("fs-12"),
                    color=var("fg-subtle"),
                ),
                min_width="0",
                overflow_wrap="anywhere",
            ),
            _state(row["state"].to(str)),
            rx.cond(row["open"].to(bool), icon("i-chev-d"), icon("i-chev-r")),
            type="button",
            id="agent-tool-" + row["id"].to(str),
            aria_expanded=row["open"].to(bool),
            on_click=cast(Any, Tools.toggle_tool)(row["id"].to(str)),
            display="grid",
            grid_template_columns="30px minmax(0, 1fr) auto auto",
            align_items="center",
            gap=f"{var('v-10')} {var('sp-10')}",
            width="100%",
            padding="0",
            border="0",
            background="none",
            color="inherit",
            font="inherit",
            font_size=var("fs-13"),
            text_align="left",
            cursor="pointer",
        ),
    )


def _action(row: Any, action: Any) -> rx.Component:
    name = action["name"].to(str)
    return cast(
        rx.Component,
        rx.el.label(
            rx.el.input(
                type="checkbox",
                checked=action["permitted"].to(bool),
                disabled=~action["reviewed"].to(bool)
                | (~row["available"].to(bool) & ~action["permitted"].to(bool)),
                on_change=cast(Any, Tools.change_action)(row["id"].to(str), name),
            ),
            rx.el.span(name, overflow_wrap="anywhere"),
            rx.cond(action["blocked"].to(bool), chip("Blocked", variant="danger", size="sm")),
            rx.cond(~action["reviewed"].to(bool), chip("Not reviewed", variant="warn", size="sm")),
            display="flex",
            gap=f"{var('v-8')} {var('sp-8')}",
            align_items="center",
        ),
    )


def _constraints(row: Any) -> rx.Component:
    text, error = row["constraints"].to(str), Tools.constraints_error
    return cast(
        rx.Component,
        rx.el.form(
            rx.el.input(type="hidden", name="tool", value=row["id"].to(str)),
            rx.el.label("Input constraints", html_for="agent-tool-constraints"),
            # Shows the constraints again when they change, and else keeps what was typed.
            rx.el.textarea(
                key=text,
                id="agent-tool-constraints",
                name="constraints",
                default_value=text,
                rows=3,
                max_length=4096,
                aria_invalid=error != "",
                aria_describedby="agent-tool-constraints-hint agent-tool-constraints-error",
                **INPUT,
            ),
            rx.el.span(
                "Each call checks its input against these constraints.",
                id="agent-tool-constraints-hint",
                color=var("fg-muted"),
            ),
            rx.el.span(
                error, id="agent-tool-constraints-error", role="alert", color=var("danger-ink")
            ),
            rx.button("Apply constraints", type="submit", variant="outline"),
            on_submit=Tools.apply_constraints,
            display="grid",
            justify_items="start",
            gap=f"{var('v-8')} {var('sp-8')}",
        ),
    )


def _editor(row: Any) -> rx.Component:
    detail, available = row["detail"].to(str), row["available"].to(bool)
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(detail != "", rx.text(detail, size="2")),
            rx.el.fieldset(
                rx.el.legend("Permitted actions", font_weight=var("fw-600")),
                rx.foreach(
                    row["actions"].to(list[dict[str, Any]]), lambda action: _action(row, action)
                ),
                rx.cond(
                    ~available,
                    rx.text(
                        "The tool and its connection must be on to permit another action.",
                        id="agent-tool-unavailable",
                        size="2",
                        color=var("fg-muted"),
                    ),
                ),
                aria_describedby=rx.cond(available, "", "agent-tool-unavailable"),
                border="0",
                margin="0",
                padding="0",
                min_width="0",
            ),
            rx.el.span(Tools.action_message, role="status", color=var("danger-ink")),
            _constraints(row),
            rx.cond(
                row["published"].to(bool),
                inline_notice(
                    "warning",
                    "After a change or removal, publishing blocks the published actions of this "
                    "tool for this agent for good.",
                ),
            ),
            button(
                "Remove from agent",
                on_click=cast(Any, Tools.remove_tool)(row["id"].to(str)),
                size="sm",
            ),
            role="group",
            aria_label=row["name"].to(str) + " settings",
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            justify_items="start",
            gap=f"{var('v-12')} {var('sp-12')}",
            margin_top=var("v-12"),
            font_size=var("fs-13"),
        ),
    )


def _row(row: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.li(
            _header(row),
            rx.cond(row["open"].to(bool), _editor(row)),
            key=row["id"].to(str),
        ),
    )


def _offered(tool: Any) -> rx.Component:
    refusal, identifier = tool["refusal"].to(str), tool["id"].to(str)
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.button(
                rx.el.strong(tool["name"].to(str), display="block"),
                rx.el.span(
                    rx.cond(refusal != "", refusal, tool["description"].to(str)),
                    color=var("fg-muted"),
                ),
                type="button",
                # Stays reachable by keyboard, so that everyone learns the reason.
                aria_disabled=refusal != "",
                on_click=cast(Any, Tools.choose_tool)(identifier),
                width="100%",
                padding="0",
                border="0",
                background="none",
                color="inherit",
                font="inherit",
                font_size=var("fs-13"),
                text_align="left",
                overflow_wrap="anywhere",
                cursor=rx.cond(refusal != "", "not-allowed", "pointer"),
            ),
            key=identifier,
        ),
    )


def _pending() -> rx.Component:
    tool = cast(Any, Tools.pending)
    return cast(
        rx.Component,
        rx.el.fieldset(
            rx.el.legend(tool["name"].to(str), font_weight=var("fw-600")),
            rx.text("Choose at least one action to add this tool.", size="2"),
            rx.foreach(
                tool["actions"].to(list[str]),
                lambda action: rx.el.label(
                    rx.el.input(
                        type="checkbox",
                        checked=False,
                        on_change=cast(Any, Tools.choose_action)(action),
                    ),
                    rx.el.span(action, overflow_wrap="anywhere"),
                    display="flex",
                    gap=f"{var('v-8')} {var('sp-8')}",
                ),
            ),
            button("Cancel", on_click=cast(Any, Tools.toggle_adding), size="sm"),
            id=PENDING,
            # Reflex would turn `tab_index` of a fieldset into a style.
            custom_attrs={"tabIndex": -1},
            min_width="0",
            margin="0",
            padding=f"{var('v-12')} {var('sp-12')}",
            border=f"1px solid {var('line')}",
            border_radius=var("r-legacy-4"),
            display="grid",
            justify_items="start",
            gap=f"{var('v-8')} {var('sp-8')}",
        ),
    )


def _add() -> tuple[rx.Component, ...]:
    refusal = Tools.add_refusal
    return (
        rx.cond(Tools.pending_tool != "", _pending()),
        rx.cond(
            Tools.adding,
            rx.el.div(
                rx.el.label("Filter tools", html_for=ADD_FILTER),
                rx.el.input(id=ADD_FILTER, type="search", on_change=Tools.filter_tools, **INPUT),
                rx.cond(
                    cast(Any, Tools.offered_tools).length() > 0,
                    row_group(
                        "Reviewed tools",
                        rx.foreach(Tools.offered_tools, _offered),
                        variant="bordered",
                    ),
                    rx.text("No reviewed tool to add.", color=var("fg-muted")),
                ),
                display="grid",
                grid_template_columns="minmax(0, 1fr)",
                gap=f"{var('v-8')} {var('sp-8')}",
            ),
        ),
        rx.el.div(
            button(
                "Add a reviewed tool",
                on_click=cast(Any, Tools.toggle_adding),
                size="sm",
                icon="i-plus",
                disabled=refusal != "",
                pressed=Tools.adding,
                element_id=ADD_BUTTON,
            ),
            rx.cond(
                refusal != "",
                rx.text(refusal, id="agent-tools-refusal", size="2", color=var("fg-muted")),
            ),
            role="group",
            aria_label="Add",
            aria_describedby=rx.cond(refusal != "", "agent-tools-refusal", ""),
            display="grid",
            justify_items="start",
            gap=f"{var('v-8')} {var('sp-8')}",
        ),
    )


def tools_tab() -> rx.Component:
    load = cast(Any, Tools.load_states)(_agent_id())
    return cast(
        rx.Component,
        rx.cond(
            Editor.selected_agent_row["protected"].to(bool),
            rx.text("Pre-defined agents can't use tools.", color=var("fg-muted")),
            rx.el.div(
                _Loader.create(
                    source=rx.Var.create(f"{_agent_id()}/{Editor.loaded_revision}"),
                    focus=Tools.focus,
                    on_open=Tools.close_tools,
                    on_load=load,
                ),
                # One message for the whole tab. Each row shows its own chip.
                rx.el.span(
                    rx.cond(
                        Tools.states_loading | (Tools.states_agent != _agent_id()),
                        "Reading the states of the tools…",
                        "",
                    ),
                    role="status",
                    class_name="allegro-sr-only",
                ),
                rx.cond(
                    Tools.states_failed & (Tools.states_agent == _agent_id()),
                    error_state("The states of the tools couldn't be read", on_retry=load),
                ),
                rx.cond(
                    cast(Any, Tools.agent_tool_rows).length() > 0,
                    row_group(
                        "Tools of this agent",
                        rx.foreach(Tools.agent_tool_rows, _row),
                        variant="bordered",
                    ),
                    rx.text("This agent has no tools yet.", color=var("fg-muted")),
                ),
                *_add(),
                manage_tools(),
                display="grid",
                grid_template_columns="minmax(0, 1fr)",
                gap=f"{var('v-12')} {var('sp-12')}",
            ),
        ),
    )
