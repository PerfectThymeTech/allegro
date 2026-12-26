# Feature Specification: Console v2 Conversations - list

**Feature Branch**: `copilot/feature-console-v2-conversations-list`

**Issue**: #133 · Parent #176 · Depends on #118

**Created**: 2026-12-26

**Status**: Draft

**Input**: Add a Conversations page to Console v2 with a table of past and running
conversations that can be filtered and searched.

```sdd-scope
{
  "repair": false,
  "expected": "Editors and testers find past and running conversations in Console v2 by channel, outcome, community, revision, time, agent, tool or conversation id.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers get a new page and navigation entry in the v2 shell"},
    "intentChanged": {"value": "yes", "fact": "No console page shows past conversations today"},
    "interaction": {"value": "yes", "fact": "Filters, a search with suggestions, paging, Retry and Clear filters are new"},
    "interface": {"value": "no", "fact": "The record reads from #118 are used as they are; no endpoint or versioned contract is added or changed"},
    "data": {"value": "no", "fact": "The page only reads and stores nothing"},
    "access": {"value": "yes", "fact": "Testers, whose browsers are refused the configuration, see agent and community names, published tool names and revision numbers"},
    "security": {"value": "no", "fact": "No new endpoint, role, credential or trust boundary; the configuration itself stays closed to testers"},
    "privacy": {"value": "no", "fact": "Only start, length, channel, agent names and outcome are shown, never what was said, tool arguments or results, or who called"},
    "breaking": {"value": "no", "fact": "The legacy shell, the default everywhere, is unchanged"},
    "destructive": {"value": "no", "fact": "The page cannot change or delete a conversation"},
    "irreversible": {"value": "no", "fact": "Reverting the change removes the page"}
  }
}
```

Acceptance scenarios: US1 1-7, US2 1-6 and US3 1 below are new cases.

## Clarifications

### Session 2026-12-26

[Round 1 answers](https://github.com/PerfectThymeTech/allegro/pull/366#issuecomment-8089094322), posted from
@marvinbuss's account. Copilot decided them under his
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685);
they aren't his personal decisions.

- Q: How is the page arranged? → A: Like the issue's images: search and filters in one row with the number at the end, then one card with the privacy line and the table, at full width until #143 adds the detail panel (Q1 A).
- Q: Does the feature need a diagram? → A: No (Q2 A).
- Q: Does a complete conversation id ignore the other filters? → A: Yes. It looks through the last 30 days. The other filters stay set and are shown as not applied (Q3 A).
- Q: Can the independent security review of the testers' access wait? → A: Yes, until #297, before v2 is first switched on (Q4 A).
- Q: When does the page say "No conversations yet", and what does **Clear filters** do? → A: Only when the last 30 days hold no conversation at all. **Clear filters** removes every choice and shows the last 30 days, so it never leads to another empty table (agent decision Q5).
- Q: What counts as a complete conversation id? → A: The two forms that the runtime creates: 32 hexadecimal characters, or `test-` followed by them (agent decision Q6).

Visual decision: P133-C1 Q1 A. Search, filters and number in one row, then one full-width card; read heading, search, filters, number, privacy line, table, then **Show 50 more**. On narrow screens the filters wrap and the table scrolls inside its card.

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Look back at conversations (Priority: P1)

An editor or tester opens **Conversations** and sees when each conversation
started, how long it took, which agents took part and how it ended.

**Independent Test**: Open the page with no, 3 and more than 1,000 conversations,
including a running one and one from an older revision. Then make the read fail
and recover.

**Acceptance Scenarios**:

1. **Given** an editor or tester, **When** they open **Conversations**, **Then**
   the table shows the last 24 hours, newest first, 50 rows at a time.
2. **Given** a user who is neither, **Then** the page says that a role is needed
   and the server returns no conversation data.
3. **Given** a conversation in which more than two agents took part, **Then** its
   row shows the last two, with the last one emphasized, and all of them in the
   tooltip and to a screen reader.
4. **Given** a running conversation, **Then** its outcome is "Running" and its
   length "—".
5. **Given** a conversation that started with an older revision, **Then** its
   agents have the names from that revision. A name that can't be found reads
   "Unknown agent".
6. **Given** more rows match, **When** the user selects **Show 50 more**, **Then**
   the next rows are added. After 1,000 rows the page says "Narrow the filters to
   see older conversations."
7. **Given** a read fails, **Then** the page says "Conversations unavailable" with
   **Retry**.

### User Story 2 - Find certain conversations (Priority: P1)

An editor finds yesterday's conversations that ended with a tool timeout. A tester
finds every conversation that used one tool.

**Independent Test**: Combine filters over a known set of conversations and compare
rows and number. Search for an agent, a tool and a conversation id.

**Acceptance Scenarios**:

1. **Given** the filters, **When** the user chooses several, **Then** only
   conversations that match all of them are listed, and their number is shown.
2. **Given** the user types in the search field, **Then** it offers matching agents
   and tools of the published revision, and picking one filters the table.
3. **Given** a complete conversation id, **Then** the search finds that conversation
   in the last 30 days, whatever the other filters are. They stay set, are shown as
   not applied, and apply again when the id is removed.
4. **Given** chosen filters, **When** the user opens another page and returns in the
   same browser tab, **Then** the filters are still set.
5. **Given** the filtered result may be incomplete, **Then** the page says so and
   doesn't present the number as exact.
6. **Given** no rows, **Then** the page says "No conversations match these filters"
   with **Clear filters**, or "No conversations yet" when the last 30 days hold none.

### User Story 3 - Come from the Overview (Priority: P3)

An editor sees running conversations on the Overview and opens the list.

**Independent Test**: Select **Open conversations** on the Live now card.

**Acceptance Scenarios**:

1. **Given** the Live now card (#147) exists, **When** the user selects **Open
   conversations**, **Then** this page opens.

### Edge Cases

- Conversations that start while the user pages neither repeat nor shift rows.
- When **Show 50 more** fails, the rows already shown stay and can be extended again.
- When the filters change during a read, a late answer never replaces the newer one.
- When only the number can't be read, the rows stay and the number reads as unavailable.
- When a record couldn't keep all handovers, the agent list says it may be incomplete.
- An id of a conversation that is older than 30 days, or that doesn't exist, finds nothing.
- Text that isn't a complete id and matches no agent or tool filters nothing, and
  the field says so.
- A user who loses the role gets no further data with the next read.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The v2 navigation MUST offer **Conversations** to editors and testers.
  The legacy console MUST NOT change.
- **FR-002**: The page MUST list conversations of every origin, newest first, 50 at a
  time. **Show 50 more** MUST add the next ones up to 1,000 rows. Then the page MUST
  say "Narrow the filters to see older conversations." if more match.
- **FR-003**: Each row MUST show the start in UTC, channel, length, agents and outcome
  as text. A running conversation MUST show "Running" and "—" as length.
- **FR-004**: A row MUST show the last two agents that took part, without Welcome and
  Goodbye unless nobody else took part. All of them MUST be in a tooltip and readable
  by a screen reader. Refused handovers don't count as taking part.
- **FR-005**: Names MUST come from the revision that the conversation started with.
  What can't be found MUST show as "Unknown agent".
- **FR-006**: The user MUST be able to filter by channel, outcome, community, revision
  and time: last hour, last 24 hours (the default), last 7 days or last 30 days.
  Chosen filters apply together, except while a conversation id is searched (FR-007).
- **FR-007**: The field "Search agent, tool or id" MUST offer matching agents and tools
  of the published revision and filter by the one picked. A complete conversation id
  (32 hexadecimal characters, or `test-` followed by them) MUST find that conversation in the last 30 days and MUST ignore the other filters. They
  MUST stay set, be shown as not applied, and apply again when the id is removed.
- **FR-008**: The number of matching conversations MUST be shown for the same filters
  and period as the rows. When the result may be incomplete, the page MUST say so
  instead of presenting the number as exact.
- **FR-009**: Filters and search MUST stay while the user moves between pages in the
  same browser tab.
- **FR-010**: The page MUST tell "No conversations yet" apart from "No conversations
  match these filters" with **Clear filters**. The first MUST appear only when the last 30
  days hold no conversation. **Clear filters** MUST remove every choice and show the last
  30 days. A failed or unavailable read MUST show
  "Conversations unavailable" with **Retry**.
- **FR-011**: A line above the table MUST say: "Events, timings and outcomes only.
  Production transcripts are not stored. Test transcripts stay with their owner for
  30 days."
- **FR-012**: The server MUST check the editor or tester role on every read and return
  nothing to anyone else. The browser MUST receive only what the table, filters and
  number need, never what was said, tool arguments or results, or who called.
- **FR-013**: Logs MUST hold only outcome, duration, number of rows and the names of the
  filters used, never the search text or an id.
- **FR-014**: The page MUST work with the keyboard, in both themes and on narrow
  screens, where the table scrolls inside its card.
- **FR-015**: If the Live now card exists, it MUST offer **Open conversations**, which
  opens this page.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user finds yesterday's tool timeouts, or all conversations with one
  tool, with at most three choices.
- **SC-002**: For a known set of conversations, rows and number match the chosen filters
  exactly, and paging to 1,000 rows shows none twice and skips none.
- **SC-003**: No content of a conversation reaches the browser or the logs, and a user
  without a role receives no conversation data.
- **SC-004**: Legacy pages are unchanged, and testers still can't read the configuration.

## Assumptions

- Only time has a default. The revision "R13" in the image is an example of a chosen
  filter.
- The community filter offers the communities of the published revision, like the search
  does for agents and tools. The revision filter offers recent revisions by number.
- The community filter finds conversations that visited the community at any point. The
  revision filter also finds conversations that moved to that revision later.
- "Running" is a state, not an outcome, so the outcome filter doesn't offer it.
- The time range is fixed when the filters are applied, so rows, number and further
  pages describe the same period. **Retry** and a new filter choice renew it.
- Records are kept for 30 days after a test and 90 days after a production conversation
  (#118). The page looks back at most 30 days.
- The Live now card isn't on the default branch yet. If it still isn't when this feature
  is implemented, the button stays out, as the issue allows.
- The v2 shell stays off by default; nothing here activates or deploys it.
- Out of scope: detail panel, selecting a row and **Copy id** (#143), **Audible p95**
  (#149), **Export events** (#349), Insights (#174), test cases (#158), the outcome
  "Advisor" (#171), rows with both channels (#121), local times (#168) and a filter for
  the origin.
