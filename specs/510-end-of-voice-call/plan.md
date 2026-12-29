# Implementation Plan: The end of a voice call shows the right result and every word

**Branch**: `copilot/fix-voice-callers-end-cases` | **Date**: 2026-12-29 | **Spec**: [#510](spec.md)

## Summary

Today the app stores the last parts of a call and then sets its result. The fix
turns this around: the first ending sets the result at once, and the parts are
stored afterwards by a task of their own, which uses the app's existing way to
wait for the storage. The end of a call then no longer depends on the storage.

Rationale: The result and the parts are decided at one moment without waiting, so nothing can come in between, and the wait for the storage reuses what already stores the result.

Checks: The tests named in quickstart.md fail before the fix and pass after it, the existing tests for voice and text callers pass, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"intentChanged","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python and asyncio in `code/management`; pytest with a virtual clock and a made-up
runtime. No new dependency, setting, route, stored field, message or log event.

## Design

**The call, `services/voice_conversation.py` (FR-001, FR-003).** One function
without any wait ends the call: the first ending counts, and later ones do
nothing. If the ending is a normal one, it also hands over the open part of both
sides, as far as it was heard. An error, **End call** and a new live version drop
the open part. From this moment the call counts as over, also for **End call**.
The call then stops both sides and passes on the parts that are complete.

**Storing, `services/caller_tries.py` (FR-002, FR-004).** For a voice call, each
part goes into a queue. A task beside the call stores the parts in order with the
existing keeper and `until_stored`, which already stores the result. So the call
closes both sides and gives its places back at its end. The result is stored
after the parts, for every kind of ending. The time of the end is taken when the
call ends.

**End call.** If the call is over already, **End call** no longer stops it. It
waits as long as today for the result, and otherwise says that the end couldn't
be stored yet.

**The start.** A call has begun once its greeting is stored, as today. If the
call ends or fails before that, nothing of it is kept and the start is refused.

**Written conversations** store each message before they go on, with the same
limit as today. They share only the code for the result and **End conversation**.

**Documentation (FR-005).** `docs/management-frontend.md` and
`docs/architecture.md` say what is kept of a part that is cut off, which reason is
the result, and what the page shows while the last parts are stored.

The [research](research.md) has the observations, the limits and the rejected
alternatives.

## Constitution Check

Checked before and after the design; no violations.

- **II, IV, VI**: no permit, role or stored content changes, and logs still hold
  no words. The wait for the storage ends with the app, like the one for the
  result.
- **III**: the documentation changes with the code. The diagram of a voice call
  stays right, because its steps and their order are the same.
- **IX**: the test from the issue is committed and seen to fail before the fix.
- **X, XI, XIII, XIV**: approval comes before any test or code. Separate agents
  review the change, and a person merges it.
- **XVI**: existing functions do the storing and waiting.
- Not affected: I, V, VII, VIII, XII, XV, XVII, XVIII.

## Project Structure

```text
code/management/management_app/services/voice_conversation.py  # the first ending counts
code/management/management_app/services/caller_tries.py        # parts stored beside the call
code/management/tests/integration/test_voice_calls.py          # result, places and parts
code/management/tests/unit/test_voice_conversation.py          # which endings keep the open part
docs/management-frontend.md, docs/architecture.md
```

## Rollback

Revert the commit. Stored calls stay readable, and both corner cases return.
