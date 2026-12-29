# Feature Specification: "Stay" in the question about unsaved changes keeps the page usable

**Issue**: [#570](https://github.com/PerfectThymeTech/allegro/issues/570)

**Observed behavior**: Somebody has an unsaved change on Judges, follows a link
and chooses to stay. If the server's answer arrives while the question is open,
the page asks the same question again. If that answer says the change is saved,
the whole page is replaced by "An error occurred while rendering this page."

**Expected behavior**: The page asks once. After "stay" it is as it was, and
the change can be saved. After "leave" the other page opens.

**Not explained**: the timeout of the merge queue run in the issue wasn't
reproduced. This repair closes the issue without claiming to be its cause.

```sdd-scope
{
  "repair": true,
  "expected": "After somebody chooses to stay in the question about unsaved changes, the page asks no second time for the same link, stays usable, and the change can be saved.",
  "source": {
    "kind": "spec",
    "revision": "commit:54f3a8d761340fa50842519456c2dcfa94a44901",
    "reference": "specs/131-judges-library-editor/spec.md#FR-011",
    "authority": "Approved and merged spec of issue 131: mark unsaved changes and ask before anything discards them. FR-014 of spec 140 asks for the same on the callers page."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only how often the existing question is asked and what happens after the choice differ."},
    "intentChanged": {"value": "no", "fact": "Specs 131 and 140 already require a question that protects the change; a page lost after stay contradicts it."},
    "interaction": {"value": "no", "fact": "No question, text, control or look is added; a surplus repetition and an error page go away."},
    "interface": {"value": "no", "fact": "No API, server event or contract changes."},
    "data": {"value": "no", "fact": "Nothing is stored in another way."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "No trust boundary, input or validation changes."},
    "privacy": {"value": "no", "fact": "Typed text is not newly kept, sent or logged."},
    "breaking": {"value": "no", "fact": "Leaving, staying and saving work as specified before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted; the repair prevents a loss."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/bugsave-after-stay-failure`

**Created**: 2026-12-29

**Status**: Draft

**Input**: "[Bug]: Saving after 'stay' in the question about unsaved changes sometimes fails in the browser test"

**Restores**: FR-011 of [`specs/131-judges-library-editor`](../131-judges-library-editor/spec.md)
and FR-014 of [`specs/140-simulated-callers-page`](../140-simulated-callers-page/spec.md).

## What was observed

The test's steps were repeated 171 times in the browser, most of them with a
slowed-down browser and other work on the machine:

| Page | Tries | Timeout at the save button | Failed one step later |
| --- | --- | --- | --- |
| Judges | 114 | 0 | 4 |
| Today's configuration page | 57 | 0 | 0 |

- **The timeout of the merge queue run was not reproduced.** Its page and its
  cause remain unknown. Nothing shows that a change was lost, as the issue
  suspected.
- **Another fault showed.** In the four failed tries the save button was clicked,
  but the page had been replaced by the error page. All four came with the
  browser slowed down three times and eight other busy processes.
- **It can be forced without any load.** On Judges, with the answer to a save
  arriving while the question was open, "stay" led to the error page in 10 of 10
  tries. With the answer to typed text, the question came a second time in 10 of
  10 tries, and saving still worked.
- **Cause of this fault:** after "stay", the page can still hold the finished
  question for a moment. When an answer changes whether something is unsaved, it
  handles that question again: it asks again, or it tries to leave although the
  user stayed.
- **More tries while planning, also forced without load:** Simulated callers has
  the same fault, with a second question in 5 of 5 tries for typed text and the
  error page in 5 of 5 for a save. Choosing to leave while the answer arrives
  ended on the error page too, in 13 of 13 tries on both pages.

## Clarifications

### Session 2026-12-29

- Q1: Should this pull request repair the fault that was found, although the
  timeout was not reproduced? → A: Yes, and close #570 with it. The pull request
  says that the timeout wasn't reproduced and isn't explained. Only the handling
  of the question on Judges and Simulated callers changes. Both forced cases, a
  typed change and a save, are tested and seen to fail before the repair.
  ([answer](https://github.com/PerfectThymeTech/allegro/pull/571#issuecomment-8199626216))
- Q2: Should the existing browser test also say which page it was on and what
  state the save button had? → A: Yes. No time limit changes and no extra tries.
  ([answer](https://github.com/PerfectThymeTech/allegro/pull/571#issuecomment-8199626216))

## User Scenarios & Testing

### User Story 1 - Stay and go on (Priority: P1)

As an editor, when I choose to stay, I want to go on working where I was, so
that the question protects my change instead of interrupting me again or
costing me the page.

**Independent Test**: Hold back the server's answer, follow a link, let the
answer arrive while the question is open, and choose to stay.

**Acceptance Scenarios**:

1. **Given** a typed change on Judges that the server hasn't answered, **When**
   the user follows a link, the answer arrives while the question is open, and
   the user stays, **Then** nobody is asked again, the text is still there, and
   it can be saved.
2. **Given** a save that the server hasn't answered, **When** the same happens,
   **Then** the page stays, shows the new version and works as before.
3. **Given** the user stayed, **When** the user types again, **Then** that change
   is kept and can be saved.
4. **Given** the user stayed and still has an unsaved change, **When** the user
   follows a link again, **Then** the page asks again, once.
5. **Given** the user chooses to leave, **When** the answer arrived while the
   question was open, **Then** the other page opens, without an error page.

### Edge Cases

- The answer arrives just after the choice, before the page has taken over the
  choice: the same as while the question is open.
- Simulated callers uses the same question and gets the same repair.

## Requirements

### Functional Requirements

- **FR-001**: One attempt to leave MUST cause at most one question, whenever the
  server's answers arrive.
- **FR-002**: After "stay" the page MUST remain usable, and no answer of the
  server may open the other page or discard the typed text. After "leave" the
  other page MUST open.
- **FR-003**: A change made before or after "stay" MUST be kept and be savable.
- **FR-004**: A new attempt to leave with an unsaved change MUST ask again. The
  question from #385 for a change that the server hasn't answered MUST stay.
- **FR-005**: This MUST hold on Judges and Simulated callers, the pages with this
  question. The texts and the look MUST stay as they are.
- **FR-006**: If the save button can't be clicked in the existing browser test,
  the failure MUST tell the page and whether the button was missing, disabled or
  enabled, also in the log of CI.

## Success Criteria

- **SC-001**: With the answer arriving while the question is open, 10 of 10 tries
  end with one question and a saved change, for a typed change and for a save.
- **SC-002**: The existing browser test still fails without the fix of #477, and
  no time limit is raised and no try is added.
- **SC-003**: For each of the two pages and three button states, the log of CI
  shows a different failure.

## Assumptions

- The browser's own question on a reload isn't part of the fault that was found
  and stays as it is.
- Agent Studio and today's configuration page keep the text on a link and don't
  use this question, so they aren't changed.

Visual decision: nothing visible changes; the existing question and page are reused

Diagram decision: not required
