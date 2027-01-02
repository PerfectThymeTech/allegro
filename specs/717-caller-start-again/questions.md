---
feature: 717-caller-start-again
gate: clarify
round: 1
status: answered
presentation_id: P718C1
---

# Open questions: clarify round 1

Two decisions need a person. Answer both in one comment on the pull request that starts with
`@copilot`, for example `@copilot P718C1 Q1: A, Q2: yes`. `yes` accepts the recommendation. A
short answer in your own words (up to five words) works too. An omitted question stays open.

## Q1: Where the result shows it

**Question:** Where does the result of a run say that a call was started twice?

Why it matters: the page lists only failed and recorded calls. A call that passed at its second
start and wasn't recorded would appear nowhere.

**Recommended:** Option A: the reader sees at once which goal needed a second start, also when every call passed.

| Option | Description |
| --- | --- |
| A | One line in the result names these calls, for example "Started twice: E2E 01 Quick order question". The dialog of the call says it too. |
| B | One line in the result gives only their number, for example "1 call was started twice". The dialog of the call says it too. |
| C | Only the dialog of the call says it. A passed call without a recording then shows it nowhere. |

Depends on: nothing. Covers: FR-007 and SC-003. Scope: the result of a run.

## Q2: A single try of a caller

**Question:** Does a single try of a simulated caller (**Try one call**) get the second start too?

Why it matters: it makes the same kind of call as a run, so the caller's side can break in the
same way. The issue speaks only of a run.

**Recommended:** Option A: whoever tries a caller sees the error at once and can start again, and no release check depends on it.

| Option | Description |
| --- | --- |
| A | No, only calls of a run. The log names the cause for a single try too. |
| B | Yes, a single try gets one second start too, and its result says so. |

Depends on: nothing. Covers: FR-011. Scope: calls outside of a run.

## Worth knowing before you answer

The spec takes these points from the issue and from earlier specs. If one is wrong, say so in
your comment:

- **Allegro's greeting counts as the first word.** A break during the greeting is therefore not
  repeated. FR-007 of `specs/513-voice-caller-runs` already says that no call starts again once a
  side has spoken.
- **Every failure of the caller's side counts**, not only a broken connection. If both sides fail,
  or if it isn't clear which one did, nothing is repeated.
- **The result doesn't offer a recording of the first start.** It has no words, and it's deleted
  with the other recordings of the run.

My own choice, which your later approval confirms: the additional statement is plain text
without a new control, and the documented diagram of a run gets one more branch.

## Presentation record

- Gate: clarify
- Revision: `commit:17f4e94e12adafefe8efd07679405a2273b6d0cf`
- Presentation ID: P718C1
- Ready: Q1, Q2
- Prior presentations: none

## Answers

- **Q1**: A, with the line alone: the dialog of the call stays as it is, and the documented diagram
  gets no new branch. That replaces my own choice of a branch above. Decided by @marvinbuss in
  [his comment](https://github.com/PerfectThymeTech/allegro/pull/718#issuecomment-8298233635).
- **Q2**: A, only calls of a run. Decided by @marvinbuss in [the same comment](https://github.com/PerfectThymeTech/allegro/pull/718#issuecomment-8298233635).
