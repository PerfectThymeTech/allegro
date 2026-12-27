# Feature Specification: Conversation records: latency of turns

**Feature Branch**: `copilot/feature-conversation-records-latency`

**Created**: 2026-12-26

**Status**: Draft

**Issue**: #350

**Input**: "[Feature]: Conversation records: latency of turns"

```sdd-scope
{
  "repair": false,
  "expected": "Each conversation record and each total over many conversations says how long callers waited for the first word and for a text reply, computed over turns.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Management reads of conversation records return new values."},
    "intentChanged": {"value": "yes", "fact": "Issue 350 asks for waiting times that the records of issue 118 do not hold."},
    "interaction": {"value": "no", "fact": "Issue 350 has no UI; issues 149, 143 and 172 build the screens."},
    "interface": {"value": "yes", "fact": "The versioned contract for record reads gains optional fields in the record, the list and the totals."},
    "data": {"value": "yes", "fact": "Each stored record gains one fixed-size summary of waiting times for each kind of turn."},
    "access": {"value": "no", "fact": "The same management workload reads the same endpoints; no role or permission changes."},
    "security": {"value": "no", "fact": "No new endpoint, secret or trust boundary. A reader of the existing endpoints can ask for the new values with one fixed word."},
    "privacy": {"value": "yes", "fact": "Records newly keep how long callers waited, as durations and counts without content, under the existing expiry."},
    "breaking": {"value": "yes", "fact": "Consoles and runtimes of either version work together, but an older runtime refuses to read a stored record that holds timing."},
    "destructive": {"value": "no", "fact": "Nothing stored is deleted or rewritten; older records stay as they are."},
    "irreversible": {"value": "no", "fact": "Recording is off in every environment, and records expire."}
  }
}
```

Acceptance scenarios: the numbered cases under the three user stories cover single records, totals over many conversations and records without timing.

## Clarifications

### Session 2026-12-26

Copilot decided Q1 to Q3 under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
and posted them [from @marvinbuss's account](https://github.com/PerfectThymeTech/allegro/pull/410#issuecomment-8105378543).
They aren't his personal decisions.

- Q: Should each time bucket and the whole period also say how many turns were timed, and how many of those were estimated? → A: Yes, for voice and for text (Q1, P350-C1: A).
- Q: When a period contains conversations recorded before this change, is it enough that they add nothing to the percentiles, without a separate count of them? → A: Yes, without a count (Q2, P350-C1: A).
- Q: How precise should the values be for turns that take longer than 10 seconds? → A: At most 10 percent off up to 60 seconds. Longer waits count as 60 seconds (Q3, P350-C1: A).

Agent decisions after round 1. The approval confirms or overturns them:

- Q: Which turns count when a text conversation from before this change continues? → A: Only the turns after the change (Q4, agent decision). The issue leaves out times for older conversations, and these turns were never stored.
- Q: Where does the room for the summary come from in a very long conversation? → A: Up to 1 KiB of the room for single events such as tool calls, so such a record is marked truncated slightly earlier (Q5, agent decision). The size limit of #118 stays, and its counters stay exact.

The same comment also sets the rules in FR-004 (version of the steps), FR-011
(both release orders) and FR-012 (what the documents say).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See how long callers waited over a period (Priority: P1)

As an operator, I see how long callers waited for the first word this week, and
whether it got worse.

**Why this priority**: The Overview and Quality screens can't show latency
without these totals.

**Independent Test**: Store several conversations with known waiting times and
compare the totals with percentiles computed directly over all their turns.

**Acceptance Scenarios**:

1. **Given** a conversation with many quick turns and one with a few slow turns,
   **When** the totals for the period are read, **Then** p50, p95 and p99 match
   those of all turns taken together, within the stated accuracy, and are not an
   average of the two conversations.
2. **Given** conversations in several time buckets, **When** the totals are read,
   **Then** each bucket and the whole period hold their own p50, p95 and p99 for
   audible latency and for reply time, and the number of timed and estimated turns.
3. **Given** a bucket without timed voice turns, **When** the totals are read,
   **Then** its audible values are empty, not zero. The same holds for text.

---

### User Story 2 - Find the conversations with the longest waits (Priority: P1)

As an operator, I find the conversations in which callers waited longest.

**Why this priority**: A bad percentile is only useful if someone can open the
conversations behind it.

**Independent Test**: Run a voice and a text conversation with known waiting
times and read both from the list and by id.

**Acceptance Scenarios**:

1. **Given** a conversation with voice turns, **When** its record is read,
   **Then** it holds the number of timed turns and the p50 and p95 of the time
   from "caller stops" to "first audio".
2. **Given** a conversation with text turns, **When** its record is read,
   **Then** it holds the same for the reply time.
3. **Given** a conversation without voice turns, **When** its record is read,
   **Then** its audible values are empty, not zero. The same holds for text.
4. **Given** interrupted and estimated turns, **When** the record is read,
   **Then** interrupted turns aren't counted, estimated turns are, and the record
   says how many turns were estimated.

---

### User Story 3 - Keep using older records (Priority: P2)

As an operator, I still read conversations recorded before this change.

**Why this priority**: Adding a value must not hide existing conversations.

**Independent Test**: Read a record stored in the earlier form, alone, in the
list and in the totals.

**Acceptance Scenarios**:

1. **Given** a record written before this change, **When** it is read, **Then**
   all its earlier values are unchanged and it has no timing.
2. **Given** a period with older and newer records, **When** the totals are read,
   **Then** the older ones count as conversations, add nothing to the
   percentiles and aren't counted separately.
3. **Given** an older console and a newer runtime, or the other way round,
   **When** the console reads records, **Then** it gets all values that both
   versions know.

### Edge Cases

- The last voice turn is only reported when the conversation ends: it still counts.
- A write is repeated, or a text conversation continues later: no turn counts twice.
- A conversation switches between voice and text: each turn counts for its own kind.
- A record has reached its size limit and is marked truncated: later turns still count.
- A turn takes longer than 60 seconds: it counts as 60 seconds.
- A turn takes less than 0.1 seconds: it counts, and its value may be more than
  10 percent off.
- The steps change in a later version: summaries with other steps are recognized
  and never added up with the current ones.
- The runtime goes back to an older version: the documents say what happens to
  records that already hold timing.
- A conversation is still going on: it counts with the turns last saved.
- A text conversation from before this change continues: only its later turns
  count. If single events already fill the room for the summary, it stays without
  timing.

## Requirements *(mandatory)*

### Functional Requirements

**Which turns count**

- **FR-001**: Every completed turn MUST be counted once, for voice with the time
  from "caller stops" to "first audio" and for text with the reply time, both as
  defined by #125, whether or not a client asked for timing.
- **FR-002**: Interrupted turns and turns that failed before an answer MUST NOT
  count. Estimated turns MUST count and also be counted separately.

**Each record**

- **FR-003**: For each kind of turn, a record MUST give the number of timed
  turns, the number of estimated ones, and p50 and p95, both in the list and when
  read by id. Without timed turns of a kind, its values MUST be empty.
- **FR-004**: A record MUST store a summary of fixed size for each kind of turn,
  never single turns, and hold only durations and counts. Voice and text MUST use
  the same fixed steps. The summary MUST name the version of its steps, so that
  summaries with different steps are never added up.
- **FR-005**: The summary MUST fit within the size limit of #118 (FR-008), cost
  no event rows and stay correct after the record is truncated. It takes at most
  1 KiB of the room that single events have today.
- **FR-006**: The values MUST travel with the writes #118 already makes. No
  extra write is allowed.

**Totals**

- **FR-007**: Each time bucket and the whole period MUST hold p50, p95 and p99 of
  audible latency and of reply time, computed over all counted turns of the
  matching conversations. Values of single conversations or buckets MUST NOT be
  averaged. They MUST also hold the number of timed and of estimated turns for
  each kind. Without timed turns of a kind, its values MUST be empty.
- **FR-008**: Filters, buckets and limits of #118 MUST apply unchanged. A turn
  belongs to the bucket in which its conversation started.

**Accuracy and compatibility**

- **FR-009**: A percentile between 0.1 and 60 seconds MUST be at most 10 percent
  off the exact value. Longer waits MUST count as 60 seconds. The contract MUST
  say both.
- **FR-010**: The additions MUST be optional fields in the existing contract,
  without a new endpoint, index, setting or dependency. Records without them MUST
  stay readable and count as "no timing". The totals MUST NOT count them
  separately.
- **FR-011**: The console's record client MUST read the new values. An older
  runtime with a newer console and a newer runtime with an older console MUST
  both work, because the two are released separately.
- **FR-012**: The records contract and `docs/conversation-endpoints.md` MUST
  describe the values, which turns count and the accuracy. The document MUST also
  say which application is released first, and what happens to a record with
  timing if someone goes back to an older version.

### Key Entities

- **Latency summary**: For one kind of turn in one conversation, how many turns
  fell into each fixed step of waiting time, and how many were estimated.
  Summaries can be added up.
- **Latency values**: What a reader gets from one or many summaries: counts and
  percentiles, or empty values.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For test periods with several conversations of different length,
  every p50, p95 and p99 between 0.1 and 60 seconds is within 10 percent of the
  value computed from all single turns.
- **SC-002**: The largest possible record stays within 32 KiB with timing added.
- **SC-003**: A conversation causes the same number of record writes as before.
- **SC-004**: All records in the earlier form stay readable with unchanged values,
  and an older console reads the same answers from a newer runtime as before.
- **SC-005**: Totals for 7 days by the hour still meet #118's target of p95 under
  2 seconds, and a list page its target of under 1 second.

## Assumptions

- "Interrupted" has the meaning of #125: the caller spoke before the answer
  began. A caller who cuts in after the first word still waited for it, so that
  turn counts.
- A failed turn has no first word or reply, so it has no waiting time.
- Readers get counts and percentiles. The steps themselves stay in the store;
  they can be added to the contract later if a screen needs them.
- Recording stays off in every environment (#118, FR-036). This feature doesn't
  switch it on.
- Depends on #118 and #125, which are both merged.

## Out of Scope

- Every screen (#149, #143, #172).
- Measuring turns (#125) and a latency target (#149).
- Times for conversations recorded before this change.
- Sorting the list by waiting time.
