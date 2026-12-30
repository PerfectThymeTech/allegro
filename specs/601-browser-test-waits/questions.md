---
feature: 601-browser-test-waits
gate: clarify
round: 1
status: answered
presentation_id: P601C1
---

# Open questions: clarify round 1

Answered on 2026-12-30 in [this comment](https://github.com/PerfectThymeTech/allegro/pull/609#issuecomment-8216488849):
Q1 with "Changed tests, three rounds", Q2 and Q3 with option A.

Presentation ID: **P601C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept all three recommendations:

`@copilot P601C1 Q1: yes, Q2: yes, Q3: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay
open. These answers don't approve the implementation; that is a separate question
after the plan.

## Ready

## Q1: Proof under load

**Question:** Which tests must pass ten times in a row with all CPUs busy?

Why it matters: I measured the tests that contain a fixed wait with all 4 CPUs busy: 24 of 59 cases passed in 390 seconds, then I had to cut the run off. A session on GitHub ends after 59 minutes, so ten rounds need several sessions. The times below are projections from that.

**Recommended:** Option A: This is what the issue asks for. The other tests in these files don't change, and CI runs them on every push.

| Option | Description |
| --- | --- |
| A | Only the tests that change, about 59 cases. I run them in parts, each part ten times in a row, and record each result in the ledger. About 2.5 hours, so four or five sessions. |
| B | All 336 cases of the eight files. Roughly 7 hours, so more than ten sessions. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: SC-002 in the [spec](spec.md).

## Q2: Pauses inside a checking loop

**Question:** May a short pause stay inside a loop that checks a condition until an upper limit?

Why it matters: Three of the 21 places only pause between two checks of a condition, and stop at an upper limit. The condition is something the test itself collects, such as the messages sent so far.

**Recommended:** Option A: Such a loop already does what you expect: it waits for a condition with an upper limit. One helper leaves a single pause to explain instead of three.

| Option | Description |
| --- | --- |
| A | Yes, in one shared helper with one sentence that says why. The three places use it and keep their limits. |
| B | No. Each of the three waits for the event itself, without a pause. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-001 and FR-003 in the [spec](spec.md).

## Q3: Check for new fixed waits

**Question:** Should a check in CI reject new fixed waits that give no reason?

Why it matters: The issue fixes the 21 places but doesn't say how to keep new ones out.

**Recommended:** Option A: Without a check, the next fixed wait comes back unnoticed. The test only reads the files, so it takes no noticeable time.

| Option | Description |
| --- | --- |
| A | Yes. One small test fails when a browser test has a fixed wait without a sentence next to it. |
| B | No. Only the testing guide states the rule. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-003 in the [spec](spec.md).

## Blocked

None.

## Settled

- Q1: the changed tests, three rounds in a row with all CPUs busy, in parts if a session is too short. [marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/609#issuecomment-8216488849), for P601C1. Covers: SC-002.
- Q2: A, one shared helper for the three loops. [marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/609#issuecomment-8216488849), for P601C1. Covers: FR-001, FR-003.
- Q3: A, a check in CI. [marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/609#issuecomment-8216488849), for P601C1. Covers: FR-003, FR-007.

## Superseded

None.

## Record for the agent

The published list, kept unchanged until it is replaced.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:945c7d0ac2eb645c3b04e66ffde17380f065fd2d",
  "presentation_id": "P601C1",
  "ready_ids": [
   "Q1",
   "Q2",
   "Q3"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "601-browser-test-waits",
   "id": "Q1",
   "question": "Which tests must pass ten times in a row with all CPUs busy?",
   "decision": "proof-under-load",
   "scope": "The proof before the pull request is ready.",
   "premises": [
    "The issue asks that the changed tests pass ten times in a row with all CPUs busy.",
    "The tests that contain a fixed wait have 59 cases. With all 4 CPUs busy, 24 of them passed in 390 seconds before the run was cut off."
   ],
   "consequences": "Decides how long the proof takes and how many sessions it needs.",
   "prerequisites": [],
   "options": {
    "A": "Only the tests that change, about 59 cases. I run them in parts, each part ten times in a row, and record each result in the ledger. About 2.5 hours, so four or five sessions.",
    "B": "All 336 cases of the eight files. Roughly 7 hours, so more than ten sessions.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "This is what the issue asks for. The other tests in these files don't change, and CI runs them on every push.",
   "requirements": [
    "spec.md#measurable-outcomes"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:945c7d0ac2eb645c3b04e66ffde17380f065fd2d",
    "presentation_id": "P601C1",
    "status": "ready"
   }
  },
  {
   "feature": "601-browser-test-waits",
   "id": "Q2",
   "question": "May a short pause stay inside a loop that checks a condition until an upper limit?",
   "decision": "polling-pause",
   "scope": "Three of the 21 places: test_command_palette.py 121, test_live_now.py 74 and test_theme.py 376.",
   "premises": [
    "The three loops already go on as soon as the condition is met and stop at an upper limit.",
    "They check values that the test itself collects, such as the messages sent so far."
   ],
   "consequences": "Decides whether these three places are kept with a reason or rewritten.",
   "prerequisites": [],
   "options": {
    "A": "Yes, in one shared helper with one sentence that says why. The three places use it and keep their limits.",
    "B": "No. Each of the three waits for the event itself, without a pause.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "Such a loop already does what you expect: it waits for a condition with an upper limit. One helper leaves a single pause to explain instead of three.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:945c7d0ac2eb645c3b04e66ffde17380f065fd2d",
    "presentation_id": "P601C1",
    "status": "ready"
   }
  },
  {
   "feature": "601-browser-test-waits",
   "id": "Q3",
   "question": "Should a check in CI reject new fixed waits that give no reason?",
   "decision": "guard",
   "scope": "The browser tests of the management application.",
   "premises": [
    "The issue asks for the 21 places to be fixed and doesn't mention a check.",
    "The project already has tests that check its source files."
   ],
   "consequences": "Decides whether one small test is added to the development tools.",
   "prerequisites": [],
   "options": {
    "A": "Yes. One small test fails when a browser test has a fixed wait without a sentence next to it.",
    "B": "No. Only the testing guide states the rule.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "Without a check, the next fixed wait comes back unnoticed. The test only reads the files, so it takes no noticeable time.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:945c7d0ac2eb645c3b04e66ffde17380f065fd2d",
    "presentation_id": "P601C1",
    "status": "ready"
   }
  }
 ]
}
```
