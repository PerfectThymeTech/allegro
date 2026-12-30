---
feature: 580-voice-clock-ahead
gate: analyze
round: 1
status: answered
---

# Implementation approval

## Q1: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `6983a2e9`, so that Copilot may write the tests and the repair? Approving also confirms the one agent decision: nothing visible changes, because only the runtime's handling of speech and one log entry change (visual decision).

**Recommended:** A, approve. The analysis found nothing open, and in a trial of this design a request with the clock 60 seconds ahead reached the agent.

Review the [spec](https://github.com/PerfectThymeTech/allegro/blob/6983a2e9570b89100647e1ba3ebcda918505a6ec/specs/580-voice-clock-ahead/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/6983a2e9570b89100647e1ba3ebcda918505a6ec/specs/580-voice-clock-ahead/plan.md) and [tasks](https://github.com/PerfectThymeTech/allegro/blob/6983a2e9570b89100647e1ba3ebcda918505a6ec/specs/580-voice-clock-ahead/tasks.md) at `6983a2e9`.

Why it matters: after the approval, Copilot commits the failing test first, then the
repair with its documentation, and then checks the voice calls. Four things to know
first:

- **The voice service's clock no longer decides anything about the caller's words.**
  They count when caller audio was forwarded in the last 10 seconds and the transcript
  is newer than the last one that counted. Both checks exist today and stay.
- **The log entry keeps its name, `test.speech.unobserved`, but can now also appear for
  words that counted.** It comes at most twice per call: once when words didn't count,
  and once when only the clock was far ahead. If `since_last_frame_ms` is missing or
  over 10000, the words didn't count.
- **"Unusually far ahead" stays at 2 % plus 10 seconds**, now only for the log. Longer
  calls will often reach it, so expect this entry in many of them.
- **Two existing tests expect the fault and change with the repair.** One is the test of
  `observed_speech` that the issue names. The other is a timing test that sends words 60
  seconds ahead and expects them to be ignored. It keeps checking that ignored words
  don't change the measured times, but they are now ignored for missing audio.

The trial was discarded and isn't on this branch. The effect in a real call can only be
seen in `int` after the next deployment. Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q1: A` on the pull request. |
| B | Request changes: comment `@copilot Q1: B` and describe them, or name the agent decision to overturn. |

**Answer:** A, approved at `ccd3ff73`, including the visual decision, by @marvinbuss on
2026-12-30 ([comment](https://github.com/PerfectThymeTech/allegro/pull/589#issuecomment-8207375293)).
The spec, plan and tasks are the same at `6983a2e9` and `ccd3ff73`.
