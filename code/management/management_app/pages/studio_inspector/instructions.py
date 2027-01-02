"""The Instructions tab: name, community and the stack of texts the selected agent receives.

The layers come from `default_prompts.layers`, the rule that publishing and the runtime use, so
the tab never puts the text together itself. Shared layers are set in Channels and read-only here.
A closed layer sends only its size to the browser.
"""

import json
from typing import Any, Final, TypedDict, cast

import reflex as rx
from reflex.event import EventHandler, EventSpec
from reflex.vars.function import FunctionVar
from reflex.vars.object import ObjectVar
from reflex.vars.sequence import ArrayVar

from management_app.components import Choice, button, chip, icon, inline_notice, segmented
from management_app.components.studio_menu import test_agent
from management_app.models.configuration import DESCRIPTION_LIMIT
from management_app.pages.agents import EDIT_AGENT, RESTORE_PROMPT, agent_fields
from management_app.pages.studio_inspector.prompt_review import prompt_review
from management_app.services.default_prompts import (
    ADDITION_LIMIT,
    COMPOSED_LIMIT,
    compose,
    composed_size,
    layers,
    resolve_settings,
)
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.state.editor_draft import Document
from management_app.theme import var

PROMPT_LIMIT: Final = 16 * 1024
# The names of the modes in the shared rule for composing.
MODES: Final = {"voice": "speech", "text": "text"}
MODE_CHOICES: Final = (
    Choice("voice", "Voice", icon="i-mic"),
    Choice("text", "Text", icon="i-chat"),
)
ADDITION, ADD = "prompt-stack-addition", "prompt-stack-add"
PREVIEW: Final = "prompt-stack-preview"
DESCRIPTION: Final = "prompt-stack-description"
COPY: Final = rx.Var(
    "(async (text) => { try { await navigator.clipboard.writeText(text); return true; } "
    "catch { return false; } })"
).to(FunctionVar)

STACK_CSS = f"""
.prompt-stack-head {{ display: flex; flex-wrap: wrap; align-items: center;
  justify-content: space-between; gap: {var("v-8")} 8px; }}
.prompt-stack {{ display: grid; gap: {var("v-8")} 8px; margin: 0; padding: 0; list-style: none; }}
.prompt-layer {{ display: grid; gap: {var("v-8")} 8px; min-width: 0; padding: {var("v-10")} 10px;
  border: 1px solid {var("line")}; border-radius: {var("r-10")}; background: {var("surface-2")}; }}
.prompt-layer[data-kind="shared"] {{ border-style: dashed; }}
.prompt-layer[data-kind="frontend"] {{ border: 1px dashed {var("voice-line")}; }}
.prompt-layer-row {{ display: flex; align-items: center; gap: {var("v-8")} 8px; width: 100%;
  min-height: 28px;
  padding: 0; border: none; background: none; color: inherit; font: inherit; text-align: left; }}
button.prompt-layer-row {{ cursor: pointer; border-radius: {var("r-6")}; }}
button.prompt-layer-row:focus-visible {{ outline: 2px solid {var("focus")}; outline-offset: 3px; }}
.prompt-layer-row > svg {{ flex: none; }}
.prompt-layer-row > strong {{ flex: 1; min-width: 0; font-size: {var("fs-13")}; }}
.prompt-layer-size {{ font-size: {var("fs-12")}; color: {var("fg-muted")}; }}
.prompt-layer-note {{ display: flex; flex-wrap: wrap; align-items: center; gap: {var("v-4")} 12px;
  margin: 0; font-size: {var("fs-12")}; color: {var("fg-muted")}; }}
.prompt-layer-note a {{ display: inline-flex; align-items: center; min-height: 24px; }}
.prompt-layer-note[data-over="true"] {{ color: {var("warn-ink")}; }}
.prompt-stack-total {{ display: flex; flex-wrap: wrap; justify-content: space-between;
  gap: {var("v-4")} 12px; margin: 0; font-size: {var("fs-13")}; }}
.prompt-stack-actions, .prompt-layer-actions {{ display: flex; flex-wrap: wrap;
  gap: {var("v-8")} 8px; }}
.handover-description {{ display: grid; gap: {var("v-6")} 6px; }}
.prompt-preview textarea {{ margin: {var("v-16")} 0; }}
.prompt-layer textarea, .prompt-preview textarea, .handover-description textarea {{
  box-sizing: border-box; width: 100%; padding: {var("v-10")} 10px; resize: vertical;
  font-family: {var("mono")}; font-size: {var("fs-12")}; line-height: 1.5; color: {var("fg-2")};
  background: {var("code-bg")}; border: 1px solid {var("control-line")};
  border-radius: {var("r-8")}; }}
"""


class Layer(TypedDict):
    key: str
    name: str
    size: str
    text: str
    locked: bool
    open: bool
    invalid: bool
    channels: str
    # Only for the agent's own texts.
    field: str
    limit: str
    over: str
    mark: str
    addable: bool
    restorable: bool


class Description(TypedDict):
    text: str
    limit: str
    over: str
    invalid: bool
    entry: bool


def _bytes(text: str) -> int:
    return len(text.encode("utf-8"))


def _limited(text: str, limit: int) -> tuple[str, str]:
    """The size of an own text against its limit, and what a longer one means."""
    over = "Over the limit: publishing will be refused." if _bytes(text) > limit else ""
    return f"{_bytes(text):,} of {limit:,} bytes", over


def _focus(identifier: str) -> EventSpec:
    find = f"document.getElementById({json.dumps(identifier)})?.focus()"
    return rx.call_script(f"requestAnimationFrame(() => {find})")


class PromptStackState(Editor):
    """The mode and the open layer of the tab; the legacy console never imports this module."""

    stack_mode: str = "voice"
    open_layer: str = ""
    preview_open: bool = False
    copy_result: str = ""
    _stack_agent: str = ""

    @rx.event
    def set_stack_mode(self, mode: str) -> None:
        if mode in MODES and mode != self.stack_mode:
            self.stack_mode = mode
            if self.open_layer != "prompt":
                self.open_layer = ""

    @rx.event
    def enter_stack(self, agent_id: str) -> None:
        """Close the layer and preview of the agent shown before; the mode stays."""
        if agent_id != self._stack_agent:
            self._stack_agent, self.open_layer = agent_id, ""
            self.preview_open = False

    @rx.event
    def toggle_layer(self, key: str) -> None:
        self._stack_agent = self.selected_agent_id
        self.open_layer = "" if self.open_layer == key else key

    @rx.event
    def add_addition(self) -> EventSpec:
        self._stack_agent, self.open_layer = self.selected_agent_id, "addition"
        return _focus(ADDITION)

    @rx.event
    def remove_addition(self) -> EventSpec | None:
        edit = cast(EventHandler, Editor.edit_agent).fn
        edit(self, self.selected_agent_id, self.stack_mode + "Addition", "")
        if self.error:
            return None
        self.open_layer = ""
        return _focus(ADD)

    @rx.event
    def set_preview(self, opened: bool) -> None:
        self.preview_open, self.copy_result = opened, ""

    @rx.event
    def show_copy_result(self, copied: bool) -> None:
        self.copy_result = "Copied." if copied else "Copying failed. Select the text and copy it."

    def _stack_source(self) -> Document | None:
        """The selected agent with its unsaved edits, only for an editor."""
        if not self.authorized or self._draft is None:
            return None
        agents = self._draft.graph["agents"]
        return next((a for a in agents if a["agentId"] == self.selected_agent_id), None)

    def _layer(self, key: str, name: str, text: str, channels: str = "") -> Layer:
        opened = self.open_layer == key and self._stack_agent == self.selected_agent_id
        return {
            "key": key,
            "name": name,
            "size": f"{_bytes(text):,} bytes" if text.strip() else "empty",
            "text": text if opened else "",
            "locked": bool(channels),
            "open": opened,
            "invalid": False,
            "channels": channels,
            "field": "",
            "limit": "",
            "over": "",
            "mark": "",
            "addable": False,
            "restorable": False,
        }

    def _invalid(self, agent: Document, field: str) -> bool:
        agents = [row["agentId"] for row in cast(Any, self._draft).graph["agents"]]
        return f"agents[{agents.index(agent['agentId'])}].{field}" in self.errors

    def _own_layer(self, agent: Document, key: str, name: str, text: str) -> Layer:
        field = "prompt" if key == "prompt" else self.stack_mode + "Addition"
        limit, over = _limited(text, PROMPT_LIMIT if key == "prompt" else ADDITION_LIMIT)
        layer = self._layer(key, name, text)
        layer |= {
            "field": field,
            "limit": limit,
            "over": over,
            "invalid": self._invalid(agent, field),
        }
        if key == "prompt":
            layer["restorable"] = agent["role"] != "ordinary"
        else:
            loaded = self._loaded.get(f"Agent:agents:{agent['agentId']}") or {}
            before = loaded.get(field) or ""
            if text.strip() and text != before:
                layer["mark"] = "Changed" if before.strip() else "New"
            layer["addable"] = not text.strip() and not layer["open"]
        return layer

    @rx.var(cache=False)
    def voice_frontend(self) -> list[Layer]:
        """The instructions of the voice frontend, which the agent never receives."""
        if self._stack_source() is None or self.stack_mode != "voice":
            return []
        text = resolve_settings(self._settings)["voiceInstructions"]
        return [self._layer("frontend", "Voice frontend", text, "/channels?section=voice")]

    @rx.var(cache=False)
    def stack(self) -> list[Layer]:
        """The layers of the selected mode in the order the agent receives them."""
        agent = self._stack_source()
        if agent is None:
            return []
        shared = {"platformRules": "Platform rules", "globalPrompt": "Global prompt"}
        own = {"prompt": "Agent prompt", "addition": self.stack_mode.capitalize() + " addition"}
        channels = f"/channels?section={self.stack_mode}"
        return [
            self._layer(key, shared[key], text, channels)
            if key in shared
            else self._own_layer(agent, key, own[key], text)
            for key, text in layers(self._settings, agent, MODES[self.stack_mode]).items()
        ]

    @rx.var(cache=False)
    def handover_description(self) -> list[Description]:
        """The description of an ordinary agent; a pre-defined agent has none."""
        agent = self._stack_source()
        if agent is None or agent["role"] != "ordinary":
            return []
        text = agent.get("description") or ""
        limit, over = _limited(text, DESCRIPTION_LIMIT)
        communities = cast(Any, self._draft).graph["communities"]
        return [
            {
                "text": text,
                "limit": limit,
                "over": over,
                "invalid": self._invalid(agent, "description"),
                "entry": any(c["entryAgentId"] == agent["agentId"] for c in communities),
            }
        ]

    @rx.var(cache=False)
    def stack_total(self) -> str:
        """The size of the full text of the selected mode, as publishing counts it: without the
        fixed line about being an AI."""
        agent = self._stack_source()
        if agent is None:
            return ""
        text = compose(self._settings, agent, MODES[self.stack_mode])
        return f"{composed_size(text):,} of {COMPOSED_LIMIT:,} bytes"

    @rx.var(cache=False)
    def over_limit(self) -> str:
        """Every mode whose full text publishing refuses, also the one that isn't selected."""
        agent = self._stack_source()
        if agent is None:
            return ""
        sizes = {
            mode: composed_size(compose(self._settings, agent, name))
            for mode, name in MODES.items()
        }
        over = [
            f"{mode.capitalize()} has {size:,} of {COMPOSED_LIMIT:,} bytes."
            for mode, size in sizes.items()
            if size > COMPOSED_LIMIT
        ]
        return " ".join([*over, "Publishing will be refused."]) if over else ""

    @rx.var(cache=False)
    def preview_text(self) -> str:
        """The full text of the selected mode, only while the preview is open."""
        agent = self._stack_source() if self.preview_open else None
        return compose(self._settings, agent, MODES[self.stack_mode]) if agent else ""


STATE = cast(Any, PromptStackState)


def _toggle(layer: ObjectVar[Layer]) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.button(
            rx.cond(layer["locked"], icon("i-lock", size=14)),
            rx.el.strong(layer["name"]),
            rx.cond(layer["mark"] != "", chip(layer["mark"].to(str), variant="draft", size="sm")),
            " ",
            rx.el.span(layer["size"], class_name="prompt-layer-size"),
            rx.cond(layer["open"], icon("i-chev-d", size=14), icon("i-chev-r", size=14)),
            type="button",
            aria_expanded=layer["open"],
            on_click=STATE.toggle_layer(layer["key"]),
            class_name="prompt-layer-row",
        ),
    )


def _shared(layer: ObjectVar[Layer], *, kind: str = "shared") -> rx.Component:
    return cast(
        rx.Component,
        rx.fragment(
            _toggle(layer),
            rx.cond(
                layer["open"],
                rx.el.textarea(
                    value=layer["text"],
                    read_only=True,
                    rows=8,
                    aria_label=layer["name"],
                ),
            ),
            rx.el.div(
                rx.link(
                    "Set in Channels",
                    rx.el.span(": " + layer["name"].to(str), class_name="allegro-sr-only"),
                    href=layer["channels"],
                    size="1",
                    underline="always",
                ),
                class_name="prompt-layer-note",
            ),
        ),
    )


def _text_field(
    identifier: Any, text: Any, field: Any, invalid: Any, *, rows: int, described_by: Any = ""
) -> rx.Component:
    """Send an edit after a pause in typing or on leaving the field, not for each key press."""
    agent_id = Editor.selected_agent_row["agentId"].to(str)
    return cast(
        rx.Component,
        rx.debounce_input(
            rx.el.textarea(
                id=identifier,
                value=text,
                data_server_text=text,
                on_change=EDIT_AGENT(agent_id, field),
                rows=rows,
                aria_invalid=invalid,
                aria_describedby=identifier + "-limit" + described_by,
            ),
            debounce_timeout=500,
            force_notify_on_blur=True,
        ),
    )


def _problems(over: Any, invalid: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.fragment(
            rx.cond(over != "", rx.el.p(over, class_name="prompt-layer-note", data_over="true")),
            rx.cond(
                invalid, rx.el.p("Invalid value", class_name="prompt-layer-note", data_over="true")
            ),
        ),
    )


def _own(layer: ObjectVar[Layer]) -> rx.Component:
    agent: ObjectVar[dict[str, Any]] = Editor.selected_agent_row
    agent_id = agent["agentId"].to(str)
    identifier = "prompt-stack-" + layer["key"].to(str)
    addable = rx.el.div(
        rx.el.strong(layer["name"]),
        rx.el.span(layer["size"], class_name="prompt-layer-size"),
        rx.button(
            icon("i-plus", size=14),
            "Add",
            rx.el.span(" " + layer["name"].to(str), class_name="allegro-sr-only"),
            id=ADD,
            type="button",
            variant="soft",
            size="1",
            on_click=STATE.add_addition,
        ),
        class_name="prompt-layer-row",
    )
    editor = rx.fragment(
        rx.el.label(layer["name"], html_for=identifier, class_name="allegro-sr-only"),
        _text_field(identifier, layer["text"], layer["field"].to(str), layer["invalid"], rows=7),
        rx.el.p(layer["limit"], id=identifier + "-limit", class_name="prompt-layer-note"),
        rx.cond(
            layer["field"] != "prompt",
            rx.el.div(
                rx.button(
                    "Remove",
                    rx.el.span(" " + layer["name"].to(str), class_name="allegro-sr-only"),
                    type="button",
                    variant="soft",
                    size="1",
                    on_click=STATE.remove_addition,
                ),
                class_name="prompt-layer-actions",
            ),
            prompt_review(),
        ),
    )
    return cast(
        rx.Component,
        rx.fragment(
            rx.cond(layer["addable"], addable, _toggle(layer)),
            rx.cond(layer["open"], editor),
            _problems(layer["over"], layer["invalid"]),
            rx.cond(
                layer["restorable"],
                rx.el.div(
                    rx.button(
                        "Restore default",
                        type="button",
                        variant="soft",
                        size="1",
                        aria_label="Restore default prompt for " + agent["name"].to(str),
                        on_click=RESTORE_PROMPT(agent_id),
                    ),
                    class_name="prompt-layer-actions",
                ),
            ),
        ),
    )


def _frontend(layer: ObjectVar[Layer]) -> rx.Component:
    name = Editor.selected_agent_row["name"].to(str)
    return cast(
        rx.Component,
        rx.el.div(
            _shared(layer),
            rx.el.p(
                "Speaks with the caller and passes each request to " + name + ". It never sees "
                "the texts below.",
                class_name="prompt-layer-note",
            ),
            class_name="prompt-layer",
            data_kind="frontend",
            data_testid="voice-frontend",
        ),
    )


def _preview() -> rx.Component:
    voice = STATE.stack_mode == "voice"
    title = rx.cond(voice, "Full prompt for voice", "Full prompt for text")
    copy = rx.run_script(cast(Any, COPY).call(STATE.preview_text), callback=STATE.show_copy_result)
    return cast(
        rx.Component,
        rx.dialog.root(
            rx.dialog.content(
                rx.dialog.title(title),
                rx.dialog.description(
                    Editor.selected_agent_row["name"].to(str)
                    + " receives exactly this text, unsaved changes included. "
                    + STATE.stack_total,
                    size="2",
                ),
                rx.el.textarea(value=STATE.preview_text, read_only=True, rows=16, aria_label=title),
                rx.el.div(
                    rx.button(icon("i-copy", size=14), "Copy", type="button", on_click=copy),
                    rx.dialog.close(rx.button("Close", type="button", variant="soft")),
                    rx.el.span(STATE.copy_result, role="status"),
                    class_name="prompt-stack-actions",
                    align_items="center",
                ),
                class_name="prompt-preview",
                max_width="760px",
                overflow_wrap="anywhere",
                on_close_auto_focus=rx.set_focus(PREVIEW),
            ),
            open=STATE.preview_open,
            on_open_change=STATE.set_preview,
        ),
    )


def _total() -> rx.Component:
    voice = STATE.stack_mode == "voice"
    return cast(
        rx.Component,
        rx.fragment(
            rx.el.p(
                rx.el.span("Agent receives in ", rx.cond(voice, "voice", "text")),
                " ",
                rx.el.strong(STATE.stack_total),
                class_name="prompt-stack-total",
                data_testid="prompt-stack-total",
            ),
            rx.el.div(
                rx.cond(STATE.over_limit != "", inline_notice("warning", STATE.over_limit)),
                aria_live="polite",
            ),
        ),
    )


def _actions() -> rx.Component:
    return cast(
        rx.Component,
        rx.fragment(
            rx.el.div(
                button(
                    "Preview full prompt",
                    icon="i-eye",
                    variant="default",
                    element_id=PREVIEW,
                    on_click=STATE.set_preview(True),
                ),
                test_agent("Try in Test Lab", reason_id="prompt-stack-test-reason"),
                class_name="prompt-stack-actions",
            ),
            _preview(),
        ),
    )


def prompt_stack() -> rx.Component:
    frontend = cast("ArrayVar[list[Layer]]", STATE.voice_frontend)
    stack = cast("ArrayVar[list[Layer]]", STATE.stack)
    return cast(
        rx.Component,
        rx.el.section(
            rx.el.div(
                rx.heading("Prompt stack", as_="h3", size="2"),
                segmented(
                    "Prompt stack for",
                    MODE_CHOICES,
                    STATE.stack_mode,
                    on_change=lambda mode: STATE.set_stack_mode(mode),
                ),
                class_name="prompt-stack-head",
            ),
            rx.foreach(frontend, _frontend),
            rx.el.ol(
                rx.foreach(
                    stack,
                    lambda layer: rx.el.li(
                        rx.cond(layer["locked"], _shared(layer), _own(layer)),
                        key=layer["name"],
                        class_name="prompt-layer",
                        data_kind=rx.cond(layer["locked"], "shared", "own"),
                    ),
                ),
                class_name="prompt-stack",
            ),
            _total(),
            on_mount=STATE.enter_stack(Editor.selected_agent_id),
            aria_label="Prompt stack",
            display="grid",
            gap=f"{var('v-8')} 8px",
        ),
    )


def _handover_description(row: ObjectVar[Description]) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.label("Handover description", html_for=DESCRIPTION),
            _text_field(
                DESCRIPTION,
                row["text"],
                "description",
                row["invalid"],
                rows=3,
                described_by=" " + DESCRIPTION + "-readers",
            ),
            rx.el.p(row["limit"], id=DESCRIPTION + "-limit", class_name="prompt-layer-note"),
            _problems(row["over"], row["invalid"]),
            rx.el.p(
                "Read by colleagues and by agents of other communities to decide on a handover. "
                "Other communities read only the beginning.",
                rx.cond(
                    row["entry"],
                    " Routing and other communities also read the community's routing description.",
                    "",
                ),
                id=DESCRIPTION + "-readers",
                class_name="prompt-layer-note",
            ),
            class_name="handover-description",
        ),
    )


def instructions_tab() -> rx.Component:
    # The prompt stack replaces the fields after the model.
    names, model, *_ = agent_fields(Editor.selected_agent_row)
    description = cast("ArrayVar[list[Description]]", STATE.handover_description)
    return cast(
        rx.Component,
        rx.vstack(
            names,
            model,
            prompt_stack(),
            rx.foreach(description, _handover_description),
            _actions(),
            align="stretch",
            spacing="4",
        ),
    )
