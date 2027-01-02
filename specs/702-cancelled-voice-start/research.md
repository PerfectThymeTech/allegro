# Research: A cancelled voice start frees its test slot at once

## Trial of the design

The results come from a scratch copy outside the repository, with the composed runtime and
controlled doubles for the store and the voice service. Nothing was measured in `int`.

| Case | Before | With the planned fix |
| --- | --- | --- |
| Start cancelled right after the first attempt was stored | still held after 30 seconds | freed by the close, same person starts again |
| Call ends at the same moment | still held after 30 seconds | freed by the close, same person starts again |
| Store fails during the write, attempt stored or not | error at once, slot freed only by the sweep | error at once, slot freed 0.25 seconds after the store is back |

In no case was a connection to the voice service opened. The test clock stands still, so the
sweep frees a slot only where a test moves the clock on.

With the fix, these existing test files passed unchanged, 227 tests in total: `test_admission.py`,
`test_recovery.py`, `test_live_second_attempt.py`, `test_live_second_attempt_limits.py` and
`test_slot_release_failures.py`.

**Not covered**: the repository check and the rest of the backend tests. The voice endpoint tests
take long, also without the fix, and only part of them ran. The tasks and CI run the rest.

## Decisions

**D1: Remove the branch.** The issue suggests it. Since #696, the shared path settles voice
attempts in the form that the store accepts: behind the fence, as unconfirmed.

Rejected: a withdrawal of its own in the first branch. It would copy the shared path.

Rejected: letting the adapter settle the attempt. It never learns which attempt was stored,
because `begin_attempt` raises before it returns it.

Rejected: a faster sweep. It would hide the fault and could free slots that are still closing.

**D2: A new test file.** The evidence of the regression holds only while its file stays as it was
when it failed. A file of its own isn't touched by later changes to the limits of the second
attempt.
