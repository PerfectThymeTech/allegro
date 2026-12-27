---
feature: 156-try-text-caller
gate: clarify
round: 1
status: answered
presentation_id: P156-C1
---

# Open questions: clarify round 1

Answered on 2026-12-27 in [this comment](https://github.com/PerfectThymeTech/allegro/pull/446#issuecomment-8119563673): Q1 A, Q2 A, Q3 A, Q4 A. Decided by Copilot under
the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685). These aren't personal decisions of @marvinbuss.

```json
{
  "presentation": {
    "gate": "clarify",
    "revision": "commit:46bccdecc2f7f68dea35b609372147c4fa9fee5c",
    "presentation_id": "P156-C1",
    "ready_ids": [
      "Q1",
      "Q2",
      "Q3",
      "Q4"
    ],
    "prior_ids": [],
    "status": "ready"
  }
}
```

## Ready

## Q1: Slots during a dataset run

**Question:** When may a try start while a dataset run is going on?

Why it matters: Dataset runs hold at most three conversations at once, so that people keep the other two of the five slots. A run fills a free place at once, so a long run can keep all three busy until it ends.

**Recommended:** Option A: It keeps the limits of #126 and matches the message in the issue. The price: during a long dataset run a try is usually refused, for longer than a minute.

| Option | Description |
| --- | --- |
| A | Only when one of the three places is free; otherwise the page says that all test slots are in use |
| B | One of the three places is kept for tries; dataset runs then use two and take up to half as long again |
| C | Tries get a fourth place; people then keep only one slot while a run and a try are going on |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-004](spec.md#functional-requirements).

**Answer:** A ([source](https://github.com/PerfectThymeTech/allegro/pull/446#issuecomment-8119563673))

Scope: Starting one text caller. Premises: The engine runs at most three conversations at once; The runtime takes five at a time. Consequences: B and C change the limits that #126 set for dataset runs or people.

## Q2: Goal reached or given up

**Question:** Who decides that the caller has reached its goal or gives up, and what does it know?

Why it matters: This is the result that people see. The success criteria can name things a customer wouldn't know, such as "Billing Desk handles it, with at most one handover".

**Recommended:** Option A: It behaves like a real customer, needs no extra model call, and leaves the success criteria to the judges.

| Option | Description |
| --- | --- |
| A | The caller itself, with each message, from its instructions and the conversation only |
| B | The caller itself, and it also sees its success criteria |
| C | A separate check after each answer, against the success criteria; this doubles the model calls for the caller |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-007](spec.md#functional-requirements).

**Answer:** A ([source](https://github.com/PerfectThymeTech/allegro/pull/446#issuecomment-8119563673))

Scope: The ending of one conversation. Premises: Scores by judges are out of scope; The caller's messages come from a model. Consequences: With B the caller may steer towards the criteria, which makes later scores less useful.

## Q3: Leaving the page

**Question:** What happens to a running conversation when the editor leaves or reloads the page?

Why it matters: A conversation can take up to 10 minutes, uses a slot and costs model calls.

**Recommended:** Option A: A reload or lost connection doesn't destroy a try, and the caller's own limits still end it.

| Option | Description |
| --- | --- |
| A | It goes on to its end; whoever opens the caller sees it live, and any editor can end it |
| B | It ends shortly after the editor has left, and a reload ends it too |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-011](spec.md#functional-requirements).

**Answer:** A ([source](https://github.com/PerfectThymeTech/allegro/pull/446#issuecomment-8119563673))

Scope: A running conversation without its page. Premises: Each caller has a limit of 1 to 10 minutes. Consequences: With A an unwatched conversation can hold a slot for up to 10 minutes.

## Q4: Stored conversations

**Question:** How many conversations of a caller should be kept?

Why it matters: The page only shows the newest one. The stored text includes the caller's messages and the agents' answers, with the name and ID of the editor who started it.

**Recommended:** Option A: It works like dataset runs, deletes nothing, and #273 has to set an expiry before the setting is switched on anywhere.

| Option | Description |
| --- | --- |
| A | All of them, without an expiry for now, as for dataset runs |
| B | Only the newest of each caller; the previous one is deleted when a new one has ended |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-016](spec.md#functional-requirements).

**Answer:** A ([source](https://github.com/PerfectThymeTech/allegro/pull/446#issuecomment-8119563673))

Scope: Stored conversations of simulated callers. Premises: The evaluation setting is off in every environment; #273 decides the expiry of runs and answers. Consequences: B stores less text but adds deletion, which the evaluation storage doesn't have today.

## Blocked

None.

## Settled

None.
