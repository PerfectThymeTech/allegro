"""Browser-only cue of a Test Lab text test: what is going on while someone waits."""

LAB_CUE_CODE = r"""
// The cue is worked out from what the page sent and was told. It is never kept.
class LabCue {
    constructor(engine) { this.engine = engine; this.reset(); }

    // Every end of a test comes here, also of one that never became ready.
    reset() {
        clearTimeout(this.timer);
        if (this.announcedAt != null) this.engine.write("voice-announcement", "");
        this.waiting = []; // One entry for each message without an answer.
        this.greeting = this.early = false;
        this.agent = this.announcedAt = null;
        this.turn();
        this.show();
    }

    turn() {
        this.handover = null;
        this.tools = [];
        this.words = false;
    }

    // The first message can be sent before the test is ready. It counts from then on.
    start(message) {
        this.greeting = true;
        if (message) this.sent();
        this.early = message;
        this.update();
    }

    sent() {
        if (this.early) {
            this.early = false;
            return;
        }
        if (!this.waiting.length && !this.greeting) this.turn();
        this.waiting.push({at: performance.now(), announced: false});
        this.update();
    }

    follow(agent) {
        if (agent === this.agent) return;
        // Without a waiting message nobody waits for this agent.
        if (this.agent && this.waiting.length) {
            this.handover = [this.agent, agent];
            this.words = false;
        }
        this.agent = agent;
        this.update();
    }

    tool(id, state) {
        if (state === "started") {
            this.tools.push(id);
            this.words = false;
        } else {
            const index = this.tools.lastIndexOf(id);
            if (index >= 0) this.tools.splice(index, 1);
        }
        this.update();
    }

    spoken() {
        this.words = true;
        this.update();
    }

    // The greeting, then the oldest message, got its whole answer or failed.
    ended() {
        if (this.greeting) this.greeting = false;
        else {
            this.waiting.shift();
            if (this.waiting.length) this.waiting[0].at = performance.now();
        }
        this.turn();
        this.update();
    }

    names() {
        const {engine, agent, handover, tools} = this;
        if (tools.length) return engine.label(agent) + " · " + engine.tool(tools.at(-1));
        return handover ? handover.map(id => engine.label(id)).join(" → ") : "";
    }

    update() {
        clearTimeout(this.timer);
        const now = performance.now(), message = this.waiting[0], next = [];
        const shown = !this.words && (this.greeting || !!message);
        // A screen reader hears this once for each message. Names and seconds change too often.
        if (shown && message && !message.announced) {
            message.announced = true;
            this.announcedAt = now;
            this.engine.write("voice-announcement", "Checking");
        }
        if (this.announcedAt !== null) {
            const left = this.announcedAt + LAB_ANNOUNCED_MS - now;
            if (left > 0) next.push(left);
            else {
                this.announcedAt = null;
                this.engine.write("voice-announcement", "");
            }
        }
        let seconds = "";
        if (shown && message) {
            const time = now - message.at, late = time > LAB_SECONDS_AFTER_MS;
            if (late) seconds = Math.floor(time / 1000) + " s";
            next.push((late ? (Math.floor(time / 1000) + 1) * 1000 :
                LAB_SECONDS_AFTER_MS + 1) - time);
        }
        this.show(shown ? [this.names(), seconds] : null);
        if (next.length)
            this.timer = setTimeout(() => this.update(), Math.ceil(Math.min(...next)));
    }

    show(texts = null) {
        if (!texts) {
            if (this.line) this.engine.renderThread(() => { this.line = null; });
            return;
        }
        if (!this.line) {
            const sample = this.engine.element("cue")?.firstElementChild;
            if (!sample) return;
            const line = sample.cloneNode(true);
            line.dataset.cue = "true";
            this.engine.renderThread(() => { this.line = line; });
            if (!this.line) return;
        }
        texts.forEach((text, index) => {
            const part = this.line.children[index + 1];
            if (part.textContent !== text) part.textContent = text;
        });
    }

    // New rows go in front of the cue. Its dots go on where they were, so they still rest
    // after three rounds.
    aside(render) {
        const line = this.line, times = new Map();
        if (line) for (const move of line.getAnimations({subtree: true}))
            times.set(move.effect.target, move.currentTime);
        line?.remove();
        render();
        if (!this.line) return;
        this.engine.element("messages").append(this.line);
        if (line) for (const move of line.getAnimations({subtree: true})) {
            if (times.has(move.effect.target)) move.currentTime = times.get(move.effect.target);
            else move.finish();
        }
    }
}
"""
