"""Accessible agent controls; protected lifecycle roles expose only safe prompt/name edits.

`agent_row` renders one agent as a labelled fieldset with its editable fields, enable switch and
position inputs; `field_control` is the shared labelled-input helper that the other editor pages
reuse. Rows read the editor state only: every edit is a Reflex event that the server validates,
so the page decides nothing about what is allowed. Protected lifecycle roles cannot be deleted
and show only the fields that are safe to change.
"""

from typing import Any, cast

import reflex as rx
from reflex.event import EventHandler
from reflex.vars.object import ObjectVar

from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.theme import var

ERRORS = cast(ObjectVar[dict[str, str]], Editor.errors)
EDIT_AGENT = cast(EventHandler, Editor.edit_agent)
DELETE_AGENT = cast(EventHandler, Editor.delete_agent)
ENABLE_AGENT = cast(EventHandler, Editor.set_agent_enabled)
RESTORE_PROMPT = cast(EventHandler, Editor.restore_default_prompt)


def field_control(
    label: str, control: rx.Component, identifier: Any, path: Any, message: Any = "Invalid value"
) -> rx.Component:
    if control.tag in {"input", "textarea"} and "on_change" in control.event_triggers:
        control.custom_attrs["data-server-text"] = cast(Any, control).value
        # Debounce typing so each keystroke is not a server round trip; blur flushes the last value.
        control = rx.debounce_input(control, debounce_timeout=200, force_notify_on_blur=True)
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.label(label, html_for=identifier),
            control,
            rx.cond(
                ERRORS.contains(path),
                rx.el.span(
                    message,
                    id=identifier + "-error",
                    color=var("danger-ink"),
                    font_size=var("fs-13"),
                ),
            ),
            display="flex",
            flex_direction="column",
            gap=f"{var('v-6')} 6px",
            min_width="0",
        ),
    )


def addition_control(
    agent: ObjectVar[dict[str, Any]], field: str, label: str, prefix: Any
) -> rx.Component:
    """A per-agent text with a byte counter: a per-modality addition, appended after the prompt
    in that modality only (FR-027), or the handover description (feature 007)."""
    identifier = agent["agentId"].to(str) + "-" + field
    return cast(
        rx.Component,
        rx.el.div(
            field_control(
                label,
                rx.el.textarea(
                    id=identifier,
                    value=agent[field].to(str),
                    on_change=EDIT_AGENT(agent["agentId"].to(str), field),
                    rows=2,
                    aria_invalid=ERRORS.contains(prefix + field),
                    aria_describedby=identifier + "-bytes",
                    width="100%",
                    padding=f"{var('v-10')} 10px",
                    border=f"1px solid {var('control-line')}",
                    border_radius=var("r-legacy-4"),
                    resize="vertical",
                ),
                identifier,
                prefix + field,
            ),
            rx.text(
                agent[field + "Bytes"].to(str),
                id=identifier + "-bytes",
                size="1",
                color=var("fg-muted"),
                text_align="right",
            ),
            width="100%",
        ),
    )


def delete_control(agent: ObjectVar[dict[str, Any]], on_delete: EventHandler) -> rx.Component:
    """Delete with its confirmation, which names the handovers that go too."""
    return cast(
        rx.Component,
        rx.cond(
            ~agent["protected"].to(bool),
            rx.alert_dialog.root(
                rx.alert_dialog.trigger(
                    rx.icon_button(
                        rx.icon("trash-2", size=16),
                        aria_label="Delete agent",
                        title="Delete agent",
                        variant="ghost",
                        color_scheme="red",
                    )
                ),
                rx.alert_dialog.content(
                    rx.alert_dialog.title("Delete agent?"),
                    rx.alert_dialog.description(
                        rx.cond(
                            Editor.selected_handover_names != "",
                            agent["name"].to(str)
                            + " and its handovers will be removed: "
                            + Editor.selected_handover_names,
                            agent["name"].to(str) + " will be removed.",
                        )
                    ),
                    rx.flex(
                        rx.alert_dialog.cancel(rx.button("Cancel", variant="soft")),
                        rx.alert_dialog.action(
                            rx.button(
                                "Delete agent",
                                color_scheme="red",
                                on_click=on_delete(agent["agentId"].to(str)),
                            )
                        ),
                        justify="end",
                        gap=f"{var('v-10')} 10px",
                        margin_top=var("v-20"),
                    ),
                ),
            ),
        ),
    )


def model_control(agent: ObjectVar[dict[str, Any]], prefix: Any) -> rx.Component:
    """The text model of an agent, only where the environment has a second, faster one."""
    identifier = agent["agentId"].to(str) + "-model"
    invalid = ERRORS.contains(prefix + "model")
    return cast(
        rx.Component,
        rx.cond(
            Editor.has_fast_model,
            rx.el.div(
                field_control(
                    "Model",
                    rx.el.select(
                        rx.el.option("Thorough", value="thorough"),
                        rx.el.option("Fast", value="fast"),
                        id=identifier,
                        value=agent["model"].to(str),
                        on_change=EDIT_AGENT(agent["agentId"].to(str), "model"),
                        aria_invalid=invalid,
                        aria_describedby=rx.cond(
                            invalid,
                            identifier + "-hint " + identifier + "-error",
                            identifier + "-hint",
                        ),
                        padding=f"{var('v-9')} 10px",
                        border=f"1px solid {var('control-line')}",
                        border_radius=var("r-legacy-4"),
                        width="100%",
                    ),
                    identifier,
                    prefix + "model",
                ),
                rx.text(
                    agent["modelHint"].to(str),
                    id=identifier + "-hint",
                    size="2",
                    color=var("fg-muted"),
                    margin_top=var("v-6"),
                ),
                width="100%",
            ),
        ),
    )


def agent_fields(agent: ObjectVar[dict[str, Any]]) -> tuple[rx.Component, ...]:
    """Name, community, model, the texts and, for a pre-defined agent, Restore default."""
    identifier = agent["agentId"].to(str)
    prefix = "agents[" + agent["index"].to(str) + "]."
    name_id, prompt_id = identifier + "-name", identifier + "-prompt"
    return (
        rx.grid(
            field_control(
                "Name",
                rx.el.input(
                    id=name_id,
                    value=agent["name"].to(str),
                    on_change=EDIT_AGENT(identifier, "name"),
                    aria_invalid=ERRORS.contains(prefix + "name"),
                    aria_describedby=rx.cond(
                        ERRORS.contains(prefix + "name"), name_id + "-error", ""
                    ),
                    width="100%",
                    padding=f"{var('v-9')} 10px",
                    border=f"1px solid {var('control-line')}",
                    border_radius=var("r-legacy-4"),
                ),
                name_id,
                prefix + "name",
            ),
            rx.el.div(
                rx.el.label("Community", html_for=identifier + "-community"),
                rx.el.select(
                    rx.cond(agent["protected"].to(bool), rx.el.option("Lifecycle", value="")),
                    rx.foreach(
                        agent["communityOptions"].to(list[dict[str, str]]),
                        lambda community: rx.el.option(community["name"], value=community["id"]),
                    ),
                    id=identifier + "-community",
                    value=rx.cond(agent["protected"].to(bool), "", agent["communityId"].to(str)),
                    disabled=agent["protected"].to(bool),
                    on_change=EDIT_AGENT(identifier, "communityId"),
                    padding=f"{var('v-9')} 10px",
                    border=f"1px solid {var('control-line')}",
                    border_radius=var("r-legacy-4"),
                    width="100%",
                ),
                display="flex",
                flex_direction="column",
                gap=f"{var('v-6')} 6px",
                min_width="0",
            ),
            columns=rx.breakpoints(initial="1", md="2"),
            spacing="4",
            width="100%",
        ),
        model_control(agent, prefix),
        field_control(
            "Prompt",
            rx.el.textarea(
                id=prompt_id,
                value=agent["prompt"].to(str),
                on_change=EDIT_AGENT(identifier, "prompt"),
                rows=4,
                aria_invalid=ERRORS.contains(prefix + "prompt"),
                aria_describedby=rx.cond(
                    ERRORS.contains(prefix + "prompt"), prompt_id + "-error", ""
                ),
                width="100%",
                padding=f"{var('v-10')} 10px",
                border=f"1px solid {var('control-line')}",
                border_radius=var("r-legacy-4"),
                resize="vertical",
            ),
            prompt_id,
            prefix + "prompt",
        ),
        addition_control(agent, "voiceAddition", "Voice addition", prefix),
        addition_control(agent, "textAddition", "Text addition", prefix),
        addition_control(
            agent, "description", "Description (used to choose handover destinations)", prefix
        ),
        rx.cond(
            agent["protected"].to(bool),
            rx.flex(
                rx.text(
                    "Pre-defined agent: it cannot be deleted, moved, disabled or given tools.",
                    size="2",
                    color=var("fg-muted"),
                ),
                rx.button(
                    "Restore default",
                    type="button",
                    variant="soft",
                    size="1",
                    aria_label="Restore default prompt for " + agent["name"].to(str),
                    on_click=RESTORE_PROMPT(identifier),
                ),
                align="center",
                justify="between",
                wrap="wrap",
                gap=f"{var('v-8')} 8px",
            ),
        ),
    )


def last_changed(agent: ObjectVar[dict[str, Any]]) -> rx.Component:
    return cast(
        rx.Component,
        rx.text(
            "Last changed: " + agent["lastChanged"].to(str),
            size="2",
            color=var("fg-muted"),
            data_testid="agent-last-changed",
        ),
    )


def agent_row(agent: ObjectVar[dict[str, Any]]) -> rx.Component:
    identifier = agent["agentId"].to(str)
    return cast(
        rx.Component,
        rx.el.fieldset(
            rx.el.legend(
                agent["name"].to(str),
                font_weight=var("fw-600"),
                font_size=var("fs-legacy-16"),
                overflow_wrap="anywhere",
            ),
            rx.flex(
                rx.badge(agent["role"].to(str), color_scheme="gray"),
                rx.spacer(),
                delete_control(agent, DELETE_AGENT),
                align="center",
                width="100%",
            ),
            *agent_fields(agent),
            rx.el.label(
                rx.el.input(
                    type="checkbox",
                    checked=agent["enabled"].to(bool),
                    disabled=agent["protected"].to(bool),
                    on_change=ENABLE_AGENT(identifier),
                ),
                "Enabled",
                display="flex",
                align_items="center",
                gap="8px",
            ),
            last_changed(agent),
            id=identifier,
            aria_label=agent["groupLabel"].to(str),
            border=f"1px solid {var('line')}",
            border_radius=var("r-6"),
            padding="18px",
            display="flex",
            flex_direction="column",
            gap="16px",
            min_width="0",
            margin="0",
        ),
    )
