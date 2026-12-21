"""Browser-only Test Lab bindings around the shipped engine, in the local fixture."""

# Reflex emits child component code before its parent's engine declaration.
LAB_CODE = r"""
const createLabEngine = events => new class CallerLabEngine extends CallerTestEngine {
    canWrite() {
        return !this.detached && (!this.snapshot.status ||
            (!this.terminal && this.mode === "text" && this.snapshot.status === "ready"));
    }

    updateComposer() {
        const input = this.element("text");
        const send = this.element("send-action")?.querySelector("button");
        if (!input || !send) return;
        input.readOnly = !this.canWrite();
        const text = input.value.trim();
        send.disabled = input.readOnly || !text || new TextEncoder().encode(text).length > 4096;
        send.ariaDisabled = String(send.disabled);
        send.tabIndex = send.disabled ? -1 : 0;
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
        if (!this.snapshot.status) {
            this.firstSend = text;
            void this.start("text");
        } else {
            this.submit(text);
            this.updateComposer();
        }
    }

    write(name, value) {
        // The authorized snapshot has identifiers but no display names.
        if (!["status", "agent", "revision", "community"].includes(name)) super.write(name, value);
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
        if (status === "ready" && this.admittedAt == null) {
            this.admittedAt = performance.now();
            if (session) session.hidden = false;
            const tick = () => this.write("elapsed", this.elapsed());
            tick();
            this.elapsedTimer = setInterval(tick, 1000);
        } else if (this.terminal) {
            clearInterval(this.elapsedTimer);
        }
    }

    purge() {
        super.purge();
        clearInterval(this.elapsedTimer);
        this.admittedAt = null;
        this.element("completion")?.replaceChildren();
        const session = this.element("session");
        if (session) session.hidden = true;
        this.write("elapsed", "");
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
        render(thread);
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
        const channel = node("span", "Text");
        channel.className = "allegro-chip allegro-chip-sm allegro-family-text";
        meta.append(node("strong", caller ? "You" : "Allegro"), channel,
            node("time", this.elapsed()));
        if (!caller) meta.append(node("span", "· Agent"));
        // Keep the engine's bounded content node as the stream and formatting target.
        body.firstChild.deleteData(0, caller ? "You: ".length : "Agent: ".length);
        body.replaceWith(turn);
        bubble.append(meta, body);
        turn.append(avatar, bubble);
    }

    announce(body) {
        if (body.dataset.complete) return;
        body.dataset.complete = "true";
        const line = document.createElement("span");
        const label = body.dataset.speaker === "user" ? "You" : "Allegro";
        line.textContent = label + ": " + body.textContent;
        this.element("completion")?.replaceChildren(line);
    }

    append(speaker, text, identifier = null) {
        this.renderThread(thread => {
            super.append(speaker, text, identifier);
            const body = identifier ? this.reply.get(identifier) : thread.lastElementChild;
            if (body.parentElement === thread) this.bubble(body, speaker);
            if (speaker === "user") this.announce(body);
        });
    }

    message(raw, epoch) {
        super.message(raw, epoch);
        // Only validated text.completed events enter the two-entry formatting cache.
        for (const body of this.completed.values()) this.announce(body);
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

    report(status, code, cleanupStatus) {
        super.report(status, code, cleanupStatus);
        const labels = {starting: "Connecting…", ready: "Live", stopping: "Stopping…",
            cleanup_pending: "Cleanup pending", ended: code === "stopped" ? "Ended" : "Failed"};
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
        this.firstSend = null;
        this.stop();
        this.purge();
        this.updateComposer();
    }
}(events);

function CallerLabAudio({authorized, onBegin, onControl}) {
    const callbacks = useRef({onBegin, onControl});
    callbacks.current = {onBegin, onControl};
    useEffect(() => {
        if (!authorized) return;
        const engine = createLabEngine({
            begin: mode => callbacks.current.onBegin?.(mode),
            control: encoded => callbacks.current.onControl?.(encoded)
        });
        const listeners = new AbortController(), options = {signal: listeners.signal};
        const input = engine.element("text");
        const action = engine.element("send-action");
        engine.updateComposer();
        input.addEventListener("input", () => engine.updateComposer(), options);
        input.addEventListener("keydown", event => {
            if (event.key !== "Enter" || event.shiftKey || event.isComposing ||
                event.keyCode === 229) return;
            event.preventDefault();
            if (!event.repeat) engine.sendDraft();
        }, options);
        action.addEventListener("pointerdown", event => event.preventDefault(), options);
        action.querySelector("button").addEventListener("click", () => engine.sendDraft(), options);
        document.addEventListener("visibilitychange", () => {
            if (document.visibilityState !== "visible") engine.leave();
        }, options);
        window.addEventListener("pagehide", () => engine.leave(), options);
        window.addEventListener("beforeunload", () => engine.leave(), options);
        return () => {
            listeners.abort();
            engine.firstSend = null;
            engine.purge();
            engine.dispose();
        };
    }, [authorized]);
    return null;
}
"""
