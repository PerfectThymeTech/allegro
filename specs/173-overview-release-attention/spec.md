# Feature Specification: Console v2 Overview: Release and Needs attention

**Feature Branch**: `copilot/feature-console-v2-overview-release-needs-attentio`

**Issue**: #173 · Parent #176 · Depends on #151, #154 and #166

**Created**: 2026-12-27

**Status**: Draft

**Input**: Add two cards to the Overview. **Release** shows what is live and how far
my draft is. **Needs attention** lists what I should look at, each with one button
that opens the right page.

```sdd-scope
{
  "repair": false,
  "expected": "Editors and testers see on the Console v2 Overview what is live, and editors also how far their own draft is. Everyone sees what needs attention and can be handled with their role, and opens the right page with one button.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers get two new cards on the Overview"},
    "intentChanged": {"value": "yes", "fact": "The Overview shows neither a draft nor a list of things to do today"},
    "interaction": {"value": "yes", "fact": "The cards add buttons to Releases, Agent Studio and the Test Lab, and Retry"},
    "interface": {"value": "no", "fact": "The cards use reads that exist; no endpoint or contract changes"},
    "data": {"value": "no", "fact": "Nothing new is stored"},
    "access": {"value": "no", "fact": "Each role sees only what the pages it can already open show; testers get no way into Releases"},
    "security": {"value": "no", "fact": "No new role, credential or trust boundary; the existing roles are checked on the server on every read"},
    "privacy": {"value": "no", "fact": "Other people's drafts appear only as a number, without names or content"},
    "breaking": {"value": "no", "fact": "The legacy console and the existing cards are unchanged"},
    "destructive": {"value": "no", "fact": "The cards only read"},
    "irreversible": {"value": "no", "fact": "Reverting the change removes both cards and leaves no data behind"}
  }
}
```

Acceptance scenarios: every numbered case in US1 to US3 below is new.

Visual decision: both cards take one column each in the last row, to the right of Service health: Release first, then Needs attention. Release shows from top to bottom the live revision beside the title, the draft with its number of changes, the result of the checks, colleagues' drafts, and one button. Needs attention shows the number of items beside the title and one row per item: icon, what is wrong, a detail, and the button. At a glance: what is live, can my draft go out, and is anything broken? Results are told by words and an icon, never by color alone.

Diagram decision: not required

## Clarifications

### Session 2026-12-27

- Q: What should the Release card offer testers, who can't open Releases today? → A: Only the
  live revision, no button. Nobody gets new access. This replaces **Open Releases** for testers
  in the issue (FR-005). [Reply](https://github.com/PerfectThymeTech/allegro/pull/443#issuecomment-8117126419),
  decided by Copilot under the
  [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
  not a personal decision of @marvinbuss.
- Q: When does the voice call item change on an open page? → A: Together with Service health,
  whose status it uses; the 60-second refresh doesn't read the status again (FR-009) (agent
  decision Q2).
- Q: What does the card say when nothing is live? → A: "Nothing live", as the issue says; the
  header keeps "Nothing is live yet" (FR-001) (agent decision Q3).
- Q: Does the card say "errors" or "problems"? → A: The words of Releases: "Passed", "2
  problems", "1 warning" (FR-002) (agent decision Q4).
- Q: What happens when a check answers after two seconds? → A: Its result still appears, and
  the note about unavailable checks goes away (FR-008) (agent decision Q5).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See how far the release is (Priority: P2)

An editor sees what is live and whether the own draft can be published, and opens it.

**Independent Test**: Open the Overview as an editor with and without a draft, with
a colleague's draft, and as a tester.

**Acceptance Scenarios**:

1. **Given** a live revision, **Then** the card shows it, such as "R13 live".
   **Given** nothing is live, **Then** it says "Nothing live".
2. **Given** an editor with a draft, **Then** the card shows "Draft R14", the number
   of changes, and the result of the checks in the words of Releases: "Passed", or
   the number of problems or warnings. **Review release** opens Releases with this draft selected.
3. **Given** an editor without a draft, **Then** the card says so and offers
   **Open Releases**.
4. **Given** colleagues have drafts, **Then** the card shows how many, without
   names, and opens Releases.
5. **Given** a tester who isn't an editor, **Then** the card shows only the live
   revision, without a button.
6. **Given** per-user drafts are off, **Then** the card shows an editor only the live
   revision and **Open Releases**.

### User Story 2 - Fix communities that can't be reached (Priority: P2)

An editor sees that callers can't reach some communities and goes to Agent Studio.

**Independent Test**: Load a draft and a live revision with none, one and more than
three communities that can't be reached.

**Acceptance Scenarios**:

1. **Given** communities can't be reached in my draft, or in the live revision when
   I have no draft, **Then** the card shows how many and up to three names. **Fix**
   opens Agent Studio.
2. **Given** a tester who isn't an editor, **Then** this item is missing and isn't counted.

### User Story 3 - Notice that nobody calls (Priority: P2)

A tester sees that nobody has made a voice call for days and opens the Test Lab.

**Independent Test**: Load last calls just under and exactly 72 hours ago, none, and
an unknown one.

**Acceptance Scenarios**:

1. **Given** the last voice call was at least 72 hours ago, or none is known,
   **Then** the card says so and **Test** opens the Test Lab.
2. **Given** a person who can't open the Test Lab, **Then** this item is missing and
   isn't counted.
3. **Given** nothing to do, **Then** the card says "Nothing needs attention."
4. **Given** one check fails or takes longer than two seconds, **Then** the other
   items still show and the card says that some checks are unavailable.

### Edge Cases

- A draft without changes counts as no draft.
- Live moved on since the draft was started: the card says that the draft must be
  updated first, as Releases does, instead of a check result.
- The draft has problems and warnings: the card shows the problems, as Releases does.
- Nothing was ever published, or no community of the live revision is enabled: the card
  says "Nothing live". The header keeps its own sentence, "Nothing is live yet".
- A check answers after more than two seconds: its result still appears, and the note about
  unavailable checks goes away.
- The conversation service doesn't answer: the last voice call is unknown. This is an
  unavailable check, not "no voice call".
- A failed voice call is a call. Service health already reports the failure.
- A check is unavailable and no other item exists: the card doesn't say "Nothing needs
  attention."
- The draft can't be read: the reachability check is unavailable. It doesn't fall back
  to the live revision.
- A role is removed while the page is open: the next read shows nothing of that role.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The Release card MUST show the live revision, or "Nothing live" when nothing
  was ever published or no community is enabled, from the same answer as the header of the
  Overview.
- **FR-002**: For an editor with a draft, the card MUST show the draft's expected
  revision, its number of changes and the result of the checks of #166, with the same
  words and numbers as Releases. **Review release** MUST open Releases with this draft selected.
- **FR-003**: For an editor without a draft, the card MUST say so and offer **Open
  Releases**. With per-user drafts off, it MUST show only the live revision and **Open
  Releases**.
- **FR-004**: The card MUST show an editor how many drafts colleagues have, without
  names. Details of a draft MUST reach only its owner.
- **FR-005**: A tester who isn't an editor MUST see only the live revision, without a button.
- **FR-006**: Needs attention MUST list, in this order, communities that can't be reached
  (number, up to three names, **Fix**) and no voice call for at least 72 hours or none
  known (**Test**).
- **FR-007**: The server MUST leave out, and not count, every item whose page the person
  can't open. Every read MUST check the role on the server.
- **FR-008**: Each check MUST have at most two seconds. A failed or late one MUST NOT hide
  the others; the card MUST then say that some checks are unavailable. "Nothing needs
  attention." MUST appear only when every check answered. A late answer MUST still appear.
- **FR-009**: Loading, errors with **Retry** and the refresh of an open, visible page MUST
  work as in the other cards of the Overview. One card's failure MUST NOT affect another.
  The last voice call MUST come from the status that Service health shows, and changes with it.
- **FR-010**: Both cards MUST appear only in Console v2 and work with the keyboard, in both
  themes and on a narrow screen.
- **FR-011**: Logs MUST NOT contain names or content of the configuration.
- **FR-012**: A later issue MUST be able to add an item without changing the existing ones.
- **FR-013**: The console documentation MUST explain both cards.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An editor learns from the Overview alone what is live and whether the own
  draft can be published, and reaches it with one click.
- **SC-002**: Every item opens a page that the person may use.
- **SC-003**: With one failing or slow check, the other results show within three seconds.
- **SC-004**: Nobody receives a colleague's name or draft content through these cards.

## Assumptions

- "Can't be reached" covers every enabled community that callers can't reach, also
  because its entry agent is missing or disabled. Agent Studio shows that cause on a
  line of its own.
- If #355 or #169 is merged first, this issue adds their line; otherwise they add it. Today
  neither is merged.
- An open, visible page refreshes the cards every 60 seconds, like the figures of #148.
- Each role already sees this information elsewhere in the console, so no new access
  arises.
- The Test Lab is open only to people who are both tester and editor today. A tester who
  isn't an editor therefore gets no voice call item until that changes, and neither does an
  editor who isn't a tester.
- Per-user drafts stay off until #298 and Console v2 until #297. Nothing here switches
  them on.

## Out of Scope

The lines about approval (#355), the quality gate and failing quality cases (#169),
dismissing items, notifications (#146), and changes to the Service health card.
