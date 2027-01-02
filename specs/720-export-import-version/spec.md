# Feature Specification: Console v2 · Export a published version and import it in another environment

**Feature Branch**: `copilot/feature-console-v2-export-import`

**Issue**: #720 · Basis for #721

**Created**: 2027-01-02

**Status**: Draft

**Observed**: A published version exists only in the environment in which it was
made. To bring it to another one, an editor types everything again, and nobody
can tell whether both are the same.

**Expected**: An editor exports a complete published version as one file. In
another environment, an editor imports it, sees what would change and what is
missing there, and gets it as their own draft. It is then tested and published
as usual, and the published version says where it came from.

```sdd-scope
{
  "repair": false,
  "expected": "An editor can export a complete published version as one file and import it in another environment as their own draft, after a check that lists the changes and what is missing there.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Issue #720 adds Export and Import version to the Releases page that editors use."},
    "intentChanged": {"value": "yes", "fact": "A configuration can leave its environment and enter another one, which the product doesn't offer today."},
    "interaction": {"value": "yes", "fact": "Two new buttons, a file choice, the result of the check and a question before a draft is replaced."},
    "interface": {"value": "yes", "fact": "A new file format with a version, which #721 builds on, and new export and import actions of the console."},
    "data": {"value": "yes", "fact": "A draft and the version published from it newly keep where their content came from."},
    "access": {"value": "yes", "fact": "The editor role stays the same, but it can newly take a complete configuration out of an environment."},
    "security": {"value": "yes", "fact": "A file from outside becomes the content of a draft and must pass the checks of a publish."},
    "privacy": {"value": "yes", "fact": "Prompts and texts leave the environment in a file. Names of people who made or published a version must not."},
    "breaking": {"value": "yes", "fact": "An earlier release of the console refuses a version with a field it doesn't know, so going back to it after an imported version was published needs a plan."},
    "destructive": {"value": "no", "fact": "Only the editor's own draft can be replaced, and only after they confirm."},
    "irreversible": {"value": "no", "fact": "An import is only a draft that can be discarded, and published versions stay as they are."}
  }
}
```

Acceptance scenarios: export live and an older version; the same version twice; import the live version; import an older version; something missing here; an existing draft; origin after publishing; damaged, too large, newer and hand-changed files; no editor role; audit not available.

Visual decision: **Export** is a button in the details of a version, next to the existing action. **Import version** is a button above the list, next to **Compare revisions**. The result of the check uses the card on the right of the list, where details and comparisons already appear. It shows one sentence, the list of changes, what is missing here, then **Use as my draft** and **Cancel**. On narrow windows the card sits below the list.

Diagram decision: required

## Clarifications

### Session 2027-01-02

The answers Q1 to Q5 are in [this comment](https://github.com/PerfectThymeTech/allegro/pull/726#issuecomment-8302775848).

- Q: What happens to a part that isn't offered or allowed here? → A: It is left
  out and named before the editor confirms. A voice or language keeps the value
  of this environment (Q1, FR-009).
- Q: What does **Releases** say when the published content differs from the
  file? → A: It adds "changed", for example "From INT, R28, changed". Values of
  this environment don't count (Q2, FR-011).
- Q: Does the checksum have to prove who made the file? → A: No. It finds damage
  and changes by hand, and the origin is information (Q3, FR-012).
- Q: Does the note of the file fill in the release note? → A: Yes, as a
  suggestion that the editor can change or clear (Q4, FR-014).
- Q: Who reviews security and privacy, and where does it work? → A: An
  independent review agent before the approval, and the owner accepts its
  result. After the merge it works where drafts are on. What is still due before
  other environments and other people is in the list of #297 (Q5, FR-001).
- Q: How can #721 use the file? → A: One short document with an example
  describes the format, so that a GitHub workflow can read and compare files
  without the console (same comment, FR-017).
- Q: What if a version gives a file above the limit? → A: It isn't exported, and
  one sentence says so. Texts of ordinary versions are far below the limit, so
  only an extreme version is affected (agent decision Q6).
- Q: May the file show the names of addresses and sign-ins of its environment? → A:
  No, only fingerprints, which are enough to say that one differs (agent decision Q7).
- Q: What if the voices of this environment aren't known yet? → A: The check
  says that it isn't possible at the moment, and leaves nothing out (agent decision Q8).
- Q: What if the result would differ between the check and **Use as my draft**? → A:
  Nothing is stored, and the page asks to check again (agent decision Q9).
- Q: Does an approval of the replaced draft stay if the content is the same? → A: No,
  it always ends, so that nobody publishes an import on an older approval (agent decision Q10).
- Q: May a tool's input constraints in a file refer to another document? → A: No. The
  rule holds for every new version, because import and publish share their rules (agent decision Q11).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Export a published version (Priority: P1)

An editor downloads a published version as one file.

**Independent Test**: Export the live version twice and an older version once,
then compare the files and look for data that must not be in them.

1. **Given** any published version, **When** the editor chooses **Export**,
   **Then** they get one JSON file with its complete configuration and its
   details (FR-002).
2. **Given** the same version is exported twice, also by two editors on
   different days, **Then** both files are identical.
3. **Given** the file, **Then** it contains no secret, no name or account of the
   people who made or published the version, and no conversation.
4. **Given** the export can't be recorded in the audit log, **Then** there is no
   file, and the page says that it can be tried again.

### User Story 2 - Import it as my draft (Priority: P1)

An editor of another environment sees what the file would change, and uses it.

**Independent Test**: Import a file that differs from live in one prompt and one
handover, and that uses a voice and a tool that don't exist here.

1. **Given** a valid file, **When** the editor chooses it, **Then** the page
   shows the changes compared with live, in the same list as for a draft, and
   names each thing that is missing here. Nothing is stored yet.
2. **Given** the editor chooses **Use as my draft**, **Then** the content is
   their draft, and live is unchanged. Test Lab, Quality, approval and Publish
   work as for every draft.
3. **Given** the editor has a draft already, **Then** they are asked before it
   is replaced. If they cancel, it stays as it is.
4. **Given** the content is the same as live, **Then** the page says that
   nothing would change, and there is no **Use as my draft**.
5. **Given** a tool whose address or sign-in differs here, **Then** the draft
   has the values of this environment, and the page names the tool.

### User Story 3 - See where a version came from (Priority: P2)

An operator opens a version and sees its origin.

**Independent Test**: Publish an imported draft and open it on **Releases**.

1. **Given** a version published from an imported file, **Then** its entry says
   where it came from, for example "From INT, R28".
2. **Given** a version that was made here, **Then** nothing is said about an
   origin.
3. **Given** an imported draft was changed before it was published, **Then** its
   entry says "From INT, R28, changed".

### User Story 4 - A file that can't be used (Priority: P2)

**Independent Test**: Import one file for each case.

1. **Given** a file that is damaged, too large or in a newer format, **Then** one
   plain sentence says so, and nothing can be used.
2. **Given** a file that is complete but was changed by hand, **Then** a warning
   says so, and the editor can go on.
3. **Given** a voice, tool or action that isn't available here, **Then** the
   draft is made without it, and the page named it before (FR-009).

### Edge Cases

- The first version and versions made before this feature can be exported.
- A version made here with a voice that is no longer offered can be exported.
  The import says what is missing.
- Live or the editor's draft changes between the check and **Use as my draft**:
  nothing is stored, and the page asks to check the file again.
- A file exported here and imported here, also from an older version, works the
  same.
- Another file is chosen while one is checked: only the last result appears.
- The editor role ends between the check and the confirmation: it is refused.
- The draft that is replaced had an approval or an open request: it ends, as for
  every change of a draft.
- Names and texts in the file could contain code or markup: they are only ever
  shown as text.
- The file names itself with an invalid environment or number: it counts as
  damaged.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Access**: Only editors can export or import. The server checks the
  role for each step. Without the role there are no buttons, and a direct call is
  refused without content. Both exist where the v2 console has drafts, without
  a switch of their own. That is only `int` today. What is still due before other
  environments and other people is in the list of #297.
- **FR-002 Content**: The file has the communities, agents, prompts, handovers,
  texts and settings of Channels, tools and MCP servers of that version. It also
  has the version of the format, the short code of the environment, the number
  of the version, its release note and a checksum over everything else.
- **FR-003 Left out**: The file has no secret, no name or account of the people
  who made or published the version, no time of the export, no conversation and
  no name of a deployed model. An agent's own choice, such as "fast", is content.
  The names of addresses and secrets are only in the file as fingerprints. One
  sentence next to **Export** says that callers, datasets, judges, recordings and
  the settings of Azure aren't included.
- **FR-004 Secret check**: Before the export, the content and the note pass the
  current check for secrets. If it finds one, there is no file, and one sentence
  says why without showing the secret.
- **FR-005 Same file**: The same version always gives the same file, byte by
  byte, while the format stays the same. The file is laid out so that a changed
  prompt or setting shows only its own lines in a Git comparison.
- **FR-006 Import check**: The file is untrusted input. It is at most 2 MB. A
  version whose file would be larger isn't exported, and one sentence says so.
  Content that is larger than an environment can store counts as too large. The
  server checks the size, the format, the checksum and the content with the same
  rules as a publish. A check stores nothing.
- **FR-007 Result**: The result shows one sentence, then the changes compared
  with live in the same list as for a draft, then what is missing here. If
  nothing would change, it says so.
- **FR-008 Values of this environment**: The address and the sign-in of a tool or
  MCP server always come from this environment, never from the file. Each one that
  differs is named, without its value. The models are settings of each
  environment and aren't part of the file.
- **FR-009 Missing here**: The result names each voice, language, tool, tool
  action and MCP server that isn't offered or allowed here, and who uses it.
  It is left out of the draft: a voice or language keeps the value of this
  environment, and a tool, action or server is left out, also for the agents that
  use it. If the remaining content breaks another
  rule of a publish, the page names the rule, and the file can't be used. If the
  voices and languages of this environment can't be read and the file has others than
  live, nothing counts as missing: the page says that the check isn't possible at the
  moment.
- **FR-010 Use as my draft**: After the editor confirms, the content replaces
  their whole draft, based on the current live version. They are asked first if
  they have one. Nothing is published by itself, and no other draft changes. An
  approval or open request of the replaced draft always ends. If the result would now
  differ from the one shown, nothing is stored, and the page asks to check again.
- **FR-011 Origin**: The draft and the version published from it keep the
  environment code and the number from the file. **Releases** shows them as
  "From INT, R28". Discarding the whole draft or loading another version removes
  the origin from the draft. If the published content differs from the content
  of the exported version, it says "From INT, R28, changed". This covers edits of
  the draft, parts left out on import and a file that was changed by hand. The
  values of FR-008 don't count as a change.
- **FR-012 Changed by hand**: If only the checksum doesn't fit, the page warns
  and the editor can go on. All other checks still apply. The checksum finds
  damage and ordinary changes, but doesn't prove who made the file.
- **FR-013 Refusals**: A damaged file, a file above the limit and a file with a
  newer format each get their own plain sentence. None changes anything.
- **FR-014 Release note**: The result shows the note of the file. It
  also fills in the release note for publishing, as a suggestion that the editor
  can change or clear.
- **FR-015 Audit**: Each export and each **Use as my draft** is recorded with the
  person, the time, the version and the result, without content, note or file
  name. Without the record, there is no file and no changed draft. The record of a
  draft is stored in the same step as the draft and may reach the audit log a little
  later, as for every change of a draft. Refused attempts are recorded as for the other actions on drafts.
- **FR-016 Use**: Everything works by keyboard and with a screen reader, in both
  themes and on narrow windows, and meets WCAG 2.2 AA. Problems are never shown
  by colour alone.
- **FR-017 Format document**: One short document describes the format with an
  example. With it, a GitHub workflow can read a file, check its checksum and
  compare the content of two files, also from different environments, without
  the console.

### Key Entities

- **Exported file**: the configuration of one published version with the version
  of the format, environment code, number, note and checksum.
- **Result of a check**: changes compared with live, values of this environment
  that apply, and what is missing here. It isn't stored.
- **Origin**: environment code and number that a draft and its published version
  keep.

## Success Criteria *(mandatory)*

- **SC-001**: In `int`, exporting the live version and importing the file says
  that nothing would change.
- **SC-002**: In `int`, importing an older version shows exactly the changes that
  the comparison of this version with live shows.
- **SC-003**: Two exports of the same version are identical in every test, and a
  file with one changed prompt line differs from the earlier one only in this
  line, the number, the note and the checksum.
- **SC-004**: No test file contains a secret, a person's name from the record of
  the version, the name of an address or secret, or the name of a deployed model.
- **SC-005**: Each invalid or hostile file in the tests gets one plain sentence
  and changes nothing.
- **SC-006**: With the commands of the format document alone, a file passes its
  checksum, and two files with the same content from different environments
  compare as equal.

## Assumptions

- The three protected agents have the same identity in every environment,
  because they are created from fixed names. An import can therefore change
  their prompts.
- Names that an editor typed into a prompt, a text or a note are content and are
  exported unchanged.
- Out of scope: GitHub Actions and access without a person (#721), callers,
  datasets, judges, merging two versions, and creating new environments.
