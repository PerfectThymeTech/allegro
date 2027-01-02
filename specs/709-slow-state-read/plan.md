# Implementation Plan: One slow read of the stored state doesn't end a running call

**Branch**: `copilot/fix-slow-read-state-error` | **Date**: 2027-01-02 | **Spec**: [#709](spec.md)

## Summary

The admission service keeps the last state that the store confirmed. When a check is slow or fails,
a running call goes on with it, and the check once per second tries again. The call ends only when
the last success of that check is 5 seconds ago.

Rationale: This is the smaller design that @marvinbuss [asked for](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8298159838). Every call depends on `admission.py`, so it has to stay easy to read.

Checks: The regression in quickstart.md fails before the fix and passes after it, the other new tests and the existing tests of calls pass, and the repository check, the docs check and Project checks pass.

Impact: Running calls survive short disturbances of the store or the sign-in service. In exchange, a withdrawal that is stored during a disturbance takes effect up to about 6 seconds later than it was stored. Starts, writes, messages and stored data stay as they are.

Rollout: With the next normal deployment of the runtime, first to `int`. There is no setting and no migration, and old and new versions can run side by side.

Success and failure checks: After the deployment, repeat the recorded run of 20 calls in `int`. It succeeds if no call ends because of a single check; lines of `test.check` with `recovered` show calls that were saved. It fails if a voice call ends with the cause `state_store` without a line `ended`, or if a call goes on after a confirmed refusal.

Recovery: Revert the change or deploy the version before it. Nothing stored has to be restored.

Evidence: {"track":"high-risk","reason":"intentChanged, interface, security","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","contract","compatibility","impact","rollout","success and failure checks","recovery","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15, FastAPI and asyncio in `code/backend`; pytest, ruff and mypy through `ci.py`. No
new dependency, setting, stored field or message to the browser or console.

## Design

All limits are in the [contract of the check](contracts/running-call-check.md).

1. **The last confirmed state.** `_confirmed` replaces today's `_media`: one state with its time. Every
   successful read and every own write that succeeded sets it. Today's counter `_writes` stays: a
   read or write that overlapped another own write isn't kept. Otherwise a late answer could put an
   older state in place of a newer one.
2. **The check once per second (`watch`).** If the read is slow or fails, or the sign-in service gives
   no answer, it tries again after 0.25 seconds. When its last success is 5 seconds ago, it raises
   `authority_unavailable`. Meanwhile the end of the time is checked against the last confirmed state.
   Every refusal ends the call at once.
3. **Sound and other output (`check_media`, `check_output`).** A state under half a second old is
   used without a read, as today. Otherwise the read gets 0.3 seconds if a confirmed state under 5
   seconds old exists, and 1 second if not. If it fails, that state counts, and for half a second no
   new read is tried. Without this pause each piece of sound would wait 0.3 seconds again. Here and in
   `watch`, a call that the runtime itself has stopped is refused before any read.
4. **The work of an agent (`check_work`, and the read in `perform` when it belongs to such work).** A
   failed read is repeated every 0.25 seconds within the time of the work, for 5 seconds at most.
   The first read keeps the whole time of the work, as today; only the repeats end after 5 seconds.
5. **The log.** When a disturbance is over or the watch stops during it, `watch` reports it once, and
   the composition writes [`test.check`](contracts/check-event.md) with the ID of the call.

Two small parts outside `admission.py` make this possible. A failed read says whether it was slow or
refused. And "no answer from the sign-in service" becomes its own error: today it looks like a
wrong identity, which would end the call at once.

**Size**: in the trial, `admission.py` has 135 new and 53 removed lines, so it grows by 82. 22 of the
new lines only replace `self.repository.read(` with `self._read(`. The other four source files have
37 new lines together.

## Left out on purpose

- The early end of a text conversation whose model is silent (Q11). It notices an outage at its next
  check, as today.
- The exact reason while an agent works (Q12). A call that ends through another part than `watch`
  can give the browser another existing reason, such as `model_unavailable`.
- The rules for overlapping reads (Q13, Q14) and `check_work` in front of tools and model requests.
  Before anything is sent to a model or a tool, the attempt is recorded with a read and a write of the
  store, as today. So nothing starts without the store.

## Risks

| Risk | Answer |
| --- | --- |
| A call goes on although its right was withdrawn elsewhere | Up to about 6 seconds, and only while the store or the sign-in service gives no answer. The next answer ends it, and no tool or model request starts without the store. |
| Another replica takes over the slot while the call goes on | It does so 20 seconds after the last sign of life, which is stored every 10 seconds. A voice call or simulated caller ends about 5 seconds after its last successful check, well before that. |
| The sound of a call keeps it alive without the identity being checked | The check once per second counts its own successes, and for it a read without the identity isn't one. |
| The repeats add load to a slow store | Each call asks at most about 4 times per second, and all sound checks of a replica share one read. |
| Private text gets into the log | The line has only fixed codes and a number. A test puts a private text into the store's error. |

**Cost**: a healthy call reads the store no more often than today. Own writes and the check once per
second now refresh the state that sound uses, so some reads are no longer needed.

## Tests

The new tests are in `tests/integration/test_slow_state_read.py`, with real endpoints and a store that
disturbs only reads. These existing tests need another setup, and no assertion about the result of a
call changes:

- `test_frame_rate_media_checks_share_one_authority_read_for_at_most_half_a_second` and
  `test_output_authority_check_is_bounded_and_terminal_generation_is_denied`: an own write now counts as
  a fresh state. They let half a second pass first.
- `test_authority_watcher_callback_cannot_block_rechecks_indefinitely`: expects the end after about a
  second and gets the new limit.
- `test_a_store_outage_ends_the_test_and_the_sweep_releases_its_slot_afterwards`: a call now survives its
  outage of 4 seconds, so the outage gets longer.

The [research](research.md) has the trial.

## Constitution Check

Checked before and after the design; no violations.

- **II**: a confirmed refusal still ends the call at once. What changes is the time without any
  answer, from about 1 to 5 seconds.
- **III**: the architecture page and the runbooks change with the code. No boundary or flow between
  services changes, so there is no diagram.
- **VI, VII**: the repeats are bounded in time, only reads are repeated, and the entry follows the
  shared log format.
- **IX**: the regression is committed and seen to fail before the fix.
- **X**: Enhanced, because a call may act for longer on a right that was withdrawn. Threats,
  failures, cost and recovery are above. The owner of the runtime and its security has to review
  the design before the approval, so the approval question asks for both.
- **XI, XIII, XIV**: a person approves before any test or code in this branch. Separate agents
  review the change, and a person merges it.
- **XVI**: no new module or setting.
- **XVIII**: no prompt, instruction, tool or routing changes, so no evaluation is due.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/
├── services/admission.py               # the five points
├── adapters/admission_repository.py    # slow or refused, as the cause of a failed read
├── adapters/workload_identity.py       # no answer is told apart from a wrong identity
├── composition.py                      # writes the line with the ID of the call
└── observability.py                    # the new log entry
code/backend/tests/
├── integration/test_slow_state_read.py # new
├── integration/test_slot_release_failures.py, unit/test_admission.py   # setup, see Tests
└── unit/test_observability.py          # the new entry
docs/architecture.md, docs/conversation-endpoints.md, docs/runbooks/monitoring.md, docs/runbooks/scaling.md
```
