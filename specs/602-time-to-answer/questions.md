---
feature: 602-time-to-answer
gate: clarify
round: 1
status: answered
presentation_id: P602-1
---

# Open questions: clarify round 1

**Presentation ID: P602-1**

These seven decisions need a person. Answer them in one comment on the pull request, for
example `@copilot P602-1 Q1: A, Q2: yes, Q3: B`. To accept every recommendation:

`@copilot P602-1 Q1: yes, Q2: yes, Q3: yes, Q4: yes, Q5: yes, Q6: yes, Q7: yes`

`yes` accepts the recommendation of that question. A short answer has at most five words.
Questions you leave out stay open. They refer to the [spec](https://github.com/PerfectThymeTech/allegro/blob/fa45061b9f3c3f637ab16419d90bc6ec0814a15b/specs/602-time-to-answer/spec.md).

The look of the page isn't a question. Copilot chose it and you confirm it with the approval:
one block **Time to the answer** with a row for answers with a handover and one for those
without, and the sentence about the limits first.

## Ready

## Q1: The run before

**Question:** Which run should the times of a run be compared with? (FR-009)

Why it matters: It decides what "slower" means. Today Quality compares a draft with the newest finished run of the live version and never compares the live version itself.

**Recommended:** Option A: It answers "does my draft make callers wait longer than now?", fits the other numbers on the page, and still shows when the live version gets slower.

| Option | Description |
| --- | --- |
| A | A draft with the newest finished run of the live version, as today. The live version with its previous finished run |
| B | Every run with the finished Quality run directly before it that the person may read, also of another version |
| C | Both: the live version and the run directly before |
| Short | A different short answer (5 words) |

Depends on: none. Covers: [FR-009](https://github.com/PerfectThymeTech/allegro/blob/fa45061b9f3c3f637ab16419d90bc6ec0814a15b/specs/602-time-to-answer/spec.md#functional-requirements).
Scope: Difference of the new times. Premises: The page already compares a draft with the live version. Consequence: Decides which run is read and named next to each value.

## Q2: Too few answers

**Question:** How many answers does a group (with or without a handover) need at least before a run shows its times and checks its limits? (FR-006)

Why it matters: The present response time needs 20 voice turns in the whole run. The two groups are smaller, so a small run would often show nothing.

**Recommended:** Option A: With 10 answers, one slow answer can't decide the 90 % value alone. With fewer, that value is always the slowest answer.

| Option | Description |
| --- | --- |
| A | 10 answers in the group |
| B | 20 answers in the group, like the present response time |
| C | 5 answers in the group; one slow answer then decides the 90 % value |
| Short | A different short answer (5 words) |

Depends on: none. Covers: [FR-006](https://github.com/PerfectThymeTech/allegro/blob/fa45061b9f3c3f637ab16419d90bc6ec0814a15b/specs/602-time-to-answer/spec.md#functional-requirements).
Scope: Values and limits of one group. Premises: The response time keeps its minimum of 20. Consequence: Decides how often a run says Too few answers.

## Q3: A limit that can't be judged

**Question:** If an editor has switched the block on and a group has too few answers or no measured times, may the draft still be released? (FR-017)

Why it matters: It is the difference between a gap that is only visible and one that stops a release.

**Recommended:** Option A: This is how a judge that couldn't check anything works today. It doesn't stop a release only because few calls had a handover. The price: such a release goes out without its speed being checked, and the page says so.

| Option | Description |
| --- | --- |
| A | Yes, if the other limits and judges pass. The page says what wasn't checked. If nothing else could decide, the run has no verdict |
| B | No: a run with spoken conversations gets no verdict until every limit could be checked |
| Short | A different short answer (5 words) |

Depends on: none. Covers: [FR-017](https://github.com/PerfectThymeTech/allegro/blob/fa45061b9f3c3f637ab16419d90bc6ec0814a15b/specs/602-time-to-answer/spec.md#functional-requirements).
Scope: Result of a run while the block is on. Premises: A blocking judge without any result is left out of the verdict today; Runs with only text conversations are never affected. Consequence: Decides whether a gap in the measurement can stop a release.

## Q4: Turns without an answer

**Question:** How should turns count in which the caller got no answer, or spoke again before it started? (FR-007)

Why it matters: They have no time to the answer. If they simply disappeared, a run with many of them could look fast.

**Recommended:** Option A: A turn can end this way because the caller interrupts, which isn't always Allegro's fault. The number next to the times makes it visible without inventing a time.

| Option | Description |
| --- | --- |
| A | Leave them out of the times and show how many there were |
| B | Count each one as slower than every limit |
| C | Count a turn without any answer as too slow, and only show those where the caller spoke again |
| Short | A different short answer (5 words) |

Depends on: none. Covers: [FR-007](https://github.com/PerfectThymeTech/allegro/blob/fa45061b9f3c3f637ab16419d90bc6ec0814a15b/specs/602-time-to-answer/spec.md#functional-requirements).
Scope: Turns without a time to the answer. Premises: The runtime sends no total time for an interrupted turn. Consequence: Decides whether such turns can make a run miss a limit.

## Q5: The switch

**Question:** Should one switch make all four limits block a release, or can they be switched on separately? (FR-016)

Why it matters: It decides how fine the control is, and how much there is to understand and to check in the form.

**Recommended:** Option A: It is the simplest form, and a limit that isn't ready yet can be set higher.

| Option | Description |
| --- | --- |
| A | One switch for all four limits |
| B | One switch for each group: with a handover and without |
| C | One switch for each of the four limits |
| Short | A different short answer (5 words) |

Depends on: none. Covers: [FR-016](https://github.com/PerfectThymeTech/allegro/blob/fa45061b9f3c3f637ab16419d90bc6ec0814a15b/specs/602-time-to-answer/spec.md#functional-requirements).
Scope: The block on the Quality page. Premises: There is one set of limits for all runs; The block is off at first. Consequence: Decides the form and what is stored with the limits.

## Q6: Before anyone sets a limit

**Question:** Should the suggested limits already apply as advice before an editor has saved any?

Why it matters: It decides whether a slow run is reported from the first day, or only after somebody has opened the form.

**Recommended:** Option A: The issue wants a slow run to be noticed. Advice changes no result, and the page says that these are the suggested limits.

| Option | Description |
| --- | --- |
| A | Yes, as advice from the first run after this change |
| B | No: the page says "No limits set", and the form offers the suggestions |
| Short | A different short answer (5 words) |

Depends on: none. Covers: [Assumptions](https://github.com/PerfectThymeTech/allegro/blob/fa45061b9f3c3f637ab16419d90bc6ec0814a15b/specs/602-time-to-answer/spec.md#assumptions).
Scope: Runs before the first saved limits. Premises: The suggestions are those of the issue; Nothing blocks until an editor switches it on. Consequence: Decides what the first runs say.

## Q7: Estimated times

**Question:** Should a time count when the runtime could only estimate when the caller stopped speaking?

Why it matters: Such a time can be too short, mostly in the first turns of a call without a handover, and can make a run look faster than it was.

**Recommended:** Option A: Leaving them out could leave too few answers. The number of estimated times shows how much to trust the value.

| Option | Description |
| --- | --- |
| A | Yes, and the page says how many times are estimated |
| B | No: leave them out and say how many were left out |
| Short | A different short answer (5 words) |

Depends on: none. Covers: [Assumptions](https://github.com/PerfectThymeTech/allegro/blob/fa45061b9f3c3f637ab16419d90bc6ec0814a15b/specs/602-time-to-answer/spec.md#assumptions).
Scope: Times that the runtime marks as estimated. Premises: The runtime marks such turns already. Consequence: Decides which turns the values and limits use.

## Blocked

None.

## Settled

All seven answers are A, by @marvinbuss in [the comment of 2026-12-30](https://github.com/PerfectThymeTech/allegro/pull/612#issuecomment-8216363416) for the presentation P602-1 at `fa45061`. The [spec](spec.md#clarifications) has each of them.

- Q1: A. Covers: FR-009.
- Q2: A. Covers: FR-006.
- Q3: A. Covers: FR-017.
- Q4: A. Covers: FR-007.
- Q5: A. Covers: FR-016.
- Q6: A. Covers: FR-011.
- Q7: A. Covers: FR-007.

## Presentation record

```json
{
  "gate": "clarify",
  "revision": "commit:fa45061b9f3c3f637ab16419d90bc6ec0814a15b",
  "presentation_id": "P602-1",
  "ready_ids": [
    "Q1",
    "Q2",
    "Q3",
    "Q4",
    "Q5",
    "Q6",
    "Q7"
  ],
  "prior_ids": []
}
```
