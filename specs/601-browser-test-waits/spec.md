# Feature Specification: Browser tests wait for conditions, not for fixed times

**Issue**: [#601](https://github.com/PerfectThymeTech/allegro/issues/601)

**Observed behavior**: 21 places in the browser tests of the management application
wait for a fixed time, between 25 and 5,000 ms. On a busy runner that can be too
short, so the test fails although nothing is wrong. On a free one it only costs time.

**Expected behavior**: A test waits for the condition that it needs, with an upper
limit. A test that proves that nothing happens waits for a later event that must have
come by then, or uses a clock that it controls.

```sdd-scope
{
  "repair": false,
  "expected": "The browser tests that wait for a fixed time today wait for a condition with an upper limit, a later event or a clock that they control, and pass three times in a row with all CPUs busy, with no check weaker and no change to the application.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only tests of the management application change, with one check of these tests and their documentation."},
    "intentChanged": {"value": "no", "fact": "Each test keeps proving the same behavior of the application."},
    "interaction": {"value": "no", "fact": "No page, text, control or look changes."},
    "interface": {"value": "no", "fact": "No request, answer or contract changes."},
    "data": {"value": "no", "fact": "No stored field or format changes."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "The tests of access and of the session keep every check."},
    "privacy": {"value": "no", "fact": "The tests use made-up data only, as before."},
    "breaking": {"value": "no", "fact": "Nothing that people or other systems use changes."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous tests."}
  }
}
```

Visual decision: no visual change. Only tests change.

Diagram decision: not required

**Feature Branch**: `copilot/fix-browser-tests-fixed-time-wait`

**Created**: 2026-12-30

**Status**: Draft

**Input**: "[Bug]: Browser tests fail at random because they wait for fixed times"

**Restores**: no requirement of an earlier spec. None says how tests wait, so the issue
is the source of the expected behavior.

## What was observed

The five failed runs of the merge queue on 29 December:

| Run | What failed | A fixed wait? | State |
| --- | --- | --- | --- |
| [#538](https://github.com/PerfectThymeTech/allegro/actions/runs/52461756772) | `test_live_now.py`, line 322 | Yes, half a second for the page to connect | Repaired with #539 |
| [#534](https://github.com/PerfectThymeTech/allegro/actions/runs/52468847569) | `test_live_now.py`, line 322 | Yes, the same | Repaired with #539 |
| [#563](https://github.com/PerfectThymeTech/allegro/actions/runs/52567845519) | `test_lab_recordings.py`, line 385 | No, the test didn't wait for all recordings | Repaired with #566 |
| [#569](https://github.com/PerfectThymeTech/allegro/actions/runs/52601026084) | `test_judges.py`, line 636 | No fixed wait in this file | #570 is closed; its spec says that the timeout wasn't reproduced |
| [#560](https://github.com/PerfectThymeTech/allegro/actions/runs/52551970847) | Preparing Terraform in the image job | Not a browser test | Not part of this issue |

So the known failures have their own issues. This one removes the same weakness from
the 21 places that are left:

| Kind | Places | Where |
| --- | --- | --- |
| Pause between two checks of a condition that already has an upper limit | 3 | `test_command_palette.py` 121, `test_live_now.py` 74, `test_theme.py` 376 |
| Waits for something to happen | 1 | `test_channels_page.py` 681 |
| Proves that nothing happens | 17 | `test_channels_page.py` 242; `test_command_palette.py` 271, 324, 367, 460, 568; `test_live_now.py` 184, 236, 323; `test_overview.py` 160; `test_studio.py` 305; `test_studio_inspector.py` 646; `test_test_lab.py` 1222, 1250; `test_theme.py` 398, 504, 541 |

The 17 have a second weakness. On a busy runner, the unwanted event can come after the
fixed time. The test then passes although the application is wrong.

## Clarifications

### Session 2026-12-30

All answers are from [this comment](https://github.com/PerfectThymeTech/allegro/pull/609#issuecomment-8216488849).

- Q1: Which tests must pass ten times in a row with all CPUs busy? → A: The changed tests,
  three times instead of ten, in parts if a session is too short. This replaces the ten times
  of the issue.
- Q2: May a short pause stay inside a loop that checks a condition until an upper limit? → A:
  Yes, in one shared helper with one sentence that says why.
- Q3: Should a check in CI reject new fixed waits that give no reason? → A: Yes, one small test.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A busy runner doesn't fail a test (Priority: P1)

A maintainer puts a finished pull request into the merge queue. The browser tests pass
however busy the runner is, as long as the application is right.

**Why this priority**: Each random failure costs about 40 minutes and puts a finished
pull request back.

**Independent Test**: Run the changed tests three times in a row with all CPUs busy.

**Acceptance Scenarios**:

1. **Given** a test waits for something to happen, **When** it comes late but within the
   upper limit, **Then** the test goes on as soon as it is there and passes.
2. **Given** a test waits for something to happen, **When** it doesn't come within the
   upper limit, **Then** the test fails.
3. **Given** all CPUs are busy, **When** the changed tests run three times in a row,
   **Then** they pass every time.

---

### User Story 2 - A test still notices what must not happen (Priority: P1)

A developer breaks a rule such as "a hidden tab doesn't ask". The test for this rule
fails, on a free and on a busy machine.

**Why this priority**: A faster or calmer test that proves less would hide real faults.

**Independent Test**: For each changed test that proves that nothing happens, let the
unwanted thing happen once and see the test fail.

**Acceptance Scenarios**:

1. **Given** a test proves that nothing happens, **When** it checks this, **Then** a later
   event that must have come by then has been seen, or the test's own clock has passed the
   moment at which the unwanted thing would have come.
2. **Given** the unwanted thing does happen, **When** the test runs, **Then** it fails.
3. **Given** neither a later event nor a controlled clock is possible, **When** a fixed
   time stays, **Then** one sentence next to it says why.

### Edge Cases

- The later event comes by another way than the unwanted one, so it can overtake it: it
  proves nothing, and the test needs another event.
- The test's clock doesn't move what the server or the network delays: the test has to see
  the delayed answer arrive.
- A test shows that the application itself is wrong: that gets its own issue, and the
  application doesn't change here.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Something happens**: A test that waits for something to happen MUST wait for that
  condition, go on as soon as it is met, and fail after an upper limit.
- **FR-002 Nothing happens**: A test that proves that nothing happens MUST first see a later
  event that must have come by then, or let a clock that it controls pass the moment in
  question.
- **FR-003 Exceptions**: A fixed time MUST stay only where FR-001 and FR-002 aren't possible,
  with one sentence next to it that says why. A short pause inside a loop that checks a
  condition until an upper limit is such a case. The three loops of today share one helper
  with one such sentence, and each keeps its limit.
- **FR-004 Same strength**: Every check that exists today MUST stay, with the same or a
  stricter condition. No existing upper limit gets longer.
- **FR-005 Tests only**: The application MUST NOT change, and neither may other test suites,
  except for the one check of FR-007. Failed tests are not repeated automatically.
- **FR-006 Documentation**: The testing guide MUST say how a browser test waits and when a
  fixed time is allowed.
- **FR-007 Check**: CI MUST fail when a browser test of the management application has a fixed
  time without a sentence next to it.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Each of the 21 places is replaced or has its one sentence.
- **SC-002**: The changed tests pass three times in a row with all CPUs busy, in parts if a
  session is too short. Every later run of CI and of the merge queue adds to this proof. A test
  that still fails at random is reopened with its name.
- **SC-003**: Each changed test that proves that nothing happens fails when the unwanted
  thing is made to happen.
- **SC-004**: The change contains no file of the application.
- **SC-005**: The check of FR-007 fails on the 21 places of today and passes after the change.

## Assumptions

- The failures in `test_lab_recordings.py` and `test_judges.py` aren't reopened here, because
  neither file has a fixed wait and both have their own closed issues.
- The upper limits stay those that the tests use today.
- Delays that a test gives to its own stand-in server, such as an answer held back for four
  seconds, are part of the case and not a wait of the test. They may become controlled by
  the test if that is what FR-002 needs.
