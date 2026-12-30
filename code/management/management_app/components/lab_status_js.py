"""Browser-only status of a Test Lab voice test: what is going on in the call now."""

LAB_STATUS_CODE = r"""
// How loud a 20 ms piece of the microphone is while the caller speaks, of 1. Three of the
// last five have to be, so one knock isn't speech.
const LAB_CALLER_LEVEL = 0.03;
// A pause between two words may last this long.
const LAB_PAUSE_MS = 600;
// The end of a request can come this long before its answer is heard.
const LAB_ANSWER_MS = 1500;
const LAB_SECONDS_AFTER_MS = 3000;
const LAB_ANNOUNCED_MS = 1000;

// The status is worked out from what the page heard, played and was told. It is never kept.
class LabStatus {
    constructor(engine) { this.engine = engine; this.reset(); }

    reset() {
        clearTimeout(this.timer);
        // On, off, or null while no voice test runs.
        this.microphone = null;
        this.levels = [];
        this.callerAt = this.voiceAt = this.requestAt = this.endedAt = this.announcedAt = null;
    }

    // The shared engine names the microphone Active, Muted or Off, and Off at every end.
    capture(value) {
        if (value === "Off") {
            this.reset();
            this.engine.write("voice-status", "");
            this.engine.write("voice-announcement", "");
            const bars = this.engine.element("voice-bars");
            if (bars) {
                delete bars.dataset.bars;
                bars.style.removeProperty("--level");
            }
            return;
        }
        this.microphone = value === "Active";
        this.levels = [];
        this.callerAt = null;
        this.announce(this.microphone ? "Listening" : "Muted");
        this.update();
    }

    level(peak) {
        if (!this.microphone) return;
        this.levels = [...this.levels.slice(-4), peak];
        if (peak >= LAB_CALLER_LEVEL && (this.callerAt !== null ||
            this.levels.filter(level => level >= LAB_CALLER_LEVEL).length >= 3)) {
            this.callerAt = performance.now();
            this.spoken();
        }
        this.update();
    }

    // The page has finished playing sound of the voice.
    voice() {
        if (this.microphone === null) return;
        this.voiceAt = performance.now();
        this.spoken();
        this.update();
    }

    // Only new sound ends the wait for the answer. Sound from before the end of the request
    // doesn't, also while its pause still runs.
    spoken() {
        if (this.endedAt !== null) this.requestAt = this.endedAt = null;
    }

    request(state) {
        if (this.microphone === null) return;
        const now = performance.now();
        if (state === "started") {
            this.requestAt = now;
            this.endedAt = null;
            this.announce("Checking");
        } else if (this.requestAt !== null) this.endedAt = now;
        this.update();
    }

    // Only the changes that matter to a screen reader. The text goes, so nobody reads it later.
    announce(text) {
        this.announcedAt = performance.now();
        this.engine.write("voice-announcement", text);
    }

    // What the bars show, and the text.
    status(now) {
        const muted = this.microphone ? "" : ", muted";
        if (this.voiceAt !== null) return ["speaking", "Speaking" + muted];
        if (this.callerAt !== null) return ["level", "Hearing you"];
        if (this.requestAt !== null) {
            const time = now - this.requestAt;
            return ["checking", "Checking" + (time > LAB_SECONDS_AFTER_MS ?
                " " + Math.floor(time / 1000) + " s" : "") + muted];
        }
        return this.microphone ? ["level", "Listening"] : ["muted", "Muted"];
    }

    update() {
        clearTimeout(this.timer);
        if (this.microphone === null) return;
        const now = performance.now();
        const over = (since, time) => since !== null && now - since >= time;
        if (over(this.callerAt, LAB_PAUSE_MS)) this.callerAt = null;
        if (over(this.voiceAt, LAB_PAUSE_MS)) this.voiceAt = null;
        if (over(this.endedAt, LAB_ANSWER_MS)) this.requestAt = this.endedAt = null;
        if (over(this.announcedAt, LAB_ANNOUNCED_MS)) {
            this.announcedAt = null;
            this.engine.write("voice-announcement", "");
        }
        const [shown, text] = this.status(now), element = this.engine.element("voice-status");
        if (element && element.textContent !== text) element.textContent = text;
        const bars = this.engine.element("voice-bars");
        if (bars) {
            if (bars.dataset.bars !== shown) bars.dataset.bars = shown;
            // The root also shows quiet sound. Without sound the bars are flat.
            const level = Math.min(1, 1.2 * Math.sqrt(Math.max(0, ...this.levels)));
            bars.style.setProperty("--level", (.2 + .8 * level).toFixed(2));
        }
        // The next moment at which something can change without a new sound or event.
        const next = [[this.callerAt, LAB_PAUSE_MS], [this.voiceAt, LAB_PAUSE_MS],
            [this.endedAt, LAB_ANSWER_MS], [this.announcedAt, LAB_ANNOUNCED_MS]]
            .filter(([since]) => since !== null).map(([since, time]) => since + time - now);
        if (this.requestAt !== null) {
            const time = now - this.requestAt;
            next.push((time > LAB_SECONDS_AFTER_MS ? (Math.floor(time / 1000) + 1) * 1000 :
                LAB_SECONDS_AFTER_MS + 1) - time);
        }
        if (next.length)
            this.timer = setTimeout(() => this.update(), Math.ceil(Math.min(...next)));
    }
}
"""
