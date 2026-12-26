"""Browser-only turns of the Test Lab conversation: their timing, shown as chips."""

TURNS_CODE = r"""
const labSeconds = ms => (Math.round(ms / 100) / 10).toFixed(1) + " s";

// The page doesn't show numbers that contradict each other.
const labTimingFits = ({phases, totalMs}) => {
    if (totalMs === null) return true;
    const reply = phases.find(phase => phase.kind === "reply");
    return phases.every(phase => phase.startMs + phase.durationMs <= totalMs) &&
        !!reply && reply.startMs + reply.durationMs === totalMs;
};

class LabTurns {
    turns = [];

    constructor(engine) { this.engine = engine; }

    clear() { this.turns = []; }

    // A text message starts a turn. The runtime answers one message after the other.
    asked(message) { this.turns.push({number: this.turns.length + 1, message}); }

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

    // An event can come after its reply. The first one for a turn counts.
    receive(timing) {
        const turn = timing.mode === this.engine.mode &&
            this.turns.find(other => other.reply === timing.messageId);
        if (!turn || turn.reported) return;
        turn.reported = true;
        if (!labTimingFits(timing)) return;
        turn.timing = timing;
        this.engine.renderThread(() => turn.message.after(this.row(turn)));
    }

    chips({handovers, phases, estimated, interrupted, totalMs}) {
        const chips = handovers.map(({result}) => result === "applied" ?
            ["agent", "Agent → Agent"] : ["warn", "Agent → Agent, refused"]);
        for (const {kind, durationMs, ok} of phases)
            if (kind === "tool") chips.push([ok ? "tool" : "danger",
                "Tool " + labSeconds(durationMs) + (ok ? "" : ", failed")]);
        chips.push(interrupted ? ["default", "Interrupted"] :
            ["text", "Reply in " + (estimated ? "about " : "") + labSeconds(totalMs)]);
        return chips;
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
