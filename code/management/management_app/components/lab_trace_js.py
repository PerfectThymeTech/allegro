"""Browser-only Trace tab of the Test Lab: one turn, step by step."""

from json import dumps

# The order is also the order of the sample rows in `lab_trace.py`.
STEPS = {
    "received": "Received",
    "delegated": "Handed to the agents",
    "end_of_turn": "End of turn",
    "agents": "Agents",
    "agent": "Agent",
    "tool": "Tool",
    "speech_starts": "Speech starts",
    "reply": "Reply",
}
SPLIT = ("end_of_turn", "agents", "speech_starts")

TRACE_CODE = (
    f"const LAB_STEPS = {dumps(STEPS)}, LAB_SPLIT = {dumps(SPLIT)};"
    + r"""
class LabTrace {
    // Without a selected turn, the tab follows the last one.
    selected = null;

    constructor(engine) { this.engine = engine; }

    part(name) { return this.engine.element("trace-" + name); }

    // A turn that hasn't ended doesn't replace the one before it.
    update() { this.show(this.selected ?? this.engine.turns.last()); }

    select(turn) {
        this.selected = turn;
        this.engine.turns.mark(turn);
        this.update();
    }

    open(turn) {
        this.select(turn);
        this.part("open")?.click();
    }

    // The button disappears, so the focus goes to what replaced the turn.
    follow() {
        this.select(null);
        this.part("title").focus();
    }

    show(turn) {
        tellTurn(this.engine, turn);
        tellConversation(this.engine);
        const root = this.part("turn");
        if (!root) return;
        const timing = turn?.timing;
        root.hidden = !turn;
        this.part("last").hidden = !this.selected;
        this.part("last").onclick = () => this.follow();
        this.part("empty").hidden = !!turn;
        this.part("missing").hidden = !!timing;
        this.part("text").hidden = timing?.mode !== "text";
        this.part("voice").hidden = timing?.mode !== "speech";
        this.part("title").textContent = turn ? "Turn " + turn.number : "Turn";
        this.part("timing").replaceChildren(...(timing ? this.parts(timing) : []));
    }

    parts(timing) {
        const {mode, phases, limits, delegated, interrupted, truncated} = timing;
        const voice = mode === "speech" && !interrupted;
        const agents = phases.filter(phase => phase.kind === "agent")
            .map(phase => this.engine.label(phase.id));
        const parts = [];
        if (agents.length) parts.push(this.line("Agents: " + agents.join(" → ")));
        if (voice && !delegated) parts.push(this.line("The voice model answered itself."));
        parts.push(this.steps(timing));
        if (truncated) parts.push(this.line("Some steps aren't shown."));
        if (delegated) {
            const {usedMs, allowedMs, usedSteps, allowedSteps} = limits;
            const allowed = allowedMs % 1000 ? labSeconds(allowedMs) : allowedMs / 1000 + " s";
            parts.push(
                this.limit("Time used " + labSeconds(usedMs) + " of " + allowed,
                    usedMs, allowedMs),
                this.limit("Model steps used " + usedSteps + " of " + allowedSteps,
                    usedSteps, allowedSteps));
        }
        if (voice) parts.push(this.split(timing));
        return parts;
    }

    // The page's charts are the pattern: only text, order and widths change here.
    sample(index) { return this.part("samples").children[index].cloneNode(true); }

    line(text) {
        const line = document.createElement("p");
        line.textContent = text;
        return line;
    }

    total({estimated, totalMs}) { return (estimated ? " about " : " ") + totalMs + " ms"; }

    name({kind, id, ok}) {
        if (kind === "agent") return this.engine.label(id);
        if (kind === "tool") return "Substep: " + this.engine.tool(id) + (ok ? "" : ", failed");
        return LAB_STEPS[kind];
    }

    steps(timing) {
        const {phases, totalMs, interrupted} = timing;
        const chart = this.sample(0), list = chart.querySelector("ol"), rows = [...list.children];
        const kinds = Object.keys(LAB_STEPS);
        const end = totalMs ?? Math.max(...phases.map(phase => phase.startMs + phase.durationMs));
        const share = ms => (end ? ms / end * 100 : 0) + "%";
        list.replaceChildren(...phases.map(phase => {
            const row = rows[kinds.indexOf(phase.kind)].cloneNode(true);
            const [text, track] = row.children;
            text.textContent = this.name(phase) + " " + phase.durationMs + " ms · start " +
                phase.startMs + " ms";
            Object.assign(track.firstElementChild.style,
                {left: share(phase.startMs), width: share(phase.durationMs)});
            return row;
        }));
        chart.lastElementChild.textContent =
            interrupted ? "Interrupted" : "Total" + this.total(timing);
        return chart;
    }

    limit(text, used, allowed) {
        const meter = this.sample(2), [label, track] = meter.children;
        label.textContent = text;
        track.firstElementChild.firstElementChild.style.width =
            (allowed ? Math.min(100, used / allowed * 100) : 100) + "%";
        // A block of its own, so the two limits are read one after the other.
        const row = document.createElement("div");
        row.append(meter);
        return row;
    }

    split(timing) {
        const chart = this.sample(1), [total, bar, list] = chart.children;
        const parts = [...bar.children], entries = [...list.children];
        total.textContent = "Time to first audio" + this.total(timing);
        LAB_SPLIT.forEach((kind, index) => {
            const phase = timing.phases.find(other => other.kind === kind);
            if (phase) entries[index].lastChild.textContent = this.name(phase) + " " +
                phase.durationMs + " ms";
            else entries[index].remove();
            if (phase?.durationMs) parts[index].style.flexGrow = phase.durationMs;
            else parts[index].remove();
        });
        return chart;
    }
}
"""
)
