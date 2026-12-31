# Implementation Plan: Every word stands in the message in which it is heard

**Branch**: `copilot/fix-simulated-voice-call-text` | **Date**: 2026-12-31 | **Spec**: [#673](spec.md)

## Summary

Today a word joins the message that is open when it arrives. From now on, words that belong
together wait until their sound starts, and only then join a message. The console tells such
groups apart by the times of the words, which it already receives and throws away today.

Rationale: The console plays the sound and builds the messages, so only it knows both the sound and the words. The times of the words can't be matched directly to the sound, because the clock of the voice jumps. So the console matches groups of words to stretches of sound in their order, and uses the times only for pauses and lengths.

Checks: The regression in quickstart.md fails before the fix and passes after it, with the same agent and with a change of the agent; the tables for a change without a pause, unheard words and jumps of the clock pass; the existing tests of voice calls keep their expected results; the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"intentChanged","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and asyncio in `code/management` (Reflex), as today; pytest and the linters of
`ci.py check`. No new dependency, module or setting, and no change in the runtime.

## Design

All of it is in two files: `adapters/caller_voice_client.py` passes the times on, and `Speaker`
in `services/voice_conversation.py` assigns the words. A throwaway prototype outside the
repository passed the existing voice and run tests and the cases below
([research](research.md#the-prototype)).

**1. Words with times (FR-001).** `Side.read` hands out each piece with its text, start and end in
seconds instead of the text alone.

**2. Phrases (FR-001, FR-003, FR-005).** A *phrase* is a row of pieces without a gap of 0.3 seconds
in their times. If the time runs backwards, a new phrase starts too. Pieces with the same start
stay together, because the runtime splits a long text into such pieces.

- A piece joins the open message at once if it continues the phrase that is heard now, or if the
  current sound has no words yet. So late words still join the message in which they were heard.
- Every other piece waits, in its phrase.
- When sound starts after a pause of 0.3 seconds or more, the next waiting phrase joins the
  message: the open one, or a new one after one second of silence. It doesn't join yet if more than
  0.5 seconds of the words before are still to be heard; then the voice paused inside a phrase.
- `Stretch.words` counts the words before that sound, as today.

**3. Jumps of the clock (FR-001).** The runtime adds text while the voice speaks, and then the clock
of the words jumps, also inside a sentence. If the sound goes on without a pause for 0.5 seconds
beyond the words of its phrase, the next waiting phrase joins the same message. When a message
closes, a waiting phrase still joins it only if it arrived before the sound stopped, and the sound
was longer than the words by 0.5 seconds or half the length of that phrase, whichever is less, but
at least by 0.1 seconds.

**4. Change of the agent (FR-002, Q2, Q5, Q6).**

- With a pause of 0.3 seconds in the sound, the message closes when the sound starts again, as
  today. All waiting words then go to the new agent's message.
- Without one, the new agent's words start with a piece that arrives after the change was
  announced, follows a complete sentence, and comes at least 0.4 seconds after the piece before.
  They wait. The message closes when the sound has reached the end of the words before, plus the
  gap between them in their times; a gap of 0.3 seconds or more counts as 0.5 seconds of sound.
- If there is no such piece, the words stay with the first agent until the next pause.

**5. Unheard words (FR-004, Q1).**

- When a message closes that the caller interrupted, the waiting phrases that arrived before its
  sound stopped are forgotten. They join neither this message nor a later one or another agent. The
  caller interrupted if it began to speak before the last sound of the message. If a new agent goes
  on without a pause instead, its words are heard, so nothing is forgotten.
- No single pieces are removed from a message that broke off, and the end of a call isn't treated
  specially. So the words of such a message can be a few off, as today.
- When the simulated caller decides to interrupt, it is told the words of the phrase that is being
  said, as today, so a few of them may not be heard yet. It isn't told phrases that still wait (Q7).
- Waiting words that find no sound within one second are dropped, as today. The second counts from
  the newest of them, and again from the end of a message.

**Documents (FR-008).** `docs/architecture.md` says in its part about voice callers how words are
assigned. It changes with each step.

Stored messages aren't touched (FR-006): only `Speaker` changes, which runs during a call.

## Risks and limits

- The limits are 0.1, 0.3, 0.4 and 0.5 seconds. They come from the runtime's own waits and from made-up
  sound, not from a recording. The recorded run in `int` shows whether they fit (SC-002).
- A second sentence of the first agent after the change was announced stands under the new agent if
  there is a pause before it (Q6).
- A phrase that breaks off stays whole, so an interrupted message can show words that weren't heard,
  up to the end of that phrase.
- If a jump of the clock comes together with a real pause, words can still be off by a phrase in
  one message. The next pause puts them right again.

Recovery: revert the commits and deploy the console again. Messages that were stored in between
have the same form and stay readable.

Rejected alternatives are in the [research](research.md).

## Constitution Check

Checked before and after the design; no violations.

- **II**: the words stay untrusted data. Nothing new is logged.
- **III**: the document changes in the same commits.
- **IV, VI**: no new service, message or wait.
- **IX**: the regression is committed and seen to fail before the fix.
- **X, XI, XIII, XIV**: a person approves before any code. Separate agents review the change, and a
  person merges it.
- **XVI**: no new module, setting or dependency. The new limits are 0.4 seconds without words, and
  0.5 and 0.1 seconds of sound beyond the words; 0.3 seconds and one second exist already.
- The other principles aren't affected: no page, agent, prompt or infrastructure changes.

## Project Structure

```text
code/management/management_app/adapters/caller_voice_client.py    # times of the words
code/management/management_app/services/voice_conversation.py     # Speaker, interruption
code/management/tests/unit/test_voice_conversation_words.py       # regression, never edited later
code/management/tests/unit/test_voice_conversation_phrases.py     # tables of the other cases
code/management/tests/unit/test_voice_conversation.py             # helper gives words a time
code/management/tests/voice_double.py                             # stand-in sends times
docs/architecture.md                                              # how words are assigned
```
