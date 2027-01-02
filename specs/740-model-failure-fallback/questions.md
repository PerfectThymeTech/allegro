---
feature: 740-model-failure-fallback
gate: analyze
round: 3
status: answered
---

# Answered question: approval

Answered by marvinbuss: [`approve`](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8307815388),
with one change to Q19. The documents have exactly this change.

The documents are checked. The agent starts to implement only after a person approves. Answer from any
device:

- **On the pull request**, add one comment: `@copilot approve`.
- To change something, comment `@copilot Q25: B` and say what, or name a decision to overturn.
- **In a live agent session**, answer in chat.

It refers to the [spec](https://github.com/PerfectThymeTech/allegro/blob/fb6cf59930aa9c0e4a31171323994f1c3cf779a2/specs/740-model-failure-fallback/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/fb6cf59930aa9c0e4a31171323994f1c3cf779a2/specs/740-model-failure-fallback/plan.md) and [tasks](https://github.com/PerfectThymeTech/allegro/blob/fb6cf59930aa9c0e4a31171323994f1c3cf779a2/specs/740-model-failure-fallback/tasks.md) at commit `fb6cf59930aa9c0e4a31171323994f1c3cf779a2`.
Earlier answers and decisions are in the [ledger](gates.md).

## Q25: Implementation approval

**Question:** Do you approve the spec, plan, and tasks for implementation? Approving also confirms these agent decisions. Q16: one failure is one voice start that did not work, or one text request without an answer within its limit (a break or a fault of the store says little about the model). Q17: a broken model is tried last, not never (a conversation should not end while one model might work). Q18: a call keeps the text model it started with, and each message of a text conversation picks anew (each message is a start of its own). Q19: a call that ends because of the text models has no spoken goodbye (no model could write it, and the platform speaks to the caller). Q24: if a call ends before it is ready, Test Lab still shows the sentence, and a simulated call waits and tries again as today (without this, Test Lab would only say that it is unavailable, and the simulated call would fail for good). Visual: Test Lab shows the sentence as a row of the conversation, where it already says why a test ended (no new element is needed).

Why it matters: implementation starts automatically once you approve. The limit is 600 new lines of
product code, and about 540 are expected. That is an estimate; the files of the trial add up to at most
667. The lines are counted after each task, and the work stops before a task that would pass 600.

Until PerfectThymeTech/allegro#763 is done, nobody can cause a failure in `int` on purpose. Automated
tests show those cases.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |
