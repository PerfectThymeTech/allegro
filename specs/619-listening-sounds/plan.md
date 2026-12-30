# Implementation Plan: A listening sound counts the same for Allegro and the caller

**Branch**: `copilot/fix-mm-hmm-measurements` | **Date**: 2026-12-30 | **Spec**: [#619](spec.md)

## Summary

The rule for listening sounds already exists once, in `services/turn_taking.py`, but
only for the caller. It becomes a function for either side. The judge and the slowest
answer use it for both sides, and the response time on Quality uses it too.

Rationale: One function that both measurements call can't drift apart, and it needs no new module. The rule looks at when a sound begins and at its words, so it needs nothing that isn't stored already.

Checks: The new rows in test_run_figures.py and test_turn_taking.py fail before the change and pass after it, all existing rows pass unchanged, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"intentChanged","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 in `code/management` (Reflex); pytest and the linters of `ci.py check`. No
new module, dependency, setting, stored field or log event. The runtime doesn't change.

## Design

**1. One rule for both sides (FR-001 to FR-003).** In `services/turn_taking.py`,
`_callers(messages)` becomes `spoken(messages, speaker)`: what one side said, without
its listening sounds. The list, the limits and the check stay as they are. Only the
side is no longer fixed: a sound is left out if it begins while the *other* side
speaks. `taken` and `longest_wait` call it for both sides.

The end of a sound plays no part, so answer A to Q1 needs no code of its own. The
other side's sounds are compared unfiltered, so of two sounds at once only the one that
began second is left out.

**2. Response time (FR-003, FR-004).** `turn_waits` in `services/turn_waits.py` takes
the last stop of the caller and the first start of the agent in each turn from `spoken`
instead of from the whole parts. Its other conditions stay: no greeting, no turn
without an answer, and no answer that began before the caller had stopped.

**3. Calls without stretches.** `turn_waits` also counts parts without `stretches`, so
such a part counts as one stretch from its start to its stop. The rule compares only
with parts that have stretches, so it leaves nothing out of a call without them. The
judge and the slowest answer already skip such calls.

**Documents (FR-006).** `docs/management-frontend.md` (Judges and Response time) and
`docs/architecture.md` (Turn-taking, Response time and the last runs) change in the
same commit.

Rejected alternatives are in the [research](research.md).

## The time to the answer from the runtime (#612)

[#612](https://github.com/PerfectThymeTech/allegro/pull/612) (issue #602) will show the
time to the answer next to the response time. **Yes, both can differ in the case of
Q1.** The runtime measures without the words, so for it a "Mm-hmm" is speech like any
other.

The caller stops at 4.0 s, "Mm-hmm" goes from 3.8 to 4.2 s, and the real answer comes
at 9.0 s:

| Case | This change | Runtime, as in #612 |
| --- | --- | --- |
| The agents answer | 5 s | 5 s |
| The agents answer, and the caller's last words begin after the sound | 5 s | 0 s and 5 s, as two times |
| The voice service answers by itself | 5 s | 0 s |
| The voice service answers by itself, and the caller's last words begin after the sound | 5 s | 0 s and 5 s, as two times |
| Only "Okay.", then the caller speaks again | no answer | 0 s if the voice service answers by itself; no time if the agents were asked |

- The runtime's numbers come from the collector in `turn_timing.py` of #612 at
  `3a4fcd3`, run with these times ([research](research.md)). How the console assigns
  the 0 s to a turn was only read.
- So the response time can say 5 s where the time to the answer says 0 s. The 5 s is
  what the caller waited for real words.
- The 0 s is the third row of issue #619. It is out of scope here and is decided after
  the next 20 recorded calls in `int`. This plan changes nothing in #612.
- #612 changes neither `turn_waits.py` nor `turn_taking.py`. Both pull requests change
  the paragraphs about the slowest answer and the response time in the two documents,
  so whoever merges second may have to resolve a small conflict there.

## Risks and recovery

- **Results get stricter in one case.** A call with a sound across the end of a turn and
  a late answer passes today and fails afterwards, and a run can get a longer response
  time. That is the decision of Q1.
- **Old and new runs differ slightly.** Stored results and response times stay (FR-005),
  so a new run is compared with older ones that were measured without the rule. The
  slowest answer isn't stored: an older call that passed can now show 5.0 seconds next to
  its pass.
- **Recovery:** revert the commit. No stored data has to be restored.

## Constitution Check

Checked before and after the design; no violations.

- **II**: only stored times and words are read. Nothing more is kept, sent or logged,
  and no finding quotes the call.
- **III**: both documents change in the same commit as the behavior.
- **IX**: the failing rows are committed first, then the change.
- **X, XI, XIII, XIV**: Q1 was answered by a person, and a person approves before any
  code. Only this feature's directory, the two services, their tests and the two
  documents change.
- **XVI**: one existing function gets a parameter; no new module.
- **XVIII**: no prompt, tool or model changes. Only the measurement does.
- The other principles aren't affected.

## Project Structure

```text
code/management/management_app/services/turn_taking.py   # the rule, for either side
code/management/management_app/services/turn_waits.py    # uses the rule
code/management/tests/unit/test_turn_taking.py           # new rows
code/management/tests/unit/test_run_figures.py           # new rows
docs/management-frontend.md                              # Judges, Response time
docs/architecture.md                                     # Turn-taking, Response time
```
