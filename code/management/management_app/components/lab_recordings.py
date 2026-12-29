"""The tester's own recordings in the Session tab of Test Lab.

The browser remembers only the ID and the start of the last ten, for each user. The server
decides for every request whether this tester may still have a recording.
"""

from typing import cast

import reflex as rx
from reflex_base.constants import MemoizationDisposition, MemoizationMode
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.preferences import PREFERENCE_CODE
from management_app.components.time_display import TIME_CODE
from management_app.theme import var

_RECORDINGS_CODE = r"""
const CALLER_RECORDING_LIFE = 30 * 86400000, CALLER_RECORDINGS_KEPT = 10;
const CALLER_RECORDING_BUSY = "The recording can't be loaded right now.";
const CALLER_RECORDING_CUT = "This recording is incomplete.";
const CALLER_RECORDING_KEPT = "The recording wasn't deleted. Try again.";
const CALLER_RECORDING_TEXT = {
    waiting: "Waiting for the recording…",
    ready: "The recording is ready.",
    missing: "The recording couldn't be found. It may still show up after a reload.",
    unstored: "The recording couldn't be stored.",
    failed: CALLER_RECORDING_BUSY
};
const callerRecordingsKey = owner =>
    "caller-lab-recordings:" + window.location.origin + ":" + owner;
function callerReadRecordings(owner) {
    let value;
    try { value = JSON.parse(localStorage.getItem(callerRecordingsKey(owner))); } catch {}
    if (!Array.isArray(value)) return [];
    return value.filter(entry => /^t_[a-f0-9]{32}$/.test(entry?.id) &&
        Number.isInteger(entry.at) && Date.now() - entry.at < CALLER_RECORDING_LIFE)
        .sort((a, b) => b.at - a.at).slice(0, CALLER_RECORDINGS_KEPT)
        .map(({id, at}) => ({id, at}));
}
function callerWriteRecordings(owner, change) {
    try {
        const key = callerRecordingsKey(owner);
        const left = change(callerReadRecordings(owner)).slice(0, CALLER_RECORDINGS_KEPT);
        if (left.length) localStorage.setItem(key, JSON.stringify(left));
        else localStorage.removeItem(key);
    } catch {}
}
// The levels of 10 ms say whether there is a recording and how long it is, without its sound.
async function callerAskRecording(id) {
    try {
        const answer = await fetch("/v1/recordings/" + id + "/peaks?track=caller&fromMs=0&toMs=10",
            {credentials: "same-origin", cache: "no-store"});
        if (answer.status === 429 || answer.status >= 500) return {phase: "failed"};
        const value = answer.ok ? await answer.json().catch(() => null) : null;
        if (!Number.isInteger(value?.durationMs)) return {phase: "missing"};
        return {phase: value.durationMs ? "ready" : "unstored", length: value.durationMs,
            complete: value.state === "complete"};
    } catch { return {phase: "failed"}; }
}
// `entries` holds what the page knows about each recording. `latest` is the one of the session
// that runs or just ended; it says what happened to it. Of the others, only those that can be
// played show.
const createCallerRecordings = (owner, changed) => {
    // What has expired also leaves the browser, as soon as the page opens.
    callerWriteRecordings(owner, known => known);
    const entries = new Map();
    const say = text => {
        const status = document.getElementById("test-recording-status");
        if (status) status.textContent = text;
    };
    const list = {
        entries, latest: null, gone: false, opened: 0,
        async check(id, broken) {
            const answer = await callerAskRecording(id), entry = entries.get(id);
            if (list.gone || !entry) return;
            // The server has it, but the player couldn't load it.
            if (broken && answer.phase === "ready") answer.phase = "failed";
            if (entry.pending && answer.phase === "missing") answer.phase = "waiting";
            if (id === list.latest && answer.phase !== entry.phase)
                say(CALLER_RECORDING_TEXT[answer.phase] +
                    (answer.phase === "ready" && !answer.complete ?
                        " " + CALLER_RECORDING_CUT : ""));
            Object.assign(entry, answer);
            changed();
        },
        async wait(id) {
            const entry = entries.get(id), ended = Date.now();
            for (const seconds of [2, 5, 10, 20, 30, 45, 60]) {
                await new Promise(done => setTimeout(done, ended + seconds * 1000 - Date.now()));
                if (list.gone || entries.get(id) !== entry) return;
                entry.pending = seconds < 60;
                if (["waiting", "failed"].includes(entry.phase)) await list.check(id);
            }
        },
        async open() {
            const opened = ++list.opened;
            for (const {id, at} of callerReadRecordings(owner)) {
                if (id === list.latest || ["ready", "waiting"].includes(entries.get(id)?.phase))
                    continue;
                if (!entries.has(id)) entries.set(id, {id, at, phase: "asking"});
                await list.check(id);
                if (list.gone || opened !== list.opened) return;
            }
        },
        async remove(id) {
            const entry = entries.get(id);
            if (!entry || entry.deleting) return;
            Object.assign(entry, {deleting: true, kept: false});
            changed();
            let status = 0;
            try {
                // A fresh token, and proof that the same tester is still signed in.
                const session = await callerLoadSession("test");
                if (session?.actor_ref === owner &&
                    callerSessionStatus(session, "test") === "allowed")
                    status = (await fetch("/v1/recordings/" + id, {
                        method: "DELETE", credentials: "same-origin", cache: "no-store",
                        headers: {"x-csrf-token": session.csrf}
                    })).status;
            } catch {}
            const deleted = status === 204 || status === 404;
            if (deleted) callerWriteRecordings(owner, known => known.filter(one => one.id !== id));
            if (list.gone) return;
            if (deleted) entries.delete(id);
            else Object.assign(entry, {deleting: false, kept: true});
            say(deleted ? "The recording was deleted." : CALLER_RECORDING_KEPT);
            changed();
        },
        accept(id) {
            const entry = {id, at: Date.now()};
            callerWriteRecordings(owner, known => [entry, ...known]);
            entries.set(id, {...entry, phase: "running"});
            for (const old of [...entries.values()].sort((a, b) => b.at - a.at)
                .slice(CALLER_RECORDINGS_KEPT)) entries.delete(old.id);
            list.latest = id;
            changed();
        },
        follow(status, terminal) {
            const entry = entries.get(list.latest);
            if (terminal && status !== "stopping" && entry?.phase === "running") {
                Object.assign(entry, {phase: "waiting", pending: true});
                say(CALLER_RECORDING_TEXT.waiting);
                void list.wait(entry.id);
            } else if (["permission", "starting"].includes(status)) {
                for (const audio of document.querySelectorAll(".caller-recording audio"))
                    audio.pause();
                list.latest = null;
                say("");
            }
            changed();
        }
    };
    return list;
};
const callerRecordingAction = (text, onClick, names) => createElement("button", {
    type: "button", onClick, ...names,
    className: "allegro-control allegro-button allegro-button-default allegro-size-sm"
}, text);
function CallerRecording({entry, list}) {
    const choice = useCallerPreference("timeZone"), question = useRef(null);
    const when = callerFormatTime(new Date(entry.at), "datetime", choice);
    const until = new Date(entry.at + CALLER_RECORDING_LIFE);
    const seconds = Math.max(1, Math.round(entry.length / 1000));
    return createElement("div", {className: "caller-recording"},
        createElement("p", null, when + " · Length " + Math.floor(seconds / 60) + ":" +
            String(seconds % 60).padStart(2, "0") + " · Deleted on " +
            callerFormatTime(until, "date", choice)),
        !entry.complete && createElement("p", null, CALLER_RECORDING_CUT),
        createElement("audio", {
            controls: true, controlsList: "nodownload", preload: "none", tabIndex: 0,
            "aria-label": "Recording of " + when,
            src: "/v1/recordings/" + entry.id + "/audio",
            onPlay(event) {
                for (const other of document.querySelectorAll(".caller-recording audio"))
                    if (other !== event.currentTarget) other.pause();
            },
            onError() { void list.check(entry.id, true); }
        }),
        callerRecordingAction("Delete", () => question.current.showModal(),
            {"aria-label": "Delete recording of " + when, "aria-disabled": !!entry.deleting}),
        entry.kept && createElement("p", {className: "allegro-error"}, CALLER_RECORDING_KEPT),
        createElement("dialog", {ref: question, "aria-labelledby": "delete-" + entry.id},
            createElement("h4", {id: "delete-" + entry.id},
                "Delete the recording of " + when + "?"),
            createElement("p", null, "You can't undo this."),
            createElement("div", null,
                callerRecordingAction("Cancel", () => question.current.close()),
                callerRecordingAction("Delete recording", () => {
                    question.current.close();
                    void list.remove(entry.id);
                }))));
}
function CallerRecordingRetry({text, onRetry}) {
    return createElement("div", {className: "caller-recording"},
        createElement("p", null, text),
        callerRecordingAction("Try again", onRetry));
}
function CallerLabRecordings({open}) {
    const session = useCallerSession(), [, redraw] = useReducer(count => count + 1, 0);
    // The page reloads when somebody else signs in, so the first tester stays the owner.
    const owner = useRef(null), focused = useRef(false), part = useRef(null);
    if (callerSessionStatus(session, "test") === "allowed") owner.current ??= session.actor_ref;
    const [list, setList] = useState(null);
    useEffect(() => {
        if (!owner.current) return;
        const created = createCallerRecordings(owner.current, () => {
            focused.current ||= !!part.current?.contains(document.activeElement);
            redraw();
        });
        setList(created);
        // The engine of the session lives in another module.
        window.__callerRecordings = created;
        return () => { created.gone = true; delete window.__callerRecordings; };
    }, [owner.current]);
    useEffect(() => { if (open) void list?.open(); }, [open, list]);
    // What had the focus may be gone now.
    useEffect(() => {
        if (focused.current && document.activeElement === document.body)
            (part.current?.querySelector("h3") ||
                document.querySelector("[role=tab][aria-selected=true]"))?.focus();
        focused.current = false;
    });
    const all = [...list?.entries.values() ?? []].sort((a, b) => b.at - a.at);
    const latest = all.find(entry => entry.id === list.latest && entry.phase !== "running");
    const others = all.filter(entry => entry.id !== list.latest);
    const earlier = others.filter(entry => entry.phase === "ready");
    const failed = others.some(entry => entry.phase === "failed");
    if (!latest && !earlier.length && !failed) return null;
    const heading = text => createElement("h3", {tabIndex: -1}, text);
    return createElement("section", {
        ref: part, className: "caller-recordings", "aria-label": "Recording"
    },
        latest && createElement(Fragment, null, heading("Recording"),
            latest.phase === "ready" ? createElement(CallerRecording, {entry: latest, list}) :
            latest.phase === "failed" ? createElement(CallerRecordingRetry, {
                text: CALLER_RECORDING_BUSY, onRetry: () => void list.check(latest.id)
            }) : createElement("p", null, CALLER_RECORDING_TEXT[latest.phase])),
        (earlier.length > 0 || failed) && createElement(Fragment, null,
            heading("Earlier recordings"),
            earlier.map(entry => createElement(CallerRecording, {key: entry.id, entry, list})),
            failed && createElement(CallerRecordingRetry, {
                text: CALLER_RECORDING_BUSY, onRetry: () => void list.open()
            })));
}
"""


class _Recordings(rx.Component):
    # It uses the frame's session, so it has to stay in the page's own module.
    _memoization_mode = MemoizationMode(disposition=MemoizationDisposition.NEVER)
    tag = "CallerLabRecordings"
    open: rx.Var[bool]

    def add_imports(self) -> ImportDict:
        names = (
            "createElement",
            "Fragment",
            "useEffect",
            "useReducer",
            "useRef",
            "useState",
            "useSyncExternalStore",
        )
        return {"react": [ImportVar(tag=name) for name in names]}

    def add_custom_code(self) -> list[str]:
        return [PREFERENCE_CODE, TIME_CODE, _RECORDINGS_CODE]


def recordings_status() -> rx.Component:
    """What happens to a recording, said also while the Session tab is closed."""
    return cast(
        rx.Component,
        rx.el.div(id="test-recording-status", role="status", class_name="allegro-sr-only"),
    )


def lab_recordings(opened: rx.Var[bool]) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            _Recordings.create(open=opened),
            style={
                "& .caller-recordings": {
                    "display": "grid",
                    "gap": var("v-14"),
                    "margin_bottom": var("v-14"),
                    "font_size": var("fs-12-5"),
                },
                "& .caller-recordings h3": {"margin": "0", "font_size": var("fs-14")},
                "& .caller-recordings p": {"margin": "0", "overflow_wrap": "anywhere"},
                "& .caller-recording": {
                    "display": "grid",
                    "gap": var("v-8"),
                    "justify_items": "start",
                },
                "& .caller-recording audio": {"width": "100%"},
                "& .caller-recording dialog": {
                    "background": var("surface"),
                    "color": var("fg"),
                    "border": f"1px solid {var('control-line')}",
                    "border_radius": var("r-10"),
                    "margin": "auto",
                    "padding": var("sp-14"),
                    "max_width": "min(90vw, 28rem)",
                },
                "& .caller-recording h4": {"margin": "0", "font_size": var("fs-14")},
                "& .caller-recording dialog p": {"margin_block": var("v-14")},
                "& .caller-recording dialog div": {
                    "display": "flex",
                    "flex_wrap": "wrap",
                    "gap": var("sp-8"),
                },
            },
        ),
    )
