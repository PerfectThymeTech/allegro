---
feature: 721-move-version-stages
gate: analyze
round: 3
status: answered
presentation_id: A721-2
---

# Open questions: analyze round 3

Answer in one pull request comment. To accept every recommendation:
`@copilot A721-2 Q16: yes, Q17: yes, Q18: yes`. To choose yourself, write for example `Q16: B`.
Questions you leave out stay open, and a short answer of up to ten words is fine too.

Your approval of 2027-01-02 holds only if the fresh check finds nothing above MEDIUM. It found four
points that are HIGH, so **the approval isn't recorded and there is no product code.** Two separate
agents did this check: one compared the documents with each other, the other one with the existing code.
I checked each point myself. **These questions aren't the approval.** It comes as a question of its own
once your answers are in the plan and a fresh check finds nothing above MEDIUM.

Read the [spec](https://github.com/PerfectThymeTech/allegro/blob/d818c45c37502af3e4bba3b1c6a4bbb7758edba2/specs/721-move-version-stages/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/d818c45c37502af3e4bba3b1c6a4bbb7758edba2/specs/721-move-version-stages/plan.md), [tasks](https://github.com/PerfectThymeTech/allegro/blob/d818c45c37502af3e4bba3b1c6a4bbb7758edba2/specs/721-move-version-stages/tasks.md) and
[contract](https://github.com/PerfectThymeTech/allegro/blob/d818c45c37502af3e4bba3b1c6a4bbb7758edba2/specs/721-move-version-stages/contracts/move-version.md) at `d818c45c`, with your answers Q11 to Q15.
The round before is in the [version before](https://github.com/PerfectThymeTech/allegro/blob/d818c45c37502af3e4bba3b1c6a4bbb7758edba2/specs/721-move-version-stages/questions.md).

### Analysis scan

```json
{"revision": "commit:d818c45c37502af3e4bba3b1c6a4bbb7758edba2", "pass": 3, "finding_ids": ["K1", "K2", "K3", "K4"]}
```

### Presentation

```json
{"gate": "analyze", "revision": "commit:d818c45c37502af3e4bba3b1c6a4bbb7758edba2", "presentation_id": "A721-2", "ready_ids": ["Q16", "Q17", "Q18"], "prior_ids": ["C721-1", "A721-1"]}
```

## Ready

## Q16: Two runs for the same target

**Question:** May checks for the same target run at the same time, so that only the publishes wait for each other? (K1, HIGH)

Why it matters: the spec says that two runs for one target never run at once. Plan and T005 only make the publish wait. Both can't be right.

**Recommended:** Option A: a run that waits for its approval then doesn't block a check. It is just as safe: if live changed in the meantime, the publish is refused.

| Option | Description |
| --- | --- |
| A | Yes. Publishes for one target run one after the other, in the order they came, and none is dropped. The sentence in the spec says so, and T005 tests it. |
| B | No. The whole run waits. Then an open approval also blocks every check for this target until somebody decides or it expires. |
| Short | Provide a different short answer (10 words) |

Depends on: none. Covers: [K1, HIGH](https://github.com/PerfectThymeTech/allegro/blob/d818c45c37502af3e4bba3b1c6a4bbb7758edba2/specs/721-move-version-stages/spec.md#edge-cases), [spec](https://github.com/PerfectThymeTech/allegro/blob/d818c45c37502af3e4bba3b1c6a4bbb7758edba2/specs/721-move-version-stages/spec.md#edge-cases), [spec](https://github.com/PerfectThymeTech/allegro/blob/d818c45c37502af3e4bba3b1c6a4bbb7758edba2/specs/721-move-version-stages/spec.md#functional-requirements).
Scope, premises and consequences: Only the order of runs. I haven't verified whether GitHub already holds back the next publish while one waits for its approval. To go back in a hurry, reject the waiting one first. No new product line.

## Q17: A stage without stored drafts

**Question:** Should the console refuse to start if the access is on, but Console v2 or its stored drafts are off? (K2, HIGH)

Why it matters: the workflow publishes through a stored draft. Without that it can't work, and no document says what happens then.

**Recommended:** Option A: the required quality check already works like this, and nobody believes that a stage is ready when it isn't.

| Option | Description |
| --- | --- |
| A | Yes. Terraform refuses the combination before that, and the console doesn't start with it. T001 and T006 test both, and contract and runbook name the condition. |
| B | No. The console starts, the access stays closed, and the workflow is refused as for a stage that is off. |
| Short | Provide a different short answer (10 words) |

Depends on: none. Covers: [K2, HIGH](https://github.com/PerfectThymeTech/allegro/blob/d818c45c37502af3e4bba3b1c6a4bbb7758edba2/specs/721-move-version-stages/plan.md#design), [spec](https://github.com/PerfectThymeTech/allegro/blob/d818c45c37502af3e4bba3b1c6a4bbb7758edba2/specs/721-move-version-stages/spec.md#functional-requirements).
Scope, premises and consequences: Only stages with `version_move`. `int` has both, so nothing changes there. With A, going back to the older console means removing `version_move` too. I estimate 15 new lines, about 515 of 580.

## Q18: Two gaps in the documents

**Question:** Should I correct these two gaps before the approval? (K3, K4, HIGH)

Why it matters: with the first one, switching a stage on as described would fail. With the second one, the export could be built so that it refuses every request.

**Recommended:** Option A: both are mistakes in the documents, and the behavior you approved stays.

| Option | Description |
| --- | --- |
| A | Yes, both as listed below. The seven tasks and their order stay. |
| B | Only the first one. |
| Short | Provide a different short answer (10 words) |

- **K3**, plan, T001 and T007: switching on or off changes the reviewed fingerprint of the console's settings. The
  runbook says to calculate it and to record it in the same pull request as the setting, and T001 tests that it changes.
- **K4**, contract and T002: only check and publish need the file, and a test exports without one.

Depends on: none. Covers: [K3, HIGH](https://github.com/PerfectThymeTech/allegro/blob/d818c45c37502af3e4bba3b1c6a4bbb7758edba2/specs/721-move-version-stages/plan.md#impact-rollout-and-recovery), [K4, HIGH](https://github.com/PerfectThymeTech/allegro/blob/d818c45c37502af3e4bba3b1c6a4bbb7758edba2/specs/721-move-version-stages/contracts/move-version.md#routes), [spec](https://github.com/PerfectThymeTech/allegro/blob/d818c45c37502af3e4bba3b1c6a4bbb7758edba2/specs/721-move-version-stages/spec.md#functional-requirements).
Scope, premises and consequences: Only documents and tests. No new product line.

## Blocked

None.

## Settled

None from this check. Q1 to Q5 are answered in [this comment](https://github.com/PerfectThymeTech/allegro/pull/773#issuecomment-8311412561), Q11 to Q15
in [this one](https://github.com/PerfectThymeTech/allegro/pull/773#issuecomment-8312221750). Q6 to Q10 and Q19 to Q21 are agent decisions in the [ledger](gates.md#history).

## Answers

Q16 to Q18: A, by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/773#issuecomment-8312513669), which also approves the design
with these corrections.
