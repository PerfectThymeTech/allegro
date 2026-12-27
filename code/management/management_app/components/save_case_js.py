"""Browser-only reading of the Test Lab conversation for the dialog that saves a test case."""

SAVE_CASE_CODE = r"""
// The caller's words, one text for each turn, and who answered last. Replies stay in the browser.
const labCase = engine => {
    const {turns} = engine.turns;
    const answers = engine.element("messages")?.querySelectorAll('article[data-turn="assistant"]');
    // A greeting can come after the caller's first words. Only an answer has an ID or timing.
    const agent = turns.some(turn => turn.reply || turn.reported) &&
        answers?.[answers.length - 1]?.label;
    return {
        turns: turns.map(turn => turn.messages.map(
            message => message.querySelector("[data-speaker]").textContent).join(" ")),
        agent: !agent || agent === "Agent" ? "" : agent
    };
};

// The button is on the page only for editors, and off while there is nothing to save.
const updateSaveCase = engine => {
    const button = engine.element("save-case");
    if (!button) return;
    const empty = !engine.turns.turns.length;
    button.disabled = empty;
    button.ariaDisabled = String(empty);
    button.tabIndex = empty ? -1 : 0;
    const reason = engine.element("save-case-reason");
    reason.hidden = !empty;
    if (empty) button.setAttribute("aria-describedby", reason.id);
    else button.removeAttribute("aria-describedby");
};
"""
