"""Reflex-owned browser media bridge; raw content stays in bounded browser memory.

`LiveAudio` is a Reflex component without markup of its own: it loads the engine from
`live_audio_js`, binds it to the test console controls once the user is authorized, and sends
only encoded control snapshots and begin events back to Reflex. Audio and transcript content never
leave the browser except over the relay socket.
"""

from typing import Any, cast

import reflex as rx
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.live_audio_js import (
    BUDGET_CODE,
    ENGINE_CODE,
    HOOK_CODE,
    WORKLET_SOURCE_CODE,
)
from management_app.theme import var


def recording_controls() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.flex(
                rx.flex(
                    rx.icon("info", size=16, flex_shrink="0", aria_hidden="true"),
                    rx.el.span(
                        "Turn on Record this session to keep this voice session for playback. "
                        "Only you can play it. It is deleted 30 days after recording.",
                        id="test-record-note",
                        role="status",
                    ),
                    align="center",
                    gap=f"{var('v-6')} {var('sp-6')}",
                    flex="1 1 360px",
                    min_width="0",
                    font_size=var("fs-12"),
                    color=var("fg-subtle"),
                ),
                rx.el.button(
                    rx.el.span(
                        rx.el.span(
                            display="block",
                            width="12px",
                            height="12px",
                            border_radius=var("r-pill"),
                            background="currentColor",
                        ),
                        display="flex",
                        width="32px",
                        padding=f"{var('v-3')} 3px",
                        border="1px solid currentColor",
                        border_radius=var("r-pill"),
                    ),
                    "Record this session",
                    type="button",
                    role="switch",
                    aria_checked="false",
                    aria_describedby="test-record-note",
                    id="test-record",
                    display="inline-flex",
                    align_items="center",
                    gap=f"{var('v-8')} {var('sp-8')}",
                    min_height="40px",
                    font_size=var("fs-14"),
                    color=var("fg"),
                    style={
                        "&[aria-checked=true] > span": {
                            "justify_content": "flex-end",
                            "background": var("fg"),
                            "color": var("surface"),
                            "border_color": var("fg"),
                        },
                    },
                ),
                align="center",
                wrap="wrap",
                gap=f"{var('v-8')} {var('sp-8')}",
                width="100%",
            ),
            id="test-recording",
            hidden=True,
            width="100%",
        ),
    )


def control_args(encoded: rx.Var[str]) -> tuple[rx.Var[str]]:
    return (encoded,)


class LiveAudio(rx.Component):
    tag = "CallerLiveAudio"
    authorized: rx.Var[bool]
    on_begin: rx.EventHandler
    on_control: rx.EventHandler

    def add_imports(self) -> ImportDict:
        return {"react": [ImportVar(tag="useEffect"), ImportVar(tag="useRef")]}

    def add_custom_code(self) -> list[str]:
        return [BUDGET_CODE, WORKLET_SOURCE_CODE, ENGINE_CODE, HOOK_CODE]

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {"on_begin": control_args, "on_control": control_args}
