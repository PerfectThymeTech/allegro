# Implementation Plan: In a voice call, the answer is heard and ends the wait

**Branch**: `copilot/bug-fix-allegro-voice-call` | **Date**: 2026-12-29 | **Spec**: [#542](spec.md)

## Summary

After the first part of an answer, the runtime looks for words of the voice model. Without
them it sends the part once more, and otherwise records the answer as not delivered. Before
the answer, it waits for everything that is still being spoken. See
[decisions](research.md), [data](data-model.md) and [how to verify](quickstart.md).

Rationale: Everything needed is there: the times of the words of both sides, the wait for a remark, the record of an answer that was not delivered and the closed list of log events. So the fix extends the existing wait instead of adding a state machine, and needs no new setting, route, stored field, model call or dependency.

Checks: The test for the lost answer fails without the fix and passes with it. Each task adds its tests for the order of the events first. `ci.py check` runs the linters, type checks and repository checks, and Project checks run the complete suite in CI. See [quickstart](quickstart.md).

Evidence: {"track":"standard","reason":"intentChanged","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python and FastAPI in `code/backend`, with asyncio and pytest. The runtime stays where it
runs today, and storage doesn't change. No new language, framework or dependency. The
runtime sees only the transcript of the voice model, never whether the caller heard the
audio.

## Design

All paths are below `code/backend/src/caller_runtime/`.

1. **Was it heard? (FR-001 to FR-005)**, `services/conversation.py`: one helper sends the
   first part. For each attempt, `accept_transcript` remembers which side's words came first
   after it was sent, and the helper reads only that:
   - the voice model: the part is spoken, and the later parts follow as today;
   - the caller, a newer request, 4 seconds without a word, or the end of the call: the part
     is lost.

   The 4 seconds are a constant of their own, `ANSWER_START_SECONDS`. The 2 seconds for a
   remark or a progress report (step 3) stay. Once the first part has been sent, the running
   timeout of the work is extended by these 4 seconds, once, so that the check can end and its
   result is recorded. Nothing else gets more time: a second attempt or a later part never
   starts after the time limit of the work.

   After the first loss it waits until neither side has said a word for 0.5 seconds and
   sends the same part again, but not when a newer request was accepted, the call is ending
   or the time limit of the work has passed. While it waits, words of the voice model still
   count if the caller hasn't spoken since the part was sent: the part was heard, so there is
   no second attempt and no event. After words of the caller they are a reaction to the
   caller and don't count. `append_context` (`adapters/gpt_live.py`) takes an optional check
   that runs under the write lock right before the write. It withholds the second attempt when
   a newer request has come or the first one is being spoken by then. After the second loss it
   gives up. `_speak`
   then returns the whole reply as dropped, and the existing code records it as
   `not_delivered`. Late words of the request itself, up to the position in the audio at
   which the request was made, don't count as an interruption. `api/voice.py` uses the same
   check before it drops the later parts of an answer.
2. **Log event (FR-005)**, `observability.py`: `test.delivery`, `success` when an answer is
   sent again, only after the write, and `failure` when it isn't delivered, with one reason:
   `caller_spoke`, `no_words`, `newer_request`, `closing` or `budget`. No other field.
3. **Wait before the answer (FR-006)**, `services/conversation.py`: `_remark_spoken` looks
   at the time of the last line that the application sent, a remark or a progress report,
   and at the voice model's words. That time moves from `WaitFeedback.remarked_at` to the
   executor, because a report that names a final state ends the wait before the answer
   comes. The limits stay: 0.5 seconds of quiet, 2 seconds without a word, 8 seconds in
   total, and the time limit of the work. A line that was sent while an earlier one is still
   unspoken or being spoken needs words of its own: its 2 seconds begin when the earlier words
   have ended.
4. **Complete answer (FR-007)**, `services/speech_parts.py`: `answer_parts` puts a fixed
   text before the first part. Together they stay within 500 bytes. `_speak` adds the text
   only when it sends, so the history and the records hold the answer alone.
5. **Fixed sentences (FR-008)**: the failure sentence and "Please clarify your request." go
   through the same wait, text and helper. The failure sentence can come after the time
   limit of the work, so for it the wait and the second attempt have 8 seconds each.
6. **Own words (FR-009)**, `services/wait_feedback.py`: until the first remark or report, the
   next remark is due 10 seconds after the last word of the voice model, and never before
   the 2.5 seconds of today. A new wait starts with the words that the voice model said
   after the caller's last words.
7. **Quiet update (FR-010)**, `services/speech_parts.py`: an instruction instead of a
   sentence.
8. **Documentation (FR-012)**: "Quiet update", "Spoken parts", "Progress" and "Waits" with
   its diagram in `docs/conversation-endpoints.md`, and the new event in
   `docs/runbooks/monitoring.md`.

The existing tests use a voice model that never speaks. They get one that says a word after
an answer, or expect the second attempt where silence is the point.

## Constitution Check

Before design: no violation. After design: no violation.

- The added texts are fixed, and the log event has no content (II, VII).
- Failing tests come first (IX), and the documentation changes with the code (III).
- Each wait is bounded and ends with the call (VI).
- One helper serves three callers, and nothing is configurable (XVI).
- Shared assets and other features' directories stay unedited (XIII). A person approves
  before code (XI).

## Project Structure

Changed: the six modules above, their tests in `code/backend/tests`, and two documents.
New: nothing outside this directory.
