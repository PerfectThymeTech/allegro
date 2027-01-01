# Implementation Plan: No long pause after the first sentence of an answer

**Branch**: `copilot/bug-fix-allegro-pause-issue` | **Date**: 2026-12-31 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/675-pause-after-first-sentence/spec.md`

## Summary

The rest of an early answer no longer waits for GPT-Live's confirmation of the first sentence. It
goes out as soon as it is written and the voice has said its first word. The log gets one new value,
how long the finished rest waited, and its pause stays the silence before the rest.

Rationale: Removing one wait is the smallest change that ends the delay on our side, and the first word of the first sentence stays as the safeguard for the order (Q1, Q2).

Checks: The failing test first, then the files named in each task, `ci.py check` after each task, `verify_docs.py` for the documents, and `Project checks` as the full suite.

Evidence: {"track": "standard", "reason": "intentChanged, interface", "required": ["spec", "ledger", "scope", "expected outcome", "requirement link", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "contract", "compatibility", "tasks", "reproducer and linked fix", "failed reproduction", "passing regression", "current scope"]}

## Technical Context

**Language/Version**: Python 3.15 (backend)

**Primary Dependencies**: FastAPI and the present GPT-Live connection; nothing new

**Storage**: None

**Testing**: pytest with the scripted voice of `tests/integration/test_early_answer.py`

**Target Platform**: Linux container (caller runtime)

**Project Type**: Web service

**Performance Goals**: 90 % of the pauses at most 0.6 seconds in the next recorded run (SC-002), and
the time to the answer not longer than in run 23 (SC-003)

**Constraints**: The first sentence starts as soon as now. No text, voice, setting or prompt changes.

**Scale/Scope**: Three source files, about 30 changed lines

## Design

### 1. The rest doesn't wait for the confirmation (FR-001, FR-002, FR-003)

In `services/conversation.py`, `_give` waits in `_part_taken` before each further part. That wait
stays between the pieces of one text (`index > 0`) and goes away before the first piece of the rest.

| Step | Today | After the change |
| --- | --- | --- |
| The whole answer is written | needed | needed |
| First word of the first sentence was heard | needed | needed (the safeguard) |
| Confirmation of the first sentence, or 2 seconds | needed | not needed |
| Pieces of a rest over 500 bytes | each after the confirmation of the one before | unchanged |

A first sentence over 500 bytes is itself sent in pieces. Those keep their pacing, and only the rest
after them skips the wait.

### 2. What stays as it is (FR-004, FR-005, FR-006)

- The first sentence is given at the same moment, with the same text.
- `_early_ended` still waits until the first sentence was given and heard. A rest never comes alone
  or before the sentence, and one connection keeps the order.
- Right before the write, the budget, an interruption and a newer request are checked as today.
- An interruption after the rest went out is handled by GPT-Live. `_rest_lost` still notices a rest
  that nobody heard and records it as not delivered.
- A late confirmation of the first sentence is still cleaned up (`acknowledged(..., within=0)`).

### 3. A breath doesn't count as the begin of the rest (FR-005, FR-006, FR-009, Q5)

The watch over the rest (`_rest_lost`) takes any words of GPT-Live after a gap of 0.5 seconds as the
begin of the rest. Once the rest goes out during the first sentence, that gap can be a breath inside
this sentence. In a discarded trial, a rest that was then lost through an "okay" of the caller was no
longer given again after a late confirmation. Today it is.

So such a gap counts only when GPT-Live's words before it end a sentence (`.`, `!`, `?` or `…`). The
two other signs stay: more words than the first sentence has, and the first words of the rest. In the
trial the lost rest was given again in all cases, and no further existing test changed.

### 4. How long the finished rest waited (FR-008)

`Turn` in `services/turn_timing.py` keeps the time from `written` to the first `handed_over` of the
rest. `_report` writes it as `rest_wait_seconds`, and `observability.py` allows the name. A second
attempt doesn't change it. A rest that was never given leaves it out.

### 5. The pause stays the silence before the rest (FR-009, Q4)

Today a turn takes the **first** silence of 0.2 seconds after the rest was given, and ends there.
Once the rest goes out during the first sentence, that can be a breath inside it. In a discarded
trial the same sound gave 0.3 instead of 1.5 seconds.

- From the moment the rest was given, `Turn` keeps the **longest** silence.
- When the present watch (`_rest_lost`) hears the words of the rest, also after a second attempt, it
  calls the new `TurnTiming.rest_begun(task_id)`. The next sound ends the turn. Waiting for that
  sound covers words that arrive before their sound.
- If the watch never hears the rest, the turn ends with the next turn, a failure or the call, as
  today for a rest without a pause.

The live event `turn.timing` is sent at the same point: when the rest begins or the turn ends.

## Existing tests to adapt

A discarded trial of the whole change ran these files. Only these tests changed their result:

| Test | Why | Change |
| --- | --- | --- |
| `test_early_answer.py::test_the_watch_starts_when_the_rest_is_written` (4 cases that hold the acknowledgement) | That hold no longer exists | Drop the hold; the four cases that hold the write stay and prove the same |
| `test_conversation.py::test_long_speech_reply_is_delivered_in_paced_parts[interrupted]` | The first piece of the rest is out before the interruption | Expect two parts, and the later pieces dropped into the quiet note |
| `test_turn_timing.py::test_an_early_answer_counts_from_its_first_word_and_shows_the_pause` and `..._after_other_speech_without_a_pause_is_an_estimate` | The turn now ends when the rest has begun | Report the begin of the rest, and expect the new field |

## Limits that are known

- **GPT-Live's own share is unknown.** If it needs long to go on although it has the rest, this
  change can't shorten that. `rest_wait_seconds` near zero with a long pause shows it (Q2).
- **That GPT-Live finishes the first sentence is an assumption.** It happens today when the
  confirmation comes quickly. No trial with the real voice measured it, and the run will show it.
- **The begin of the rest is recognized by its words.** GPT-Live can use its own, and in doubt the
  rest counts as begun, as in the present watch. A gap between two short sentences that were given
  together as the first part still counts as well.
- **The logged pause can then be too short**, also if the words of the rest arrive while the first
  sentence still sounds. Step 4 of the [quickstart](quickstart.md) compares it with recorded calls.

## Rollout and rollback

The change goes out with the next deployment, without a setting or a data change. @marvinbuss then
starts the recorded run (Q3). Reverting the commits restores the present behavior.

## Constitution Check

*Checked before and after the design.*

| Principle | Result |
| --- | --- |
| III Documentation | `docs/conversation-endpoints.md` and `docs/runbooks/monitoring.md` change in the same commits as the code |
| VII Observability | One log field with a fixed name and a time in seconds, no words of the call |
| IX Tests | The failing test comes first; each change brings its tests |
| X Risk | Standard: small, reversible, no access, security or data change. Due before approval: this plan and tasks. Due before merge: green checks and the independent reviews |
| XIII Shared assets | None change |
| XIV Reviews | Separate agents review, a person merges |
| XVI Simplicity | One wait removed; the present watch is reused, with no new task, setting or timer |
| XVIII AI behavior | No prompt, instruction, tool or routing changes. The recorded run after the deployment checks the spoken result |

No violation. The other principles aren't touched.

## Project Structure

```text
specs/675-pause-after-first-sentence/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md, tasks.md
├── contracts/turn-log-fields.md
└── gates.md, questions.md, checklists/requirements.md

code/backend/src/caller_runtime/
├── services/conversation.py     # the rest skips the wait; a breath isn't its begin; reports it
├── services/turn_timing.py      # rest_wait_seconds, longest silence, rest_begun
└── observability.py             # allows the new field

code/backend/tests/
├── integration/test_early_answer.py
└── unit/test_turn_timing.py, test_observability.py, test_conversation.py

docs/conversation-endpoints.md, docs/runbooks/monitoring.md
```
