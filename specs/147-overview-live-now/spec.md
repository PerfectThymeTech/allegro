# Feature Specification: Console v2 Overview - Live now

**Feature Branch**: `copilot/feature-console-v2-overview-live-now`

**Issue**: #147 · Parent #176 · Depends on #118

**Created**: 2026-12-26

**Status**: Draft

**Input**: Show on the Console v2 Overview how many conversations are running and
which three have run longest, with a small count next to Overview in the sidebar.

```sdd-scope
{
  "repair": false,
  "expected": "Editors and testers see in Console v2 how many conversations are running, how many are voice and text, and which three have run longest.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers see a new Overview card and a sidebar badge in the v2 shell"},
    "intentChanged": {"value": "yes", "fact": "The Overview gains live conversations, which no console page shows today"},
    "interaction": {"value": "yes", "fact": "A card that refreshes by itself, with Retry, and a changing badge in the sidebar"},
    "interface": {"value": "no", "fact": "The live read from #118 is used as it is; no endpoint or versioned contract is added or changed"},
    "data": {"value": "no", "fact": "Nothing is stored; the reads are read-only"},
    "access": {"value": "yes", "fact": "Testers, whose browsers are refused the published configuration, see the published names of agents and communities that are in use"},
    "security": {"value": "no", "fact": "No new endpoint, role, credential or trust boundary; the configuration itself stays closed to testers"},
    "privacy": {"value": "no", "fact": "Only counts, channel, agent and community names and start times are shown, never an identifier or content of a conversation"},
    "breaking": {"value": "no", "fact": "The legacy shell, the default everywhere, is unchanged"},
    "destructive": {"value": "no", "fact": "The card never changes or ends a conversation"},
    "irreversible": {"value": "no", "fact": "Reverting the change removes the card and the badge"}
  }
}
```

## Clarifications

### Session 2026-12-26

Q1 to Q4 were answered in [one comment](https://github.com/PerfectThymeTech/allegro/pull/367#issuecomment-8088889294)
from @marvinbuss's account, decided by Copilot under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685).

- Q1: Should the card and the badge follow the issue's two images, without the parts
  that are out of scope? → A: Yes, without **Open conversations** and "switched mid-call".
- Q2: Does this feature need a new diagram? → A: No. A short text and a table of
  states are enough.
- Q3: What does a row show as community while the conversation isn't in one? → A: "Default".
- Q4: May the independent security review wait until v2 is activated? → A: Yes. It is
  deferred to #297 and done before v2 is switched on.
- Q5: How old may the badge be on another page? → A: It keeps its value until its
  next refresh, at most 40 seconds after the last update. A strict 30-second limit
  would hide it before each 30-second refresh (agent decision Q5).
- Q6: May the browser also get the time of its own request back? → A: Yes. It needs it
  to work out how old the values are, and it is not live data (agent decision Q6).

Visual decision: heading and refresh note, then total, split bar and legend on the left and up to three rows on the right; on narrow screens the rows follow the counts (Q1). Reading order: heading, refresh note, total, voice and text counts, rows.

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See what is running on the Overview (Priority: P1)

An editor about to publish opens the Overview and sees whether conversations are
running. A tester sees their own test session with the agent that has it now.

**Independent Test**: Open the v2 Overview with zero, two and five running
conversations, then make the live read fail and recover.

Acceptance scenarios: new cases for the Live now card and the sidebar badge (both stories)

1. **Given** running conversations, **When** an editor or tester opens the
   Overview, **Then** the card shows the total and the voice and text counts, as
   numbers and as a split bar.
2. **Given** more than three are running, **Then** the card lists the three that
   have run longest, longest first, each with voice or text, agent, community
   and elapsed time.
3. **Given** the published configuration no longer has a row's agent or
   community, **Then** the row says "Unknown agent" or "Unknown community". A
   conversation that isn't in a community says "Default".
4. **Given** nothing is running, **Then** the card shows 0 and "No conversations
   right now."
5. **Given** a refresh fails, **Then** the last values stay for up to 30 seconds
   with the time of the last update. After that, or when the first read fails,
   the card says "Live data unavailable" with **Retry**.
6. **Given** a user who is neither editor nor tester, **Then** the server
   returns no live data.

### User Story 2 - See from any page whether the service is busy (Priority: P2)

An editor or tester working on another v2 page sees "3 live" next to Overview in
the sidebar.

**Independent Test**: Open another v2 page, change the number of running
conversations and watch the badge. Then make the read fail.

Scenarios for the badge:

1. **Given** three running conversations, **Then** the badge says "3 live" and
   the link's name is "Overview, 3 live".
2. **Given** nothing is running or live data is unavailable, **Then** there is no
   badge and the link's name is "Overview".

### Edge Cases

- With one to three conversations the card lists all of them.
- Many open browsers cause no more reads than one.
- A hidden browser tab stops refreshing and continues when it is visible again.
- The card never shows values older than 30 seconds and the badge none older than
  40 seconds, also after a tab was hidden or the connection was lost.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: In the v2 shell the Overview MUST show a Live now card with the
  number of running conversations and how many are voice and text, as numbers and
  as a split bar. Every conversation the live read returns counts, tests included.
- **FR-002**: The card MUST list at most three conversations, longest running
  first. Each row MUST show voice or text, the agent, the community and an
  elapsed time that keeps counting. Names come from the published configuration;
  a missing one reads "Unknown agent" or "Unknown community". A conversation that
  isn't in a community, for example with the routing agent, reads "Default".
- **FR-003**: With nothing running, the card MUST show 0 and "No conversations
  right now."
- **FR-004**: While visible, the Overview MUST refresh live data every 5 seconds
  and any other v2 page every 30 seconds. Refreshing MUST pause while the browser
  tab is hidden. All browsers together MUST cause at most one runtime read every
  5 seconds.
- **FR-005**: After a failed refresh the last values MUST stay for at most 30
  seconds, with the time of the last update. After that, when the first read
  fails, or when live data isn't set up, the card MUST say "Live data
  unavailable" and offer **Retry**. Service health MUST keep working.
- **FR-006**: The sidebar MUST show the number of running conversations next to
  Overview, as part of the link's name. It MUST be hidden at zero, when live data
  is unavailable, and 40 seconds after the last update.
- **FR-007**: The server MUST check the editor or tester role on every read and
  return nothing to anyone else. The browser MUST receive only the counts, the
  time and age of the last update, the time of its own request and at most three
  rows with channel, agent name, community name and start time, never an identifier
  or content of a conversation.
- **FR-008**: Logs MUST hold only outcome, duration and counts.
- **FR-009**: Counts and rows MUST be readable as text by a screen reader, and
  automatic refreshes MUST NOT be announced. The card and badge MUST work with
  the keyboard, in both themes, on narrow screens and with reduced motion.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A conversation that starts or ends shows on a visible Overview
  within 15 seconds, and in the badge on another page within 40 seconds.
- **SC-002**: With 50 open browsers the runtime gets at most one live read in any
  5 seconds.
- **SC-003**: Nothing that reaches the browser contains a conversation identifier
  or content, and a user without a role receives no live data.
- **SC-004**: Legacy pages are unchanged, and testers still can't read the
  configuration.

## Assumptions

- "Running" is what #118 defines: active voice sessions, running text turns and
  text conversations that wait for the next message before their idle timeout.
- Elapsed time counts from the conversation's start.
- If the published names can't be read, the refresh counts as failed. Otherwise
  every row would wrongly say "Unknown agent".
- The v2 shell stays off by default; nothing here activates or deploys it.
- Out of scope: the **Open conversations** button (#133), "switched mid-call"
  (#121), listening in on or ending a conversation, and the other Overview cards
  (#148, #149, #161, #173).
