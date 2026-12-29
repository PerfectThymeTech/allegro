"""The tester's own recordings in the Session tab of Test Lab, and the one of a simulated call.

For Test Lab, the browser remembers only the ID and the start of the last ten, for each user.
The server decides for every request whether this person may still have a recording.
"""

from typing import cast

import reflex as rx
from reflex_base.constants import MemoizationDisposition, MemoizationMode
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.preferences import PREFERENCE_CODE
from management_app.components.time_display import TIME_CODE
from management_app.theme import var

# What Test Lab and the results of simulated calls have in common.
_PLAYER_CODE = r"""
const CALLER_RECORDING_LIMIT = 10000;
const CALLER_RECORDING_CUT = "This recording is incomplete.";
const CALLER_RECORDINGS_DELETED = "caller-recordings-deleted";
// The levels of 10 ms say whether there is a recording and how long it is, without its sound.
async function callerAskRecording(id) {
    try {
        const answer = await fetch("/v1/recordings/" + id + "/peaks?track=caller&fromMs=0&toMs=10",
            {credentials: "same-origin", cache: "no-store",
                signal: AbortSignal.timeout(CALLER_RECORDING_LIMIT)});
        if (answer.status === 429 || answer.status >= 500) return {phase: "failed"};
        // Something else than JSON is no recording. An answer that breaks off is a failure.
        const value = answer.ok ? await answer.json().catch(error => {
            if (!(error instanceof SyntaxError)) throw error;
        }) : null;
        if (!Number.isInteger(value?.durationMs)) return {phase: "missing"};
        return {phase: value.durationMs ? "ready" : "unstored", length: value.durationMs,
            complete: value.state === "complete"};
    } catch { return {phase: "failed"}; }
}
const callerRecordingAction = (text, onClick, names) => createElement("button", {
    type: "button", onClick, ...names,
    className: "allegro-control allegro-button allegro-button-default allegro-size-sm"
}, text);
const callerRecordingAudio = (id, when, onError) => createElement("audio", {
    controls: true, controlsList: "nodownload", preload: "none", tabIndex: 0,
    "aria-label": "Recording of " + when,
    src: "/v1/recordings/" + id + "/audio",
    onPlay(event) {
        for (const other of document.querySelectorAll(".caller-recording audio"))
            if (other !== event.currentTarget) other.pause();
    },
    onError
});
function CallerRecordingRetry({text, onRetry}) {
    return createElement("div", {className: "caller-recording"},
        createElement("p", null, text),
        callerRecordingAction("Try again", onRetry));
}
"""

_RECORDINGS_CODE = r"""
const CALLER_RECORDING_LIFE = 30 * 86400000, CALLER_RECORDINGS_KEPT = 10;
const CALLER_RECORDING_BUSY = "The recording can't be loaded right now.";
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
// Returns whether the browser took it.
function callerWriteRecordings(owner, change) {
    try {
        const key = callerRecordingsKey(owner);
        const left = change(callerReadRecordings(owner)).slice(0, CALLER_RECORDINGS_KEPT);
        if (left.length) localStorage.setItem(key, JSON.stringify(left));
        else localStorage.removeItem(key);
        return true;
    } catch { return false; }
}
// Every tester's, because somebody who doesn't come back can't clean up.
function callerExpireRecordings() {
    const start = callerRecordingsKey("");
    try {
        for (const key of Object.keys(localStorage))
            if (key.startsWith(start))
                callerWriteRecordings(key.slice(start.length), known => known);
    } catch {}
}
// `entries` holds what the page knows about each recording. `latest` is the one of the session
// that runs or just ended; it says what happened to it. Of the others, only those that can be
// played show. `lost` says that the server didn't find the one that was to be deleted last.
const createCallerRecordings = (owner, changed) => {
    callerExpireRecordings();
    const entries = new Map();
    const say = text => {
        const status = document.getElementById("test-recording-status");
        if (status) status.textContent = text;
    };
    const list = {
        entries, latest: null, gone: false, opened: 0, lost: false,
        earlier: phase => [...entries.values()].filter(entry =>
            entry.id !== list.latest && entry.phase === phase).sort((a, b) => b.at - a.at),
        async check(id, {broken, retried} = {}) {
            const entry = entries.get(id);
            if (!entry) return;
            const asked = entry.asked = (entry.asked ?? 0) + 1;
            if (retried) say("");
            const answer = await callerAskRecording(id);
            // Only the answer to the last question counts.
            if (list.gone || entries.get(id) !== entry || entry.asked !== asked) return;
            // The server has it, but the player couldn't load it.
            if (broken && answer.phase === "ready") answer.phase = "failed";
            if (entry.pending && answer.phase === "missing") answer.phase = "waiting";
            if (id === list.latest ? retried || answer.phase !== entry.phase :
                broken && answer.phase === "failed")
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
            const opened = ++list.opened, failed = list.earlier("failed").length;
            const known = callerReadRecordings(owner);
            // Deleted in another tab, or expired.
            for (const {id, stored} of [...entries.values()])
                if (stored && !known.some(one => one.id === id)) entries.delete(id);
            list.lost = false;
            if (failed) say("");
            changed();
            for (const {id, at} of known) {
                if (id === list.latest || ["ready", "waiting"].includes(entries.get(id)?.phase))
                    continue;
                if (!entries.has(id)) entries.set(id, {id, at, stored: true, phase: "asking"});
                await list.check(id);
                if (list.gone || opened !== list.opened) return;
            }
            if (list.earlier("failed").length) say(CALLER_RECORDING_BUSY);
            else if (failed) say(list.earlier("ready").length ?
                "The earlier recordings are ready." : "There are no earlier recordings.");
        },
        async remove(id) {
            const entry = entries.get(id);
            if (!entry || entry.deleting) return;
            Object.assign(entry, {deleting: true, kept: false});
            list.lost = false;
            changed();
            let status = 0;
            try {
                // A fresh token, and proof that the same tester is still signed in.
                const session = await callerLoadSession("test");
                if (session?.actor_ref === owner &&
                    callerSessionStatus(session, "test") === "allowed")
                    status = (await fetch("/v1/recordings/" + id, {
                        method: "DELETE", credentials: "same-origin", cache: "no-store",
                        headers: {"x-csrf-token": session.csrf},
                        signal: AbortSignal.timeout(CALLER_RECORDING_LIMIT)
                    })).status;
            } catch {}
            // The server also answers 404 when it no longer accepts the session, so only 204 is
            // a proof.
            const deleted = status === 204, missing = status === 404;
            if (deleted) callerWriteRecordings(owner, known => known.filter(one => one.id !== id));
            if (list.gone) return;
            Object.assign(entry, {deleting: false, kept: !deleted && !missing});
            if (missing && id === list.latest) entry.phase = "missing";
            else if (deleted || missing) entries.delete(id);
            list.lost = missing && id !== list.latest;
            say(deleted ? "The recording was deleted." :
                missing ? CALLER_RECORDING_TEXT.missing : CALLER_RECORDING_KEPT);
            changed();
        },
        accept(id) {
            const entry = {id, at: Date.now()};
            const stored = callerWriteRecordings(owner, known => [entry, ...known]);
            entries.set(id, {...entry, stored, phase: "running"});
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
                list.lost = false;
                say("");
            }
            changed();
        }
    };
    return list;
};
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
        callerRecordingAudio(entry.id, when, () => void list.check(entry.id, {broken: true})),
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
    if (!list) return null;
    const newest = list.entries.get(list.latest);
    const latest = newest?.phase !== "running" && newest;
    const earlier = list.earlier("ready"), failed = list.earlier("failed").length > 0;
    const others = earlier.length > 0 || failed || list.lost;
    if (!latest && !others) return null;
    const heading = text => createElement("h3", {tabIndex: -1}, text);
    return createElement("section", {
        ref: part, className: "caller-recordings", "aria-label": "Recording"
    },
        latest && createElement(Fragment, null, heading("Recording"),
            latest.phase === "ready" ? createElement(CallerRecording, {entry: latest, list}) :
            latest.phase === "failed" ? createElement(CallerRecordingRetry, {
                text: CALLER_RECORDING_BUSY,
                onRetry: () => void list.check(latest.id, {retried: true})
            }) : createElement("p", null, CALLER_RECORDING_TEXT[latest.phase])),
        others && createElement(Fragment, null,
            heading("Earlier recordings"),
            list.lost && createElement("p", null, CALLER_RECORDING_TEXT.missing),
            earlier.map(entry => createElement(CallerRecording, {key: entry.id, entry, list})),
            failed && createElement(CallerRecordingRetry, {
                text: CALLER_RECORDING_BUSY, onRetry: () => void list.open()
            })));
}
"""


# The recording of one simulated call, next to its result. Nothing is remembered in the browser.
_CALL_CODE = r"""
const CALLER_CALL_RECORDING = {
    none: "This call wasn't recorded.",
    waiting: "The recording is being stored.",
    missing: "The recording can no longer be played.",
    unstored: "The recording can no longer be played.",
    failed: "The recording can't be reached right now."
};
// The side that answers gets silence as soon as the caller hangs up.
const CALLER_CALL_RECORDING_NOTE =
    "The caller's last words before hanging up aren't in the recording.";
// `left` is how many seconds the recording may still take until it is stored.
function CallerCallRecording({recording, started, ended, left}) {
    const choice = useCallerPreference("timeZone"), part = useRef(null), focused = useRef(false);
    const [answer, setAnswer] = useState({}), check = useRef(() => {});
    useEffect(() => {
        let gone = false, asked = 0, timer;
        const began = Date.now(), pauses = [2, 5, 10, 20, 30, 45, 60];
        const over = () => Date.now() - began >= Number(left) * 1000;
        check.current = async broken => {
            clearTimeout(timer);
            const question = ++asked, found = await callerAskRecording(recording);
            // Only the answer to the last question counts.
            if (gone || question !== asked) return;
            // The server has it, but the player couldn't load it.
            if (broken && found.phase === "ready") found.phase = "failed";
            if (found.phase === "missing" && !over()) found.phase = "waiting";
            focused.current = !!part.current?.contains(document.activeElement);
            setAnswer(found);
            if (!broken && !over() && ["waiting", "failed"].includes(found.phase)) {
                const next = pauses.find(seconds => began + seconds * 1000 > Date.now()) ?? 60;
                const until = Math.min(next, Number(left)) * 1000;
                timer = setTimeout(() => check.current(), Math.max(0, began + until - Date.now()));
            }
        };
        // The person deleted it on this page.
        const deleted = event => {
            if (event.detail !== recording.slice(2, 34)) return;
            asked++;
            clearTimeout(timer);
            setAnswer({phase: "missing"});
        };
        window.addEventListener(CALLER_RECORDINGS_DELETED, deleted);
        setAnswer({phase: ended && !recording ? "none" : ""});
        if (ended && recording) void check.current();
        return () => {
            gone = true;
            clearTimeout(timer);
            window.removeEventListener(CALLER_RECORDINGS_DELETED, deleted);
        };
    }, [recording, ended]);
    // What had the focus may be gone now.
    useEffect(() => {
        if (focused.current && document.activeElement === document.body) part.current?.focus();
        focused.current = false;
    });
    const {phase} = answer, ready = phase === "ready";
    const text = ready ? !answer.complete && CALLER_RECORDING_CUT : CALLER_CALL_RECORDING[phase];
    // The empty part is there before its sentence, so that a screen reader says it.
    return createElement("div", {
        ref: part, tabIndex: -1, role: "group", "aria-label": "Recording",
        className: "caller-recording"
    },
        createElement("p", {"aria-live": "polite"}, text || null),
        ready && callerRecordingAudio(recording,
            callerFormatTime(new Date(started), "datetime", choice),
            () => void check.current(true)),
        ready && createElement("p", null, CALLER_CALL_RECORDING_NOTE),
        phase === "failed" && callerRecordingAction("Try again", () => void check.current()));
}
"""

# The server deletes in parts that take up to 30 seconds. After 202, some recordings are left.
_DELETE_CODE = r"""
const CALLER_DELETE_LIMIT = 35000, CALLER_DELETE_PATIENCE = 120000;
const CALLER_DELETE_TEXT = {
    asking: "Deleting…",
    204: "The recordings were deleted.",
    202: "Not all recordings are deleted yet.",
    409: "The recordings are still being stored. Try again in a minute.",
    404: "There are no recordings left that you can delete.",
    failed: "The recordings couldn't be deleted."
};
async function callerDeleteRecordings(run) {
    try {
        // A fresh token, and proof that somebody is still signed in.
        const session = await callerLoadSession();
        if (!session) return "failed";
        const answer = await fetch("/v1/recordings/runs/" + run, {
            method: "DELETE", credentials: "same-origin", cache: "no-store",
            headers: {"x-csrf-token": session.csrf},
            signal: AbortSignal.timeout(CALLER_DELETE_LIMIT)
        });
        return [202, 204, 404, 409].includes(answer.status) ? answer.status : "failed";
    } catch { return "failed"; }
}
function CallerDeleteRecordings({run}) {
    const [state, setState] = useState(""), question = useRef(null), gone = useRef(false);
    useEffect(() => { gone.current = false; return () => { gone.current = true; }; }, []);
    const remove = async () => {
        question.current.close();
        setState("asking");
        const began = Date.now();
        let answer = await callerDeleteRecordings(run);
        for (let pause = 1000; answer === 202; pause = Math.min(2 * pause, 32000)) {
            if (gone.current || Date.now() + pause - began > CALLER_DELETE_PATIENCE) break;
            await new Promise(done => setTimeout(done, pause));
            if (gone.current) return;
            answer = await callerDeleteRecordings(run);
        }
        if (gone.current) return;
        setState(answer);
        if (answer === 204)
            window.dispatchEvent(new CustomEvent(CALLER_RECORDINGS_DELETED, {detail: run}));
    };
    const off = ["asking", 204, 404].includes(state), again = [202, "failed"].includes(state);
    return createElement("div", {className: "caller-recording"},
        // It stays the same button, so that it keeps the focus.
        callerRecordingAction(again ? "Try again" : "Delete recordings",
            () => { if (!off) question.current.showModal(); }, {"aria-disabled": off}),
        createElement("p", {"aria-live": "polite"}, CALLER_DELETE_TEXT[state] || null),
        createElement("dialog", {ref: question, "aria-labelledby": "delete-" + run},
            createElement("h4", {id: "delete-" + run}, "Delete the recordings?"),
            createElement("p", null, "You can't undo this. Transcripts and scores stay."),
            createElement("div", null,
                callerRecordingAction("Cancel", () => question.current.close()),
                callerRecordingAction("Delete recordings", remove))));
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
        return [PREFERENCE_CODE, TIME_CODE, _PLAYER_CODE, _RECORDINGS_CODE]


class _CallRecording(rx.Component):
    tag = "CallerCallRecording"
    recording: rx.Var[str]
    started: rx.Var[str]
    ended: rx.Var[bool]
    left: rx.Var[str]

    def add_imports(self) -> ImportDict:
        names = ("createElement", "useEffect", "useRef", "useState", "useSyncExternalStore")
        return {"react": [ImportVar(tag=name) for name in names]}

    def add_custom_code(self) -> list[str]:
        return [PREFERENCE_CODE, TIME_CODE, _PLAYER_CODE, _CALL_CODE]


class _DeleteRecordings(rx.Component):
    # Like the recordings of Test Lab, it uses the frame's session.
    _memoization_mode = MemoizationMode(disposition=MemoizationDisposition.NEVER)
    tag = "CallerDeleteRecordings"
    run: rx.Var[str]

    def add_imports(self) -> ImportDict:
        names = ("createElement", "useEffect", "useRef", "useState")
        return {"react": [ImportVar(tag=name) for name in names]}

    def add_custom_code(self) -> list[str]:
        return [_PLAYER_CODE, _DELETE_CODE]


_PLAYER_STYLE = {
    "& .caller-recording": {"display": "grid", "gap": var("v-8"), "justify_items": "start"},
    "& .caller-recording audio": {"width": "100%"},
}
_SENTENCE_STYLE = {
    "& .caller-recording p": {"margin": "0", "overflow_wrap": "anywhere"},
    # Out of the grid, so that it leaves no gap, but still there for a screen reader.
    "& .caller-recording p:empty": {"position": "absolute"},
}
_QUESTION_STYLE = {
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
}


def call_recording(
    recording: rx.Var[str], started: rx.Var[str], *, ended: rx.Var[bool], left: rx.Var[str]
) -> rx.Component:
    """The player of a simulated voice call, or one sentence that says why there is none."""
    return cast(
        rx.Component,
        rx.el.div(
            _CallRecording.create(recording=recording, started=started, ended=ended, left=left),
            style={**_PLAYER_STYLE, **_SENTENCE_STYLE},
        ),
    )


def delete_recordings(run: rx.Var[str]) -> rx.Component:
    """The button for the person who started the run with these recordings, and its question."""
    return cast(
        rx.Component,
        rx.el.div(
            _DeleteRecordings.create(run=run, key=run),
            style={**_PLAYER_STYLE, **_SENTENCE_STYLE, **_QUESTION_STYLE},
        ),
    )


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
                **_PLAYER_STYLE,
                **_QUESTION_STYLE,
            },
        ),
    )
