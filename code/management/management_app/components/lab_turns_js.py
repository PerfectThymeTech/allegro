"""Browser-only turns of the Test Lab conversation: their chips and the way to their trace."""

from management_app.targets import VOICE_ANSWER_TARGET_SECONDS

TURNS_CODE = (
    f"const LAB_VOICE_TARGET_MS = {round(VOICE_ANSWER_TARGET_SECONDS * 1000)};"
    + r"""
const labSeconds = ms => (Math.round(ms / 100) / 10).toFixed(1) + " s";

// The page doesn't show numbers that contradict each other.
const labTimingFits = ({mode, phases, totalMs}) => {
    if (totalMs === null) return true;
    if (phases.some(phase => phase.startMs + phase.durationMs > totalMs)) return false;
    if (mode === "text") return phases.some(phase => phase.kind === "reply" &&
        phase.startMs + phase.durationMs === totalMs);
    return phases.filter(phase => ["end_of_turn", "agents", "speech_starts"].includes(phase.kind))
        .reduce((sum, phase) => sum + phase.durationMs, 0) === totalMs;
};

class LabTurns {
    turns = [];
    // The runtime greets first in a text session. Messages wait, and the greeting is no turn.
    opened = false;
    // Timing for a turn that still waits for the ID of its reply.
    early = [];

    constructor(engine) { this.engine = engine; }

    clear() {
        this.turns = [];
        this.opened = false;
        this.early = [];
        this.engine.trace.select(null);
    }

    // The last turn that has timing or can't get it anymore.
    last() { return this.turns.findLast(turn => turn.reported || turn.ended); }

    // Nothing waits for an answer anymore. A stop before the first word brings no ID, but the
    // runtime answers in order.
    close() {
        for (const turn of this.turns) {
            if (!turn.ended && !turn.reply && this.early.length)
                this.report(turn, this.early.shift());
            this.end(turn);
        }
        this.early = [];
        this.engine.trace.update();
    }

    // A text message starts a turn. The runtime answers one message after the other.
    asked(message) {
        this.turns.push({number: this.turns.length + 1, message, messages: [message], answers: []});
    }

    // Voice: the caller's messages in a row are one turn until an answer or an event.
    heard(message) {
        const turn = this.turns.at(-1);
        if (turn && !turn.replied && !turn.reported) {
            if (turn.message !== message) turn.messages.push(message);
            turn.message = message;
            return;
        }
        this.close();
        this.asked(message);
    }

    spoken(answer) {
        const turn = this.turns.at(-1);
        if (!turn) return;
        turn.replied = true;
        if (!turn.answers.includes(answer)) turn.answers.push(answer);
    }

    waiting() { return this.turns.find(turn => !turn.ended); }

    answered(reply, answer) {
        if (!this.opened) return;
        const turn = this.turns.find(other => other.reply === reply) || this.waiting();
        if (!turn) return;
        turn.reply ??= reply;
        if (!turn.answers.includes(answer)) turn.answers.push(answer);
        const timing = this.early.find(other => other.messageId === turn.reply);
        if (timing) {
            this.early = this.early.filter(other => other.messageId !== turn.reply);
            this.report(turn, timing);
        }
    }

    // The greeting, then the oldest message, got its whole reply or failed.
    ended(failed = false) {
        this.early = []; // What matched no reply until now never will.
        if (!this.opened) {
            this.opened = true;
            return;
        }
        const turn = this.waiting();
        if (turn) {
            turn.failed = failed;
            this.end(turn);
        }
        this.engine.trace.update();
    }

    end(turn) {
        turn.ended = true;
        this.place(turn);
    }

    // Text timing can arrive after the reply. Voice timing has no ID and needs an open turn.
    // The first event for a turn counts.
    receive(timing) {
        if (timing.mode !== this.engine.mode) return;
        const turn = timing.mode === "text" ?
            this.turns.find(other => other.reply === timing.messageId) : this.turns.at(-1);
        if (turn) this.report(turn, timing);
        else if (this.turns.some(other => !other.ended && !other.reply)) this.early.push(timing);
    }

    report(turn, timing) {
        if (turn.reported || (timing.mode === "speech" && turn.ended)) return;
        turn.reported = true;
        // Words after the event belong to the next turn.
        if (this.engine.openVoice?.speaker === "user") this.engine.closeVoice();
        if (labTimingFits(timing)) turn.timing = timing;
        this.place(turn);
        this.engine.trace.update();
    }

    answer({mode, estimated, interrupted, totalMs}) {
        if (interrupted) return ["default", "Interrupted"];
        const time = (estimated ? "about " : "") + labSeconds(totalMs);
        if (mode === "text") return ["text", "Reply in " + time];
        return totalMs > LAB_VOICE_TARGET_MS ? ["warn", "Audible " + time + ", above the " +
            labSeconds(LAB_VOICE_TARGET_MS) + " target"] : ["voice", "Audible " + time];
    }

    chips(timing) {
        const {handovers, phases} = timing;
        const chips = handovers.map(({from, to, result}) => {
            const path = this.engine.label(from) + " → " + this.engine.label(to);
            return result === "applied" ? ["agent", path] : ["warn", path + ", refused"];
        });
        for (const {kind, id, durationMs, ok} of phases)
            if (kind === "tool") chips.push([ok ? "tool" : "danger", this.engine.tool(id) + " " +
                labSeconds(durationMs) + (ok ? "" : ", failed")]);
        return [...chips, this.answer(timing)];
    }

    // A turn without timing has no chips, but it can be selected too.
    place(turn) {
        this.engine.renderThread(() => {
            if (!turn.list) turn.message.after(this.row(turn));
            this.fill(turn);
        });
    }

    row(turn) {
        const row = document.createElement("div");
        const samples = this.engine.element("turn-samples");
        turn.list = document.createElement("ul");
        turn.marker = document.createElement("strong");
        turn.button = samples.querySelector("button").cloneNode(true);
        row.dataset.kind = "turn";
        turn.list.role = "list";
        turn.list.ariaLabel = "Turn " + turn.number;
        turn.marker.textContent = "Selected";
        turn.marker.hidden = true;
        turn.button.ariaLabel = "Show trace, turn " + turn.number;
        turn.button.ariaPressed = "false";
        turn.button.onclick = () => this.engine.trace.open(turn);
        row.append(turn.list, turn.marker, turn.button);
        return row;
    }

    mark(selected) {
        for (const turn of this.turns.filter(other => other.button)) {
            turn.button.ariaPressed = String(turn === selected);
            turn.marker.hidden = turn !== selected;
        }
    }

    fill({list, timing}) {
        const samples = this.engine.element("turn-samples");
        list.replaceChildren(...(timing ? this.chips(timing) : []).map(([family, text]) => {
            const item = document.createElement("li");
            const chip = samples.querySelector(".allegro-family-" + family).cloneNode();
            chip.textContent = text;
            item.append(chip);
            return item;
        }));
    }

    // Names can arrive after the chips, and leave with the editor role.
    rename() {
        for (const turn of this.turns) if (turn.list) this.fill(turn);
        this.engine.trace.update();
    }
}
"""
)
