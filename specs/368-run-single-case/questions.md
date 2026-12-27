---
feature: 368-run-single-case
gate: clarify
round: 1
status: answered
presentation_id: P368-C1
---

# Clarify round 1: answered

Presentation **P368-C1**, for the spec at [`d00c5fb`](https://github.com/PerfectThymeTech/allegro/blob/d00c5fbb3a73a4ddb21fe6d41debc57aaa5ca917/specs/368-run-single-case/spec.md):

```json
{"gate": "clarify", "revision": "commit:d00c5fbb3a73a4ddb21fe6d41debc57aaa5ca917", "presentation_id": "P368-C1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}
```

## Settled

| Question | Answer |
| --- | --- |
| Q1 | A: the same button shows the run that is going on or the last single result, with target and time |
| Q2 | A: "No verdict", with the reason, the conversation and the results of the other judges |

Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), in [this comment](https://github.com/PerfectThymeTech/allegro/pull/471#issuecomment-8133569577). They aren't personal decisions of the maintainer.

## Asked

## Q1: Finding the result again

**Question:** Where does an editor find the result of a single run after closing the dialog? (FR-006)

Why it matters: The issue says that the result isn't lost, but leaves out a list of earlier single runs. So it has to say where the result shows up.

**Recommended:** Option A: the editor looks where they started the run, and no new list or message is needed. The downside: nothing tells them that the run has ended.

| Option | Description |
| --- | --- |
| A | **Run this case** on the same case shows the run that is going on, or the editor's last single result for it, with its target and time. From there they can run it again. If the draft has changed since, the dialog says so |
| B | As A, and the case row also shows "Running", "Passed" or "Failed" for the editor's last single run |
| C | Only a run that is still going on can be opened again. A finished result is stored, but this page doesn't show it |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-006](spec.md).
Scope, premises and consequences: The editor's own single runs of the same version of the dataset. With B, someone could mistake the result in the row for the result of the Quality page.

## Q2: No judge decides

**Question:** What does the dialog say when the conversation ended without an error, but no judge that can block a release applies to the case? (FR-009)

Why it matters: On the Quality page only judges that can block a release decide. Without one, a conversation is neither passed nor failed. The issue names only "Passed", "Failed" and an error.

**Recommended:** Option A: the dialog and the Quality page then never disagree about the same conversation. The downside: such a case gets no clear answer until a judge that can block a release applies to it.

| Option | Description |
| --- | --- |
| A | "No verdict", with the reason, the conversation and the results of the other judges |
| B | The other judges decide: "Failed" if one of them fails, otherwise "Passed". Without any judge it stays "No verdict" |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-009](spec.md).
Scope, premises and consequences: Only the answer in the dialog. The gate and the Quality page stay as they are. With B a case can be "Failed" here and not count on the Quality page.

## Blocked

None.
