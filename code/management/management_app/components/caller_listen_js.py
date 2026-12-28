"""**Listen in**: a switch that plays the sound of a running call. It never sends anything."""

from typing import Any

import reflex as rx
from reflex_base.utils.imports import ImportDict, ImportVar

LISTEN_CODE = """
const CALLER_LISTEN_ENDS = {
    1000: "",
    1008: "The sound stopped because your session has ended. Sign in again.",
    1013: "Five people are listening already. Try again later.",
    4404: "Listening isn't possible. The call is over, or another part of the app holds it.",
};
// Plays the call until it is stopped. `ended` gets what to tell the listener, at most once.
function callerListen(path, ended) {
    const rate = 24000, samples = 480;
    let context, socket, waiting, next = 0, over = false;
    const stop = (problem) => {
        if (over) return;
        over = true;
        clearTimeout(waiting);
        if (socket) socket.onmessage = socket.onclose = null;
        socket?.close();
        context?.close().catch(() => {});
        if (problem !== undefined) ended(problem);
    };
    const play = ({data}) => {
        if (!(data instanceof ArrayBuffer) || data.byteLength !== samples * 2) {
            stop("The sound stopped. The call goes on.");
            return;
        }
        // Sound that comes too early for a second is left out, so that it stays live.
        const now = context.currentTime;
        if (context.state !== "running" || next - now > 1) return;
        if (next < now) next = now + 0.1;
        const pcm = new DataView(data), buffer = context.createBuffer(1, samples, rate);
        const channel = buffer.getChannelData(0);
        for (let i = 0; i < samples; i++) channel[i] = pcm.getInt16(i * 2, true) / 32768;
        const source = context.createBufferSource();
        source.buffer = buffer;
        source.connect(context.destination);
        source.start(next);
        next += samples / rate;
    };
    try {
        // Browsers allow sound only from inside the press on the switch.
        context = new AudioContext({sampleRate: rate, latencyHint: "interactive"});
        context.resume().catch(() => {});
        waiting = setTimeout(() => {
            if (context.state !== "running")
                stop("Your browser blocks the sound. Allow sound for this page and try again.");
        }, 2000);
        socket = new WebSocket(
            window.location.origin.replace(/^http/, "ws") + path, "caller.listen.v1");
        socket.binaryType = "arraybuffer";
        socket.onmessage = play;
        socket.onclose = ({code}) =>
            stop(CALLER_LISTEN_ENDS[code] ?? "The sound stopped. The call goes on.");
    } catch {
        // The switch must be on before it can go off again.
        setTimeout(() => stop("This browser can't play the call."));
    }
    return () => stop();
}
function CallerListen({path, onListen}) {
    const [on, setOn] = useState(false);
    const [problem, setProblem] = useState("");
    const stop = useRef(null);
    const turn = (wanted, why) => {
        stop.current?.();
        stop.current = null;
        setOn(wanted);
        setProblem(why);
        onListen?.(wanted);
        if (wanted) stop.current = callerListen(path, (why) => turn(false, why));
    };
    // Another call or another page ends the sound.
    useEffect(() => {
        if (path) setProblem("");
        return () => {
            if (!stop.current) return;
            stop.current();
            stop.current = null;
            setOn(false);
            onListen?.(false);
        };
    }, [path]);
    return createElement("div", {className: "caller-listen"},
        createElement("label", {className: "allegro-switch-label"},
            createElement(ListenSwitch, {
                "aria-label": "Listen in",
                className: "allegro-control allegro-switch",
                checked: on, disabled: !path, onCheckedChange: (wanted) => turn(wanted, ""),
            }),
            "Listen in", createElement("span", {"aria-hidden": "true"}, on ? "On" : "Off")),
        createElement("div", {role: "alert"}, problem));
}
"""


class ListenIn(rx.Component):
    tag = "CallerListen"
    # Empty while no call is running.
    path: rx.Var[str]
    on_listen: rx.EventHandler

    def add_imports(self) -> ImportDict:
        return {
            "react": [
                ImportVar(tag=name) for name in ("createElement", "useEffect", "useRef", "useState")
            ],
            "@radix-ui/themes": [ImportVar(tag="Switch", alias="ListenSwitch", install=False)],
        }

    def add_custom_code(self) -> list[str]:
        return [LISTEN_CODE]

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {"on_listen": lambda on: [on]}
