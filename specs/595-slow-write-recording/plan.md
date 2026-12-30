# Implementation Plan: One slow write no longer ends a recording

**Branch**: `copilot/fix-storage-timeout-issue` | **Date**: 2026-12-30 | **Spec**: [#595](spec.md)

## Summary

The function that writes to the storage repeats a write that failed, for up to 30 seconds.
Every attempt sends the same bytes with the same position as its condition. If the storage
answers that the recording is already longer, the write has arrived and isn't repeated.
Meanwhile the sound of the call waits in the queue that exists today, which gets larger.

Rationale: The storage itself refuses a second copy at an old position, so one loop in one place is enough. It needs no second queue, no reading of the recording and no new right.

Checks: The regression in quickstart.md fails before the fix and passes after it, the tests for a lasting fault, faults that repeating cannot cure, the limits and the log line pass, the existing recording tests pass, and the repository check and Project checks pass.

Evidence: {"track":"high-risk","reason":"intentChanged, privacy","required":["spec","ledger","scope","expected outcome","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","impact","rollout","success and failure checks","recovery","tasks","current scope"]}

## Technical Context

Python 3.15 and asyncio in `code/backend`, `azure-storage-blob` 12.31.1; pytest. No new
dependency, setting, permission, alert, page or Terraform change.

## Design

**`adapters/recording_store.py`: the one place that repeats (FR-001 to FR-003, FR-005).**
`_write` becomes a loop that creating and appending share. It gets a function that makes a
new request for each attempt. `retry_total=0` stays, so the Azure SDK doesn't repeat on its
own.

- **Time**: each attempt has 2 seconds, as today, with 1 second between attempts. The last
  attempt ends at the latest 30 seconds after the first one failed. The next write starts a
  new count. The three times are constants of the module.
- **Repeated**: a timeout, a lost or refused connection, and the answers 408, 429, 500, 502,
  503 and 504. Everything else, such as a refused right or a deleted recording, ends the
  recording at once.
- **Append that already arrived**: the storage answers 412 `AppendPositionConditionNotMet`.
  Only this runtime writes to the recording, the position was confirmed before, and an
  append blob never gets shorter. So the block is in it, once. This also holds for a first
  attempt, because the HTTP client can send a request twice on a lost connection. An
  attempt that reaches the storage late is refused by its own condition.
- **Create that already arrived**: "already exists" after a failed attempt is our own
  recording, because its ID is random. On the first attempt it stays a `collision`, as today.
- **Reason**: `storage_timeout` if the last attempt timed out, otherwise
  `storage_unavailable`. A write that is still failing when the time after the call is over
  keeps this reason instead of `drain`.

**`services/recording.py`: the queue (FR-004, FR-006, FR-007).** Its limits grow from
512 frames and 256 KiB to 6,144 frames and 3 MiB for each recording. That is 32.8 seconds of
both directions: the 30 seconds and the 2 seconds of the first attempt. Five recordings hold
at most 15 MiB of sound, about 19 MiB with its objects. At the limit the recording ends with
`queue_full`, as today. The call only puts sound into the queue and never waits, as today.

**`services/recording.py`: the time after the call (FR-007).** It stays at 15 seconds. As
today, the last 2 of them are kept for the closing block, so the work ends after 13 seconds if
a closing block could be written safely. While a create or an append is under way there is no
such block. That write may then use the time up to 15 seconds and is cancelled there. If it
succeeds, the rest is written until the same limit.

**Log line (FR-008).** `recording.recovered` with outcome `success`, the reason of the last
failed attempt, the hashed reference of the recording and the duration of the fault in
milliseconds. It goes through the existing check of recording events in `observability.py`.
`composition.py` passes the telemetry to the store. The alert counts only
`recording.failed`, so the line raises none.

**Documentation (FR-009).** The queue in `docs/capacity.md`, the sentence about storage
failures in `docs/architecture.md`, the advice on timeouts in `docs/runbooks/recordings.md`,
and the new event in `docs/runbooks/monitoring.md`. The last one also says that
`caller.recording.store.duration` now includes repeated attempts.

**Tests.** One table in `test_recording_failures.py` records a call through the real store
code and a synthetic append blob that checks positions. It compares the stored sound with
the sound of the call (SC-001). A lasting fault is tested next to it (SC-002). The existing
tests of the live call (SC-003) and of the full queue (SC-004) get the new values.
A clock that the test controls checks the limits of 30 seconds for a fault and of 13 and 15
seconds after the call. The scenario with five calls at once gets one short fault through the
real store: all five recordings are complete, the queues stay within the limit, and the delay
of the sound stays within the tolerance of that scenario (SC-003, SC-004).

The [research](research.md) has the trials and the rejected alternatives. The
[data model](data-model.md) lists the states of a write.

## Sound that waits in memory

The track is Enhanced (constitution X; `high-risk` in the harness), because the handling of
sensitive data changes: raw sound of a call waits in memory in a larger amount and for longer.

- **Exposure**: up to 3 MiB or 6,144 frames of uncompressed sound for each recording, about
  19 MiB with its objects for five. The 30 seconds limit one fault, not the age of a piece of
  sound: references of a recording can last for the call and up to 15 seconds after it. No sound
  reaches a log, a metric, a trace or a disk of the runtime. Who can play a recording, the
  notice and the retention stay.
- **What clears it**: after the call stops or fails, after an overflow or at a shutdown, no new
  sound is accepted, and the sound that waits is still written within the 15 seconds. If the
  recording itself fails, the sound that waits is dropped. The end of the capture clears the
  queue and the closing block, also when it is cancelled before it starts. The encoder and a
  write that is being repeated hold sound until they return. Clearing references isn't a secure
  erasure: the memory can keep the bytes until it is used again.
- **Failure**: at the limit of the queue or of the time, only the recording ends, as incomplete.
  If the replica stops, the sound that waits is lost with its memory.
- **Cost**: about 19 MiB is 1.9 % of the 1 GiB of a replica, before the encoder and the storage
  client. A lasting fault in five recordings leads to at most about 150 attempts, five at a time.
- **Review**: a review agent that had no part in the design or the code reviewed privacy,
  capacity and reliability at `83174dd7` ([result](https://github.com/PerfectThymeTech/allegro/pull/597#issuecomment-8212696697)). The review
  by the affected owners stays due before anybody else gets access, before real callers and
  before any other environment.

Impact: raw sound of recorded test calls stays in memory in a larger amount and for longer. Calls, access, notice, retention and stored recordings stay as they are.

Rollout: one release of the backend image, without a setting, a migration or an order of steps. Only `int`, with made-up data and one person, until the affected owners have reviewed it.

Success and failure checks: success is a complete recording with one `recording.recovered` line after a short fault. Failure is `recording.failed` with `queue_full` or a storage reason during a short fault, or a replica whose memory gets close to its 1 GiB.

Recovery: deploy the image before this change, or switch recording off with `enabled: false`. The sound in memory is gone with the replica, and stored recordings stay playable.

## Known limits

- **Catching up**: after a fault of 32 seconds in five recordings at once, on half a CPU, the
  event loop paused for up to 101 ms while the waiting sound was compressed. Five recordings
  without a fault already reach 85 ms when their windows end together. One recording
  reached 24 ms. The calls themselves never wait for a write.
- **Create sent twice by the HTTP client**: if the connection is lost during the first
  attempt to create, the client may repeat it unseen and get "already exists". The recording
  then ends as `collision`. Treating this as our own could write into a foreign recording.
- **A fault of almost 30 seconds**: attempts start 1 to 3 seconds apart, and none may end
  after the 30 seconds. If the storage works again only in the last 3 seconds, the recording
  can still end as incomplete. A later last attempt would break SC-002.
- **Two long faults in a row**: if the second one starts before the queue is empty, the
  limit can be reached before 30 seconds.
- **A late write near the end**: if a write succeeds between 13 and 15 seconds after the call
  and more sound is left at 15 seconds, no closing block can follow. The stored part stays
  playable, and the recording counts as incomplete, as after any write that was cut off.

## Constitution Check

Checked before and after the design; no violations.

- **II**: no new right, and the log line has no sound, text or personal data. The recording
  ID is hashed, as in the other events.
- **III**: the documents change in the same commits as the behavior.
- **VI**: the queue and the time stay bounded, and nothing waits on the path of the call.
- **VII**: a survived fault is visible with a fixed event name and reason.
- **IX**: the regression is committed and seen to fail before the fix.
- **X**: Enhanced, with the analysis and the review in *Sound that waits in memory*. The review
  uses the rule *One person in `int`*.
- **XI, XIII, XIV**: approval comes before any test or code in this branch. The changes after
  the review of `83174dd7` are approved in [this comment](https://github.com/PerfectThymeTech/allegro/pull/597#issuecomment-8212697277).
  Separate agents review the change, and a person merges it.
- **XVI**: one loop in an existing function; no new module, setting or class.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/adapters/recording_store.py      # the repeat
code/backend/src/caller_runtime/services/recording.py            # limits of the queue
code/backend/src/caller_runtime/observability.py                 # the log line
code/backend/src/caller_runtime/composition.py                   # passes the telemetry
code/backend/tests/integration/test_recording_failures.py        # regression, lasting fault, limits
code/backend/tests/load/test_recording_capacity.py               # five recordings with a fault
code/backend/tests/unit/test_recording_store.py                  # attempts and answers
code/backend/tests/unit/test_recording_events.py                 # the log line
docs/capacity.md, docs/architecture.md, docs/runbooks/recordings.md, docs/runbooks/monitoring.md
```

## Rollback

Revert the fix commits. No data or configuration needs to be restored.
