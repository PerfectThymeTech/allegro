# Feature Specification: Console v2 Overview: audible latency

**Feature Branch**: `copilot/add-audible-latency-card`

**Issue**: #149 · Parent #176 · Depends on #350, #148, #133 and #161

**Created**: 2026-12-27

**Status**: Draft

**Input**: Add the card **Audible latency, p95** to the Overview and the column
**Audible p95** to Conversations, both judged by a target of 2.0 seconds.

```sdd-scope
{
  "repair": false,
  "expected": "Editors and testers see in Console v2 how long callers waited for the first word in a chosen time range, whether that got faster or slower, and which conversations were above the 2.0 second target.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers get a new Overview card and a new Conversations column"},
    "intentChanged": {"value": "yes", "fact": "No console page shows audible latency today, and no target for it exists"},
    "interaction": {"value": "yes", "fact": "The card adds percentiles, a change and Retry; the column marks values above the target"},
    "interface": {"value": "no", "fact": "The console already asks for and reads the latency values of #350; no endpoint or contract changes"},
    "data": {"value": "no", "fact": "Nothing is stored; the card's result stays in memory for 60 seconds like the cards of #148"},
    "access": {"value": "yes", "fact": "Editors and testers can see waiting times, in total and per conversation, that no console page shows today"},
    "security": {"value": "no", "fact": "No new role, credential, endpoint or trust boundary; the existing roles are checked on every read"},
    "privacy": {"value": "no", "fact": "Only durations and counts reach the browser, without content or caller data"},
    "breaking": {"value": "no", "fact": "The legacy console and the existing cards and columns are unchanged"},
    "destructive": {"value": "no", "fact": "The card and the column only read"},
    "irreversible": {"value": "no", "fact": "Reverting the change removes both and leaves no data behind"}
  }
}
```

Acceptance scenarios: every numbered case in US1 to US3 below is new.

Visual decision: the card takes the fourth column of the second row, to the right of the two cards of #161 and before Service health. From top to bottom it shows the label, the large p95, the change with its comparison (such as "vs. yesterday", as on the neighboring cards), "Caller stops → first audio", the meters for p50, p95 and p99 with a marker at the target, and "Marker shows the 2.0 s target". At a glance: is p95 below the marker, and did it get better? The column follows Length and puts "above target" in words next to a marked value. Both read in that order.

Diagram decision: not required

## Clarifications

### Session 2026-12-27

Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not personal decisions of
@marvinbuss, in [this reply](https://github.com/PerfectThymeTech/allegro/pull/429#issuecomment-8112682614) to `P149-C1`.

- Q: Is it enough to say in the docs that stored waiting times can be up to 10% off, or should the console say it too? → A: In the docs only (Q1, FR-002, FR-004, FR-011)
- Q: May the independent security review of this new access wait until just before Console v2 is first switched on (#297)? → A: Yes, wait for #297 (Q2, FR-008)

Settled by the analysis:

- Q: Which turns belong to a range? → A: All timed turns of the conversations started in it, as the totals of #350 and the cards of #148 count (FR-001) (agent decision Q4)
- Q: For which waiting times do the docs promise the accuracy of 10 percent? → A: From 0.1 to 60 seconds, as #350 guarantees (FR-011) (agent decision Q5)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See whether callers wait too long (Priority: P2)

An editor opens the Overview and sees whether most callers wait less than two seconds.

**Independent Test**: Open the Overview with known waiting times below and above
the target, with few turns, with none, and with a failing read.

**Acceptance Scenarios**:

1. **Given** at least 100 voice turns in the selected range, **When** the card
   loads, **Then** it shows their p95 in seconds with one decimal, such as "1.9 s",
   and compares p50, p95 and p99 with the target.
2. **Given** a percentile above 2.0 seconds, **When** the card loads, **Then** that
   percentile is marked by color and with the words "above target".
3. **Given** 20 to 99 voice turns, **When** the card loads, **Then** only p99 shows
   "—" and says that it needs at least 100 voice turns.
4. **Given** 1 to 19 voice turns, **When** the card loads, **Then** it shows "—" and
   "Needs at least 20 voice turns", without percentiles or a change.
5. **Given** no voice calls, and so no voice turns, **When** the card loads, **Then**
   it says "No voice calls in this period".
6. **Given** the read fails, **When** the card loads, **Then** it says "Latency data
   unavailable" with **Retry**, never zero.

### User Story 2 - See whether answers got slower (Priority: P2)

An editor who published longer voice instructions compares the waiting time with
the period before.

**Independent Test**: Load periods that are faster, slower, equal and without
enough earlier turns.

**Acceptance Scenarios**:

1. **Given** at least 20 voice turns in both periods, **When** the p95 went down,
   **Then** the card shows the change in seconds in green, with a down arrow and
   in words as better. When it went up, it shows red, an up arrow and worse.
2. **Given** a change that rounds to 0.0 seconds, **Then** the card says "No change".
3. **Given** fewer than 20 voice turns in the period before, **Then** the card says
   "No earlier data".
4. **Given** another range is selected, **Then** the card never shows the values of
   the former range under it.

### User Story 3 - Find the slow conversations (Priority: P2)

An editor opens Conversations and finds those in which callers waited too long.

**Independent Test**: List voice conversations below and above the target, a text
conversation and one without a value.

**Acceptance Scenarios**:

1. **Given** a conversation with timed voice turns, **When** the list loads,
   **Then** **Audible p95** shows its p95 in seconds with one decimal.
2. **Given** a value above 2.0 seconds, **Then** it is marked by color and with the
   words "above target".
3. **Given** a text conversation or one without a value, **Then** it shows "—".

### Edge Cases

- A percentile of exactly 2.0 seconds isn't above the target.
- The comparison with the target and the change use the unrounded values, rounded
  once for display.
- The records answer, but without any latency values (an older runtime): the card
  counts as unavailable, because this isn't the same as no voice calls. The other
  cards keep their figures.
- Voice calls took place, but none has a timed turn (for example only interrupted
  turns): the card says "Needs at least 20 voice turns", because "No voice calls"
  would be false.
- A running conversation shows the value of its turns saved so far.
- A conversation with few turns still shows its value. The minimum of 20 turns
  applies to the card only.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The card MUST show p95 of all timed voice turns of the conversations
  started in the range selected on the Overview (#148), from the total of the whole
  period. Percentiles of buckets or conversations MUST NOT be averaged.
- **FR-002**: The card MUST compare p50, p95 and p99 with the target. Every value
  above it MUST be marked by color and with "above target".
- **FR-003**: The target MUST be 2.0 seconds, held once and used by the card and
  the column. It MUST NOT be a setting.
- **FR-004**: The change MUST compare p95 with the same earlier period as the cards
  of #148, from the values as stored, in seconds with one decimal, green for faster
  and red for slower. It MUST say "No earlier data" with fewer than 20 earlier voice
  turns, and "No change" when it rounds to zero.
- **FR-005**: With fewer than 20 voice turns the card MUST show "—" and "Needs at
  least 20 voice turns". With fewer than 100, only p99 MUST show "—" with the
  reason. Without voice calls it MUST say "No voice calls in this period".
- **FR-006**: The card MUST be read, kept, shared and refreshed together with the
  cards of #148, without extra reads. When latency can't be read it MUST say
  "Latency data unavailable" with **Retry**. Missing latency alone MUST NOT affect
  the other cards.
- **FR-007**: Conversations MUST have the column **Audible p95** with the value of
  each conversation, marked as in FR-002, and "—" without a value.
- **FR-008**: Every read MUST check the editor or tester role on the server. Any
  other user MUST get nothing. Only durations and counts may reach the browser.
- **FR-009**: A screen reader MUST hear the value, the change in words and each
  percentile, with "above target" where it applies. **Retry** MUST work with the
  keyboard. Card and column MUST work in both themes and on narrow screens.
- **FR-010**: The card and the column MUST appear only in Console v2.
- **FR-011**: The console documentation MUST explain the card, the column, the
  target, the minimum numbers of turns and the accuracy; the console itself doesn't
  mention the accuracy. `docs/capacity.md` MUST NOT quote the card. The entry about
  service use in `docs/security.md` MUST name the waiting times and say without
  contradiction what users see: numbers for each channel and the shares of communities,
  while the counts for each community and outcome stay on the server.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For known turns, the card shows the right p95, change and marks in all
  three ranges, and the right text for 0, 19, 20, 99 and 100 voice turns.
- **SC-002**: Without color, a user can tell which values are above the target and
  whether the wait got longer or shorter.
- **SC-003**: The Overview causes as many record reads as before.
- **SC-004**: No user without the editor or tester role receives a duration or count.
- **SC-005**: Loading, failure and **Retry** can be completed with the keyboard in
  both themes.

## Assumptions

- "Voice turns" are the timed voice turns of #350: completed ones, including
  estimated ones, but not interrupted or failed ones. Those "in" a range or period
  belong to the conversations started in it, also when a turn itself came later.
- Values have the accuracy of #350: at most 10 percent off from 0.1 to 60 seconds. They are
  compared and marked as stored, so a real 2.04 seconds can show as "1.9 s", unmarked.
- All conversations count, as in #148. All are console tests today.
- The card shows measured values and doesn't prove capacity.
- Console v2 stays off by default; nothing here activates or deploys it.
- The independent security review of this access is due in #297, before Console v2 is
  first switched on or used live. The deferral takes effect with the implementation approval.
- #161 (#417) lands first. Its two cards stand to the left of this one.

## Out of Scope

Measuring (#125) and storing (#350) latency, the time range (#148), latency of text
replies or single agents, the target in Channels (#153), sorting or filtering by
latency, and alerts.
