# Feature Specification: Console v2 Conversations - export events

**Feature Branch**: `copilot/add-export-events-to-conversations`

**Issue**: #349 · Parent #176 · Depends on #133 and #118

**Created**: 2026-12-28

**Status**: Draft

**Input**: Add **Export events** to the header of the Conversations page, so that
editors can download the conversations that match the filters and analyze them in
their own tool.

```sdd-scope
{
  "repair": false,
  "expected": "Editors download up to 1,000 conversations, at most 10 MB, that match the filters of the Conversations page as one JSON Lines file of events, times and names.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors get a new button on the Conversations page of the v2 shell"},
    "intentChanged": {"value": "yes", "fact": "No console page offers conversations as a file today"},
    "interaction": {"value": "yes", "fact": "The button, its busy and disabled states, the messages and Retry are new"},
    "interface": {"value": "yes", "fact": "The downloaded file has a format that people's own tools read"},
    "data": {"value": "yes", "fact": "Each export stores an audit record with a new action, the names of the filters used and the count"},
    "access": {"value": "yes", "fact": "Editors, and only they, receive the complete stored records of many conversations at once"},
    "security": {"value": "yes", "fact": "A new download needs its own role check on the server and an audit record before anything is handed over"},
    "privacy": {"value": "yes", "fact": "Conversation ids, times and events leave the console in a file that its access rules and retention no longer cover; it holds no content and no caller"},
    "breaking": {"value": "no", "fact": "The legacy shell, the runtime and existing audit records are unchanged"},
    "destructive": {"value": "no", "fact": "An export changes and deletes no conversation"},
    "irreversible": {"value": "no", "fact": "Reverting the change removes the export; files already downloaded stay with the editor"}
  }
}
```

Acceptance scenarios: US1 1-7, US2 1-3 and US3 1-3 below are new cases.

## Clarifications

### Session 2026-12-28

[Round 1 answers](https://github.com/PerfectThymeTech/allegro/pull/496#issuecomment-8156700242), posted from @marvinbuss's account.
Copilot decided them under his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685);
they aren't his personal decisions. The entries that name the review come from
[a later comment](https://github.com/PerfectThymeTech/allegro/pull/496#issuecomment-8158946426) from the
same account, posted after an independent review of the code.

- Q: May an editor export while a complete conversation id is in the search field? → A: No,
  the button is disabled while an id is searched (Q1 A).
- Q: What happens when the page can't be sure that the filters found every matching
  conversation? → A: Export, and say in the message and in the file's first line that
  conversations may be missing (Q2 A).
- Q: Can the independent security and privacy reviews wait? → A: Yes, in two steps (Q3, own
  answer). The first is done: an independent review agent that had no part in the design or
  the code [reviewed both](https://github.com/PerfectThymeTech/allegro/issues/287#issuecomment-8158947566).
  The review by another person stays due before other people or real callers use an
  environment with records. #287 records both.
- Q: How large may a file be? → A: At most 10 MB. A larger export stops with the message of
  the limit of 1,000 conversations, reworded so that it is right for both (review).
- Q: What does the file say for a conversation that tested a draft? → A: It names a frozen
  copy instead of a revision, so its agents and communities read as unknown (review).
- Q: Which environment name does the file hold? → A: The one in the page's sidebar, for
  example "Integration" (agent decision Q4).
- Q: How does the file hold the names? → A: Each conversation keeps its stored fields and
  gets one more field with the names by agent and community id (agent decision Q5).
- Q: May an export take any time? → A: No, it fails after 60 seconds, and each server runs
  one export at a time while others wait (agent decision Q6).
- Q: What does the message say when conversations may be missing? → A: "Export ready: 128
  conversations. Some may be missing." (agent decision Q7).
- Q: How does the message write the count? → A: Like the page: "1 conversation" and "1,000
  conversations" (agent decision Q11).

Visual decision: like the images of #133, a default button with the dataset icon at the right of the page header. "Export ready" uses the console's usual short confirmation. The limit and "Export failed" with **Retry** stay in a line below the header until the next export or filter change, because they ask the editor to act. Read heading, button, message, then filters. On narrow screens the button wraps below the heading.

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Download matching conversations (Priority: P1)

An editor filters to last week's tool timeouts and downloads their events to
analyze them in their own tool.

**Independent Test**: Export a known set of conversations with and without filters
and compare the file with it. Try no, 1, 1,000 and 1,001 matches.

**Acceptance Scenarios**:

1. **Given** an editor and 1 to 1,000 matching conversations of at most 10 MB, **When** they
   select **Export events**, **Then** the browser downloads a JSON Lines file and a message
   says "Export ready: 128 conversations", with the actual count.
2. **Given** the file, **Then** its first line holds the export time, the
   environment, the filters and the count, and each further line is one conversation
   as the runtime returns it, with the names of its agents and communities.
3. **Given** the file, **Then** it never holds what was said, tool arguments or
   results, or who called.
4. **Given** more than 1,000 conversations match or their lines take more than 10 MB,
   **Then** nothing downloads and the message says "Too much for one export. Narrow the
   filters."
5. **Given** no conversation matches, **Then** the button is disabled.
6. **Given** a complete conversation id is searched, **Then** the button is disabled, also
   when the page lists that conversation.
7. **Given** the filters may not have found every matching conversation, **When** the
   editor exports, **Then** the file downloads, its first line says that conversations may
   be missing, and the message adds "Some may be missing."

### User Story 2 - Never get half a file (Priority: P1)

An editor can rely on every downloaded file being whole and recorded.

**Independent Test**: Let a read in the middle of an export fail, then let the audit
record fail, and retry each.

**Acceptance Scenarios**:

1. **Given** an export fails halfway, **Then** no partial file is offered and the
   message says "Export failed" with **Retry**.
2. **Given** a finished export, **Then** an audit record `conversations.export` holds
   who exported, when, the names of the filters used and the count.
3. **Given** the audit record can't be written, **Then** nothing downloads and the
   message says "Export failed" with **Retry**.

### User Story 3 - Only editors export (Priority: P1)

A tester can read the page, but can't take its data away as a file.

**Independent Test**: Open the page as a tester and request an export from the server
directly. Remove an editor's role during an export.

**Acceptance Scenarios**:

1. **Given** a tester, **Then** the button isn't shown.
2. **Given** a tester or a person without a role, **When** they request an export from
   the server directly, **Then** it refuses, reads no conversation and offers no file.
3. **Given** an editor who loses the role during an export, **Then** nothing downloads.

### Edge Cases

- The number shown on the page can be missing or inexact. The limit counts the
  conversations that were actually read, not that number.
- When the page can't list conversations, for example because records are switched
  off, the button is disabled.
- An export that takes longer than 60 seconds fails like any other. While another export
  runs on the same server, a new one waits, and the wait counts.
- When the last matching conversations expire between the list and the export, nothing
  downloads and the page says "No conversations match these filters".
- While an export runs, the button shows that it is busy and can't start a second one.
- When the filters change during an export, the file, its first line and its audit
  record still describe the filters from the start of the export.
- When the editor leaves the page or signs out during an export, nothing downloads.
- An audit record can exist for a file that the browser then failed to save, but never
  the other way round.
- A name that can't be found reads "Unknown agent" or "Unknown community". Failing to
  read the names at all fails the export.
- A conversation that tested a draft has no revision whose names could be read. It is
  exported with "Unknown agent" and "Unknown community", and doesn't fail the export.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The v2 Conversations page MUST offer **Export events** to editors at the
  right of its header. The legacy console MUST NOT change.
- **FR-002**: An export MUST hold every conversation that matches the page's filters and
  period, once each, newest first. The button MUST be disabled while the page lists none and
  while a complete conversation id is searched.
- **FR-003**: An export MUST hold at most 1,000 conversations, and their lines together at
  most 10 MB (10,000,000 bytes). If more match or the lines are larger, reading MUST stop,
  nothing may download and the page MUST say "Too much for one export. Narrow the filters."
- **FR-004**: The file MUST be JSON Lines. Its first line MUST hold the export time, the
  name of the environment, the filters with their chosen values, the count and whether
  conversations may be missing. Each further line MUST hold one conversation as the runtime
  returns it, with the names of its agents and communities.
- **FR-005**: The file MUST NOT hold what was said, tool arguments or results, or who
  called.
- **FR-006**: The browser MUST get the file only when it is complete. Any failure MUST
  show "Export failed" with **Retry**, which starts a new export with the page's current
  filters.
- **FR-007**: Before the file is offered, an audit record `conversations.export` MUST be
  stored with who exported, when, the names of the filters used and the count, never the
  chosen values. If it can't be stored, nothing may download.
- **FR-008**: The server MUST check the editor role when an export starts, for each read
  and before the file is offered. It MUST refuse everyone else.
- **FR-009**: A finished export MUST say "Export ready: N conversations", with N as in
  the file, and add "Some may be missing." if the first line says so.
- **FR-010**: Logs MUST hold only outcome, duration and count of an export.
- **FR-011**: The button and its messages MUST work with the keyboard and a screen
  reader, in both themes and on narrow screens.

### Key Entities

- **Export file**: one line about the export, then one line per conversation. The console
  keeps no copy.
- **Export audit record**: who, when, the names of the filters used and the count.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An editor gets last week's tool timeouts as a file with at most three
  choices and one click.
- **SC-002**: For a known set within the limits of FR-003, the file holds each matching
  one exactly once and no other, and every line can be read as JSON.
- **SC-003**: No failure, at any point of an export, leaves a partial or unrecorded file.
- **SC-004**: No export contains content of a conversation or who called, and nobody
  without the editor role gets a file.

## Assumptions

- Running conversations that match are exported as they are at that moment, because the
  page lists and counts them too.
- The period is the one that the page shows, fixed when its filters were applied.
- Names come from the revision that a conversation started with, as on the page.
- A record that could not keep all of its events is exported with the mark it already
  has for that.
- What happens to a downloaded file is the editor's responsibility. The documentation
  says that the console's access rules and retention no longer apply to it.
- Conversation records are off in every environment today. A separate change switches them
  on in `int`, probably before this merges. This feature switches nothing on.
- Out of scope: CSV, scheduled exports, sending the file anywhere, exporting single
  conversations, and any change to the runtime.
