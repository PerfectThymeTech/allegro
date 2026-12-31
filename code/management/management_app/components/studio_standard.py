"""The standard system bar of the v2 Agent Studio: what stands behind every agent.

It shows the voice model, the voice and the sizes of the shared texts for text conversations.
They are set in Channels, so each part only leads there. The model comes from the service status,
which may be missing; the bar then says so and the rest of the page keeps working.
"""

from typing import Any, Final, TypedDict, cast

import reflex as rx
from reflex.vars.object import ObjectVar
from reflex.vars.sequence import ArrayVar

from management_app.components import icon
from management_app.services.default_prompts import layers
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.theme import var

UNKNOWN: Final = "model unknown"
STANDARD_CSS = f"""
.studio-standard {{ flex: none; display: flex; flex-wrap: wrap; align-items: center;
  gap: {var("v-4")} 12px; padding: {var("v-6")} 16px; max-height: 20%; overflow-y: auto;
  box-sizing: border-box;
  font-size: {var("fs-12")}; background: {var("surface")};
  border-top: 1px solid {var("line")}; }}
.studio-standard > p {{ margin: 0; color: {var("fg-muted")}; }}
.studio-standard > p > strong {{ color: {var("fg")}; }}
.studio-standard a {{ display: inline-flex; align-items: center; gap: {var("v-8")} 8px;
  min-width: 0;
  min-height: 28px; padding: 2px 10px; box-sizing: border-box; color: inherit;
  overflow-wrap: anywhere; border: 1px dashed {var("control-line")};
  border-radius: {var("r-8")}; }}
.studio-standard a:hover {{ background: {var("surface-2")}; }}
.studio-standard a > svg {{ flex: none; }}
"""


class Part(TypedDict):
    key: str
    name: str
    value: str


def _size(text: str) -> str:
    return f"{len(text.encode('utf-8')):,} B" if text.strip() else "empty"


class StandardSystemState(Editor):
    """The service status behind the bar; the legacy console never imports this module."""

    voice_model: str = ""
    _voice_names: dict[str, str] = {}
    _default_voice: str = ""
    _standard_generation: int = 0

    @rx.var(cache=False)
    def standard_parts(self) -> list[Part]:
        if not self.authorized or self._draft is None:
            return []
        voice = self._settings.get("voice") or self._default_voice
        if self._voice_names and voice not in self._voice_names:
            # Calls use the default voice when the catalog no longer has the chosen one.
            voice = self._default_voice
        named = f"voice {self._voice_names.get(voice, voice)}" if voice else "default voice"
        shared = layers(self._settings, {}, "text")
        return [
            {
                "key": "voice",
                "name": "Voice",
                "value": f"{self.voice_model or 'reading model'} · {named}",
            },
            {
                "key": "text",
                "name": "Text",
                "value": f"Rules {_size(shared['platformRules'])} · "
                f"global prompt {_size(shared['globalPrompt'])}",
            },
        ]

    @rx.event(background=True)
    async def read_standard(self) -> None:
        """Read the service status in the background; a failure only leaves the model unknown."""
        generation: int | None = None
        model, names, default = UNKNOWN, {}, ""
        try:
            async with self:
                self._standard_generation += 1
                generation = self._standard_generation
                services = self._services()
                session = self.router.session
                sid, token = session.session_id, session.client_token
            response = await services.request(sid, token, "GET", path="/v1/status")
            if response.status_code != 200:
                raise ValueError("status_unavailable")
            status = response.json()["status"]
            names = {str(v["id"]): str(v["name"]) for v in status["supportedVoices"]}
            default = str(status["defaults"]["voice"])
            model = str(status["voice"]["model"]) or UNKNOWN
        except Exception:
            model, names, default = UNKNOWN, {}, ""
        async with self:
            if self._standard_generation == generation:
                self.voice_model, self._voice_names, self._default_voice = model, names, default


STATE = cast(Any, StandardSystemState)


@rx.memo
def standard_status_reader() -> rx.Component:
    """Start the read once the page shows the bar to an editor."""
    return cast(rx.Component, rx.fragment(on_mount=STATE.read_standard))


def _part(part: ObjectVar[Part]) -> rx.Component:
    return cast(
        rx.Component,
        rx.link(
            rx.cond(part["key"] == "voice", icon("i-mic", size=14), icon("i-chat", size=14)),
            rx.el.span(rx.el.strong(part["name"]), " ", part["value"]),
            icon("i-lock", size=11),
            href="/channels?section=" + part["key"].to(str),
            underline="none",
            key=part["key"],
        ),
    )


def standard_bar() -> rx.Component:
    parts = cast("ArrayVar[list[Part]]", STATE.standard_parts)
    return cast(
        rx.Component,
        rx.cond(
            parts.length() > 0,
            rx.el.section(
                rx.el.p(rx.el.strong("Standard system"), " Behind every agent · set in Channels"),
                rx.foreach(parts, _part),
                standard_status_reader(),
                aria_label="Standard system",
                class_name="studio-standard",
            ),
        ),
    )
