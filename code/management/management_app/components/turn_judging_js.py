"""Browser-only link between the Test Lab conversation and the judges of its turns."""

TURN_JUDGING_CODE = r"""
const labText = article => article.querySelector("[data-speaker]").innerText.trim();

// Only an answer that has come to its end can be judged.
const labAnswered = turn => !!turn && !turn.failed && !turn.timing?.interrupted &&
    turn.answers.length > 0 && turn.answers.every(answer => {
        const body = answer.querySelector("[data-speaker]");
        return !!(body?.dataset.complete || body?.dataset.formatted) && !!labText(answer);
    });

// Number 0 says that the page shows no turn any more, also after it was left.
const tellTurn = (engine, turn) => {
    const shown = [turn?.number ?? 0, labAnswered(turn)], told = shown.join();
    if (told === (engine.toldTurn ?? "0,false")) return;
    engine.toldTurn = told;
    engine.events.turn?.(...shown);
};

// The conversation leaves the browser only here, after a click. The greeting is no turn.
const labTranscript = (engine, last) => {
    const {turns} = engine.turns;
    const answers = [...engine.element("messages").querySelectorAll(
        'article[data-turn="assistant"]')];
    const greeting = answers.filter(answer => !turns.some(turn => turn.answers.includes(answer)));
    return [greeting.map(labText), ...turns.slice(0, last).map(turn =>
        [turn.messages.map(labText).join(" "), ...turn.answers.map(labText)])];
};

const judgeTurn = (engine, target, judge) => {
    const row = target.closest?.("[data-judge]");
    const control = target.closest?.("#test-judge-turn, [data-judge] button");
    const number = Number(control?.closest("section").dataset.turn);
    const turn = engine.turns.turns[number - 1];
    if (!turn || control.ariaDisabled === "true") return;
    judge?.(number, row?.dataset.judge ?? "", labTranscript(engine, number),
        JSON.stringify(turn.timing ?? null));
    // Retry disappears, so the focus goes to its row.
    row?.focus();
};
"""
