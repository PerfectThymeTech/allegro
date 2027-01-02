"""Browser-only bindings of the Console v2 Test Lab page around the shared audio engine."""

from management_app.components.lab_cue_js import LAB_CUE_CODE
from management_app.components.lab_replay_js import REPLAY_CODE
from management_app.components.lab_status_js import LAB_STATUS_CODE
from management_app.components.lab_trace_js import TRACE_CODE
from management_app.components.lab_turns_js import TURNS_CODE
from management_app.components.lab_volume_js import LAB_VOLUME_CODE
from management_app.components.save_case_js import SAVE_CASE_CODE
from management_app.components.session_caller_js import SESSION_CALLER_CODE
from management_app.components.turn_judging_js import TURN_JUDGING_CODE

# Reflex emits child component code before its parent's engine declaration.
LAB_CODE = (
    TURNS_CODE
    + TRACE_CODE
    + SAVE_CASE_CODE
    + TURN_JUDGING_CODE
    + SESSION_CALLER_CODE
    + REPLAY_CODE
    + LAB_STATUS_CODE
    + LAB_CUE_CODE
    + LAB_VOLUME_CODE
    + r"""
// Peaks from here on are sound, as in the runtime (`AUDIBLE_PEAK`). The rest is silence.
const LAB_AUDIBLE = 256 / 32768;

const createLabBudget = (status, volume) => new class extends CallerAudioBudget {
    peaks = {user: [], assistant: []};

    measure(speaker, pcm) {
        const samples = new DataView(pcm), bars = this.peaks[speaker];
        let peak = 0;
        for (let i = 0; i < samples.byteLength; i += 2)
            peak = Math.max(peak, Math.abs(samples.getInt16(i, true)));
        if (bars.length === 120) {
            for (let i = 0; i < 60; i++) bars[i] = Math.max(bars[2*i], bars[2*i + 1]);
            bars.length = 60;
        }
        bars.push(peak / 32768);
        return peak / 32768;
    }

    reset(generation) {
        super.reset(generation);
        this.audible = new Set();
        volume.dropped();
    }

    clear() {
        super.clear();
        this.audible.clear();
    }

    capture(pcm, generation, captureEpoch) {
        const frame = super.capture(pcm, generation, captureEpoch);
        if (frame) {
            const peak = this.measure("user", pcm);
            status.level(peak);
            volume.level(peak);
        }
        return frame;
    }

    receive(raw) {
        const frame = super.receive(raw);
        if (frame && this.measure("assistant", frame.pcm) >= LAB_AUDIBLE) {
            this.audible.add(frame.sequence);
            volume.arrives();
        }
        return frame;
    }

    // Milliseconds of silence in front of the next waiting sound, or null without one.
    silence() {
        if (!this.audible.size) return null;
        const next = Math.min(...this.audible);
        let bytes = 0;
        for (const [sequence, size] of this.output) if (sequence < next) bytes += size;
        return bytes / 48;
    }

    played(sequence, generation) {
        const known = super.played(sequence, generation);
        const heard = known ? [...this.audible].filter(number => number <= sequence) : [];
        for (const number of heard) this.audible.delete(number);
        if (heard.length) {
            status.voice();
            volume.voice();
        }
        if (known) volume.next(this.silence());
        return known;
    }
}();

// Display names come only from data the caller is already authorized to see,
// pinned to one revision. Without a name, the label stays neutral.
const labNames = authorized => {
    const revision = typeof authorized?.revisionId === "string" ? authorized.revisionId : null;
    const known = named => {
        const names = new Map();
        if (revision && named && typeof named === "object" && !Array.isArray(named))
            for (const [id, value] of Object.entries(named)) {
                const name = typeof value === "string" ? value.trim() : "";
                const length = [...name].length;
                if (length && length <= 128 && name !== id && name !== revision &&
                    !/[\p{C}\p{Zl}\p{Zp}]/u.test(name)) names.set(id, name);
            }
        return names;
    };
    return {revision, agents: known(authorized?.agents), tools: known(authorized?.tools)};
};

const UNTESTED = "The chosen revision couldn't be tested, and the live revision " +
    "wasn't used instead.";
const SWITCHED = "Switched to text, same conversation";

const createLabEngine = (events, authorized = null) =>
    new class CallerLabEngine extends CallerTestEngine {
    voiceStatus = new LabStatus(this);
    cue = new LabCue(this);
    volume = new LabVolume();
    budget = createLabBudget(this.voiceStatus, this.volume);
    attribution = labNames(authorized);
    turns = new LabTurns(this);
    trace = new LabTrace(this);
    comparison = new LabComparison(this);
    // An open try to switch to text, and the call that text goes on with.
    switching = false;
    continues = null;

    // The session behind a comparison stays as it is, so nothing starts or writes.
    canStart() {
        return !this.comparison.holds && !this.detached && !this.departed && this.terminal &&
            !this.continues && (!this.snapshot.status ||
                (!this.snapshot.sessionId && this.snapshot.cleanupStatus === "complete"));
    }

    canWrite() {
        return (this.canStart() && !this.awaitingMic) || (!this.comparison.holds &&
            !this.detached && !this.terminal && this.mode === "text" &&
            this.snapshot.status === "ready");
    }

    canChoose() {
        return !this.comparison.holds && !this.detached && !this.departed && (
            this.snapshot.status === "ready" ||
            this.canStart() || this.snapshot.cleanupStatus === "complete");
    }

    async startFresh(mode) {
        this.continues = null;
        this.purge();
        this.resetRecording();
        this.snapshot = {};
        this.write("error", "");
        this.write("error-hint", "");
        if (mode === "text") {
            void this.start("text");
            this.element("text").focus();
            return;
        }
        // Cleanup can outlive the confirmation gesture. Never open the mic
        // from a socket callback or carry consent forward to the next test.
        this.awaitingMic = true;
        this.showSession("idle", "Press the mic to start Voice.");
        await this.refreshRecording();
        if (this.awaitingMic) this.element("voice-action")?.focus();
    }

    updateComposer() {
        this.comparison.offer();
        const input = this.element("text");
        const send = this.element("send-action")?.querySelector("button");
        if (!input || !send) return;
        input.readOnly = !this.canWrite();
        // After the end the field is off. In a hidden tab that waits until the person is back,
        // because only then New session can take the focus.
        const over = input.readOnly && !this.departed && !this.continues &&
            this.snapshot.status === "ended" &&
            this.snapshot.cleanupStatus === "complete";
        const leaves = over && document.activeElement === input;
        input.dataset.usual ??= input.placeholder;
        input.placeholder = over ? "This session ended. Start a new session." : input.dataset.usual;
        input.disabled = over;
        const text = input.value.trim();
        send.disabled = input.readOnly || !text || new TextEncoder().encode(text).length > 4096;
        send.ariaDisabled = String(send.disabled);
        send.tabIndex = send.disabled ? -1 : 0;
        const mic = this.element("voice-action");
        const voice = this.mode === "speech" && !this.terminal;
        const live = voice && this.snapshot.status === "ready";
        this.element("end-action").hidden = this.terminal;
        const choose = this.element("new-action").querySelector("button");
        choose.disabled = !this.canChoose();
        choose.ariaDisabled = String(choose.disabled);
        choose.tabIndex = choose.disabled ? -1 : 0;
        if (leaves) choose.focus();
        mic.disabled = this.switching || !live && (!this.canStart() || this.probing);
        const muted = live && this.budget.muted;
        mic.ariaLabel = !live ? "Start voice" :
            muted ? "Unmute the microphone" : "Mute the microphone";
        mic.dataset.microphone = !live ? "" : muted ? "off" : "on";
        this.element("mutes").hidden = !live;
        this.element("mute").disabled = this.switching;
        this.element("mute").ariaPressed = String(live && this.budget.muted);
        this.element("mute-output").ariaPressed = String(live && this.outputMuted);
        this.element("device-menu").disabled = !this.canStart();
        this.element("text-chip").hidden = this.mode === "speech";
        this.element("voice-chip").hidden = this.mode !== "speech";
        this.element("capture").hidden = !voice;
        this.element("text-notice").hidden = voice;
        const change = this.element("switch-action");
        const waits = this.continues && this.terminal && !this.comparison.holds;
        if (!live && !waits && document.activeElement === change) this.element("messages").focus();
        change.hidden = !live && !waits;
        change.ariaDisabled = String(this.switching);
        this.write("switch-label", this.switching ? "Switching…" : "Switch to text");
        this.element("switch-notice").hidden = !live;
    }

    switchAction() {
        if (this.continues) { this.goOn(); return; }
        if (this.switching || this.terminal || this.mode !== "speech" ||
            this.snapshot.status !== "ready") return;
        this.wasMuted = this.budget.muted;
        if (!this.wasMuted) this.mute();
        this.switching = true;
        this.write("error", "");
        try { this.command("switch"); } catch { this.stop("protocol_error"); }
        this.updateComposer();
    }

    switchFailed(mayBeKept) {
        if (!this.switching) return;
        this.switching = false;
        if (!this.wasMuted) this.mute();
        this.write("error", "The switch to text failed, and the call goes on." +
            (mayBeKept ? " Its words may have been kept." : ""));
        this.updateComposer();
    }

    // Text goes on below the call. The call was greeted, so the next answer is a turn.
    goOn() {
        if (!this.terminal || this.detached || this.comparison.holds) return;
        this.snapshot = {};
        this.write("error", "");
        this.write("error-hint", "");
        this.turns.opened = this.keepThread = true;
        void this.start("text");
        this.keepThread = false;
        this.element("text").focus();
    }

    async refreshRecording() {
        if (!this.canStart()) {
            this.resetRecording();
            return;
        }
        this.probing = true;
        this.updateComposer();
        await super.refreshRecording();
        this.probing = false;
        this.updateComposer();
    }

    voiceAction() {
        if (this.switching) return;
        if (this.canStart() && !this.probing) {
            const input = this.element("input-device"), output = this.element("output-device");
            void this.start("speech", input.value, output.disabled ? "" : output.value);
        } else if (this.mode === "speech" && this.snapshot.status === "ready") {
            this.mute();
            this.updateComposer();
        }
    }

    sendDraft() {
        if (!this.canWrite()) return;
        const input = this.element("text"), text = input.value.trim();
        if (!text) return;
        if (new TextEncoder().encode(text).length > 4096) {
            this.write("error", "Message exceeds 4 KiB. Shorten it before sending.");
            return;
        }
        this.write("error", "");
        input.focus();
        if (this.canStart()) {
            this.resetRecording();
            this.firstSend = text;
            void this.start("text");
        } else {
            this.submit(text);
            this.updateComposer();
        }
    }

    write(name, value) {
        // The snapshot has identifiers but no display names.
        if (name === "agent") this.attribute();
        if (name === "capture") {
            this.voiceStatus.capture(value);
            this.volume.capture(value);
        }
        if (!["capture", "status", "agent", "revision", "community"].includes(name))
            super.write(name, value);
    }

    label(agent = this.snapshot.agentId) {
        const {revision, agents} = this.attribution;
        return revision === this.snapshot.revisionId && agents.get(agent) || "Agent";
    }

    tool(id) {
        const {revision, tools} = this.attribution;
        return revision === this.snapshot.revisionId && tools.get(id) || "Tool";
    }

    // Names can arrive after the first reply, and leave with the editor role.
    rename(authorized) {
        this.attribution = labNames(authorized);
        for (const turn of this.element("messages")?.querySelectorAll(
            'article[data-turn="assistant"]') || []) this.title(turn, this.label(turn.agent));
        this.write("agent-label", this.label());
        this.turns.rename();
        this.cue.update();
        // The names of the other version leave with the editor role too.
        if (!this.attribution.agents.size) this.comparison.names = labNames(null);
        this.comparison.render();
        if (!this.attribution.agents.size) this.element("completion")?.replaceChildren();
    }

    // Admission and handover re-evaluate the name. An unfinished reply may
    // span agents, so it falls back to neutral; completed rows keep theirs.
    attribute() {
        this.write("agent-label", this.label());
        for (const turn of this.element("messages")?.querySelectorAll(
            'article[data-turn="assistant"]') || []) {
            const body = turn.querySelector("[data-speaker]");
            if (body && !body.dataset.complete && !body.dataset.formatted &&
                turn.agent !== this.snapshot.agentId) {
                turn.agent = null;
                this.title(turn, "Agent");
            }
        }
    }

    title(turn, label) {
        turn.label = label;
        const meta = turn.querySelector("header");
        meta.firstElementChild.textContent = label;
        meta.querySelector("[data-role]")?.remove();
        if (label === "Agent") return;
        const role = document.createElement("span");
        role.dataset.role = "agent";
        role.textContent = "· Agent";
        meta.append(role);
    }

    elapsed() {
        const seconds = Math.floor((performance.now() - this.admittedAt) / 1000) || 0;
        return [Math.floor(seconds / 60), seconds % 60]
            .map(n => String(n).padStart(2, "0")).join(":");
    }

    showSession(status, label) {
        const dot = this.element("status")?.firstElementChild;
        if (dot && dot.lastChild.textContent !== label) {
            dot.lastChild.textContent = label;
            dot.classList.toggle("allegro-status-live", status === "ready");
        }
        const session = this.element("session");
        if (status === "ready" && (this.admittedAt == null || this.elapsedTimer === null)) {
            this.admittedAt ??= performance.now();
            if (session) session.hidden = false;
            const tick = () => this.write("elapsed", this.elapsed());
            tick();
            this.elapsedTimer = setInterval(tick, 1000);
        } else if (this.terminal && status !== "stopping") {
            clearInterval(this.elapsedTimer);
            this.elapsedTimer = null;
            if (this.admittedAt != null) this.write("elapsed", this.elapsed());
        }
    }

    async start(mode, ...devices) {
        const epoch = this.epoch, running = super.start(mode, ...devices);
        if (mode === "text" && this.epoch !== epoch && !this.terminal && !this.continues)
            this.cue.start(!!this.firstSend);
        await running;
    }

    disposeMedia() {
        super.disposeMedia();
        this.cue.reset();
        this.discardVoice();
        this.pending.clear(); this.reply.clear(); this.queue = [];
        this.completed.clear(); this.replySizes.clear();
        const input = this.element("text");
        if (input) input.value = "";
    }

    purge() {
        // The shared Stop clears the thread. Keep only its bounded DOM while
        // waiting for a normal End receipt; failure or departure always purges.
        if (this.keepThread) return;
        this.behind = false;
        this.discardVoice();
        this.turns.clear();
        updateSaveCase(this);
        super.purge();
        clearInterval(this.elapsedTimer);
        this.admittedAt = null;
        this.element("completion")?.replaceChildren();
        if (this.snapshot.status === "ended" && SERVER_ENDS[this.snapshot.code])
            this.write("error-hint", "");
        const session = this.element("session");
        if (session) session.hidden = true;
        this.write("elapsed", "");
        this.write("agent-label", "Agent");
    }

    // The shared renderer follows every chunk. Restore the reader's anchor instead
    // when they have scrolled back, including formatting changes above that anchor.
    renderThread(render) {
        const thread = this.element("messages");
        if (!thread) return;
        const top = thread.getBoundingClientRect().top;
        const follow = thread.scrollHeight - thread.clientHeight - thread.scrollTop <= 1;
        const anchor = !follow && Array.from(thread.children).find(
            row => row.getBoundingClientRect().bottom > top);
        const before = anchor && anchor.getBoundingClientRect().top;
        this.cue.aside(() => render(thread));
        if (anchor) thread.scrollTop += anchor.getBoundingClientRect().top - before;
        else thread.scrollTop = thread.scrollHeight;
    }

    bubble(body, speaker) {
        const caller = speaker === "user";
        const node = (tag, text) => {
            const element = document.createElement(tag);
            if (text) element.textContent = text;
            return element;
        };
        const turn = node("article"), avatar = node("span", caller ? "You" : "A");
        turn.dataset.turn = speaker;
        avatar.ariaHidden = "true";
        const bubble = node("div"), meta = node("header");
        const voice = this.mode === "speech";
        turn.dataset.channel = voice ? "voice" : "text";
        const channel = node("span", voice ? "Voice" : "Text");
        channel.className = "allegro-chip allegro-chip-sm allegro-family-" +
            (voice ? "voice" : "text");
        meta.append(node("strong", "You"), channel, node("time", this.elapsed()));
        // Keep the engine's bounded content node as the stream and formatting target.
        body.firstChild.deleteData(0, caller ? "You: ".length : "Agent: ".length);
        body.replaceWith(turn);
        bubble.append(meta, body);
        turn.append(avatar, bubble);
        if (caller) return;
        turn.agent = this.snapshot.agentId;
        this.title(turn, this.label());
    }

    announce(body) {
        if (body.dataset.complete) return;
        body.dataset.complete = "true";
        const line = document.createElement("span");
        const label = body.dataset.speaker === "user" ? "You" :
            body.closest("article")?.label || "Agent";
        line.textContent = label + ": " + body.textContent;
        this.element("completion")?.replaceChildren(line);
    }

    clip(turn) {
        const clip = this.element("clip").firstElementChild.cloneNode(true);
        clip.dataset.clip = "true";
        clip.lastElementChild.textContent = ((turn.end - turn.start) / 1000).toFixed(1) + " s";
        const bars = clip.firstElementChild, peaks = this.budget.peaks[turn.speaker];
        if (!peaks.length) bars.remove();
        else {
            const width = peaks.length * 4.5 - 2;
            bars.style.width = width + "px";
            bars.style.gap = `min(2px, ${200 / width}%)`;
            bars.style.gridTemplateColumns = `repeat(${peaks.length}, minmax(0, 1fr))`;
            bars.replaceChildren(...peaks.map(peak => {
                const bar = bars.firstElementChild.cloneNode();
                bar.style.height = peak * 100 + "%";
                return bar;
            }));
            peaks.length = 0;
        }
        turn.body.after(clip);
    }

    closeVoice() {
        const turn = this.openVoice;
        if (!turn) return;
        this.openVoice = this.fragmentRow = this.fragmentSpeaker = null;
        clearTimeout(this.voiceTimer);
        this.renderThread(() => this.clip(turn));
        this.announce(turn.body);
        this.trace.update();
    }

    discardVoice() {
        clearTimeout(this.voiceTimer);
        this.openVoice = this.fragmentRow = this.fragmentSpeaker = null;
        this.budget.peaks.user.length = this.budget.peaks.assistant.length = 0;
    }

    scheduleVoice(turn) {
        const epoch = this.epoch;
        const check = () => {
            if (!this.current(epoch) || this.detached || this.openVoice !== turn) return;
            const remaining = turn.deadline - performance.now();
            if (remaining > 0) this.voiceTimer = setTimeout(check, Math.ceil(remaining));
            else this.closeVoice();
        };
        clearTimeout(this.voiceTimer);
        check();
    }

    append(speaker, text, identifier = null) {
        const voice = this.mode === "speech";
        const now = performance.now();
        if (voice) {
            if (!text.trim()) return;
            if (this.openVoice && (speaker !== this.openVoice.speaker ||
                now >= this.openVoice.deadline)) this.closeVoice();
            // Status rows reset the legacy caption pointer, not the displayed turn.
            if (this.openVoice) {
                this.fragmentRow = this.openVoice.body;
                this.fragmentSpeaker = speaker;
            }
        }
        this.renderThread(thread => {
            super.append(speaker, text, identifier);
            const body = this.fragmentRow ||
                (identifier ? this.reply.get(identifier) : thread.lastElementChild);
            if (body.parentElement === thread) this.bubble(body, speaker);
            if (voice) {
                this.openVoice = {...this.openVoice, speaker, body, deadline: now + 1000};
                if (speaker === "user") this.turns.heard(body.closest("article"));
                else this.turns.spoken(body.closest("article"));
            } else if (speaker === "user") {
                this.announce(body);
                this.turns.asked(body.closest("article"));
            } else this.turns.answered(identifier, body.closest("article"));
        });
        if (speaker === "user") updateSaveCase(this);
        if (voice) return;
        if (speaker === "user") this.cue.sent();
        else if (text) this.cue.spoken();
    }

    message(raw, epoch) {
        if (this.terminal && (this.snapshot.status !== "stopping" ||
            epoch !== this.epoch - 1)) return;
        const previous = this.openVoice;
        super.message(raw, epoch);
        // append receives only speaker and text. Read timing only for an accepted delta.
        if (this.openVoice && this.openVoice !== previous) {
            const {start_ms, end_ms} = JSON.parse(raw);
            const turn = this.openVoice;
            turn.start = Math.min(turn.start ?? start_ms, start_ms);
            turn.end = Math.max(turn.end ?? end_ms, end_ms);
            this.scheduleVoice(turn);
        }
        // Only validated text.completed events enter the two-entry formatting cache.
        for (const body of this.completed.values()) this.announce(body);
        // The shared engine also counts the greeting as the answer to a waiting message.
        if (this.mode === "text" && !this.terminal) {
            const {type, generation} = JSON.parse(raw);
            if (["text.completed", "error"].includes(type) &&
                generation === this.snapshot.generation) {
                this.turns.ended(type === "error");
                this.cue.ended();
            }
            this.cue.follow(this.snapshot.agentId);
        }
        this.comparison.offer();
        this.comparison.render();
    }

    timing(timing) { this.turns.receive(timing); }

    requestStatus(state) { this.voiceStatus.request(state); }

    toolStatus(id, state) { this.cue.tool(id, state); }

    speaker(context) { return this.volume.speaker(context); }

    muteOutput() {
        super.muteOutput();
        this.volume.replies(this.outputMuted);
    }

    // A session that ends behind a comparison stays readable, unless the access is lost.
    stays(code) {
        if (code === "permission_denied") this.comparison.leave();
        this.behind ||= this.comparison.shown;
        return this.behind && code !== "permission_denied";
    }

    format(body, tree) {
        this.renderThread(() => {
            const bubble = body.parentElement;
            super.format(body, tree);
            if (!body.parentElement) bubble.lastElementChild.firstElementChild.remove();
        });
    }

    status(text, prefix) {
        this.renderThread(() => super.status(text, prefix));
    }

    stop(code = "stopped") {
        if (this.terminal) return;
        // Whoever ends the call or leaves it doesn't get text afterwards.
        this.switching = false;
        const stays = this.stays(code);
        this.keepThread = !this.departed && (this.snapshot.sessionId ?
            stays || code === "stopped" : !!this.continues);
        if (this.keepThread) this.closeVoice();
        super.stop(code);
        this.keepThread = false;
    }

    finish(code, cleanupStatus, conversationId = null) {
        const switched = this.switching && !!conversationId;
        this.switching = false;
        // The same version goes on, whatever is chosen on the page by now.
        if (switched)
            this.continues = {id: conversationId, revision: this.revision === ":draft" ?
                this.revision : this.snapshot.revisionId, at: {conversationId,
                agentId: this.snapshot.agentId, communityId: this.snapshot.communityId}};
        else if (this.snapshot.sessionId) this.continues = null;
        // A stop acknowledgment after device loss or expiry confirms cleanup,
        // not success. Keep the initiating failure visible.
        if (this.snapshot.status === "stopping" && this.snapshot.code !== "stopped" &&
            code === "stopped") code = this.snapshot.code;
        this.keepThread = !this.departed && !!this.snapshot.sessionId && (this.stays(code) ||
            (cleanupStatus === "complete" && (code === "stopped" || !!SERVER_ENDS[code])));
        this.keepThread ||= !this.departed && !!this.continues;
        if (this.keepThread) { this.closeVoice(); this.turns.close(); }
        else this.purge();
        const rowsBeforeEnd = this.rowCount;
        super.finish(code, cleanupStatus);
        // The shared renderer skips the reason when the thread has no room for it.
        if (this.keepThread && SERVER_ENDS[code] && this.rowCount === rowsBeforeEnd)
            this.write("error-hint", SERVER_ENDS[code]);
        // A text session is ready before the runtime has read the revision for its greeting.
        if (this.revisionAsked && !this.snapshot.conversationId &&
            code !== "stopped" && code !== "manager_busy")
            this.write("error-hint", UNTESTED + (cleanupStatus === "complete" ? "" :
                " Cleanup not confirmed. Reload before trying again."));
        this.keepThread = false;
        if (this.departed) this.purge();
        if (switched) {
            this.status(SWITCHED, "");
            const line = document.createElement("span");
            line.textContent = SWITCHED;
            this.element("completion").replaceChildren(line);
            if (cleanupStatus === "complete") { this.goOn(); return; }
        }
        if (this.continues)
            this.write("error-hint", "Text didn't start. Choose Switch to text to try again.");
        const replacement = this.replacement;
        this.replacement = null;
        if (replacement && (code === "stopped" || !!SERVER_ENDS[code]) &&
            cleanupStatus === "complete" && this.canChoose()) void this.startFresh(replacement);
    }

    recorded(id) {
        this.events.recorded?.(id);
        return "Recording is on";
    }

    report(status, code, cleanupStatus) {
        super.report(status, code, cleanupStatus);
        this.events.follow?.(status, this.terminal);
        this.awaitingMic = false;
        if (this.terminal) this.element("channel-dialog")?.close();
        const labels = {permission: "Connecting…", starting: "Connecting…",
            ready: "Live", stopping: "Stopping…",
            cleanup_pending: "Cleanup pending",
            ended: code === "stopped" || SERVER_ENDS[code] ? "Ended" : "Failed"};
        if (status === "cleanup_pending")
            this.write("error-hint", "Cleanup not confirmed. Reload before trying again.");
        this.showSession(status, labels[status] || "Failed");
        if (status === "ready" && this.firstSend) {
            const text = this.firstSend;
            this.firstSend = null;
            this.submit(text);
        }
        if (this.terminal) this.firstSend = null;
        this.updateComposer();
    }

    leave() {
        this.departed = true;
        this.continues = null;
        this.comparison.leave();
        this.replacement = null;
        this.awaitingMic = false;
        this.element("channel-dialog")?.close();
        this.firstSend = null;
        this.discardVoice();
        this.stop();
        this.resetRecording();
        this.purge();
        this.updateComposer();
    }
}(events);

function CallerLabAudio({
    authorized, voice, language, revision, restarts, names, savable, replays, replay, blocked,
    onBegin, onControl, onSaveCase, onReplay, onTurn, onJudgeTurn, onConversation, onWriteCaller
}) {
    const callbacks = useRef(), running = useRef(null);
    callbacks.current = {
        onBegin, onControl, onSaveCase, onReplay, onTurn, onJudgeTurn, onConversation,
        onWriteCaller, voice, language, revision
    };
    useEffect(() => {
        if (!authorized) return;
        const engine = createLabEngine({
            begin: mode => callbacks.current.onBegin?.(mode),
            control: encoded => callbacks.current.onControl?.(encoded),
            turn: (...shown) => callbacks.current.onTurn?.(...shown),
            conversation: answered => callbacks.current.onConversation?.(answered),
            voice: () => callbacks.current.voice,
            language: () => callbacks.current.language,
            revision: () => callbacks.current.revision,
            recorded: id => window.__callerRecordings?.accept(id),
            follow: (status, terminal) => window.__callerRecordings?.follow(status, terminal)
        });
        running.current = engine;
        const listeners = new AbortController(), options = {signal: listeners.signal};
        const opened = callerLoadSession();
        const input = engine.element("text");
        const action = engine.element("send-action");
        const choose = engine.element("new-action").querySelector("button");
        const dialog = engine.element("channel-dialog");
        const voice = engine.element("choose-voice");
        choose.addEventListener("click", () => {
            if (!engine.canChoose() || dialog.open) return;
            engine.write("dialog-title", engine.terminal ? "New session" :
                "End this session and start a new one?");
            engine.write("confirm", engine.terminal ? "Start" : "End and start new");
            engine.element("choose-text").checked = true;
            dialog.showModal();
        }, options);
        const cancel = () => { dialog.close(); choose.focus(); };
        dialog.addEventListener("cancel", cancel, options);
        engine.element("cancel").querySelector("button").addEventListener("click", cancel, options);
        engine.element("confirm").addEventListener("click", () => {
            if (!dialog.open || !engine.canChoose()) return;
            const mode = voice.checked ? "speech" : "text";
            dialog.close();
            if (engine.terminal) void engine.startFresh(mode);
            else {
                engine.replacement = mode;
                engine.stop();
                engine.element("messages").focus();
            }
        }, options);
        engine.element("end-action").querySelector("button").addEventListener("click", () => {
            engine.stop();
            engine.element("messages").focus();
        }, options);
        // The button comes and goes with the editor role, so the page listens for it.
        document.addEventListener("click", event => {
            if (!event.target.closest?.("#test-save-case")) return;
            const {turns, agent} = labCase(engine);
            if (turns.length) callbacks.current.onSaveCase?.(turns, agent);
        }, options);
        document.addEventListener("click", event =>
            judgeTurn(engine, event.target, callbacks.current.onJudgeTurn), options);
        document.addEventListener("click", event =>
            writeCaller(engine, event.target, callbacks.current.onWriteCaller), options);
        for (const kind of ["compare", "text"])
            engine.element("replay-" + kind).addEventListener("click", () => {
                engine.element("replay").dataset.asked = kind;
                callbacks.current.onReplay?.(kind, engine.turns.turns.length);
            }, options);
        engine.element("comparison-stop").addEventListener("click", () =>
            engine.comparison.stop(), options);
        engine.element("comparison-back").addEventListener("click", () =>
            engine.comparison.back(), options);
        engine.disclosure = engine.element("record-note").textContent;
        void engine.refreshRecording();
        engine.element("record").addEventListener("click", event => {
            const choice = event.currentTarget;
            if (engine.canStart() && engine.available && !choice.disabled)
                choice.ariaChecked = String(choice.ariaChecked !== "true");
        }, options);
        const mic = engine.element("voice-action");
        mic.addEventListener("click", () => engine.voiceAction(), options);
        engine.element("mute").addEventListener("click", () => engine.voiceAction(), options);
        engine.element("switch-action").addEventListener("click", () =>
            engine.switchAction(), options);
        engine.element("mute-output").addEventListener("click", () => engine.muteOutput(), options);
        const menu = engine.element("device-menu"), devices = engine.element("devices");
        const output = engine.element("output-device");
        output.disabled = typeof window.AudioContext?.prototype?.setSinkId !== "function";
        menu.addEventListener("click", () => {
            if (!engine.canStart()) return;
            devices.showPopover();
            menu.ariaExpanded = "true";
            engine.element("input-device").focus();
            void engine.devices();
        }, options);
        devices.addEventListener("toggle", () => {
            if (!devices.matches(":popover-open")) menu.ariaExpanded = "false";
        }, options);
        devices.addEventListener("keydown", event => {
            if (event.key === "Escape") {
                event.preventDefault();
                devices.hidePopover();
                menu.focus();
            }
        }, options);
        navigator.mediaDevices?.addEventListener("devicechange", () => {
            if (!engine.terminal && engine.mode === "speech") engine.stop("unavailable");
            engine.element("input-device").value = output.value = "";
            engine.write("device-status", "Device changed. Using system default.");
        }, options);
        document.addEventListener("keydown", event => {
            if (event.key !== " " || event.defaultPrevented || event.repeat || event.isComposing ||
                event.ctrlKey || event.altKey || event.metaKey || event.shiftKey || mic.disabled ||
                event.target.isContentEditable || event.target.closest(
                    "input,textarea,button,a,select,summary,audio,video,[role=dialog]," +
                    "[role=button],[role=tab],[role=textbox],[role=combobox],[role=switch]," +
                    "[tabindex]:not([tabindex='-1']):not(#test-messages)"
                ) || document.querySelector("dialog[open],:popover-open,[aria-modal=true]")) return;
            event.preventDefault();
            engine.voiceAction();
        }, options);
        input.addEventListener("input", () => engine.updateComposer(), options);
        input.addEventListener("keydown", event => {
            if (event.key !== "Enter" || event.shiftKey || event.isComposing ||
                event.keyCode === 229) return;
            event.preventDefault();
            if (!event.repeat) engine.sendDraft();
        }, options);
        action.addEventListener("pointerdown", event => event.preventDefault(), options);
        // Sending moves the composer, so a second press can land beside the button, or above the
        // composer in the empty part of the conversation.
        for (const area of [action.parentElement, action.parentElement.parentElement])
            area.addEventListener("pointerdown", event => {
                if (event.target === event.currentTarget) event.preventDefault();
            }, options);
        action.querySelector("button").addEventListener("click", () => engine.sendDraft(), options);
        document.addEventListener("visibilitychange", () => {
            if (document.visibilityState !== "visible") engine.leave();
            else {
                engine.departed = false;
                engine.updateComposer();
                void engine.refreshRecording();
            }
        }, options);
        window.addEventListener("focus", async () => {
            const [owner, session] = await Promise.all([opened, callerLoadSession()]);
            if (!engine.detached && (session?.actor_ref !== owner?.actor_ref ||
                callerSessionStatus(session, "test") !== "allowed")) {
                engine.leave();
                window.location.reload();
            }
        }, options);
        window.addEventListener("pagehide", () => engine.leave(), options);
        window.addEventListener("pageshow", event => {
            if (event.persisted) window.location.reload();
        }, options);
        window.addEventListener("beforeunload", () => engine.leave(), options);
        return () => {
            listeners.abort();
            if (!engine.terminal || engine.comparison.ending) window.__callerTestLeft = true;
            engine.leave();
            engine.dispose();
            engine.comparison.engine?.dispose();
            running.current = null;
        };
    }, [authorized]);
    const known = JSON.stringify(names);
    useEffect(() => { running.current?.rename(JSON.parse(known)); }, [authorized, known]);
    useEffect(() => { if (running.current) updateSaveCase(running.current); },
        [authorized, savable]);
    const refused = JSON.stringify(blocked);
    useEffect(() => {
        const comparison = running.current?.comparison;
        if (!comparison) return;
        comparison.blocked = JSON.parse(refused);
        comparison.offer();
    }, [authorized, refused]);
    useEffect(() => { if (replays) running.current?.comparison.start(replay); }, [replays]);
    // Each confirmed change ends the running session once. Voice then waits for the microphone.
    useEffect(() => {
        const engine = running.current;
        if (!restarts || !engine || engine.terminal) return;
        engine.replacement = engine.mode;
        engine.stop();
        engine.element("messages").focus();
    }, [restarts]);
    return null;
}
"""
)
