# Feature Specification: Console v2 Overview KPIs and time range

**Feature Branch**: `copilot/add-console-overview-cards`

**Issue**: #148 · Parent #176

**Created**: 2026-12-26

**Status**: Draft

**Input**: Add the cards **Conversations** and **Resolved by agents** to the Console v2
Overview, with a time range that later cards share.

```sdd-scope
{
  "repair": false,
  "expected": "Editors and testers see on the Console v2 Overview how many conversations took place in a chosen time range, what share the agents resolved, and how both compare with the period before.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers see two new cards and a time range on the Overview"},
    "intentChanged": {"value": "no", "fact": "The Overview was specified to take later cards; its header text and Service health stay as they are"},
    "interaction": {"value": "yes", "fact": "A time range control, a refresh every 60 seconds and Retry are added to the Overview"},
    "interface": {"value": "no", "fact": "The existing conversation aggregates are read as they are; no endpoint or contract is added or changed"},
    "data": {"value": "no", "fact": "Nothing is stored; results are only kept in memory for 60 seconds"},
    "access": {"value": "yes", "fact": "Editors and testers can see conversation counts and outcome shares that no console page shows today"},
    "security": {"value": "no", "fact": "No new role, credential, endpoint or trust boundary; the existing roles are checked on every read"},
    "privacy": {"value": "no", "fact": "Only counts and shares reach the browser, without conversation content, identifiers or caller data"},
    "breaking": {"value": "no", "fact": "The legacy console and the existing Overview content are unchanged"},
    "destructive": {"value": "no", "fact": "The cards only read"},
    "irreversible": {"value": "no", "fact": "Reverting the change removes the cards and leaves no data behind"}
  }
}
```

## Clarifications

### Session 2026-12-26

Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
and given in [answer P148-1](https://github.com/PerfectThymeTech/allegro/pull/365#issuecomment-8088888495).
These are not personal decisions of @marvinbuss.

- Q1: How are the range and the cards arranged? → A: As in the issue's images, with the
  line across the card's width and a neutral color for the change of Conversations.
- Q2: Is a new diagram needed? → A: No. A table of the three ranges and a short text are enough.
- Q3: What does "last 7 days" cover? → A: Today and the six days before it, in UTC
  days, up to now, compared with the same stretch one week earlier.
- Q4: What does the line show? → A: Each interval on its own.

Visual decision: the range sits on the right of the page header; each card shows, from top to bottom, label, large value, change with its comparison, and a line across its width. Reading order: header, range, then for each card label, value and change ([Q1](https://github.com/PerfectThymeTech/allegro/pull/365#issuecomment-8088888495)).

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See today's conversations and how many were resolved (Priority: P2)

An editor opens the Overview and sees how many conversations took place today,
which share the agents resolved, and how both compare with yesterday. After
publishing in the morning they use this to see whether agents resolve more or fewer.

**Independent Test**: Open the Overview with known counts for today and
yesterday, then with an empty day, no earlier data and a failing read.

Acceptance scenarios: new cases for the two cards

1. **Given** conversations today and yesterday, **When** an editor opens the
   Overview, **Then** both cards show today's value since 00:00 UTC, the change
   "vs. yesterday" up to the same time, and a trend line.
2. **Given** some conversations are still running, **When** the cards load,
   **Then** they count in Conversations but not in Resolved by agents.
3. **Given** no conversation in the period, **When** the cards load, **Then**
   they show "0" and "—" with a short explanation and no line.
4. **Given** nothing in the earlier period, **When** the cards load, **Then**
   the change says "No earlier data".
5. **Given** the counts can't be read, **When** the cards load, **Then** they say
   "Metrics unavailable" with **Retry**, and the rest of the Overview still works.
6. **Given** a user with neither role, **When** they request the counts,
   **Then** the server returns nothing.

### User Story 2 - Change the time range (Priority: P2)

A tester switches to the last hour after a test run and sees their conversations
counted. The range stays selected while they move between pages.

**Independent Test**: Switch between the three ranges with the keyboard, also
while a slow read is running, then visit another page and return.

Acceptance scenarios: new cases for the time range

1. **Given** the Overview is opened for the first time in a tab, **When** it
   loads, **Then** the header offers "1 h", "24 h" and "7 days" with "24 h" selected.
2. **Given** a range, **When** the user selects another, **Then** both cards take
   its label, period and comparison, and never show the earlier values under it.
3. **Given** a read for one range is running, **When** the user selects another
   range, **Then** the late result of the first read is not shown.
4. **Given** "1 h" is selected, **When** the user visits another page in the same
   tab and returns, **Then** "1 h" is still selected.

### Edge Cases

- Just after 00:00 UTC the 24-hour period is empty and shows as a period without
  conversations, not as an error.
- Conversations took place but none has ended: Resolved by agents shows "—" and
  says that no conversation has ended yet, with no line.
- Ended conversations now but none in the earlier period: Resolved by agents
  says "No earlier data".
- A change that rounds to zero says "No change".
- A failed or partial read is never shown as zero conversations.
- A hidden page doesn't refresh; when it is visible again, figures older than 60
  seconds refresh.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The Overview header MUST offer the ranges "1 h", "24 h" (selected
  first) and "7 days". The choice MUST stay while the user moves between pages in
  the same browser tab, and MUST be held once, so that later cards use the same range.
- **FR-002**: Each range MUST set the period, the comparison and both texts:

  | Range | Conversations card | Period | Compared with |
  | --- | --- | --- | --- |
  | 1 h | "Conversations, last hour" | The 60 minutes up to now | "vs. previous hour" |
  | 24 h | "Conversations today" | Since 00:00 UTC | "vs. yesterday", up to the same time |
  | 7 days | "Conversations, last 7 days" | Today and the six days before it, in UTC days, up to now | "vs. previous 7 days", the same stretch one week earlier |

- **FR-003**: **Conversations** MUST show the number of conversations that
  started in the period, including running ones. When both periods have
  conversations, it MUST show the change in whole percent in a neutral color.
- **FR-004**: **Resolved by agents** MUST show the share of ended conversations
  with the outcome Resolved in whole percent, and the change in percentage points,
  green for up and red for down. Running conversations MUST NOT count.
- **FR-005**: The change MUST say "No earlier data" when there is nothing to
  compare with and "No change" when it rounds to zero. Direction MUST be
  readable without color.
- **FR-006**: Each card MUST show a small line across its width with one point per
  interval: 5 minutes for 1 h, an hour for 24 h and a UTC day for 7 days. Each point
  shows that interval on its own: the conversations started in it, or the resolved
  share of those that ended. Resolved by agents MUST skip intervals without an ended
  conversation. The first and last interval can cover less time than the others.
  Without conversations the cards MUST show "0" and "—" with a short explanation
  instead of the change, and no line.
- **FR-007**: While a new range loads, the cards MUST NOT show values of another
  range. A late result for a range that is no longer selected MUST be dropped.
- **FR-008**: When the counts can't be read, or conversation records aren't set
  up, both cards MUST say "Metrics unavailable" with **Retry**. A failure MUST NOT
  affect other parts of the Overview, and MUST NOT be kept as a result.
- **FR-009**: While the page is open and visible, the cards MUST refresh every 60
  seconds without moving focus or announcing each refresh. The server MUST keep
  each result for 60 seconds and share it between users.
- **FR-010**: Every read MUST check the editor or tester role on the server,
  including for a kept result, and accept only the three ranges. Any other user or
  range MUST get no data. Only counts and shares may reach the browser. Logs MUST
  hold only range, outcome and duration.
- **FR-011**: To a screen reader each card MUST read as label, value and change
  in words, and the selected range MUST be announced. The control and **Retry**
  MUST work with the keyboard. Both cards MUST work in both themes and on narrow
  screens, one grid column each.
- **FR-012**: The cards MUST appear only in Console v2.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For a known set of conversations, both cards show the correct value
  and change in all three ranges, including zero and missing values.
- **SC-002**: A recorded conversation shows in the last hour within two
  minutes while the page stays open.
- **SC-003**: Without color, a user can tell whether each figure went up, went down
  or stayed the same.
- **SC-004**: One keyboard journey (open, change range, failure, Retry) succeeds in
  both themes.
- **SC-005**: No user without the editor or tester role receives a count or share.

## Assumptions

- "Resolved" is the outcome defined with the conversation records (#118). It is an
  operational measure, not proof that the caller's goal was met. The documentation
  says so.
- All conversations count. Evaluation runs are excluded later by #126.
- The change is calculated from exact figures and rounded once for display.
- If the earlier period can't be read, the cards count as unavailable rather than
  showing a value with a false "No earlier data".
- Live now (#147) is built in parallel. Until it is on the page, the two cards
  start the first row; afterwards they sit to its right.
- Console v2 stays off by default; nothing here activates or deploys it.
- Testers newly see these figures. The independent security review of that access is
  deferred to #297 and MUST be done before Console v2 is switched on.
- Out of scope: traffic and routing (#161), latency (#149), Live now (#147), release
  and attention (#173), the advisor share (#171), other time zones (#168), the
  "Illustrative data" label, and the range in the page address.
