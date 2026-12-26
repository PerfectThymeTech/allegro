# Feature Specification: Console v2 Test Lab page

**Feature Branch**: `copilot/feature-console-v2-test-lab-conversation-page`

**Issue**: #346 · Parent #176

**Created**: 2026-12-26

**Status**: Draft

**Input**: Make the Test Lab conversation that #132 designed and tested the
real Test Lab page of Console v2. Keep today's test page unchanged.

Today the new conversation exists only in the test setup, so Test Lab in
Console v2 still shows the old test page. Expected: a tester who opens Test Lab
in Console v2 gets the new conversation page, and later Test Lab issues can
build on it.

```sdd-scope
{
  "repair": false,
  "expected": "In Console v2 a tester opens Test Lab and gets the conversation page approved in #132; today's console keeps its test page.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Testers in Console v2 see a different page."},
    "intentChanged": {"value": "yes", "fact": "#132 kept the page in the test setup only; #346 asks to show it in the product."},
    "interaction": {"value": "yes", "fact": "The session bar, thread, composer and side panel replace the old test form in Console v2."},
    "interface": {"value": "no", "fact": "The page uses the existing test session calls and events unchanged."},
    "data": {"value": "no", "fact": "The same test conversation data is used, with the same limits and retention; nothing new is stored."},
    "access": {"value": "no", "fact": "Test Lab keeps its page rule and server checks, including the tester-only policy."},
    "security": {"value": "no", "fact": "No new endpoint, permission or credential. The security review deferred by #132 stays open in #299."},
    "privacy": {"value": "no", "fact": "No new content is sent, stored or logged. The privacy review of the readable thread stays open in #299."},
    "breaking": {"value": "no", "fact": "Console v2 is off by default and today's console keeps its page and address."},
    "destructive": {"value": "no", "fact": "No stored data is changed or removed."},
    "irreversible": {"value": "no", "fact": "Selecting today's console brings the old page back."}
  }
}
```

Acceptance scenarios: US1 1-4 and US2 1-3 below are new cases.

## Clarifications

### Session 2026-12-26

[Reply to P346-1](https://github.com/PerfectThymeTech/allegro/pull/348#issuecomment-8083566006),
posted by the Copilot app from @marvinbuss's account under his standing
instruction.

- Q1: Is this the right reading of the images? → A: Yes, the layout from #132,
  moved as it is.
- Q2: May the page show "Agent" to everyone for now? → A: Yes. Names for
  editors come with #142, which reads the session's revision.
- Q3: Does this change need a new diagram? → A: No. Only the text around the
  existing one is corrected.

[Reply to P346-2](https://github.com/PerfectThymeTech/allegro/pull/348#issuecomment-8083949397),
posted the same way.

- Q4: Should the server keep telling any tester whether recording is available,
  even one who may not open Test Lab? → A: Yes, as today. This is an exception
  to #132 FR-001 (F1).

Visual decision: Q1 A, one conversation card with the side panel to its right, or below it at 1180 px or less. Reading order: header with **New session**, session bar, thread, composer, **Behind the scenes**.

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

The conversation itself behaves as approved in
[#132](../132-test-lab-conversation/spec.md#functional-requirements). The
scenarios below cover what is new: which page people get, and who gets it.

### User Story 1 - Test the agents in Console v2 (Priority: P1)

A tester opens Test Lab in Console v2 and talks or writes to the published
agents on the new page.

**Why this priority**: Every later Test Lab issue needs this page.

**Independent Test**: Open Test Lab in Console v2 with a tester account, hold
one text and one voice test, end each and start a new one.

1. **Given** Console v2, **when** a tester opens Test Lab, **then** they see
   the header with **New session**, the session bar, thread and composer, and
   **Behind the scenes** with empty Trace and Session tabs.
2. **Given** the page opens or reloads, **when** the tester does nothing,
   **then** no test starts, the microphone stays off and no model is contacted.
3. **Given** the page, **when** the tester starts, mutes, replaces or ends a
   text or voice test, **then** it behaves as #132 FR-002 to FR-007 describe.
4. **Given** a handover, **when** another agent takes over, **then** the page
   shows the neutral label "Agent" for whoever is speaking.

### User Story 2 - Keep today's console and its access rules (Priority: P1)

People on today's console notice nothing, and nobody gains access.

**Why this priority**: Console v2 is off everywhere, so today's page is the one
in use.

**Independent Test**: Open the test page in both consoles with each role
combination and compare the result with today's.

1. **Given** today's console, **when** a tester opens the test page, **then**
   it is the same page as before.
2. **Given** either console, **when** a user without the needed roles asks for
   the page or a test session, **then** the server refuses both.
3. **Given** the tester-only policy is on, **when** a tester without the
   editor role opens Test Lab, **then** they can test in either console.

### Edge Cases

- A denied microphone, a failure, a timeout or leaving the page gives the
  notices and cleanup that #132 describes; text still works after a denial.
- No console selection, or an invalid one, never shows the new page.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 - Page**: Test Lab in Console v2 MUST show the conversation page
  approved in #132. Today's console MUST keep its test page unchanged.
- **FR-002 - Behavior**: The page MUST meet #132 FR-001 to FR-009, including
  the idle start, the limits, the privacy rules, keyboard use, reduced motion,
  both themes and the narrow layout. FR-003 names the one exception.
- **FR-003 - Access**: The server MUST apply the same roles as today to the
  page, permits and test sessions in both consoles, including the tester-only
  policy. **Exception to #132 FR-001:** whether recording is available stays a
  yes or no answer for any tester, as today.
- **FR-004 - Agent name**: The page MUST show the current agent as "Agent" to
  everyone, and never by an ID. Names for editors come with #142.
- **FR-005 - Later parts**: Until later issues add their contents, the Trace
  and Session tabs MUST show empty states, and the header MUST offer only
  **New session**.
- **FR-006 - No activation**: Console v2 MUST stay off everywhere. This
  change adds no endpoint, permission, storage, retention or model setting.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A tester completes a text test and a voice test on the new page
  using only the keyboard.
- **SC-002**: For every role combination, both consoles allow and refuse Test
  Lab exactly as they do today.
- **SC-003**: All existing checks of the #132 conversation pass against the
  product page, with only the recording check corrected (Q4), and only one copy
  of the page exists.
- **SC-004**: Today's test page passes its existing checks unchanged.

## Assumptions

- The privacy and security review and the page owner review that #132 deferred
  are tracked in #299 and come before Console v2 is switched on anywhere (#297).
- Q4 settles the recording answer for this change only. #299 still
  [asks for the stricter check](https://github.com/PerfectThymeTech/allegro/issues/299#issuecomment-7907602708)
  in its own reviewed change before Test Lab is activated.
- Documentation that calls the page a test-only fixture is corrected with this
  change, wherever it appears.
- Revision choice (#347), agent names for editors, voice choice and the
  Session tab (#142), turn details (#141), datasets (#158), judges and replay
  (#159), simulated callers (#160) and one conversation across channels (#121)
  are out of scope.
