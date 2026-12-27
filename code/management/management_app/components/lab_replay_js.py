"""Browser-only replay of a Test Lab session as a text test, and the comparison of both."""

REPLAY_CODE = r"""
const LAB_REPLAY_LIMIT = 20, LAB_TEXT_BYTES = 4096;
// The steps of the last answer follow right after it. A turn can also have none.
const LAB_LAST_STEPS_MS = 2000;
const LAB_ENDING = "The replay is still ending. You can write again in a moment.";
const LAB_PLACES = {waiting: "Not replayed yet", sent: "Waiting for the answer…",
    failed: "This turn failed.", stopped: "Stopped before the answer.",
    long: "Not sent. The text is longer than 4 KiB.", skipped: "Not replayed."};

const labWords = turn => turn.messages.map(
    message => message.querySelector("[data-speaker]").textContent.trim()).join(" ");

const labUsed = (turn, kind) =>
    (turn?.timing?.phases || []).filter(phase => phase.kind === kind);

const labDiffers = (one, other) => {
    const [ids, others] = [one, other].map(phases => new Set(phases.map(phase => phase.id)));
    return ids.size !== others.size || [...ids].some(id => !others.has(id));
};

// One row for each caller turn, matched by its number. Only a difference between two
// complete lists of steps counts.
const labPairs = (turns, entries) => turns.slice(0, LAB_REPLAY_LIMIT).map((original, index) => {
    const {state, turn} = entries[index];
    // Stop drops the answer that it interrupted.
    const replay = ["answered", "failed"].includes(state) ? turn : {answers: []};
    const compared = state === "answered" && [original, replay].every(({failed, timing}) =>
        !failed && !!timing && !timing.interrupted && !timing.truncated);
    return {
        number: original.number, words: labWords(original), original, replay, state, compared,
        differs: ["agent", "tool"].filter(kind => compared &&
            labDiffers(labUsed(original, kind), labUsed(replay, kind))).map(kind => kind + "s")
    };
});

// A text test of its own that writes the turns one after the other. It has no elements on
// the page and doesn't report to the state of the session.
const createLabReplay = (comparison, version) => new class LabReplay extends CallerTestEngine {
    root = document.createElement("div");
    trace = {select() {}, update() {}};
    turns = new class extends LabTurns { place() {} }(this);
    place = 0;
    reason = "";

    element(name) { return name === "messages" ? this.root : null; }

    write(name, value) { if (name === "error") this.reason = value; }

    // The base clears its rows at the end. The turns keep what they need of them.
    append(speaker, text, identifier = null) {
        super.append(speaker, text, identifier);
        const row = identifier ? this.reply.get(identifier) : this.root.lastElementChild;
        if (row.parentElement === this.root) {
            row.firstChild.deleteData(0, speaker === "user" ? "You: ".length : "Agent: ".length);
            const holder = document.createElement("div");
            row.replaceWith(holder);
            holder.append(row);
        }
        if (speaker === "user") this.turns.asked(row.parentElement);
        else this.turns.answered(identifier, row.parentElement);
    }

    format(row, tree) {
        const holder = row.parentElement;
        super.format(row, tree);
        if (!row.parentElement) holder.lastElementChild.firstElementChild.remove();
    }

    timing(timing) {
        this.turns.receive(timing);
        if (this.done) this.complete();
    }

    message(raw, epoch) {
        if (this.terminal && (this.snapshot.status !== "stopping" ||
            epoch !== this.epoch - 1)) return;
        super.message(raw, epoch);
        if (!this.terminal) {
            const {type, generation} = JSON.parse(raw);
            if (["text.completed", "error"].includes(type) &&
                generation === this.snapshot.generation) this.answered(type === "error");
        }
        comparison.render();
    }

    answered(failed) {
        // An answer that broke off gets no more text, and the base allows two open ones.
        if (failed) { this.reply.clear(); this.replySizes.clear(); }
        const entry = comparison.entries.find(other => other.state === "sent");
        this.turns.ended(failed);
        if (entry) entry.state = failed ? "failed" : "answered";
        this.next();
    }

    next() {
        const {entries} = comparison;
        while (this.place < entries.length) {
            const entry = entries[this.place++];
            if (new TextEncoder().encode(entry.words).length > LAB_TEXT_BYTES) {
                entry.state = "long";
                continue;
            }
            entry.state = "sent";
            this.submit(entry.words);
            entry.turn = this.turns.turns.at(-1);
            return;
        }
        this.done = true;
        this.lastTimer = setTimeout(() => this.stop(), LAB_LAST_STEPS_MS);
        this.complete();
    }

    complete() {
        const turn = this.turns.turns.at(-1);
        if (!turn || turn.failed || turn.reported) this.stop();
    }

    report(status, code, cleanupStatus) {
        super.report(status, code, cleanupStatus);
        if (!this.terminal) return;
        clearTimeout(this.lastTimer);
        comparison.settle();
    }
}({begin() {}, control() {}, revision: () => version});

// The page shows either the session or the comparison of its turns with a replay.
class LabComparison {
    shown = false;
    entries = [];
    original = [];
    // Why the server says that a replay can't start.
    blocked = {};
    // What the replay wrote over the error and the hint of the session.
    notices = {};

    constructor(lab) { this.lab = lab; }

    part(name) { return this.lab.element("comparison-" + name); }

    // Says something of the replay, or gives the place back to what the session said there.
    notice(name, text) {
        const now = this.lab.element(name)?.textContent ?? "", last = this.notices[name];
        const before = last?.text === now ? last.before : now;
        this.notices[name] = text ? {text, before} : null;
        if (now !== (text || before)) this.lab.write(name, text || before);
    }

    get rows() { return labPairs(this.original, this.entries); }

    get ending() {
        const engine = this.engine;
        return !!engine && (!engine.terminal || engine.snapshot.status === "stopping");
    }

    // The test slot is free again only when the replay has ended.
    get holds() { return this.shown || this.ending; }

    // Why no replay can start now, or nothing.
    refusal() {
        const {mode, terminal, snapshot, pending, turns} = this.lab;
        if (mode === "speech" && !terminal) return "The voice session has to end first.";
        if (terminal && snapshot.status === "stopping") return "The session is ending.";
        if (terminal && snapshot.cleanupStatus !== "complete")
            return "The end of the session isn't confirmed. Reload before trying again.";
        if (!terminal && (snapshot.status !== "ready" || pending.size || turns.waiting()))
            return "The agent has to answer first.";
        return this.ending ? "The last replay is still ending." : "";
    }

    offer() {
        const root = this.lab.element("replay");
        if (!root) return;
        const refusal = this.shown ? "Go back to the session first." : this.refusal();
        root.hidden = !this.lab.turns.turns.length;
        this.lab.element("replay-voice").hidden = this.lab.mode !== "speech";
        for (const kind of ["compare", "text"]) {
            const reason = refusal || this.blocked[kind] || "";
            this.lab.element("replay-" + kind).disabled = !!reason;
            this.lab.write("replay-" + kind + "-reason", reason);
        }
    }

    // `replay` names the version, so a publication in between can't change what is tested.
    start(replay) {
        const {lab} = this;
        if (!lab.turns.turns.length || this.shown || lab.replacement) return;
        const refusal = this.refusal();
        if (refusal) {
            this.notice("error", "The replay didn't start. " + refusal);
            return;
        }
        this.notice("error", "");
        this.notice("error-hint", "");
        Object.assign(this, {replay, names: labNames({...replay.names,
            revisionId: replay.version}), shown: true, over: false, halted: false, message: "",
            total: lab.turns.turns.length,
            original: lab.turns.turns.slice(0, LAB_REPLAY_LIMIT)});
        this.entries = this.original.map(turn => ({words: labWords(turn), state: "waiting"}));
        this.engine = createLabReplay(this, replay.version);
        this.layout();
        this.render();
        this.part("title")?.focus();
        void this.engine.start("text");
        lab.updateComposer();
    }

    stop() {
        this.halted = true;
        this.engine?.stop();
    }

    // Each terminal report of the replay ends here. The first one settles the rows.
    settle() {
        const {engine, lab} = this, {code} = engine.snapshot;
        if (!this.over) {
            this.over = true;
            for (const entry of this.entries) {
                if (entry.state === "sent") entry.state = this.halted ? "stopped" : "failed";
                if (entry.state === "waiting") entry.state = "skipped";
            }
            const reason = SERVER_ENDS[code] || engine.reason;
            this.message = engine.done ? "Replay finished." : this.halted ? "Replay stopped." :
                ["The replay ended early.", reason].filter(Boolean).join(" ");
            if (this.shown && !engine.turns.opened && !this.halted) {
                this.close();
                this.notice("error", "The replay didn't start. " + reason);
                if (engine.revisionAsked && code !== "manager_busy")
                    this.notice("error-hint", UNTESTED);
            }
            if (code === "permission_denied") {
                this.close();
                lab.stop(code);
                lab.purge();
                lab.write("error", "Permission denied");
            }
            this.layout();
        }
        this.render();
        lab.updateComposer();
        if (!this.ending && lab.element("error-hint")?.textContent === LAB_ENDING)
            this.notice("error-hint", "");
        if (!this.ending && lab.canStart()) void lab.refreshRecording();
    }

    // The session is there again. It can be written in once the replay has ended.
    back() {
        if (!this.over) return;
        this.close();
        if (this.ending) this.notice("error-hint", LAB_ENDING);
    }

    close() {
        if (!this.shown) return;
        this.shown = false;
        // The replay still confirms its end, but nothing reads its words anymore.
        this.engine.purge();
        this.engine.turns.clear();
        this.original = this.entries = [];
        this.part("rows")?.replaceChildren();
        this.layout();
        this.lab.updateComposer();
        const opener = this.lab.element("replay-" + this.replay.kind);
        opener?.focus();
        if (document.activeElement !== opener) this.lab.element("messages")?.focus();
    }

    // Leaving the page or losing the access ends the replay and drops both conversations.
    leave() {
        this.stop();
        this.close();
    }

    layout() {
        const {lab, replay, shown, over} = this;
        const show = (name, visible) => {
            const part = lab.element(name);
            if (part) part.hidden = !visible;
        };
        const stopping = document.activeElement === this.part("stop");
        show("conversation", !shown);
        show("comparison", shown);
        show("header-reason", shown);
        show("comparison-stop", !over);
        show("comparison-back", over);
        if (stopping && shown && over) this.part("back").focus();
        const actions = lab.element("header-actions");
        if (actions) actions.disabled = shown;
        if (!shown) return;
        lab.write("comparison-title", replay.kind === "text" ?
            replay.original + ": voice and text" : replay.original + " and " + replay.name);
        lab.write("comparison-note", this.total > LAB_REPLAY_LIMIT ? "Only the first " +
            LAB_REPLAY_LIMIT + " of " + this.total + " caller turns are replayed." : "");
    }

    // Unchanged rows stay, so a screen reader or a selection keeps its place.
    render() {
        const {lab, entries, over} = this, rows = this.part("rows"), sample = this.part("sample");
        if (!this.shown || !rows || !sample) return;
        const at = entries.filter(entry => entry.state !== "waiting").length;
        const status = over ? this.message : at ? "Turn " + at + " of " + entries.length :
            "Connecting…";
        if (this.part("status").textContent !== status) lab.write("comparison-status", status);
        this.rows.forEach((row, index) => {
            const fresh = this.fill(sample.firstElementChild.cloneNode(true), row,
                over || row.replay.reported || index + 1 < at);
            const old = rows.children[index];
            if (!old) rows.append(fresh);
            else if (!fresh.isEqualNode(old)) old.replaceWith(fresh);
        });
    }

    fill(place, {number, words, original, replay, state, compared, differs}, known) {
        const {lab, names} = this;
        const put = (root, name, text) => {
            const part = root.querySelector('[data-part="' + name + '"]');
            part.textContent = text;
            part.hidden = !text;
            return part;
        };
        const side = (name, title, turn, note, agent, tool) => {
            const root = place.querySelector('[data-part="' + name + '"]');
            const agents = labUsed(turn, "agent").map(({id}) => agent(id));
            const tools = labUsed(turn, "tool").map(
                ({id, ok}) => tool(id) + (ok ? "" : ", failed"));
            put(root, "side", title);
            put(root, "agents", !turn.timing ? "" : agents.length ? "Agents: " +
                agents.join(" → ") : turn.timing.mode === "speech" ?
                "The voice model answered itself." : "Agents: none");
            put(root, "tools", turn.timing ? "Tools: " + (tools.join(" · ") || "none") : "");
            put(root, "answers", "").append(...turn.answers.flatMap(answer =>
                [...answer.querySelectorAll("[data-speaker]")].map(said => said.cloneNode(true))));
            root.querySelector('[data-part="answers"]').hidden = !turn.answers.length;
            put(root, "note", note || (turn.answers.length ? "" : "No answer."));
        };
        place.ariaLabel = put(place, "number", "Turn " + number).textContent;
        put(place, "differs", differs.length ? "Other " + differs.join(" and ") : "");
        put(place, "words", words);
        side("original", "Original · " + this.replay.original + ", " +
            (lab.mode === "speech" ? "voice" : "text"), original,
            original.failed ? LAB_PLACES.failed : "", id => lab.label(id), id => lab.tool(id));
        side("replay", "Replay · " + this.replay.name + ", text", replay, LAB_PLACES[state],
            id => names.agents.get(id) || "Agent", id => names.tools.get(id) || "Tool");
        put(place, "uncompared", known && !compared && ["answered", "failed"].includes(state) ?
            "Agents and tools weren't compared." : "");
        return place;
    }
}
"""
