# Implementation Plan: A refused voice start gets a second attempt

**Branch**: `copilot/fix-voice-call-retry-issue` | **Date**: 2027-01-01 | **Spec**: [#696](spec.md)

## Summary

If the first attempt is refused or its connection breaks, the runtime closes this connection,
waits one second and makes one more attempt within the same ten seconds. One write to the store
ends the first attempt and records the second. A new entry in the log names each such start.

Rationale: The second attempt belongs in the adapter that starts the voice session, because only it knows why the first one failed, and real and simulated callers both use it. One write for both steps leaves no moment in which a running call has no recorded attempt.

Checks: The regression in quickstart.md fails before the fix and passes after it, the other new tests and the existing tests of voice starts pass, and the repository check, the docs check and Project checks pass.

Evidence: {"track":"standard","reason":"intentChanged, interface, data","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","contract","compatibility","integrity","transition","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15, FastAPI and asyncio in `code/backend`; pytest, ruff and mypy through `ci.py`. No
new dependency, setting, stored field, or message to the browser or console.

## Design

**When there is a second attempt (FR-001, FR-002).** One function in `gpt_live.py` decides it
from the error and the step at which the start failed.

| First attempt | Second attempt |
| --- | --- |
| The connection can't be opened, also with HTTP 429 or 5xx | yes |
| HTTP 401 or 403 while it opens | no, refused sign-in |
| Sending the request fails, or the connection breaks before the answer | yes |
| An `error` event, with any code or none | yes |
| An `error` event with a code for a refused sign-in | no |
| An invalid, too large or changed answer | no |
| The time is over, the runtime already knows that the call has ended, the start was cancelled, or the runtime refuses or can't record the attempt | no |
| The session has begun, but the runtime can't record that | no |

The codes for a refused sign-in are a short fixed list: `invalid_api_key`,
`authentication_error`, `permission_error`, `permission_denied`, `unauthorized` and
`forbidden`.

**The two attempts (FR-003, FR-004).** `GptLiveAdapter.start` keeps its one time limit, now
around both attempts. After a failure from the table it closes the first connection, which may
take at most two seconds. If this fails, or only the pause or less is left, the start ends with
the first failure. Otherwise it waits one second, records the second attempt and sends it on a
new connection. The pause is a constant. During the pause no lock is held, so the runtime can
record the end of the call, and the second attempt is then refused before it is sent. The
connection to the page isn't read during a start. A closed page is therefore noticed after the
start, as today, and the cleanup ends a session that has begun meanwhile.

**One write for both steps (FR-004).** `begin_attempt` can be told which failed attempt it
replaces. The same write then settles this attempt as unconfirmed and records the new one. The
store accepts this only for a first voice attempt without a begun session, so there can never
be a third. The [data model](data-model.md) has the exact rule. If the call ends or the start is
cancelled once the second attempt is stored but before it is sent, `begin_attempt` settles it
before it passes on the refusal or the cancellation, as it does for model attempts. For a voice
attempt, this also stores the end of the call first, because the store accepts an unconfirmed end
only then.

**After a second failure (FR-005).** The second attempt is settled at the release of the call,
as the only one is today. The caller's error and the failure entries come from the second
failure.

**The log (FR-006, FR-007).** `test.live.second_attempt` is a warning with the result of the
start and the fixed code of the first failure. It is written once the second attempt is
recorded. The [contract](contracts/second-attempt-event.md) has its fields. If there was no
second attempt, the first failure is logged as `test.live.failure`, as today.

**Simulated callers (FR-008)** use the same adapter, so this needs a test and no code.

**Tests.** New ones are in `tests/integration/test_live_second_attempt.py`, with one table for
the cases that get a second attempt and one for those that don't. Two existing tests in
`tests/unit/test_admission.py` expect a single connection and change (SC-004).

The [research](research.md) has the trial and the rejected alternatives.

## Constitution Check

Checked before and after the design; no violations.

- **II**: address, identity, encryption and the check of the answer are the same for both
  attempts. The log gets only an error class and a fixed code.
- **III**: the runbook for monitoring gets the entry in the same change. No boundary or flow
  between services changes, so there is no diagram.
- **VI**: at most one more attempt, within the time limit of today. If the service refuses
  because of too many requests, there are at most twice as many starts as today.
- **VII**: the entry follows the shared log format, and a test checks that no text of the
  service gets in.
- **IX**: the regression is committed and seen to fail before the fix.
- **X**: standard track. The change is small and reversible, with no change of trust,
  permissions or sensitive data.
- **XI, XIII, XIV**: approval comes before any test or code in this branch. Separate agents
  review the change, and a person merges it.
- **XVIII**: no prompt, instruction, tool or routing changes, so no evaluation is due.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/
├── adapters/gpt_live.py               # when and how the second attempt is made
├── adapters/admission_repository.py   # the store accepts the one write
├── services/admission.py              # begin_attempt can replace a failed attempt
└── observability.py                   # the new log entry
code/backend/tests/
├── integration/test_live_second_attempt.py   # new
├── unit/test_admission.py                    # two existing tests change, the store's rule
└── unit/test_observability.py                # the outcome of the new entry
docs/runbooks/monitoring.md            # explains the entry
```

## Rollback

Revert the change or deploy the version before it. No data needs to be restored, because that
version can read the records (FR-009).
