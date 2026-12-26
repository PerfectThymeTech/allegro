"""Browser-only turns of the Test Lab conversation: their timing, shown as chips."""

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

    constructor(engine) { this.engine = engine; }

    clear() { this.turns = []; }

    // A text message starts a turn. The runtime answers one message after the other.
    asked(message) { this.turns.push({number: this.turns.length + 1, message}); }

    // Voice: the caller's messages in a row are one turn until an answer or an event.
    heard(message) {
        const turn = this.turns.at(-1);
        if (turn && !turn.replied && !turn.reported) turn.message = message;
        else this.asked(message);
    }

    spoken() {
        const turn = this.turns.at(-1);
        if (turn) turn.replied = true;
    }

    waiting() { return this.turns.find(turn => !turn.ended); }

    answered(reply) {
        const turn = this.waiting();
        if (turn && !this.turns.some(other => other.reply === reply)) turn.reply ??= reply;
    }

    // The oldest message got its whole reply, or failed.
    ended() {
        const turn = this.waiting();
        if (turn) turn.ended = true;
    }

    // A text event names its reply and can come after it. A voice event is sent before
    // the words that start the next turn. The first event for a turn counts.
    receive(timing) {
        if (timing.mode !== this.engine.mode) return;
        const turn = timing.mode === "text" ?
            this.turns.find(other => other.reply === timing.messageId) : this.turns.at(-1);
        if (!turn || turn.reported) return;
        turn.reported = true;
        // Words after the event belong to the next turn.
        if (this.engine.openVoice?.speaker === "user") this.engine.closeVoice();
        if (!labTimingFits(timing)) return;
        turn.timing = timing;
        this.engine.renderThread(() => turn.message.after(this.row(turn)));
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
        const chips = handovers.map(({result}) => result === "applied" ?
            ["agent", "Agent → Agent"] : ["warn", "Agent → Agent, refused"]);
        for (const {kind, durationMs, ok} of phases)
            if (kind === "tool") chips.push([ok ? "tool" : "danger",
                "Tool " + labSeconds(durationMs) + (ok ? "" : ", failed")]);
        return [...chips, this.answer(timing)];
    }

    row(turn) {
        const row = document.createElement("div"), list = document.createElement("ul");
        const samples = this.engine.element("turn-samples");
        row.dataset.kind = "turn";
        list.role = "list";
        list.ariaLabel = "Turn " + turn.number;
        for (const [family, text] of this.chips(turn.timing)) {
            const item = document.createElement("li");
            const chip = samples.querySelector(".allegro-family-" + family).cloneNode();
            chip.textContent = text;
            item.append(chip);
            list.append(item);
        }
        row.append(list);
        return row;
    }
}
"""
)
