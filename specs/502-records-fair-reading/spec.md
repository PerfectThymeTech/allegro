# Feature Specification: Records: fair reading, longest storage time and corrected documentation

**Feature Branch**: `copilot/fix-fair-reading-storage-time`

**Issue**: #502

**Created**: 2026-12-28

**Status**: Draft

**Input**: [Records: fair reading, longest storage time and corrected documentation](https://github.com/PerfectThymeTech/allegro/issues/502): fix the small points that the independent review of conversation records found, before other people get access.

```sdd-scope
{
  "repair": false,
  "expected": "One person's reads of records can't keep the numbers and lists from everybody else, testers no longer get the name of who started a try, records can't be kept longer than 30 days (test) or 90 days (production), and the security documentation says which ids connect a record with other data",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Testers no longer see a name on the Simulated callers page, and a second Conversations tab of the same person replaces the read of the first"},
    "intentChanged": {"value": "yes", "fact": "Today a person can use all four read places of the runtime with several tabs, testers see who started a try, and storage times up to 2147483647 seconds are accepted"},
    "interaction": {"value": "yes", "fact": "An older Conversations tab whose read was replaced needs a defined state, and one fact disappears from the Last conversation panel for testers"},
    "interface": {"value": "yes", "fact": "The two existing values for the storage time accept a smaller range; no value, route or field is added"},
    "data": {"value": "no", "fact": "No stored format and no stored item changes; the limit applies to the settings, and records that are already stored stay readable"},
    "access": {"value": "no", "fact": "No role, grant or page permission changes"},
    "security": {"value": "yes", "fact": "One person can no longer use up the runtime's places for reading records; docs/security.md is corrected"},
    "privacy": {"value": "yes", "fact": "The name of an editor no longer reaches testers, and the storage time of records gets an upper limit"},
    "breaking": {"value": "yes", "fact": "Longer storage times that were valid are refused; the only environment file, int, has exactly the two maximums"},
    "destructive": {"value": "no", "fact": "Nothing is deleted or shortened"},
    "irreversible": {"value": "no", "fact": "Every change can be reverted without touching stored data"}
  }
}
```

Acceptance scenarios: new cases for two tabs of one person, two people at once, a tester and an editor on the same try, storage times at and just above each limit, and a missing start order, listed under the user stories below.

Visual decision: no new element. For testers the "Started by" fact is left out of the Last conversation panel, and the other facts keep their order. A replaced Conversations tab uses the messages that the page already has.

Diagram decision: not required

## Clarifications

### Session 2026-12-28

Q1 to Q3 were decided by Copilot in the maintainer's local Allegro Project under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and
[posted from the account of marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/507#issuecomment-8162052281), not as a personal decision of his.

- Q: Which reads count for the limit of one at a time per person? → A: The list, "Show 50 more" and the number on the Conversations page, over all tabs of a person. The Overview stays shared, and the export doesn't count and doesn't end a list read. (Q1)
- Q: What does an older Conversations tab show when a newer read ends its read? → A: The messages that the page already has, with Retry. Nothing repeats by itself. (Q2)
- Q: What does the runtime do with a storage time above the limit? → A: It starts, takes calls, stores no records and logs a warning, as today with an invalid value. (Q3)
- Q: What happens to a tab's own older read when its filters or period change? → A: The new read replaces it. "Show 50 more" waits for the number, as today. (agent decision Q4)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Everybody can read (Priority: P1)

An editor opens Conversations in many tabs. A colleague still gets the list and the numbers.

**Why this priority**: The runtime reads for four requests at once and refuses the rest. Today one person can take all four places.

**Independent Test**: Start slow reads in five tabs of one person, then read as a second person.

**Acceptance Scenarios**:

1. **Given** one person has a longer read running, **When** the same person starts another one in any tab, **Then** the older read ends, its place at the runtime becomes free, and the newer one runs.
2. **Given** one person starts reads in five tabs, **When** a second person opens Conversations, **Then** the second person's read isn't refused because of the first person's tabs.
3. **Given** two people read at the same time, **When** one starts a newer read, **Then** the other person's read goes on.
4. **Given** the runtime reads many records, **When** a call is running, **Then** the call gets a turn more often than once per 100 records.

### User Story 2 - Names of colleagues stay with editors (Priority: P2)

A tester reads the last conversation of a simulated caller without learning who started it.

**Why this priority**: Testers don't need the name of a colleague for their work.

**Independent Test**: Read the same try as a tester and as an editor, and compare what the browser receives.

**Acceptance Scenarios**:

1. **Given** a try that an editor started, **When** a tester without the editor role opens the caller, **Then** the panel shows no "Started by", and the name isn't in the data sent to the browser.
2. **Given** the same try, **When** an editor opens the caller, **Then** the panel shows "Started by" with the name, as today.

### User Story 3 - No storage time above the limit (Priority: P2)

An operator who types too long a storage time finds out before or right after the deployment.

**Why this priority**: The promised 30 and 90 days hold only if no setting can exceed them.

**Independent Test**: Give each of the three places the limit, and the limit plus one second.

**Acceptance Scenarios**:

1. **Given** 30 days for test records and 90 days for production records, **When** the operator plans, deploys and checks, **Then** every step accepts both values.
2. **Given** one second more than either limit, **When** the operator plans, **Then** the plan is refused with a message that names both limits.
3. **Given** one second more than either limit reaches the runtime in another way, **When** the runtime starts, **Then** it takes calls, stores no records and logs a warning.
4. **Given** one second more than either limit, **When** the check after the deployment runs, **Then** it fails.

### User Story 4 - The documentation and the start order can be trusted (Priority: P3)

Someone who reviews privacy finds in `docs/security.md` how a record can be connected with other data. Someone who edits the infrastructure can't lose the start order unnoticed.

**Why this priority**: Neither changes what the product does, but both were wrong or unguarded in the review.

**Independent Test**: Compare the text with the stored items. Take the start order out and run the tests.

**Acceptance Scenarios**:

1. **Given** the section on conversation records, **When** a reader looks for the connection with the stored conversation and an evaluation run, **Then** it names the id that both share with the record.
2. **Given** the same section, **When** a reader looks for expiry, **Then** it says that the list of recently ended conversations has none, what the list holds and when entries leave it.
3. **Given** the runtime no longer waits for the storage of the records and its access, **When** the tests run, **Then** one fails.

### Edge Cases

- One tab reads its list and then its number: together they are one longer read, so they don't replace each other.
- The filters or the period change while a tab still reads: the new read replaces the older one of the same tab.
- "Show 50 more" is pressed while the number is still loading: it waits for the number, as today.
- Two tabs are open and one read was ended: nothing repeats by itself, so the tabs can't keep ending each other's reads.
- The replaced read ends late, or its answer arrives anyway: the answer is dropped and never shown as the newer one.
- A person signs out or closes the tab while a read runs: the place becomes free.
- Someone has both roles: they count as an editor and see the name.
- A person loses the editor role while the panel is open: the next read leaves the name out.
- Records stored earlier with a longer time: they stay readable until they expire.
- A storage time is `null`, a fraction, zero or negative: it is treated as today.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The console MUST run at most one longer read of records at a time per person, across all tabs of that person. The list, "Show 50 more" and the number on the Conversations page count. The Overview, live now, a single record and the export don't count and don't end a read.
- **FR-002**: A newer longer read MUST end the older one of the same person and free its place at the runtime. It MUST NOT end a read of another person. The older tab MUST show the messages that the page already has, with a way to try again, and MUST NOT read again by itself.
- **FR-003**: While the runtime reads many records, running calls MUST get a turn more often than once per 100 records.
- **FR-004**: The name of who started a try MUST reach the browser only for editors. For testers the panel MUST leave the fact out.
- **FR-005**: `docs/security.md` MUST say that a record carries the same conversation id as the stored text conversation, and that the entry of an evaluation run or try holds this id too. It MUST NOT say that records carry the id of a run or of its entry while none does.
- **FR-006**: `docs/security.md` MUST say that the list of recently ended conversations has no expiry, what it holds, and when entries leave it.
- **FR-007**: Terraform, the runtime and the check after the deployment MUST accept at most 2592000 seconds (30 days) for test records and at most 7776000 seconds (90 days) for production records. With a longer time, the runtime MUST start and take calls, store no records and log a warning.
- **FR-008**: The values of `int` MUST stay as they are and stay valid.
- **FR-009**: A test MUST fail if the runtime no longer waits for the storage of the records and its access.
- **FR-010**: Each change MUST have a focused test. No stored data MUST change.
- **FR-011**: Every other document that names the old upper limit or shows the starter's name to testers MUST be corrected in the same change.

### Key Entities

- **Longer read**: a read of records that can go through many of them, for a list or a number.
- **Recently ended conversations**: a short list that the runtime keeps to put the turns of a text conversation in order. It holds conversation ids and times, and no content.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With five tabs of one person reading, a second person gets the list and the number in 100% of the test runs.
- **SC-002**: The name of the starter is in 0 answers to testers and in every answer to editors.
- **SC-003**: All three places accept each limit and refuse the limit plus one second: 12 of 12 cases.
- **SC-004**: 0 values change in the file of `int`.
- **SC-005**: Removing the start order makes at least one test fail.

## Out of scope

- A new page, setting or role.
- Measuring reads together with live calls ([#287](https://github.com/PerfectThymeTech/allegro/issues/287)).
- More places for reads at the runtime, or a limit for all people together.
- Other names on the Simulated callers page, such as who saved a version.
- Any change of stored data, and any deployment.

## Assumptions

- The runtime sees only the console, not the person, so the limit per person belongs in the console.
- The limit counts within one running console. Several instances don't share it.
- Live now and a single record read few records, so they aren't longer reads.
- The export ([#496](https://github.com/PerfectThymeTech/allegro/pull/496)) already runs one at a time on each server, so it needs no limit here.
- The issue asks only for "more often" than once per 100 records. The plan chooses the exact number and justifies it.
- [#489](https://github.com/PerfectThymeTech/allegro/pull/489) has merged, so this work can start.
