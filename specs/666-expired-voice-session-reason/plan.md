# Implementation Plan: An expired voice session always says that it expired

**Branch**: `copilot/fix-expired-voice-sessions-test` | **Date**: 2026-12-31 | **Spec**: [#666](spec.md)

## Summary

The voice relay and the work on a request replace the reason `session_expired` with another one.
Both now pass it on, and the endpoints close with it as they already do today. Nothing else changes:
no new state, setting, message or waiting time.

Rationale: The endpoints already turn session_expired into 4401 when it reaches them, so it is enough that the voice relay and the work on a request stop replacing it. This keeps the first reason where it is noticed, as the maintainer asked, and leaves every other failure as it is.

Checks: The forced-order tests in quickstart.md fail before the fix and pass after it, the tests for a lost authority and a failed voice model pass before and after it, the test from the issue passes 50 times in a row on a busy machine, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"No independent binding proof for the contract source; only an approved spec selects lightweight","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and asyncio in `code/backend` (FastAPI, `openai-agents`), as today; pytest and the
linters of `ci.py check`. No new dependency, module or setting.

## Design

**1. Voice relay, both endpoints (FR-001, FR-002).** In `adapters/gpt_live.py`, the methods
`send_audio`, `append_context` and `next_event` of `GptLiveSession` turn every refusal into a
failure of the voice model. An `AdmissionError` with the code `session_expired` now leaves them
unchanged. Two things follow without more code:

- `SpeechSegments.next_event` marks a session as ended only for a `PermissionError`. So the relay
  no longer marks an expired session, and a `ping` that comes right after it also finds the expiry
  (4401), not an ended session (4403).
- Both endpoints already close with the reason of the task that failed.

Only `session_expired` passes. A session that is already marked as ended still gives
`live_unavailable`, so a deliberate stop and a failed voice model stay as they are (FR-003).
`append_instructions` stays as it is: its only caller ignores every failure, so it can't change the
reason.

**2. Work on a request, Test page (FR-001).** `ConversationExecutor.process_next` in
`services/conversation.py` closes the session itself after a failure and reports nothing to the
endpoint. When failed work ends a voice session, it now asks admission right there whether the
session has expired. If so, it raises `AdmissionError("session_expired")`, and the endpoint closes
and cleans up as for every other task that fails. Text mode shares this method and keeps its
behavior.

The question is a small method `expired(slot)` in `services/admission.py`. It uses the check that
every part of the runtime already uses, reads only memory, and keeps nothing.

The kind of error doesn't matter for this. So it also covers a call to a customer system: one that
finds the expiry itself, and one that is still running when the session expires. Such a call stops
with a timeout, because it may only run until the session ends. `capability_client.py` stays as it
is.

It raises after the `test.work.failure` diagnostic and before the message about the failed work.
So that diagnostic is still recorded, and the client gets only the reason for the end. The
`test.latency` event of this one request is no longer recorded, because the session is over.

**First cause (FR-003).** A lost authority or a failed voice model marks the session as ended
before anything waits. The check looks at this mark before it looks at the time, so an expiry that
follows can't replace the first reason. This order stays. For work that failed for another reason,
the question comes right after the failure, with no wait in between, so an expiry that comes later
can't replace that reason either.

**Documents.** The error rules in `docs/conversation-endpoints.md` get one sentence: a voice session
that ended because it expired closes with `session_expired`, whichever part notices it first.

**Tests (FR-004, FR-005).** A test forces the order by moving the synthetic clock at the moment a
given part checks the session. No test waits longer than today, and the test from the issue stays
unchanged.

## Constitution Check

Checked before and after the design; no violations.

- **II**: an expired session is refused at the same moment as today. The reason is a fixed word.
- **III**: the document changes in the same commit as the behavior it describes.
- **IV, VI**: no new service, task or wait.
- **VII**: no new event or field. The existing event for a failed session gets the right code.
- **IX**: the regression is committed and seen to fail before the fix. Each place has its own test.
- **X, XI, XIII, XIV**: a person approves before any code. Separate agents review the change, and a
  person merges it.
- **XVI**: one small method; no new module, state, setting or dependency.
- **XVIII**: no instruction, tool, model or routing of an agent changes.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/adapters/gpt_live.py            # voice relay
code/backend/src/caller_runtime/services/conversation.py        # work on a request
code/backend/src/caller_runtime/services/admission.py           # has the session expired?
code/backend/tests/contract/test_voice_endpoint.py              # Test page, forced orders
code/backend/tests/contract/test_caller_voice_endpoint.py       # caller voice, forced orders
code/backend/tests/unit/test_conversation.py                    # customer system, text mode
docs/conversation-endpoints.md                                  # one sentence
```
