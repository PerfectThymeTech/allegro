# Implementation Plan: A simulated caller that says nothing for a moment stays in the call

**Branch**: `copilot/fix-caller-silence-error` | **Date**: 2026-12-31 | **Spec**: [#682](spec.md)

## Summary

The first change repairs the seen failure: a voice caller that goes on without words waits.
The second asks the caller's model once more when its answer can't be used, in calls and in
text conversations. The third puts the reason into the log when the model ended a call.

Rationale: The runtime already checks each answer and already lets a caller wait, so the repair is one changed check and one small function that voice and text share. The console needs nothing new, because every message and code that it gets exists today.

Checks: The regression in quickstart.md fails before the fix and passes after it, the table for the second request and the test for the reason in the log pass, the existing tests keep their results except the one unit case that refuses an empty message, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"intentChanged, interface","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","contract","compatibility","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and asyncio in `code/backend` (FastAPI), as today; pytest and the linters of
`ci.py check`. No new dependency, module or setting.

## Design

**1. No words means wait (FR-001).** In `domain/caller_voice.py`, `CallerWords` no longer
refuses `go_on` with an empty message. `check_words` turns `go_on` into `wait` when nothing
is left of the message after `readable()` and without spaces. `answer()` in
`api/caller_voice.py` already handles `wait`: it says nothing and sends `turn` with
`next: "wait"`.

**2. Asked once more (FR-002 to FR-004, FR-006).** One new function `asked_twice` in
`services/judging.py` gets the request and the check of its answer:

- It asks, checks, and after a refusal asks and checks once more. A second refusal is
  passed on.
- `unusable_answer` is asked again at once. `capacity_unavailable` and
  `upstream_unavailable` are asked again after one second (`BUSY_SECONDS`), but only in
  calls: in text conversations the console already does this. `too_long` is never asked
  again.
- One limit of 30 seconds (`ANSWER_SECONDS`, as today) covers both requests and the second
  between them. When it's over, the refusal is `unusable_answer`, as for a late answer
  today.

In a call, `answer()` builds the question once per turn and uses it for both requests,
because building it adds what Allegro said to the conversation. It now counts requests
instead of turns against the limit of 200. `turns` in the log stays the number of turns. In
text, `JudgeService.caller_turn` uses the same function with `check_turn`, which already
refuses `go_on` without words. Each text request first checks that a conversation slot is
free, so people still come first. If none is free, the console waits and asks again, as today.

**3. The reason in the log (FR-005).** `answer()` raises `caller_failed` together with the
code of the last refusal. The handler that ends the call puts this code into
`evaluation.caller_voice` as `refusal`, only for `caller_failed`. `observability.py` allows
the field with the closed list of `RefusalCode`. The console gets the same message as today.

**Documents (FR-007).** `docs/conversation-endpoints.md` changes with the behavior it
describes.

Rejected alternatives are in the [research](research.md).

## Risks

- A second request costs one more request to the model, at most once per turn and within the
  limit of 200.
- A text request can hold its place in the runtime longer than one quick refusal today, but
  never longer than one slow answer today.
- The cause of the seen call isn't proven. If it was another one, the second request can
  help there too, and the log now names it.

Recovery: Revert the commits and deploy the runtime again. Nothing stored changes.

## Constitution Check

Checked before and after the design; no violations.

- **II**: the same data goes to the same model, and what Allegro said stays data. No new
  input is trusted.
- **III**: the documents change in the same commits.
- **IV, VI**: no new service or message. Both requests end after 30 seconds together, or
  with the call.
- **VII**: one closed field in an existing event, without content.
- **IX**: the regression is committed and seen to fail before the fix. Due before merge: it
  passes, and Project checks is green.
- **X, XI, XIII, XIV**: a person approves before any code. Separate agents review the
  change, and a person merges it.
- **XVI**: one function with two users, one constant, and no new module, setting or
  dependency.
- **XVIII**: no agent's instructions change, and those of the caller's model stay.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/domain/caller_voice.py       # no words means wait
code/backend/src/caller_runtime/services/judging.py          # asked_twice, used for text
code/backend/src/caller_runtime/api/caller_voice.py          # used for calls, limit, reason
code/backend/src/caller_runtime/observability.py             # one field
code/backend/tests/contract/test_caller_voice_words.py       # new: the regression
code/backend/tests/contract/test_caller_voice_endpoint.py    # second request, reason
code/backend/tests/contract/test_caller_turn_endpoint.py     # second request in text
code/backend/tests/unit/test_caller_voice.py                 # an empty message is allowed
docs/conversation-endpoints.md
```
