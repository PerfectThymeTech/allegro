# Feature Specification: Console v2 Overview traffic and routing

**Feature Branch**: `copilot/feature-console-v2-overview-traffic-metrics`

**Issue**: #161 · Parent #176

**Created**: 2026-12-27

**Status**: Draft

**Input**: Add the cards **Voice and text** and **Where calls go** to the Console v2
Overview, using the time range of #148.

```sdd-scope
{
  "repair": false,
  "expected": "Editors and testers see on the Console v2 Overview when voice and text conversations take place in the chosen time range and what share of the routed conversations each community received.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers see two new cards on the Overview"},
    "intentChanged": {"value": "no", "fact": "The Overview and its time range were specified to take later cards; the existing cards stay as they are"},
    "interaction": {"value": "yes", "fact": "The cards add a data table that opens on demand and Retry, and change with the time range"},
    "interface": {"value": "no", "fact": "The conversation totals that the Overview already reads are used as they are; no endpoint or contract is added or changed"},
    "data": {"value": "no", "fact": "Nothing is stored; the kept result of the existing read is reused"},
    "access": {"value": "yes", "fact": "Editors and testers can see traffic per channel and the share per community, which no console page shows today"},
    "security": {"value": "no", "fact": "No new role, credential, endpoint or trust boundary; the existing roles are checked on every read"},
    "privacy": {"value": "no", "fact": "Only counts, shares and published community names reach the browser, without conversation content, identifiers or caller data"},
    "breaking": {"value": "no", "fact": "The legacy console and the existing Overview content are unchanged"},
    "destructive": {"value": "no", "fact": "The cards only read"},
    "irreversible": {"value": "no", "fact": "Reverting the change removes the cards and leaves no data behind"}
  }
}
```

Visual decision: both cards form the second row of the Overview, the chart two columns wide and the list one, as in the images of #161. Reading order: title, subtitle, then legend, peak and chart; or the rows from top to bottom, then the note. Where the images and the issue text differ, the text applies, so "Ended at routing" is always the last row and there is no "Advisor handover".

Diagram decision: not required

## Clarifications

### Session 2026-12-27

Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
not a personal decision of @marvinbuss, in
[this reply](https://github.com/PerfectThymeTech/allegro/pull/417#issuecomment-8109597164).

- Q: Q1: In "Where calls go", how should we count a conversation that a community handed back to routing without answering, and that the Routing agent then ended with a goodbye? → A: Use the totals as they are, without a second read. It counts in both rows, and the guide says so in one sentence.

The same reply asks for incomplete reads (FR-009), renamed communities (FR-004) and a role
lost during a read (FR-011) to be handled and tested.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See when conversations take place (Priority: P2)

An editor opens the Overview and sees at which times voice and text conversations
peak, so that they can publish outside the peak.

**Independent Test**: Open the Overview with known voice and text counts in each
range, then with one point in time, none, and a failing read.

Acceptance scenarios: new cases for Voice and text

1. **Given** conversations in the period, **When** the card loads, **Then** the
   chart stacks text on top of voice and marks the busiest point with its number and
   time, for example "peak 101 at 16:00".
2. **Given** a time range, **When** the user selects another, **Then** the chart shows
   conversations per 5 minutes for "1 h", per hour for "24 h" and per day for
   "7 days", and the subtitle says so.
3. **Given** conversations but only one point in time, **When** the card loads,
   **Then** it shows the numbers in words instead of a chart.
4. **Given** no conversation in the period, **When** the card loads, **Then** it says
   "No conversations in this period".
5. **Given** a screen reader, **When** it reads the card, **Then** it gets a summary
   with the peak and a table with every point.

### User Story 2 - Check where the Routing agent sends callers (Priority: P2)

An editor who changed a routing description checks whether the share of that
community changed, or notices that many conversations end at routing.

**Independent Test**: Open the Overview with known first communities, more than four
of them, one that is no longer published, and conversations that ended at routing.

Acceptance scenarios: new cases for Where calls go

1. **Given** routed conversations, **When** the card loads, **Then** it lists up to
   four communities with the most conversations, then "Other communities" when there
   are more, then "Ended at routing", and the shares add up to 100 %.
2. **Given** a community that the published revision no longer has, **When** the card
   loads, **Then** its conversations count under "Other communities".
3. **Given** no routed conversation in the period, **When** the card loads, **Then** it
   says "No routed conversations in this period".
4. **Given** a screen reader, **When** it reads the list, **Then** each row reads as
   name and percent.

### User Story 3 - Trust what the cards show (Priority: P2)

A tester changes the range or keeps the page open and never sees values under a label
they don't belong to.

**Independent Test**: Change the range during a slow read, let a read fail, use
**Retry**, and request the values without a role.

Acceptance scenarios: new cases for loading, failure and access

1. **Given** a read is running, **When** the user selects another range, **Then**
   neither card shows the previous values or the late result under the new range.
2. **Given** a read fails, **When** the cards load, **Then** they say "Traffic data
   unavailable" and "Routing data unavailable" with **Retry**, and the rest of the
   Overview still works.
3. **Given** the page stays open and visible, **When** the cards of #148 refresh,
   **Then** both cards refresh with them.
4. **Given** a user who is neither editor nor tester, **When** they request the
   values, **Then** the server returns nothing.

### Edge Cases

- Shortly after 00:00 UTC "24 h" has one point in time and shows words, not a chart.
- Several points share the highest number: the earliest is marked.
- Communities with the same number are listed by name.
- A small share can show as 0 % because the rows are whole percents that add up to 100 %.
- Only the community names can't be read: Where calls go is unavailable, and Voice
  and text still shows.
- A failed or partial read is never shown as "No conversations in this period".
- A conversation is handed to a community, returns to routing without an answer and
  the Routing agent says goodbye: it counts for that community and as "Ended at
  routing". The rows still add up to 100 %.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The Overview MUST show **Voice and text** and **Where calls go** in its
  second row. Both MUST use the period of the time range from #148 and change with it.
- **FR-002**: **Voice and text** MUST show the conversations per 5 minutes for "1 h",
  per hour for "24 h" and per UTC day for "7 days", with text stacked on top of voice,
  and MUST name the interval in its subtitle. Each conversation counts once, at the
  time it started. The first and last interval can cover less time than the others.
- **FR-003**: The chart MUST mark the busiest point with its number and time. With
  only one point in time the card MUST show the numbers in words instead.
- **FR-004**: **Where calls go** MUST list the four published communities that
  received the most conversations, then "Other communities" when others received any,
  then "Ended at routing". Communities that the published revision no longer has MUST
  count under "Other communities" and never by name or identifier. A renamed community
  keeps its conversations and shows its published name.
- **FR-005**: A conversation MUST count for the first community it was handed to after
  routing, as soon as it gets there. One that ended before that MUST NOT count, unless
  the Routing agent said goodbye itself; then it counts as "Ended at routing". A short
  note under the list MUST say this. A conversation that a community handed back
  unanswered and that then ended at routing counts in both rows; the documentation MUST
  say so in one sentence.
- **FR-006**: Each row MUST show its share of the sum of all rows in whole percent,
  rounded so that the rows add up to 100 %.
- **FR-007**: Without data the cards MUST say "No conversations in this period" and
  "No routed conversations in this period".
- **FR-008**: While a new range loads, the cards MUST NOT show values of another
  range. A late result for a range that is no longer selected MUST be dropped.
- **FR-009**: When the values can't be read or are incomplete, the cards MUST say "Traffic
  data unavailable" and "Routing data unavailable" with **Retry**, never zero. A failure MUST NOT affect
  the rest of the Overview.
- **FR-010**: While the page is open and visible, both cards MUST refresh together with
  the cards of #148, from the same result, without moving focus or announcing it.
- **FR-011**: Every read MUST check the editor or tester role on the server. Any other
  user, also one who loses the role during a read, MUST get no data. Only counts, shares and community names may reach the browser.
  Logs MUST hold only range, outcome and duration.
- **FR-012**: To a screen reader the chart MUST have a summary with the peak and a
  table with every point, and each row of the list MUST read as name and percent. Both
  cards MUST work with the keyboard, in both themes and on narrow screens. Color MUST
  NOT be the only signal.
- **FR-013**: The cards MUST appear only in Console v2.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For a known set of conversations, the chart, the peak and every share are
  correct in all three ranges.
- **SC-002**: The shares add up to exactly 100 % for every list with a conversation.
- **SC-003**: A recorded conversation shows in the last hour within two minutes while
  the page stays open.
- **SC-004**: One keyboard journey (open, change range, open the table, failure, Retry)
  succeeds in both themes.
- **SC-005**: No user without the editor or tester role receives a count, share or name.

## Assumptions

- All conversations count, as in #148.
- The cards use the result that the cards of #148 read, so if that read fails, also for
  its comparison period, all four are unavailable.
- "Ended at routing" always shows when the list has a conversation, also with 0 %.
- A disabled community that is still in the published revision keeps its name.
- A conversation in which an error or tool timeout outranks the goodbye has that outcome
  in the records and doesn't count as "Ended at routing".
- Times are in UTC until #168.
- Testers newly see these values. The approval question will ask whether the independent
  security review of that access moves to #297, before Console v2 is switched on.
- Out of scope: the time range (#148), a row for advisors (#171), conversations that
  switch between voice and text (#121), other time zones (#168), and opening the matching
  conversations (#133).
