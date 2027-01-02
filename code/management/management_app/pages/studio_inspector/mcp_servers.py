"""The part of the tools dialog that adds a public MCP server by its address (#723)."""

from typing import Any, cast

import reflex as rx

from management_app.components.controls import chip
from management_app.components.display import row_group
from management_app.pages.tools import INPUT
from management_app.state.mcp_servers import McpServersState as Servers
from management_app.theme import var

GAP = f"{var('v-8')} {var('sp-8')}"
STACK = {"display": "grid", "grid_template_columns": "minmax(0, 1fr)", "gap": GAP}


def _button(*children: Any, **props: Any) -> rx.Component:
    """A button as in the rest of this dialog."""
    defaults = {"type": "button", "variant": "outline", "justify_self": "start"}
    return cast(rx.Component, rx.button(*children, **(defaults | props)))


def _state(word: Any) -> rx.Component:
    """Every state needs attention, except these. They are words, not only colours."""
    plain = (word == "OK") | (word == "Off") | (word == "Checking")
    return cast(
        rx.Component, rx.cond(plain, chip(word, size="sm"), chip(word, variant="warn", size="sm"))
    )


def _step(element: str, title: Any, *children: rx.Component) -> rx.Component:
    """A new step gets the focus on its heading."""
    return cast(
        rx.Component,
        rx.el.section(
            rx.heading(title, as_="h3", size="3", id=element, custom_attrs={"tabIndex": -1}),
            *children,
            aria_labelledby=element,
            on_mount=rx.set_focus(element),
            **STACK,
        ),
    )


def _address() -> rx.Component:
    return _step(
        "mcp-address",
        "Address",
        rx.el.form(
            rx.el.label("Server name", html_for="mcp-server-name"),
            rx.el.input(
                id="mcp-server-name",
                name="name",
                default_value=Servers.server_name,
                on_change=Servers.name_server,
                max_length=128,
                required=True,
                **INPUT,
            ),
            rx.el.label("Address", html_for="mcp-server-address"),
            rx.el.input(
                id="mcp-server-address",
                name="address",
                default_value=Servers.server_address,
                max_length=2048,
                required=True,
                read_only=Servers.connected,
                aria_invalid=Servers.server_problem != "",
                aria_describedby="mcp-server-hint mcp-server-problem",
                **INPUT,
            ),
            rx.text(
                "A public https address of a server without a sign-in. Don't enter an address "
                "with a key or a password in it.",
                id="mcp-server-hint",
                size="2",
                color=var("fg-muted"),
            ),
            rx.cond(
                Servers.server_problem != "",
                rx.text(
                    Servers.server_problem,
                    id="mcp-server-problem",
                    role="alert",
                    color=var("danger-ink"),
                ),
            ),
            rx.cond(
                Servers.connected,
                _button("Use another address", on_click=Servers.change_address),
                # Never disabled while it works, so that it keeps the focus.
                _button("Connect", type="submit"),
            ),
            rx.el.span(rx.cond(Servers.connecting, "Connecting…", ""), role="status"),
            on_submit=Servers.connect_server,
            **STACK,
        ),
    )


def _input(field: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.text(
            rx.el.strong(field["name"]), f" ({field['kind']}) ", field["description"], size="2"
        ),
    )


def _filled_in(field: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.label(
            _input(field),
            rx.el.input(name=field["field"], required=field["needed"] != "", **INPUT),
        ),
    )


def _try(tool: Any) -> rx.Component:
    """The form to try the open tool, and the result as an agent would get it."""
    return cast(
        rx.Component,
        rx.el.form(
            rx.foreach(tool["inputs"].to(list[dict[str, str]]), _filled_in),
            rx.cond(
                tool["unmarked"].to(bool),
                rx.el.label(
                    rx.el.input(type="checkbox", name="confirmed", required=True),
                    "I have checked that this tool only reads data.",
                    display="flex",
                    gap=GAP,
                ),
            ),
            _button("Try it", type="submit"),
            rx.el.span(
                rx.cond(Servers.trying, "Trying…", Servers.tried["time"]),
                " ",
                Servers.tried["note"],
                role="status",
            ),
            rx.cond(
                Servers.tried["problem"],
                rx.text(Servers.tried["problem"], role="alert", color=var("danger-ink")),
            ),
            rx.cond(
                Servers.tried["time"],
                rx.text(
                    Servers.tried["result"],
                    id="mcp-result",
                    role="region",
                    aria_label="Result",
                    custom_attrs={"tabIndex": 0},
                    white_space="pre-wrap",
                    max_height="20rem",
                    overflow="auto",
                    size="2",
                ),
            ),
            on_submit=Servers.try_tool,
            **STACK,
        ),
    )


def _side(title: str, text: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.section(
            rx.heading(title, as_="h4", size="2"),
            rx.text(text.to(str), white_space="pre-wrap", size="2"),
            aria_label=title,
            flex="1 1 16rem",
            min_width="0",
        ),
    )


def _details(tool: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(
                tool["changed"].to(bool),
                rx.flex(
                    _side("Allowed", tool["was"]),
                    _side("Offered now", tool["now"]),
                    wrap="wrap",
                    gap=GAP,
                ),
                rx.text(tool["description"].to(str), white_space="pre-wrap", size="2"),
            ),
            rx.cond(
                tool["reason"].to(str) == "",
                _try(tool),
                rx.foreach(tool["inputs"].to(list[dict[str, str]]), _input),
            ),
            overflow_wrap="anywhere",
            **STACK,
        ),
    )


def _tool(tool: Any) -> rx.Component:
    name, reason = tool["name"].to(str), tool["reason"].to(str)
    element = "mcp-tool-" + tool["index"].to(str)
    return cast(
        rx.Component,
        rx.el.li(
            rx.flex(
                rx.el.label(
                    rx.el.input(
                        type="checkbox",
                        checked=tool["chosen"].to(bool),
                        disabled=reason != "",
                        aria_describedby=element,
                        on_change=cast(Any, Servers.choose_offer)(name),
                    ),
                    rx.el.span(name, overflow_wrap="anywhere"),
                    display="flex",
                    gap=GAP,
                    flex="1 1 12rem",
                    min_width="0",
                ),
                rx.cond(tool["changed"].to(bool), _state("Changed")),
                chip(tool["mark"].to(str), size="sm"),
                _button(
                    "Details",
                    size="1",
                    aria_label="Details of " + name,
                    aria_expanded=tool["open"].to(bool),
                    on_click=cast(Any, Servers.toggle_offer)(name),
                ),
                wrap="wrap",
                align="center",
                gap=GAP,
            ),
            rx.cond(reason != "", rx.text(reason, id=element, size="2", color=var("fg-muted"))),
            rx.cond(tool["open"].to(bool), _details(tool)),
            key=element,
        ),
    )


def _save() -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            Servers.any_chosen,
            rx.el.form(
                rx.heading("Save", as_="h3", size="3"),
                rx.cond(
                    Servers.saved_name,
                    rx.text(
                        "This address is already in your draft as " + Servers.saved_name + ". "
                        "Saving replaces its allowed tools.",
                        size="2",
                    ),
                ),
                rx.text(
                    "When an agent uses a tool, its inputs go to " + Servers.server_host + ". They "
                    "can contain what a caller said.",
                    size="2",
                ),
                rx.el.label(
                    rx.el.input(type="checkbox", name="confirmed", required=True),
                    "I confirm that the chosen tools only read data.",
                    display="flex",
                    gap=GAP,
                ),
                rx.cond(
                    Servers.changed_tools,
                    rx.text("Changed since they were allowed: " + Servers.changed_tools, size="2"),
                ),
                _button(
                    rx.cond(Servers.changed_tools, "Allow again", "Save to draft"), type="submit"
                ),
                on_submit=Servers.save_server,
                **STACK,
            ),
            rx.text("Choose at least one tool to save the server.", size="2"),
        ),
    )


def _server(server: Any) -> rx.Component:
    name = server["name"].to(str)
    return cast(
        rx.Component,
        rx.el.li(
            rx.flex(
                rx.el.strong(name),
                rx.text(server["host"].to(str), size="2"),
                rx.text(server["tools"].to(str), size="2"),
                _state(server["state"].to(str)),
                _button(
                    "Tools",
                    size="1",
                    aria_label="Tools of " + name,
                    disabled=Servers.adding_server | ~Servers.mcp_servers,
                    on_click=cast(Any, Servers.open_server)(name, server["address"].to(str)),
                ),
                wrap="wrap",
                align="center",
                gap=GAP,
                overflow_wrap="anywhere",
            ),
            key=server["address"].to(str),
        ),
    )


def mcp_servers() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(
                cast(Any, Servers.server_rows).length() > 0,
                row_group(
                    "MCP servers", rx.foreach(Servers.server_rows, _server), variant="bordered"
                ),
            ),
            rx.cond(
                Servers.mcp_servers,
                _button(
                    rx.icon("plus", size=16),
                    "Add MCP server",
                    id="mcp-add",
                    on_click=Servers.toggle_server,
                    aria_expanded=Servers.adding_server,
                ),
            ),
            rx.cond(Servers.adding_server, _address()),
            rx.cond(
                Servers.connected,
                _step(
                    "mcp-tools",
                    "Tools of " + Servers.server_host,
                    rx.text(
                        "The names and descriptions come from the server. Choose only tools that "
                        "read.",
                        size="2",
                    ),
                    rx.cond(
                        Servers.gone_tools,
                        rx.text("No longer offered or allowed: " + Servers.gone_tools, size="2"),
                    ),
                    row_group(
                        "Tools of this server",
                        rx.foreach(Servers.offers, _tool),
                        variant="bordered",
                    ),
                    _save(),
                ),
            ),
            on_mount=Servers.check_servers,
            **STACK,
        ),
    )
