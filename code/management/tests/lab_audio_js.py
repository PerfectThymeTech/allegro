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
        if (name !== "status") super.write(name, value);
    }

    report(status, code, cleanupStatus) {
        super.report(status, code, cleanupStatus);
        const labels = {starting: "Connecting…", ready: "Live", stopping: "Stopping…",
            cleanup_pending: "Cleanup pending", ended: code === "stopped" ? "Ended" : "Failed"};
        super.write("status", labels[status] || "Failed");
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
