# Feature Specification: Voice call tests wait for the released greeting

**Issue**: [#387](https://github.com/PerfectThymeTech/allegro/issues/387)

**Observed behavior**: A voice call test releases a greeting request that it
held back and stops the call at once. If the request needs a few more
milliseconds, the call truthfully reports its cleanup as `pending`, and the
required check fails although the product is correct.

**Expected behavior**: The test stops the call only after the released greeting
request has finished, so it fails only when the runtime handles the handover or
the cleanup wrongly.

```sdd-scope
{
  "repair": true,
  "expected": "After the released greeting request has finished, stopping the call reports cleanupStatus complete in every run of the affected voice call tests.",
  "source": {
    "kind": "manual",
    "revision": "5757d84b36e244037a642bae8c57008c0c483bc2",
    "reference": "docs/conversation-endpoints.md#L351-L352",
    "authority": "Maintained endpoint documentation: cleanupStatus is complete once the slot is released, so a stop while a request still holds the slot may report pending."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only backend test code changes; issue 387 limits the fix to tests."},
    "intentChanged": {"value": "no", "fact": "The tests keep every assertion, including cleanupStatus complete; only the moment of the stop changes."},
    "interaction": {"value": "no", "fact": "No page, control or text is touched."},
    "interface": {"value": "no", "fact": "Voice messages, fields and codes stay as documented."},
    "data": {"value": "no", "fact": "No stored field or format changes."},
    "access": {"value": "no", "fact": "Sign-in, roles and admission checks are untouched."},
    "security": {"value": "no", "fact": "No runtime code, trust boundary or validation changes."},
    "privacy": {"value": "no", "fact": "The tests use synthetic content only and log nothing new."},
    "breaking": {"value": "no", "fact": "No shipped behavior changes, so no client is affected."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten."},
    "irreversible": {"value": "no", "fact": "Reverting the test change restores the previous state."}
  }
}
```

**Feature Branch**: `copilot/fix-voice-test-assertion-error`

**Created**: 2026-12-26

**Status**: Draft

**Input**: "[Bug]: Voice test stops the call before the released greeting has
finished"

## User Scenarios & Testing

### User Story 1 - Trust a red voice call test (Priority: P1)

As a maintainer, when a voice call test fails in the required check, I want it
to point to a real fault, so that I don't repeat a run of about 40 minutes for
nothing.

**Why this priority**: It is the only story. The false failure blocks unrelated
pull requests, such as #362.

**Independent Test**: Make the held greeting request take longer after its
release, and run the affected tests with and without the correction.

**Acceptance Scenarios**:

1. **Given** a call whose greeting was skipped because of a delegation, **When**
   the held greeting request is released and needs more time, **Then** the test
   waits for it, stops the call and sees the cleanup as `complete`.
2. **Given** a call whose greeting was skipped because the caller spoke first,
   **When** the held greeting request is released and needs more time, **Then**
   the result is the same.
3. **Given** a released greeting request that never finishes, **When** the test
   waits for it, **Then** the test fails within a bounded time.
4. **Given** a runtime that doesn't free the call's slot at the stop although
   the request has finished, **When** the call is stopped, **Then** the test
   still fails.

### Edge Cases

- **The greeting is skipped before its request was sent.** The test must not
  wait for a request that never comes.
- **The request was answered, but the runtime still holds the slot for it.**
  This doesn't count as finished: a stop would still report `pending`.

## Requirements

### Functional Requirements

- **FR-001**: The quiet handover test and the skipped greeting test MUST stop
  the call only after the released greeting request has finished and no longer
  holds the call's slot.
- **FR-002**: The wait MUST end on that observed condition, not after a fixed
  time, and MUST fail the test if the condition isn't reached within a bounded
  time. It replaces the fixed 0.2 seconds in the skipped greeting test.
- **FR-003**: All existing assertions of the changed tests MUST stay as they
  are, including the cleanup result `complete`.
- **FR-004**: Product code and documented product behavior MUST NOT change.

## Success Criteria

### Measurable Outcomes

- **SC-001**: With a delay added to the released request, each affected test
  fails in every run before the correction and passes in every run after it.
- **SC-002**: The affected tests pass in 50 consecutive runs under processor
  load, without retries.
- **SC-003**: All other backend tests pass unchanged.

## Assumptions

- The runtime is right to report `pending` here: in the failed run, the log
  shows the completed cleanup 3 ms after the call ended.
- The affected tests are the two that the issue names, unless the answer to Q1
  in [questions.md](questions.md) adds the other two with the same fault.
- Out of scope: runtime changes, retries of failed tests, and the time that the
  required check takes.
