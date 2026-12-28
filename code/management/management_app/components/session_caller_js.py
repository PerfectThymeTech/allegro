"""Browser-only link between the Test Lab conversation and the caller that is made from it."""

SESSION_CALLER_CODE = r"""
// The state gets only a yes or no, also a no when the conversation is gone or the page was left.
const tellConversation = engine => {
    const answered = engine.turns.turns.some(labAnswered);
    if (answered === (engine.toldAnswered ?? false)) return;
    engine.toldAnswered = answered;
    engine.events.conversation?.(answered);
};

const writeCaller = (engine, target, write) => {
    if (!target.closest?.("#test-write-caller, #test-write-again")) return;
    const button = document.getElementById("test-write-caller");
    if (button.ariaDisabled === "true") return;
    write?.(labTranscript(engine, engine.turns.turns.length));
    // Try again disappears, so the focus goes to the button that stays.
    button.focus();
};
"""
