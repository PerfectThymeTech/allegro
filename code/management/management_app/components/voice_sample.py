"""The button that plays the short sample of a voice, beside the control that selects the voice."""

from typing import Any, cast

import reflex as rx
from reflex_base.utils.imports import ImportDict, ImportVar

from .icons import icon

_SAMPLE_CODE = """
// Stops the sample that plays now; one at a time on the whole page.
let allegroStopSample = null;

function AllegroVoiceSample({voice, name, available, children}) {
    const [state, setState] = useState("ready");
    const stop = useRef(null);
    const [playIcon, stopIcon, choice] = Children.toArray(children);
    const playing = state === "playing";

    useEffect(() => () => stop.current?.(), []);

    function play() {
        allegroStopSample?.();
        const audio = new Audio(`/v2/voices/${encodeURIComponent(voice)}/sample`);
        const finish = next => {
            // Pausing or dropping a clip that still loads also reports an error.
            if (allegroStopSample !== halt) return;
            allegroStopSample = stop.current = null;
            audio.pause();
            audio.removeAttribute("src");
            audio.load();
            setState(next);
        };
        const halt = () => finish("ready");
        const fail = () => finish("failed");
        allegroStopSample = stop.current = halt;
        audio.onended = audio.onpause = halt;
        audio.onerror = fail;
        setState("playing");
        audio.play().catch(fail);
    }

    return createElement(Fragment, null,
        createElement("button", {
            type: "button", disabled: !available,
            className: "allegro-control allegro-button allegro-icon-button",
            "aria-label": `${playing ? "Stop" : "Play"} sample of ${name}`,
            onClick: () => playing ? stop.current?.() : play()
        }, playing ? stopIcon : playIcon),
        createElement("div", {className: "allegro-voice-choice"}, choice,
            createElement("span", {
                role: available ? "status" : undefined, className: "allegro-voice-note"
            }, !available || state === "failed" ? "Sample unavailable" : null)));
}
"""


class _VoiceSample(rx.Component):
    tag = "AllegroVoiceSample"
    voice: rx.Var[str]
    name: rx.Var[str]
    available: rx.Var[bool]

    def add_imports(self) -> ImportDict:
        return {
            "react": [
                ImportVar(tag=name)
                for name in (
                    "Children",
                    "Fragment",
                    "createElement",
                    "useEffect",
                    "useRef",
                    "useState",
                )
            ]
        }

    def add_custom_code(self) -> list[str]:
        return [_SAMPLE_CODE]


def voice_sample(choice: rx.Component, *, voice: Any, name: Any, available: Any) -> rx.Component:
    """The play and stop button, then `choice` with "Sample unavailable" under it.

    The parent lays both out in a row and styles `.allegro-voice-choice` and `.allegro-voice-note`.
    """
    return cast(
        rx.Component,
        _VoiceSample.create(
            icon("i-play", size=14),
            icon("i-stop", size=14),
            choice,
            voice=voice,
            name=name,
            available=available,
        ),
    )
