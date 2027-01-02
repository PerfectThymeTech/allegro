---
feature: 740-model-failure-fallback
gate: analyze
round: 2
status: answered
presentation_id: P757A1
---

# Open questions: analyze round 2

The agent paused because this decision needs a human. Answer it from any device (GitHub web, GitHub
Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for example:
  `@copilot P757A1 Q20: A`.
- **In a live agent session**, answer in chat when the agent asks.

`Q20: yes` or `Q20: recommended` accepts the recommendation. A short answer allows ten words.
The approval to implement is a separate question and comes after this one.

The question refers to the [plan](https://github.com/PerfectThymeTech/allegro/blob/f0e9107a20d0679c47875efb1b71a431d60a9fc9/specs/740-model-failure-fallback/plan.md#size) at `f0e9107`. The answers of clarify round 1 are in
the [spec](spec.md#clarifications). Presentation:

```json
{"gate": "analyze", "revision": "commit:f0e9107a20d0679c47875efb1b71a431d60a9fc9", "presentation_id": "P757A1", "ready_ids": ["Q20"], "prior_ids": ["P757C1"]}
```

### Analysis scan

```json
{"revision": "commit:f0e9107a20d0679c47875efb1b71a431d60a9fc9", "pass": 2, "finding_ids": ["F1"]}
```

## Answer

[@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8307558161): Q20: A. Both parts move to PerfectThymeTech/allegro#763. The limit is now 600 new
lines of product code.

## Ready

## Q20: More lines than the limit

**Question:** The whole feature needs 843 new lines of product code in a trial, and you allowed about 500. Should the notice on Overview and the pretended failures in Test Lab move to an issue of their own? (F1, HIGH)

Why it matters: You named both parts for this pull request and also the limit. They don't fit together, so you decide which one counts.

**Recommended:** Option A: About 560 lines remain. That is still somewhat over 500, but closest to it, and callers and the contact center lose nothing: the other models, the avoidance of a broken model, the orderly end, the log and the alarm stay. Until the second issue is done, nobody can cause a failure in int on purpose; only automated tests show the behavior.

| Option | New lines | Description |
| --- | --- | --- |
| A | about 560 | Move both parts to a new issue. One shared helper can save about 35 lines more, an estimate. |
| B | about 675 | Move only the pretended failures. The notice stays. |
| C | 843 | Keep everything in this pull request. |
| Short | | Your own answer (10 words or fewer) |

With A or B, I correct the spec, the plan and the tasks and check them again. I also write the text of
the new issue, and you open it, because I can't create issues.

Depends on: none. Covers: [all requirements](https://github.com/PerfectThymeTech/allegro/blob/f0e9107a20d0679c47875efb1b71a431d60a9fc9/specs/740-model-failure-fallback/spec.md#functional-requirements);
F1 (HIGH), [Size in the plan](https://github.com/PerfectThymeTech/allegro/blob/f0e9107a20d0679c47875efb1b71a431d60a9fc9/specs/740-model-failure-fallback/plan.md#size), with the lines of each file.
Scope, premises and consequences: The size of this pull request. The numbers of the parts come from
the trial and were sorted by hand. GitHub will show more lines (921 for the whole feature), because it
also counts lines that only moved to the right. Both parts come last in the tasks and don't need each
other.

## Blocked

None.

## Settled

None in this round. Three smaller findings of pass 1 are fixed; the [ledger](gates.md#history) has them as
agent decisions Q21 to Q23. The approval question will list all agent decisions.
