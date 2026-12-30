"""Browser-only volume of a Test Lab voice test: Allegro gets quieter when the caller starts."""

LAB_VOLUME_CODE = r"""
// The lower volume, as a share of the full one.
const LAB_QUIET_SHARE = 0.2;
// How loud a 20 ms piece of the microphone is while the caller speaks, of 1. It is higher than
// for "Hearing you", because Allegro's own echo must stay below it.
const LAB_QUIET_CALLER_LEVEL = 0.1;
// After this time without sound the caller or Allegro has stopped speaking.
const LAB_QUIET_PAUSE_MS = 600;
// A longer sound isn't an interruption, for example a television.
const LAB_QUIET_LIMIT_MS = 5000;
// How fast the volume changes: 95 % of the way takes three times as long.
const LAB_QUIET_DOWN_S = 0.01;
const LAB_QUIET_UP_S = 0.15;

// The page doesn't wait for the voice model. All of Allegro's sound is still played, so nothing
// is lost if it goes on. Nothing about it is sent or kept.
class LabVolume {
    constructor() { this.clear(); }

    clear() {
        this.step?.disconnect();
        this.context = this.step = null;
        this.levels = [];
        this.callerAt = this.voiceAt = this.loweredAt = null;
    }

    // Its own volume step, so that Mute replies and this one can't undo each other.
    speaker(context) {
        this.clear();
        this.context = context;
        this.step = context.createGain();
        this.step.connect(context.destination);
        return this.step;
    }

    // The shared engine names the microphone Active, Muted or Off, and Off at every end.
    capture(value) {
        if (value === "Off") {
            this.clear();
            return;
        }
        // While the microphone is off, nobody can interrupt.
        this.levels = [];
        this.callerAt = null;
        this.update();
    }

    level(peak) {
        this.update();
        this.levels = [...this.levels.slice(-4), peak];
        if (peak < LAB_QUIET_CALLER_LEVEL) return;
        if (this.callerAt === null) {
            // One knock isn't speech.
            if (this.levels.filter(level => level >= LAB_QUIET_CALLER_LEVEL).length < 3) return;
            // Only the start counts. Who already spoke when Allegro began isn't interrupting.
            if (this.voiceAt !== null) {
                this.loweredAt = performance.now();
                this.change(LAB_QUIET_SHARE, LAB_QUIET_DOWN_S);
            }
        }
        this.callerAt = performance.now();
    }

    // The page has finished playing sound of the voice.
    voice() {
        this.update();
        this.voiceAt = performance.now();
    }

    // The service dropped the sound that was waiting, for example at a handover.
    dropped() {
        this.voiceAt = null;
        this.update();
    }

    // Runs at each piece of the microphone and of the voice, so it needs no timer.
    update() {
        const now = performance.now();
        const over = (since, time) => since !== null && now - since >= time;
        if (over(this.callerAt, LAB_QUIET_PAUSE_MS)) this.callerAt = null;
        if (over(this.voiceAt, LAB_QUIET_PAUSE_MS)) this.voiceAt = null;
        if (this.loweredAt === null) return;
        // Nobody hears the change while Allegro is silent, and its next answer starts loud.
        const silent = this.voiceAt === null;
        if (silent || this.callerAt === null || over(this.loweredAt, LAB_QUIET_LIMIT_MS)) {
            this.loweredAt = null;
            this.change(1, silent ? LAB_QUIET_DOWN_S : LAB_QUIET_UP_S);
        }
    }

    // It starts at the present volume, so there is no click, also in the middle of a change.
    change(share, seconds) {
        this.step.gain.setTargetAtTime(share, this.context.currentTime, seconds);
    }
}
"""
