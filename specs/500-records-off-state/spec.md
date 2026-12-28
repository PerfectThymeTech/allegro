# Feature Specification: Say calmly that conversation records are switched off

**Issue**: [#500](https://github.com/PerfectThymeTech/allegro/issues/500)

**Observed behavior**: Where conversation records are switched off, the Overview shows
red errors for every part that needs them, and Conversations says "Conversations
unavailable". Each offers **Retry**, which can never help, so it looks like an outage.
Insights also judges a page of records that says matches may be missing.

**Expected behavior**: Both pages say once, calmly and without **Retry**, that this
isn't set up here. Errors appear only when records are on but can't be read. Insights
gives no finding from incomplete numbers.

```sdd-scope
{
  "repair": true,
  "expected": "With records switched off, Overview and Conversations each show one empty state without Retry; with records on but unreadable they show today's errors; insights from possibly incomplete records fail like any other failure and aren't kept.",
  "source": {
    "kind": "spec",
    "revision": "commit:65c1d83a59ee358bbe1a8e03afa1b7c2ad946d61",
    "reference": "specs/174-conversation-insights/spec.md#FR-010",
    "authority": "Approved and merged spec of issue 174: numbers that can't be read give no finding. Issue 500 decides that this covers incomplete pages, and decides everything about records that are switched off."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Everyone who opens Overview or Conversations sees the change."},
    "intentChanged": {"value": "yes", "fact": "Approved specs 147 (FR-005) and 148 (FR-008) ask for an error with Retry when records aren't set up. Issue 500 replaces that part."},
    "interaction": {"value": "yes", "fact": "With records off, the cards, filters, time range and Retry give way to one empty state per page."},
    "interface": {"value": "yes", "fact": "The runtime's record reads get the new error code records_off, with the same status 503."},
    "data": {"value": "no", "fact": "No stored field, format or retention period changes."},
    "access": {"value": "no", "fact": "Identity, roles and input are checked before the new code is answered, as today."},
    "security": {"value": "no", "fact": "No trust boundary changes; only callers that may read records learn that they are off."},
    "privacy": {"value": "no", "fact": "No conversation data is added, shown or logged."},
    "breaking": {"value": "no", "fact": "The status stays 503, and an older console maps every 503 to today's error."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/bug-fix-overview-errors` | **Created**: 2026-12-28 | **Status**: Draft

**Input**: "[Bug]: Overview and Conversations show errors where conversation records are switched off"

**Restores**: FR-010 of
[`specs/174-conversation-insights`](../174-conversation-insights/spec.md) (numbers that
can't be read give no finding).

**Replaces**, only for records that are switched off: the error with **Retry** in FR-005 of
[`specs/147-overview-live-now`](../147-overview-live-now/spec.md) and FR-008 of
[`specs/148-overview-kpis`](../148-overview-kpis/spec.md), and the same wording for the
other cards and Conversations. Those requirements stay valid when records can't be read.

Visual decision: The existing empty state of Quality, once per page. On the Overview it takes the place of all cards that need records and of their time range.
Diagram decision: not required
Acceptance scenarios: 1 to 4 of user story 1, 1 to 3 of user story 2 and 1 to 2 of user story 3 below.

## User Scenarios & Testing

### User Story 1 - See that records are off, not broken (Priority: P1)

As someone who opens the console, I want to read that conversations aren't recorded
here, so that I don't take it for an outage.

**Independent Test**: Run the console with records switched off and open both pages.

**Acceptance Scenarios**:

1. **Given** records are off, **When** I open the Overview, **Then** one empty state says
   "Conversation figures aren't set up here", without **Retry** and without a red error.
2. **Given** records are off, **When** I open the Overview, **Then** Service health,
   Release and Needs attention look and work as they do today.
3. **Given** records are off, **When** I open Conversations, **Then** one empty state says
   "Conversations aren't set up here", without **Retry**, filters, export and insights.
4. **Given** the Overview says that records are off, **When** they are switched on,
   **Then** the cards return within about a minute, without a reload.

### User Story 2 - Still see a real outage (Priority: P1)

As someone who runs the environment, I want errors to stay errors.

**Independent Test**: Let the reads fail while records are on.

**Acceptance Scenarios**:

1. **Given** records are on and can't be read, **When** I open the Overview, **Then** its
   cards show today's errors with **Retry**.
2. **Given** records are on and can't be read, **When** I open Conversations, **Then** it
   says "Conversations unavailable" with **Retry**, and the filters stay.
3. **Given** a console from before this change, **When** records are off, **Then** it
   behaves as it does today.

### User Story 3 - No finding from incomplete numbers (Priority: P2)

As a reader of the insights, I want no finding that rests on missing conversations.

**Independent Test**: Calculate insights from a page that says matches may be missing.

**Acceptance Scenarios**:

1. **Given** one page of the records says that matches may be missing, **When** the
   insights are calculated, **Then** the card says "Insights unavailable" with **Retry**
   and shows no finding.
2. **Given** that failure, **When** the insights are asked for again and all pages are
   complete, **Then** they are calculated again at once.

### Edge Cases

- Until the first answer arrives, both pages show their loading state, as today.
- Records are switched off while a page is open: the Overview changes with its next
  refresh and drops the old figures at once. Conversations changes with its next read
  of the list, also when that was **Retry** or more rows.
- The two reads of the Overview answer at different times: the first one that says
  "off" is enough, so no red error flashes up before.
- Records are switched on while Conversations is open: the page reads again when it is
  opened or reloaded, because it doesn't refresh by itself today either.
- The person has the focus on a control that disappears: the focus moves to the part of
  the page that then holds the empty state.
- The answer names another or no code: it is an outage, as today.

## Requirements

### Functional Requirements

- **FR-001**: Record reads MUST answer a code of their own, `records_off`, when the
  environment has no record store. The status MUST stay 503, and identity, roles and
  input MUST be checked first, as today. Every other failure MUST keep its code.
- **FR-002**: With records off, the Overview MUST show one empty state in place of the
  live conversations, the key figures, traffic, routing and latency, and of their time
  range. It MUST say "Conversation figures aren't set up here" and "This environment
  doesn't record conversations. Ask the people who run it.", without **Retry**.
  Everything else on the page MUST stay as it is.
- **FR-003**: The Overview MUST show its cards again by itself after records are switched
  on, and MUST NOT show figures from before they were switched off.
- **FR-004**: With records off, Conversations MUST show one empty state,
  "Conversations aren't set up here", with the same second sentence, and no **Retry**,
  filters, number, export, insights, table or details.
- **FR-005**: When records are on but can't be read, both pages MUST behave as today.
- **FR-006**: If any page of records for the insights says that matches may be missing,
  the calculation MUST fail like any other failure: no finding, "Insights unavailable"
  with **Retry**, and nothing kept for later.
- **FR-007**: A change to the empty state MUST be announced to screen readers once, and
  the keyboard focus MUST NOT be lost.

## Success Criteria

### Measurable Outcomes

- **SC-001**: With records off, both pages show exactly one empty state, no **Retry** and
  no error that comes from records.
- **SC-002**: One test each for the new code, the two pages and the insights fails
  without the correction and passes with it.
- **SC-003**: The existing tests for unreadable records pass unedited.

## Assumptions

- "Say once" means one empty state for all parts of the Overview, not one per card.
- A console that has no connection to a runtime at all keeps today's errors. The issue
  names only a runtime without a record store.
- Hidden controls don't need a hint. The empty state names whom to ask.
- Out of scope: settings that switch records on, and the details of a conversation that
  was open while records were switched off.
