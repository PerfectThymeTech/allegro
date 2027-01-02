# Implementation Plan: A caller who asks for a moment gets it, also when the voice stays quiet

**Branch**: `copilot/fix-moment-request-response` | **Date**: 2027-01-02 | **Spec**: [#713](spec.md)

## Summary

The idle question also keeps the caller's last turn and looks in it for a second short list of
phrases. Everything after that, the 60 seconds, the question and the goodbye, stays as it is.

Rationale: The caller's words already reach the idle question with their times, but only the times are used. Keeping the words next to Allegro's repairs the fault in one class, without a model request, a setting or a change of the voice text.

Checks: The regression in quickstart.md fails before the fix and passes after it, the unit tests cover the turn and both lists, the existing tests of the question and the goodbyes keep their expected results, and the repository check, the docs check and Project checks pass.

Evidence: {"track":"standard","reason":"intentChanged","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15, FastAPI and asyncio in `code/backend`; pytest, Ruff and the type checker through
`ci.py check`. No new dependency, setting, message, log field or stored field.

## Design

The production change is in `code/backend/src/caller_runtime/services/idle_question.py`, plus the
one call in `services/conversation.py` that passes the words and their start.

- **The last turn (FR-001, FR-003).** `IdleQuestion.caller` also takes the words and `start_ms`.
  It adds the words to the turn. If Allegro began to speak before these words began, the turn
  starts afresh with them. For this, the class remembers when Allegro began each piece, with the
  number of the GPT-Live connection, because every connection starts its clock at zero. What
  arrives late is therefore put where it was spoken.
- **Two lists (FR-002, FR-004).** `CALLER_MOMENT_PHRASES` and `asks_for_a_moment` stand next to
  `MOMENT_PHRASES` and `grants_a_moment`, which don't change. So "One moment please, I'm
  checking." from Allegro still doesn't count. Both use the same comparison of whole words.
- **The decision (FR-001, FR-005, FR-006).** `look` sets `moment` when Allegro's words grant a
  moment or the caller's last turn asks for one. The log field takes its value from there, as
  today.
- **Pieces of a transcript.** The turn is compared twice, with its pieces joined directly and with
  a space, so that neither "One mo" + "ment" nor "One moment" + "It's" hides a phrase.
- **No special cases.** Handovers, pauses and Allegro's answers don't touch the turn.
- **Forgetting (FR-006).** `clear`, which runs at the end of the call, also empties the turn. Its
  size is bounded by the limit of the shared history, which is checked before.

### The caller's phrases

| | From the issue | Added (agent decision Q4) |
| --- | --- | --- |
| English | one moment, just a moment, one second, just a sec, hold on, hang on, give me a minute, bear with me, let me look, let me find, I have to look | give me a moment, give me a second, just a second, just a minute, one sec, let me check, I need to look |
| German | einen Moment, Moment bitte, einen Augenblick, eine Sekunde, ich schaue nach, ich muss nachsehen, ich suche | kleinen Moment, Moment mal, Augenblick bitte, Sekunde bitte, mir eine Minute, ich schau nach, ich schau mal nach, ich schaue mal nach, ich sehe nach, ich sehe mal nach, ich muss nachschauen, muss ich nachsehen, muss ich nachschauen |

"Moment" alone isn't listed, because it would match "at the moment" and "im Moment". "Nachsehen"
and "nachschauen" alone aren't listed either, because callers use them to ask Allegro.

### Documentation (FR-007)

`docs/conversation-endpoints.md` describes the caller's last turn, the second list and that a
request in the same turn also gets the 60 seconds. The other pages say only that the caller asked
for a moment, which stays correct.

The [research](research.md) has the trial and the rejected alternatives. The
[data model](data-model.md) lists what is kept in memory.

Diagram decision: not required

## Constitution Check

Checked before and after the design; no violations.

- **II**: the caller's words only choose between two fixed waiting times. They reach no prompt,
  tool or log. The limits for the whole call and the sign-in stay.
- **III**: the page that describes the rule changes in the same pull request.
- **VI**: a caller who asked for a moment holds the slot for about 30 seconds longer at a limit of
  30 seconds, as `docs/capacity.md` already describes. The comparison runs in memory, once per
  idle limit.
- **VII**: the log event and its fields stay, without content.
- **IX**: the regression is committed and seen to fail before the fix.
- **X**: standard track, because the change extends an approved rule. Due before approval: these
  documents, which are complete. Due before merge: the failing and the passing regression, and
  Project checks.
- **XI, XIII, XIV**: approval comes before any test or code in this branch. Separate agents
  review the change, and a person merges it.
- **XVI**: one class changes, with no new setting or abstraction.
- **XVIII**: no prompt, instruction, tool or routing changes, so no evaluation is due.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/services/idle_question.py   # the turn and the second list
code/backend/src/caller_runtime/services/conversation.py    # passes the words and their start
code/backend/tests/integration/test_caller_asks_moment.py   # regression in a running call
code/backend/tests/unit/test_idle_question.py               # the turn and the phrases
code/backend/tests/integration/test_content_privacy.py      # the words are forgotten
docs/conversation-endpoints.md                              # the rule
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored.
