# Feature Specification: The keyboard test of the comparison waits for the confirmed end

**Issue**: [#670](https://github.com/PerfectThymeTech/allegro/issues/670)

**Observed behavior**: A browser test of the comparison in Test Lab fails at random, and a
second one can. The first goes back to the session and expects the focus on "Compare with…". If
it is faster than the confirmation that the replay has ended, the button is still disabled and
the page puts the focus on the conversation instead.

**Expected behavior**: Both tests go back only after the page has handled the confirmed end.
A new test goes back before that and expects the focus on the conversation.

```sdd-scope
{
  "repair": false,
  "expected": "The browser tests of the comparison don't depend on whether the end of the replay is confirmed before or after going back, both orders are tested, and the page doesn't change.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only browser tests of the management application and the testing guide change."},
    "intentChanged": {"value": "no", "fact": "The page keeps the behavior of FR-010 and FR-014 of spec 159, and the tests keep proving it."},
    "interaction": {"value": "no", "fact": "No page, text, control or look changes."},
    "interface": {"value": "no", "fact": "No request, answer or contract changes."},
    "data": {"value": "no", "fact": "No stored field or format changes."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "No check of access or of the session changes."},
    "privacy": {"value": "no", "fact": "The tests use made-up data only, as before."},
    "breaking": {"value": "no", "fact": "Nothing that people or other systems use changes."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous tests."}
  }
}
```

Visual decision: no visual change. Only tests change.

Diagram decision: not required

**Feature Branch**: `copilot/bug-fix-keyboard-test-failure`

**Created**: 2026-12-31

**Status**: Draft

**Input**: "[Bug]: The keyboard test of the comparison in Test Lab fails at random"

**Restores**: no requirement of an earlier spec. The page meets
[spec 159](../159-test-lab-replay-compare/spec.md); only its test depends on the order.

## What was observed

- The test `test_keyboard_compares_with_another_version_and_goes_on_writing` failed once, in
  [this run](https://github.com/PerfectThymeTech/allegro/actions/runs/52919704408/attempts/1)
  of a pull request that doesn't change the console.
- "Replay finished." and "Back to session" appear before the end is confirmed.
- With the confirmation held back in a trial copy, the test failed in all three variants, on
  the focus check that failed in CI. This confirms the cause that the issue names.
- `test_a_voice_session_on_a_draft_is_replayed_as_the_understood_words` in the same file goes
  back in the same way and expects the focus on "Replay as text". It failed in the same trial
  for the same reason. The issue doesn't name it, but it belongs to this change (Q1).
- No test checks the focus after going back early. Two tests go back early:
  `test_stop_and_leaving_send_nothing_more_and_end_the_test` checks only whether writing is
  possible, and `test_the_reason_of_an_ended_session_is_there_after_every_comparison` checks
  only the notice. So the second case is new.

## Clarifications

### Session 2026-12-31

- Q1: Should this change also fix the voice test, and how often must it pass in a row with all
  CPUs busy? → Yes, and three times, because the held confirmation is the real proof. If the
  time of the session gets short, 10 times are enough for the keyboard test
  ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/671#issuecomment-8248065283))
- Q2: How often must the new test pass? → As often as the keyboard test, in the same rounds
  (agent decision Q2)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A right page doesn't fail the test (Priority: P1)

A maintainer puts a finished pull request into the merge queue. The tests of the comparison
pass however late the end of the replay is confirmed.

**Why this priority**: Each random failure throws a finished pull request out of the queue.

**Independent Test**: Run the corrected tests with the confirmation held back, and several times in
a row with all CPUs busy.

**Acceptance Scenarios**:

1. **Given** the confirmation is held back, **When** each of the two tests of today goes back,
   **Then** it fails on the focus check, which proves the cause.
2. **Given** "Replay finished." is shown and the end isn't confirmed yet, **When** the
   corrected keyboard test runs, **Then** it goes back only after the page has handled the
   confirmation, and the focus is on "Compare with…".
3. **Given** the same, **When** the corrected voice test runs, **Then** it waits in the same way,
   and the focus is on "Replay as text".
4. **Given** the end is never confirmed, **When** a corrected test runs, **Then** it fails after
   an upper limit.

---

### User Story 2 - Going back early is tested too (Priority: P1)

A developer breaks the rule that the focus moves to the conversation when the button can't
take it. A test fails.

**Why this priority**: A keyboard user would lose the place on the page, and no test would
notice.

**Independent Test**: Hold the confirmation, go back and check the focus.

**Acceptance Scenarios**:

1. **Given** "Replay finished." is shown and the confirmation is held back, **When** the
   person goes back, **Then** the focus is on the conversation, and "Compare with…" is disabled
   with the reason "The last replay is still ending."
2. **Given** the person went back early, **When** the end is confirmed, **Then** "Compare
   with…" is enabled and the focus stays on the conversation.

### Edge Cases

- The service closes the connection right after the confirmation: a held confirmation must
  still reach the page before the close.
- The page has received the confirmation but not handled it yet: the test must not go on.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Confirmed end**: The keyboard test and the voice test MUST go back only after the
  page has handled the confirmed end of the replay. They MUST wait for a signal with an upper
  limit, not for a fixed time.
- **FR-002 Early return**: A test MUST go back while the confirmation is held back, and expect
  the focus on the conversation and the disabled button with its reason. After the
  confirmation, the button MUST be enabled and the focus MUST stay.
- **FR-003 Same strength**: Every check that the changed tests have today MUST stay.
- **FR-004 Tests only**: The application MUST NOT change. Failed tests are not repeated
  automatically.
- **FR-005 Documentation**: The testing guide MUST say that both orders are covered.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With the confirmation held back, the keyboard test of today, in all three
  variants, and the voice test of today fail on the focus check. The corrected ones pass.
- **SC-002**: With all CPUs busy, the corrected keyboard test, in all three variants, and the new
  test pass 20 times in a row. If the time of the session gets short, 10 times are enough, and
  the ledger says so. The corrected voice test passes three times in a row.
- **SC-003**: The new test fails when the page doesn't move the focus to the conversation.
- **SC-004**: The change contains no file of the application.

## Assumptions

- "A busy machine" means one endless loop per CPU, as in #601.
- All rounds of a test run in one session. No round may fail: after a repair, they start again.
- The upper limits are those that the other browser tests use.
