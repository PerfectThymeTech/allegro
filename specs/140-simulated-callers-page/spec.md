# Feature Specification: Console v2 · Simulated callers library and editor

**Feature Branch**: `copilot/feature-console-v2-simulated-callers`

**Issue**: #140

**Created**: 2026-12-27

**Status**: Draft

**Input**: [Console v2 · Simulated callers: library and editor](https://github.com/PerfectThymeTech/allegro/issues/140): a page that lists all simulated callers and an editor for the selected one.

```sdd-scope
{
  "repair": false,
  "expected": "Editors can create, change and archive simulated callers on a page in the v2 console, testers can read them, and nobody else can open the page or read its data",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers get a new page"},
    "intentChanged": {"value": "yes", "fact": "Callers can be stored today, but no page shows or edits them"},
    "interaction": {"value": "yes", "fact": "Adds a page, a navigation entry with a count, an explanation strip, a list and an editor"},
    "interface": {"value": "no", "fact": "The page uses the storage service of issue 119 inside the same app; the issue rules out a new API"},
    "data": {"value": "no", "fact": "Callers are saved in the format and with the limits that issue 119 defined"},
    "access": {"value": "no", "fact": "The existing editor and tester roles apply as in issue 119; no role or grant is added"},
    "security": {"value": "no", "fact": "No new endpoint, credential or trust boundary; every read and save is checked on the server"},
    "privacy": {"value": "yes", "fact": "This page is the first way to save a caller, and each saved version keeps the name and ID of the editor, as issue 119 decided"},
    "breaking": {"value": "no", "fact": "Existing pages, routes and stored items stay as they are"},
    "destructive": {"value": "no", "fact": "Saving adds a version and archiving hides a caller; nothing is overwritten or deleted"},
    "irreversible": {"value": "no", "fact": "Archiving can't be undone on the page, but every version stays stored, and reverting the change removes the page"}
  }
}
```

Acceptance scenarios: new cases for reading, editing, creating and archiving callers, refused saves, roles and the missing setting, listed under the user stories below.

Visual decision: as in the issue's images, the strip on top, the list on the left and the editor on the right. A reader sees the name, channel and version first, then the instructions, the traits and limits, the success criteria and the judges. On a narrow screen the editor is below the list.

Diagram decision: not required

## Clarifications

### Session 2026-12-27

Round 1, presentation `P140-C1`, [answered from @marvinbuss's account](https://github.com/PerfectThymeTech/allegro/pull/431#issuecomment-8113568322).
Copilot decided these answers under his
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685).
They aren't his personal decisions.

- Q: How should editors describe language and accent, background, mood and
  interruptions? → A: In a text field with suggestions. Any text of up to 200
  characters is allowed. (Q1)
- Q: Which judges should be chosen in a new caller when no judge can block a
  release? → A: None. The editor picks at least one. (Q2)
- Q: Should the editor offer only judges that fit the caller? → A: Yes. A chosen
  judge that stops fitting is marked and has to be removed before saving. The server
  checks the same. (Q3)
- Q: Which judges are chosen in a new caller when some can block a release? → A: Those
  of them that fit the caller. This keeps the default of the issue, limited by Q3.
  (agent decision Q4)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Read what a caller does (Priority: P1)

A tester or editor opens Simulated callers and reads what each caller wants.

**Why this priority**: Every other story needs the list and the selected caller.

**Independent Test**: Store a voice caller and a text caller, and open the page in
each role.

**Acceptance Scenarios**:

1. **Given** stored callers, **When** an editor or tester opens the page, **Then**
   a strip explains how simulated callers work, the list shows each caller with
   its channel and summary, and the first one is selected.
2. **Given** a link to a caller, **When** a signed-in editor or tester opens it,
   **Then** that caller is selected.
3. **Given** a tester, **When** they open a caller, **Then** they can read
   everything and change nothing, and the server refuses a save.
4. **Given** someone with neither role, **When** they request the page or its
   data, **Then** both are refused.

### User Story 2 - Change a caller (Priority: P1)

An editor changes what a caller wants, how it behaves and what counts as success.

**Why this priority**: Editing is the main outcome of the issue.

**Independent Test**: Change a caller, save it and reload the page.

**Acceptance Scenarios**:

1. **Given** a caller, **When** an editor changes it and saves, **Then** the next
   version is stored, a message names it and earlier versions stay unchanged.
2. **Given** a missing or too long value, **When** the editor looks at the field,
   **Then** it says what is wrong and saving isn't possible. The server refuses
   the same values.
3. **Given** unsaved changes, **When** the editor selects another caller, starts a
   new one or leaves the page, **Then** the page asks before it discards them.
4. **Given** someone else saved in the meantime, **When** the editor saves,
   **Then** nothing is stored, the page says why and keeps what was typed.
5. **Given** a chosen judge that doesn't fit the caller any more, for example after a
   channel change, **When** the editor looks at Scored by, **Then** the judge is
   marked and saving waits until it is removed. The server refuses it too.

### User Story 3 - Add and archive callers (Priority: P2)

An editor describes a new caller or removes one from use.

**Why this priority**: It needs the editor of story 2.

**Independent Test**: Start without callers, add one and archive it.

**Acceptance Scenarios**:

1. **Given** **New caller**, **When** the editor chooses it, **Then** an unsaved
   caller opens with the defaults of FR-010, and the first save stores version 1.
2. **Given** a caller, **When** the editor archives it and confirms, **Then** it
   leaves the list and the count.
3. **Given** no callers, **When** an editor opens the page, **Then** it says so and
   offers **New caller**. A tester reads that an editor can add one.

### Edge Cases

- The evaluation setting is missing: the page says that simulated callers aren't
  set up here, and the navigation entry has no count.
- No judge fits: a caller can't be saved yet, and the page links to Judges.
- A caller uses a judge that was archived: the page marks it, and the editor
  removes it before the next save, because the storage refuses it.
- A link names an archived or unknown caller: the page says so and shows the list.
- Someone archives the caller that is being edited: saving is refused and the typed
  text stays.
- A stored caller uses both channels: the page shows that, and the editor chooses
  Voice or Text before saving. Its judges are compared with the chosen channel.
- A judge is changed so that it doesn't fit any more: stored callers stay readable, and
  their next save asks to remove it.
- A save gets no answer: the page checks whether this version was stored. If it can't
  tell, it says so, keeps the typed text and never stores a second caller.
- 200 callers exist: a new one is refused with the limit.
- Text looks like a secret: saving is refused, the page names the field without
  repeating the text, and the typed text stays.
- The change is stored but its audit record isn't yet: the page says that the
  change is saved and the record is pending.
- Nothing is live, or the live revision can't be read: the strip says so, and the
  rest of the page works.
- A slow answer for an earlier selection never replaces the current one.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Access**: Offer the page only in the v2 console, to editors and testers.
  Check the role on the server for every read and change. Only editors change
  callers.
- **FR-002 Setting**: Without the evaluation setting of #119, say that simulated
  callers aren't set up here.
- **FR-003 Navigation**: Show a Simulated callers entry after Test Lab with the
  number of callers that aren't archived, as the app last read it.
- **FR-004 Strip**: Explain the steps in order: instructions, caller agent, Allegro
  with the live revision, judges, quality and datasets. Say that calls can't be
  started here yet; #156 removes that note.
- **FR-005 List**: Show each caller's name, channel and summary. Select the first
  caller, or the one in the link.
- **FR-006 Editor**: Show and edit the name, summary, instructions with their size,
  channel, language and accent, background, mood, interruptions, limits, success
  criteria and judges.
- **FR-007 Limits**: Accept instructions up to 4,096 bytes, 1 to 10 minutes, 1 to 50
  turns, 1 to 10 criteria of up to 200 characters and at least one judge. A summary
  and each trait have 1 to 200 characters. Name the field that breaks a rule and
  refuse the save, on the page and on the server.
- **FR-008 Channel**: Offer Voice or Text. Refuse both in one caller, also when the
  page is bypassed.
- **FR-009 Traits**: Let the editor describe language and accent, background, mood
  and interruptions in text fields with suggestions. Accept any text within the limit.
- **FR-010 New caller**: Open an unsaved caller with Text, English, quiet background,
  neutral mood, no interruptions, 5 minutes, 20 turns and every fitting judge that can
  block a release. Without such a judge none is chosen, and the editor picks at least
  one. Name, summary, instructions and criteria are empty.
- **FR-011 Scored by**: Offer only judges that fit: they apply to callers and to the
  caller's channel. Link to Judges, and mark judges whose gate is on with a shield and
  text. Mark a chosen judge that doesn't fit or is archived, and refuse the save until
  it is removed, on the page and on the server.
- **FR-012 Save**: Every save stores the next version and a message names it. Nothing
  is saved automatically.
- **FR-013 Conflicts**: Refuse a save when the caller changed or was archived in the
  meantime. Say so, keep the typed text and offer to load the current version.
- **FR-014 Unsaved changes**: Mark them, and ask before anything discards them.
- **FR-015 Archive**: Offer it in the caller's menu. The confirmation says that it
  can't be undone and that earlier versions stay stored.
- **FR-016 Private text**: Keep instructions, criteria and names out of logs, metrics
  and audit records.
- **FR-017 States**: Say when loading is slow or fails, and offer **Retry**. A failed
  save keeps the typed text.
- **FR-018 Accessibility**: Everything works with the keyboard and a screen reader,
  in both themes and at 320 px. Meet WCAG 2.2 AA.
- **FR-019 Documentation**: Describe the page, its roles and limits in the maintained
  documentation.

### Key Entities

- **Simulated caller**: an agent that will call or write to Allegro like a customer.
  It has instructions, a channel, traits, limits, success criteria and judges.
- **Version**: one saved state of a caller. Past results keep the version that made
  them.
- **Judge**: scores a conversation. It is advisory, or blocks a release when its gate
  is on.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every save adds exactly one version. A refused save adds none and loses
  no typed text.
- **SC-002**: No value outside the limits is ever stored from this page, also when
  the page's own checks are bypassed.
- **SC-003**: Testers can't change a caller, and people with neither role receive no
  caller data.
- **SC-004**: An editor can describe and save a new caller without leaving the page
  when a judge exists.
- **SC-005**: No instructions, criteria or caller names appear in logs, metrics or
  audit records.
- **SC-006**: The page has no serious accessibility violations in either theme, and
  all tasks work with the keyboard at 320 px.

## Assumptions

- The list is sorted by name, as on Judges, so a caller keeps its place after a save.
- The count can be older than the list. It is empty after the app restarts until
  someone opens the page, as on Judges.
- "Can block a release" means that the judge's gate is on.
- The evaluation setting stays off in every environment. The privacy review and
  switching it on belong to #273.

### Out of scope

- Trying one call (#156), runs and results (#167), callers from a session or recording
  (#160), and switching channels in one conversation (#121).
- Showing earlier versions or restoring an archived caller.
