---
feature: 167-simulated-caller-runs
gate: clarify
round: 1
status: answered
presentation_id: P167-C1
---

# Open questions: clarify round 1

**Answered on 2026-12-27:** Q1: A, Q2: A, Q3: A, in [this comment](https://github.com/PerfectThymeTech/allegro/pull/457#issuecomment-8125723076). Decided by Copilot under the maintainer's [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not as his personal decisions. The answers are in the [spec](spec.md#clarifications).

Three decisions about how a result is counted need a person. Answer in one pull request comment that
starts with `@copilot`, for example:

`@copilot P167-C1 Q1: A, Q2: A, Q3: B`

`Q2: yes` or `Q2: recommended` accepts the recommendation. You can also write a different answer of at
most five words. Questions you leave out stay open. To put off a question with little effect, write
`defer Q3: <reason>`. In a live agent session, answer in chat.

Presentation **P167-C1**, for the spec at
[`3cf8536`](https://github.com/PerfectThymeTech/allegro/blob/3cf853675cbf4ca0351e36c2fa088dac3ddb44d3/specs/167-simulated-caller-runs/spec.md):

```json
{"gate": "clarify", "revision": "commit:3cf853675cbf4ca0351e36c2fa088dac3ddb44d3", "presentation_id": "P167-C1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```

## Ready

## Q1: No judge that can block

**Question:** What should a conversation count as when none of its caller's judges can block a release? (FR-010, FR-013)

Why it matters: This can be common at first. Until #157, only the two rule-based judges can block a release, and **Correct handover** doesn't apply to callers. So only **Tool use** can decide whether a conversation passed. By the wording of the issue, every conversation without it would pass, even if all its other judges failed it.

**Recommended:** Option A: no judge that counts has checked these conversations, so "Passed" would promise too much. The rows of the other judges still show their results.

| Option | Description |
| --- | --- |
| A | No verdict. They are counted separately, and if this is true for all conversations, the run says "No verdict" |
| B | Passed, because no judge objected |
| C | The run can't start until every text caller has such a judge |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-010, FR-013](spec.md#functional-requirements).
Scope, premises and consequences: Runs with simulated callers. Decides what the counts, the callers list and the verdict show. A adds a third verdict to the two in the issue.

## Q2: Errors and the pass rate

**Question:** Should errors lower a judge's pass rate, and with it the verdict? (FR-012, FR-013)

Why it matters: Errors never count as passed. But if the rate leaves them out, a run with 20 errors and 4 good conversations has a rate of 100 % and says "Passed".

**Recommended:** Option A: a run full of errors then says "Failed", and the number of errors beside it shows why. The downside is that in a small run a single error can be enough: 9 of 10 is 90 %, below the usual threshold of 95 %.

| Option | Description |
| --- | --- |
| A | Yes, an error counts as not passed in the rate |
| B | No, the rate covers only scored conversations, and the errors are shown next to the verdict |
| C | No, but a run with any error says "No verdict" |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-011, FR-012, FR-013](spec.md#functional-requirements).
Scope, premises and consequences: Runs with simulated callers. Decides whether a run with errors can say "Passed". Thresholds are 80 to 100 %.

## Q3: Cancelled or stopped runs

**Question:** What should "Latest run" and the callers list show after a run was cancelled or stopped early? (FR-015, FR-016)

Why it matters: What has finished stays, but a partial run says little about all callers. A run also stops by itself when another version goes live.

**Recommended:** Option A: the finished conversations stay visible, and without a verdict nobody takes a partial run for a full one.

| Option | Description |
| --- | --- |
| A | That run, marked "Cancelled" or "Stopped", with its finished results and without "Passed" or "Failed" |
| B | The last run that finished, with a line that a newer one was cancelled or stopped |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-015, FR-016](spec.md#functional-requirements).
Scope, premises and consequences: Runs with simulated callers. Decides which run people see after a cancel. With B, the finished results of a cancelled run stay stored, but the page doesn't show them.

## Blocked

None.

## Settled

None.
