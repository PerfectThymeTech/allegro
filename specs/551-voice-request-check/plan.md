# Implementation Plan: In voice calls, every request with words reaches an agent

**Branch**: `copilot/fix-voice-call-extra-check` | **Date**: 2026-12-29 | **Spec**: [#551](spec.md)

## Summary

The runtime no longer asks a model whether a voice request is clear. After the
transcription wait, a request with words goes straight to the active agent with
the shared history. A request without words still gets "Please clarify your
request.". This is almost only removed code.

Rationale: The active agent already gets the whole conversation, including the caller's words and the mark for a partial transcript, so it can judge a request better than a separate call that may only say yes or no.

Checks: The regression in quickstart.md fails before the fix for a vague request and passes after it, its case without words passes before and after, the changed voice tests pass, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"intentChanged","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15, asyncio and the OpenAI Agents SDK in `code/backend`; pytest. No new
dependency, setting, stored field, message or log event.

## Design

**`services/conversation.py` (FR-001, FR-002, FR-003, FR-005).**

- `TaskClarity` and `_clear_task` go, with the import that only they used.
- `_execute` takes the transcribed words after the transcription wait, as today.
  It sends "Please clarify your request." only if there are none. Otherwise it
  marks the request as ready and starts the agent loop, both as today.
- `submit_delegation` loses `unambiguous` and `requires_clarity_check`. The request
  counts as not ready until its words are there, which is the existing default.

**`services/delegation.py` and `api/voice.py`.** The field and the arguments of the
check go. A comment that mentions it is reworded.

**What stays (FR-004, FR-006).** The recording of the caller's words, the `partial`
mark, the recording of the agent's answer, the instructions, the wait and all limits
aren't touched. The agent gets the step and the time that the check used.

**Tests (SC-001, SC-002).** One regression runs through the voice WebSocket. A vague
first request must reach Routing with exactly one model call, and a request of only
spaces must cause none. It replaces the existing test of the check on the same path.
The other tests lose the stand-in for the check. Where they counted its call or its
four seconds, they now expect the behavior without it. The test that judged "And the
second one?" with the whole history now shows that the agent gets that history. It
also shows that the agent's own question is there when the caller replies (FR-004).

**Documentation (FR-007).** `docs/architecture.md`, `docs/conversation-endpoints.md`,
`docs/configuration-guide.md`, `docs/environments.md`, `docs/runbooks/monitoring.md`
and `docs/runbooks/platform.md` no longer describe the check. `docs/capacity.md` keeps
its measurement and says that the check is gone. No diagram shows the check.

The [research](research.md) has the trial of this design and the rejected
alternatives. The [data model](data-model.md) lists what happens to a request.

## Work with pull request #546

#546 changes the same functions, but not the check. This change starts from `main`.
Once #546 is merged, `main` is merged here again, and both changes are kept: its
handling of the "Please clarify your request." sentence stays, for requests without
words. Then the voice tests run again.

## Constitution Check

Checked before and after the design; no violations.

- **II, IV, VI**: the check never allowed an action. The checks of permissions,
  confirmations, steps and time stay, and each voice request makes one model call less.
- **III**: the documentation changes together with the behavior.
- **VII**: `test.delegation` keeps its codes and fields.
- **IX**: the regression is committed and seen to fail before the fix.
- **X, XI, XIII, XIV**: approval comes before any test or code in this branch. Separate
  agents review the change, and a person merges it.
- **XVI**: code is removed and nothing replaces it.
- **XVIII**: prompts, instructions and tools stay, but more requests reach an agent.
  Before the release, a person makes the Test Lab check of quickstart step 5 and links
  the result from the release record or the pull request.
- Not affected: I, V, VIII, XV, XVII.

## Project Structure

```text
code/backend/src/caller_runtime/services/conversation.py   # the check goes
code/backend/src/caller_runtime/services/delegation.py     # its field goes
code/backend/src/caller_runtime/api/voice.py               # its arguments go
code/backend/tests/integration/test_conversation.py        # regression
code/backend/tests/                                        # tests that expected the check
docs/                                                      # seven pages, see above
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored; the check
returns.
