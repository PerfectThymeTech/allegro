"""File field and player for the made-up audio clips of the Datasets page.

The file goes straight to the server, not through the page's connection. The component catches its
own errors, so that no report of a browser error can hold a part of it.
"""

from typing import Any, cast

import reflex as rx
from reflex_base.event import passthrough_event_spec
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.controls import button
from management_app.services.evaluation_clips import MAX_BYTES
from management_app.state.datasets import DatasetsState
from management_app.theme import var

_CLIP_CODE = """
const CALLER_CLIP_REFUSED = {
    format: "This isn't a WAV file with 16-bit PCM, mono, at 8, 16 or 24 kHz.",
    damaged: "This file is damaged or incomplete.",
    too_long: "This clip is longer than 10 minutes.",
    too_large: "This file is larger than 30 MB.",
    time_limit: "Sending took too long. Try again.",
    busy: "Other clips are being sent right now. Try again in a moment.",
    signed_out: "You are signed out. Sign in again.",
    forbidden: "You can't add clips any more. Ask an administrator for access."
};
async function callerSendClip(file, limit, signal) {
    if (file.size > limit) return {code: "too_large"};
    const options = {credentials: "same-origin", cache: "no-store", redirect: "error", signal};
    const session = await fetch("/auth/session", options);
    if (!session.ok) return {code: "signed_out"};
    const answer = await fetch("/v1/evaluation/clips", {
        ...options, method: "POST", body: file,
        headers: {"Content-Type": "audio/wav", "X-CSRF-Token": (await session.json()).csrf}
    });
    return answer.json();
}
function CallerClipFile({controlId, limit, disabled, sending, added, problem,
                         onChosen, onSent}) {
    const input = useRef(null), current = useRef(null);
    const [refused, setRefused] = useState("");
    useEffect(() => () => current.current?.abort(), []);
    // A removed clip must not leave the name of its file behind.
    useEffect(() => {
        if (!added && !sending && !refused) input.current.value = "";
    }, [added]);
    async function send(file) {
        current.current?.abort();
        const {signal} = current.current = new AbortController();
        let answer = {};
        try { answer = await callerSendClip(file, limit, signal); } catch (error) {}
        // Another file was chosen, or the dialog is closed.
        if (signal.aborted) return;
        if (!answer.id) {
            const reason = CALLER_CLIP_REFUSED[answer.code];
            // Without a clear refusal, the clip may be stored until the clean-up.
            setRefused(!reason ? "The clip can't be stored right now. Try again."
                : answer.code === "time_limit" ? reason : reason + " Nothing was stored.");
        }
        onSent(answer.id || "");
    }
    const error = refused || problem;
    return createElement(Fragment, null,
        createElement("input", {
            id: controlId, ref: input, type: "file", accept: ".wav,audio/wav", disabled,
            className: "allegro-control allegro-editor allegro-input",
            "aria-describedby": controlId + "-hint " + controlId + "-problem",
            "aria-invalid": error ? true : undefined,
            // Without a value, the same file counts as changed when it is chosen again.
            onClick(event) { event.currentTarget.value = ""; },
            onChange(event) {
                const file = event.currentTarget.files[0];
                if (!file) return;
                setRefused("");
                onChosen();
                send(file);
            }
        }),
        error && createElement("span", {
            id: controlId + "-problem", className: "allegro-error", role: "alert"
        }, error)
    );
}
"""

_PLAYER_CODE = """
function CallerClipCase({clipId, name, children}) {
    const audio = useRef(null);
    const [open, setOpen] = useState(false), [failed, setFailed] = useState(false);
    useEffect(() => {
        if (!open) return;
        audio.current.focus();
        audio.current.play().catch(() => {});
    }, [open]);
    if (!clipId) return children;
    return createElement("div", {className: "caller-clip-case"},
        children,
        createElement("button", {
            type: "button", "aria-label": (open ? "Close player: " : "Play: ") + name,
            className: "allegro-control allegro-button allegro-button-default allegro-size-sm",
            onClick() { setFailed(false); setOpen(!open); }
        }, open ? "Close player" : "Play"),
        open && createElement("audio", {
            ref: audio, controls: true, tabIndex: 0, preload: "metadata",
            "aria-label": "Audio of " + name,
            src: "/v1/evaluation/clips/" + clipId + "/audio",
            onPlay() {
                for (const other of document.querySelectorAll(".caller-clip-case audio"))
                    if (other !== audio.current) other.pause();
            },
            onError() { setFailed(true); }
        }),
        failed && createElement("p", {role: "alert"}, "This clip can't be played right now.")
    );
}
"""


class _ClipFile(rx.Component):
    tag = "CallerClipFile"
    control_id: rx.Var[str]
    limit: rx.Var[int]
    disabled: rx.Var[bool]
    sending: rx.Var[bool]
    added: rx.Var[bool]
    problem: rx.Var[str]
    on_chosen: rx.EventHandler
    on_sent: rx.EventHandler

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {
            "on_chosen": passthrough_event_spec(),
            "on_sent": passthrough_event_spec(str),
        }

    def add_imports(self) -> ImportDict:
        names = ("createElement", "Fragment", "useEffect", "useRef", "useState")
        return {"react": [ImportVar(tag=name) for name in names]}

    def add_custom_code(self) -> list[str]:
        return [_CLIP_CODE]


class _ClipCase(rx.Component):
    tag = "CallerClipCase"
    clip_id: rx.Var[str]
    name: rx.Var[str]

    def add_imports(self) -> ImportDict:
        names = ("createElement", "useEffect", "useRef", "useState")
        return {"react": [ImportVar(tag=name) for name in names]}

    def add_custom_code(self) -> list[str]:
        return [_PLAYER_CODE]


def clip_case(case: Any, shown: rx.Component, key: Any) -> rx.Component:
    """The row of a case; a clip adds its button beside it and its player below."""
    return _ClipCase.create(
        shown, clip_id=case["clipId"].to(str), name=case["name"].to(str), key=key
    )


CLIP_STYLE = {
    "& .caller-clip-case": {
        "display": "grid",
        "grid_template_columns": "minmax(0, 1fr) auto",
        "align_items": "start",
        "gap": f"{var('v-8')} {var('sp-8')}",
        "@media (max-width: 480px)": {"grid_template_columns": "minmax(0, 1fr)"},
    },
    "& .caller-clip-case > button": {"justify_self": "start"},
    "& .caller-clip-case > audio": {"grid_column": "1 / -1", "width": "100%"},
    "& .caller-clip-case > p": {"grid_column": "1 / -1", "margin": "0"},
}


def clip_field(problem: rx.Var[str]) -> rx.Component:
    """The file field of the case form, or why there is none."""
    added = DatasetsState.clip_length != ""
    fixed = cast(Any, DatasetsState.saving) | DatasetsState.unclear
    return cast(
        rx.Component,
        rx.cond(
            DatasetsState.audio_available,
            rx.el.div(
                rx.el.div(
                    rx.el.label("Audio clip", html_for="dataset-clip"),
                    class_name="allegro-label-row",
                ),
                _ClipFile.create(
                    control_id="dataset-clip",
                    limit=MAX_BYTES,
                    disabled=fixed,
                    sending=DatasetsState.clip_sending,
                    added=added,
                    problem=problem,
                    on_chosen=DatasetsState.expect_clip,
                    on_sent=DatasetsState.use_clip,
                ),
                rx.el.span(
                    "Optional. Only made-up audio, never a recorded call. WAV with 16-bit PCM, "
                    "mono, 8, 16 or 24 kHz, at most 10 minutes and 30 MB.",
                    id="dataset-clip-hint",
                    class_name="allegro-hint",
                ),
                rx.el.div(
                    rx.el.span(
                        rx.cond(
                            DatasetsState.clip_sending,
                            "Sending the clip…",
                            rx.cond(added, f"Clip added: {DatasetsState.clip_length}", ""),
                        ),
                        role="status",
                    ),
                    rx.cond(
                        added,
                        button(
                            "Remove clip",
                            on_click=cast(Any, DatasetsState.remove_clip),
                            size="sm",
                            disabled=fixed,
                        ),
                    ),
                    display="flex",
                    flex_wrap="wrap",
                    align_items="center",
                    gap=f"{var('v-10')} {var('sp-10')}",
                    font_size=var("fs-13"),
                ),
                class_name="allegro-field",
            ),
            rx.el.p(
                "Audio clips aren't available here. You can add text cases.",
                margin="0",
                font_size=var("fs-13"),
                color=var("fg-muted"),
            ),
        ),
    )
