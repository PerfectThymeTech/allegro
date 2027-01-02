---
feature: 762-slow-database-calls
gate: analyze
round: 2
status: open
presentation_id: P762-2
---

# Open questions: analyze round 2

Answer in one pull request comment: `@copilot P762-2 Q4: A, Q5: A`. `Q4: yes` accepts the
recommendation. A short answer of up to ten words is fine too.

A separate agent checked the design and found two faults that let a call go on or wait for too long. I
may not decide findings of this severity myself. **This isn't the approval yet.** It comes as a question of
its own once both are in the plan.

Both corrections are already in the trial outside this branch. With them it adds **120 lines** and removes
121, by `git diff --numstat`, so your limit is just met. For each, a test fails without the correction and
passes with it.

Read the [spec](https://github.com/PerfectThymeTech/allegro/blob/fb7f7394f3b30f68de12afc2b917de0efa406b7c/specs/762-slow-database-calls/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/fb7f7394f3b30f68de12afc2b917de0efa406b7c/specs/762-slow-database-calls/plan.md), [tasks](https://github.com/PerfectThymeTech/allegro/blob/fb7f7394f3b30f68de12afc2b917de0efa406b7c/specs/762-slow-database-calls/tasks.md) and the
[measurements](https://github.com/PerfectThymeTech/allegro/blob/fb7f7394f3b30f68de12afc2b917de0efa406b7c/specs/762-slow-database-calls/research.md) at `fb7f7394`.

### Analysis scan

```json
{"revision": "commit:fb7f7394f3b30f68de12afc2b917de0efa406b7c", "pass": 2, "finding_ids": ["F1", "F2"]}
```

### Presentation

```json
{"gate": "analyze", "revision": "commit:fb7f7394f3b30f68de12afc2b917de0efa406b7c", "presentation_id": "P762-2", "ready_ids": ["Q4", "Q5"], "prior_ids": ["P762-1"]}
```

## Ready

## Q4: Late answer of an own write

**Question:** Should a late answer of this copy's own write count only if nothing else has changed the record since? (F1)

Why it matters: two copies can store their changes under the same `utcHighWater` if one clock is slightly
behind. If this copy gets the answer of its own, earlier write late, it would replace the newer state, and
a refusal in that state would be lost until the next read.

**Recommended:** Option A: It keeps the refusal without another read and is in the 120 lines.

| Option | Description |
| --- | --- |
| A | Yes. With an equal time, a written state only replaces the state that it started from. |
| B | Keep the plan, and read the store again after every write whose time is equal. |
| Short | Provide a different short answer (10 words) |

Depends on: none. Covers: [F1, HIGH](https://github.com/PerfectThymeTech/allegro/blob/fb7f7394f3b30f68de12afc2b917de0efa406b7c/specs/762-slow-database-calls/plan.md#design).
Scope, premises and consequences: Which of two states with the same stored time counts. A change of another copy whose clock is slightly behind keeps the stored time. A refusal of another copy stays known.

## Q5: Limit of the sweep

**Question:** Should one limit of 10 seconds count for the whole sweep that releases old slots? (F2)

Why it matters: changes of one copy now wait for each other. The sweep gives each release 10 seconds of
its own, so with a store that hangs, the calls of its copy could wait longer than that and end.

**Recommended:** Option A: It makes the 10 seconds of the plan true and is in the 120 lines. Option B would probably need more code, and no line is left; I did not build it.

| Option | Description |
| --- | --- |
| A | Yes, 10 seconds for all its steps. What is left over is released by the next sweep. |
| B | Give the turn back between two releases. |
| Short | Provide a different short answer (10 words) |

Depends on: none. Covers: [F2, HIGH](https://github.com/PerfectThymeTech/allegro/blob/fb7f7394f3b30f68de12afc2b917de0efa406b7c/specs/762-slow-database-calls/plan.md#risks).
Scope, premises and consequences: How long the sweep may keep the turn of its copy. Each release in the sweep has a limit of its own today. Calls of the same copy wait 10 seconds at most for the sweep.

## Settled

- Q1 to Q3: A, answered by @marvinbuss in
  [this comment](https://github.com/PerfectThymeTech/allegro/pull/768#issuecomment-8308307179). The questions
  are in [round 1](https://github.com/PerfectThymeTech/allegro/blob/8f653d54/specs/762-slow-database-calls/questions.md),
  the answers in the [spec](https://github.com/PerfectThymeTech/allegro/blob/fb7f7394f3b30f68de12afc2b917de0efa406b7c/specs/762-slow-database-calls/spec.md#clarifications).
