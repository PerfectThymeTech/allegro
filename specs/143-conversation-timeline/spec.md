# Feature Specification: Console v2 Conversations - detail timeline

**Feature Branch**: `copilot/add-conversation-detail-timeline`

**Issue**: #143 · Parent #176 · Depends on #133 and #350

**Created**: 2026-12-27

**Status**: Draft

**Input**: Add a panel next to the Conversations table that shows the order of events
in the selected conversation, without anything that was said.

```sdd-scope
{
  "repair": false,
  "expected": "Editors and testers select a conversation in Console v2, see its events in order with their outcome and duration, and copy its id.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers get a new panel on the Conversations page"},
    "intentChanged": {"value": "yes", "fact": "The page says how a conversation ended, but not what happened before"},
    "interaction": {"value": "yes", "fact": "Selecting a row, the panel, Retry and Copy id are new, and the shared table's scroll area can be reached with the keyboard"},
    "interface": {"value": "no", "fact": "The record read from #118 is used as it is; no endpoint or versioned contract is added or changed"},
    "data": {"value": "no", "fact": "The panel only reads and stores nothing"},
    "access": {"value": "yes", "fact": "Testers, whose browsers are refused the configuration, see the agents, communities and tools of single events, and the id of the selected conversation"},
    "security": {"value": "no", "fact": "No new endpoint, role, credential or trust boundary; every read keeps the role check on the server"},
    "privacy": {"value": "no", "fact": "Only events, times, names and outcomes are shown, never what was said, tool arguments or results, or who called or tested"},
    "breaking": {"value": "no", "fact": "The legacy console, the default everywhere, is unchanged"},
    "destructive": {"value": "no", "fact": "The panel can't change or delete a conversation"},
    "irreversible": {"value": "no", "fact": "Reverting the change removes the panel"}
  }
}
```

Acceptance scenarios: US1 1-11, US2 1-3 and US3 1-4 below are new cases.

Visual decision: the issue's images. The table is on the left and the panel on the right; on narrow screens the panel follows the table. Read start and length with the channel, the four values, the timeline from top to bottom, then **Copy id**. At a glance, a reader sees which event went wrong, by its words and its color.

Diagram decision: not required

## Clarifications

### Session 2026-12-27

[Round 1 answers](https://github.com/PerfectThymeTech/allegro/pull/428#issuecomment-8112682184) to P143-C1, posted from
@marvinbuss's account. Copilot decided them under his
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685);
they aren't his personal decisions.

- Q: Can the independent security review of what testers newly see wait? → A: Yes, until #297. It must be done before v2 is first switched on or used live. Reviews of the pull request aren't postponed (Q1 A).
- Q: Does the timeline of a finished, cut-off conversation still show how it ended? → A: Yes. "Later events weren't recorded" follows the last recorded event, then comes the end with its outcome (Q2 A).
- Q: Does the timeline show that a text conversation continued after a break? → A: Yes, with an entry "Conversation continued" at that time (Q3 A).
- Q: Does the panel of a running conversation update by itself? → A: No. It shows the state at the time of the selection. Selecting the row again reads it again (Q4 A).
- Q: What does a handover say besides the community, and what if the community can't be found? → A: It always names the agents that it went from and to. Without a known community, the receiving agent takes its place (agent decision Q5).
- Q: Which length does a running conversation show? → A: None, only its start. The timeline says "Still running" (agent decision Q6).
- Q: Do rows keep their own tab stop for the list of all agents? → A: No. Up to 50 stops would lie between a row and the panel. The list stays in the tooltip and for screen readers, and the panel names every handover (agent decision Q7).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See what happened (Priority: P1)

An editor selects a conversation that ended with a tool timeout and sees which tool it
was and how long it took. For another one, the editor checks that Routing handed over to
the right community.

**Independent Test**: Select conversations with a tool timeout, a refused handover, a
failed turn, no timing, a running one and one that was cut off, and compare each
timeline with its record.

**Acceptance Scenarios**:

1. **Given** the Conversations page, **When** the user selects a row by click or
   keyboard, **Then** the panel shows that conversation, the row is marked as selected
   and focus stays in the table.
2. **Given** no selection, **Then** the panel says "Select a conversation to see its
   timeline."
3. **Given** a selected conversation, **Then** the panel shows its start and length
   ("23:41 · 3 min 12 s"), its channel, and p50, p95, Interrupts and Tools. Text
   conversations and those without timing show "—" for p50 and p95.
4. **Given** the timeline, **Then** it lists in order the start with channel and
   revision, each handover, each tool call with duration and outcome, each interruption,
   and the end with its outcome. The first entry shows the time of day, the others the
   time since the start ("+0:11").
5. **Given** a refused handover, a failed or denied tool call or a failed turn, **Then**
   its entry says so in words and has the warning or error color.
6. **Given** a conversation that is still running, **Then** the timeline has no end and
   says "Still running". It shows the state at the time of the selection, and selecting
   the row again reads it again.
7. **Given** a record that was cut off at its size limit, **Then** the timeline says
   "Later events weren't recorded" after the last recorded event, then shows the end with
   its outcome, or "Still running". The four values still count everything.
8. **Given** a name can't be found, **Then** the panel shows "Unknown agent" or "Unknown
   tool".
9. **Given** a user who is neither editor nor tester, **Then** the server returns nothing.
10. **Given** a text conversation that ended after a pause and was continued later,
    **Then** the timeline has an entry "Conversation continued" at that time.
11. **Given** a running conversation that stays selected, **Then** the panel doesn't
    change by itself.

### User Story 2 - Report a conversation (Priority: P2)

A tester copies a conversation's id into a bug report.

**Independent Test**: Copy the id with the clipboard allowed and refused, then search
for it on the page.

**Acceptance Scenarios**:

1. **Given** a selected conversation, **When** the user selects **Copy id**, **Then** the
   id is in the clipboard and the page confirms it.
2. **Given** the browser refuses, **Then** the page shows the id so that it can be copied
   by hand.
3. **Given** no selection, **Then** **Copy id** isn't offered.

### User Story 3 - Rely on the panel (Priority: P2)

A user moves quickly through the rows, with a mouse, the keyboard or a screen reader, and
always sees the conversation that is selected.

**Independent Test**: Select several rows quickly while reads are slow, then make a read
fail, and repeat with a record that no longer exists.

**Acceptance Scenarios**:

1. **Given** several quick selections, **Then** the panel shows the last one, and a late
   answer never replaces a newer one.
2. **Given** a read fails, **Then** the panel says "Timeline unavailable" with **Retry**.
3. **Given** the record no longer exists, **Then** the panel says "This conversation is no
   longer available."
4. **Given** a screen reader, **Then** the timeline is an ordered list, and a new
   selection is announced once.

### Edge Cases

- Events with the same time since the start always appear in the same order.
- A record can be marked as incomplete only because it lists too many revisions. If all
  its events are there, the timeline doesn't say that later events are missing.
- After an hour, the time since the start includes hours ("+1:02:11").
- While a new selection loads, the panel doesn't show the previous conversation's events
  under the new selection.
- When the filters change, the selection stays if its row is still listed. Otherwise it
  is cleared and the panel shows the text for no selection.
- A user who loses the role gets no further data with the next read.
- Two people who open the page at the same moment both see all names.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The user MUST be able to select one row of the Conversations table by click
  or keyboard. The row MUST be marked as selected, not by color alone, and focus MUST
  stay in the table. The table MUST be one stop for the Tab key, besides its scroll area.
- **FR-002**: The panel MUST show the start, the length unless it is running, the
  channel, p50, p95, Interrupts and Tools of the selected conversation. p50 and p95 MUST
  be the audible times of a voice conversation and "—" for text or without timing.
  Interrupts and Tools MUST count every event, also those that weren't recorded singly.
- **FR-003**: The timeline MUST list the start, handovers, tool calls, interruptions,
  failed turns, each time a text conversation continued after a break, and the end,
  ordered by their time since the start. The start MUST show the time of day, channel and
  revision, and every other entry the time since the start.
- **FR-004**: A handover MUST name the community if it led into one that can be found,
  otherwise the agent, and MUST show the agents that it went from and to. A tool call
  MUST name the tool and show duration and outcome. The end MUST show the outcome. A
  continued text conversation MUST say "Conversation continued".
- **FR-005**: Refused handovers, failed or denied tool calls and failed turns MUST say so
  in words and have the warning or error color.
- **FR-006**: A running conversation MUST have no end entry and MUST say "Still running".
  The panel MUST NOT update by itself. Selecting the row again MUST read it again.
- **FR-007**: If events are missing because the record reached its size limit, the
  timeline MUST say "Later events weren't recorded" after the last recorded event and
  before the end or "Still running".
- **FR-008**: Names MUST come from the revision that the conversation started with. What
  can't be found MUST show as "Unknown agent" or "Unknown tool".
- **FR-009**: **Copy id** MUST put the conversation's id in the clipboard and confirm it,
  or show the id if the browser refuses.
- **FR-010**: Without a selection the panel MUST say "Select a conversation to see its
  timeline." A failed read MUST show "Timeline unavailable" with **Retry**. A missing
  record MUST show "This conversation is no longer available."
- **FR-011**: Only the last of several quick selections MUST be shown. A late answer MUST
  NOT replace a newer one.
- **FR-012**: The server MUST check the editor or tester role on every read and return
  nothing to anyone else. The browser MUST receive only what the panel shows and the id
  of the selected conversation. It MUST never receive what was said, tool arguments or
  results, or who called or tested.
- **FR-013**: Logs MUST hold only outcome and duration, never an id.
- **FR-014**: The panel MUST work with the keyboard, in both themes and on narrow screens,
  where it follows the table. The timeline MUST be an ordered list, and a new selection
  MUST be announced once.
- **FR-015**: At a width of 320 px, the last column of the table MUST be reachable with
  the keyboard. The table's scroll area MUST have a name for screen readers.
- **FR-016**: When several people need the names of one revision at the same moment, the
  revision MUST be read once and all of them MUST get the names.
- **FR-017**: Picking a search suggestion MUST choose the one that was shown, also while
  the list refreshes. The search MUST NOT suggest an agent or tool that only an older
  revision has.

### Key Entities

- **Conversation record**: What #118 and #350 keep about one conversation: start, end,
  channel, revision, events with their time since the start, counts, outcome and timing.
- **Timeline entry**: One event as the panel shows it: time, what happened, details and
  whether something went wrong.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user finds out which tool timed out, and after how long, with one
  selection.
- **SC-002**: For a known set of records, every timeline lists all recorded events in the
  right order, and every refused or failed one is recognizable without color.
- **SC-003**: After any number of quick selections, the panel shows the selected
  conversation.
- **SC-004**: No content of a conversation reaches the browser or the logs, and a user
  without a role receives no conversation data.
- **SC-005**: The legacy console is unchanged.

## Assumptions

- Times of day are in UTC like in the table; local times are #168.
- Failed turns are listed in the timeline, because the issue asks how their entry looks.
- The page never says who called or tested, also not next to a copied id.
- The v2 shell stays off by default; nothing here activates or deploys it.
- The independent security review of what testers newly see is due in #297, before v2 is
  first switched on or used live (Q1).
- The length leaves out the breaks of a continued text conversation, as in the table. The
  times in the timeline include them.
- Out of scope: the table and its filters apart from the fixes in FR-015 to FR-017 (#133),
  insights (#174), **Turn into test case** (#158), replaying a conversation (#159), the
  change of channel (#121), the latency of single turns and delegations (#350), and
  transcripts, audio, tool arguments and results, which are never shown.
