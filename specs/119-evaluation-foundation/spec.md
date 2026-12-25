# Feature Specification: Store callers, datasets and judges

**Feature Branch**: `marvinbuss-119-evaluation-foundation`

**Issue**: #119

**Created**: 2026-12-25

**Status**: Draft

**Input**: [Evaluation foundation](https://github.com/PerfectThymeTech/allegro/issues/119): versioned storage for made-up text data, without a screen.

```sdd-scope
{
  "repair": false,
  "expected": "Editors can store versioned callers, datasets and judges made of made-up text, testers can read them, and an environment without the evaluation setting behaves as today",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "The management app gains a capability that its Test pages will use"},
    "intentChanged": {"value": "yes", "fact": "Nothing stores callers, datasets or judges today"},
    "interaction": {"value": "no", "fact": "Issue 119 has no screen; issues 130, 131 and 140 add the pages"},
    "interface": {"value": "no", "fact": "Pages of the same app call the module directly; no HTTP route or shared contract is added"},
    "data": {"value": "yes", "fact": "Two new kinds of documents in the empty evaluation-control container and one in evaluation-audit"},
    "access": {"value": "no", "fact": "The existing editor and tester roles apply; no role, grant or identity is added, and the containers are empty, so no past data becomes readable"},
    "security": {"value": "no", "fact": "No new endpoint, credential or trust boundary, and the capability is off in every environment"},
    "privacy": {"value": "yes", "fact": "Items hold made-up text only, but every version keeps the name and ID of the editor who saved it and every audit record keeps the ID, without an expiry"},
    "breaking": {"value": "no", "fact": "Existing pages, routes, documents and settings stay as they are"},
    "destructive": {"value": "no", "fact": "Nothing is overwritten or deleted; archiving only hides an item"},
    "irreversible": {"value": "no", "fact": "Removing the setting or reverting the pull request restores the current behavior"}
  }
}
```

Acceptance scenarios: new cases for saving versions, refused saves, roles, archiving and the missing setting, listed under the user stories below.

## Clarifications

### Session 2026-12-25

Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) to apply the
recommended option. No person answered these questions one by one.

- Q: Which judge types does the storage know? → A: A judge that asks a model,
  and the two rule-based checks of #131: *Correct handover* and *Tool use*. #131 needs them. (agent decision Q1)
- Q: What happens when a change is stored but its audit record isn't? → A: The
  change stays and the result says that the record is pending. The next change of the
  item writes the missing record first. Publishing works in a similar way today. (agent decision Q2)
- Q: Must the judges of a caller exist when it is saved? → A: Yes, and they
  must not be archived. A missing judge would leave conversations without a score. (agent decision Q3)
- Q: Can an archived item be restored? → A: No. No page asks for it, and a new item can
  start from an old version. (agent decision Q4)
- Q: Is personal data stored? → A: Yes, about the editor. Each version keeps the name and ID of
  the person who saved it. The first plan said no, which was wrong. The change is therefore
  *Enhanced*, and the independent privacy review is proposed for #273. (agent decision Q8)

## User Scenarios & Testing

An **item** is a simulated caller, a dataset or a judge.

### User Story 1 - Save items as fixed versions (Priority: P1)

As an editor, I save a caller, a dataset or a judge. Each later save makes a
new version, and the old ones stay as they were.

**Why this priority**: Results only make sense if they point to a version that never changes.

**Independent Test**: Save, change and archive one item of each kind, then read every version.

**Acceptance Scenarios**:

1. **Given** a valid new item, **when** an editor saves it, **then** it is
   stored as version 1. The next save stores version 2, and version 1 still
   reads exactly as saved.
2. **Given** another editor saved in the meantime, **when** I save or archive
   from the older version, **then** I'm refused and nothing changes.
3. **Given** a value outside its limit, **when** I save, **then** I'm refused
   with the field name and a fixed code. The value is not repeated.
4. **Given** an item, **when** I archive it, **then** it leaves the lists and
   counts, can't be saved again, and its versions stay readable.
5. **Given** any create, save or archive, **then** one audit record without
   content exists for it.

### User Story 2 - Read items without changing them (Priority: P1)

As a tester, I list items, see their counts and read any version.

**Why this priority**: Testers need to see how conversations are tested and scored, but must not change it.

**Independent Test**: Try every operation as a tester, as an editor and with neither role.

**Acceptance Scenarios**:

1. **Given** a tester, **when** they list or read, **then** they get the same
   items as an editor. **When** they save or archive, **then** they're refused.
2. **Given** a user with neither role, **when** they call any operation,
   **then** they're refused before anything is read.

### User Story 3 - Stay off until switched on (Priority: P1)

As the owner of an environment, I want this to have no effect until I add the
evaluation setting.

**Why this priority**: Merging must change nothing in any environment (#273 covers switching on).

**Independent Test**: Start the app without the setting and compare it with today.

**Acceptance Scenarios**:

1. **Given** no setting, **when** the app starts, **then** the module is
   absent, no evaluation container is opened, and the reviewed fingerprint is
   the same as before.
2. **Given** a setting with an invalid value, **when** the app starts,
   **then** it stops with today's fixed reason code for invalid settings.
3. **Given** an environment without the setting, **when** it moves to this release
   or back to the one before, **then** its settings and reviewed fingerprint stay valid unchanged.
4. **Given** the setting was on and is removed, **when** the app starts, **then** the module is
   absent and stored items are untouched. With the setting back, they read as before.

### Edge Cases

- If storage doesn't answer in time, the operation fails with a fixed code. Trying
  a create or save again after it did succeed is reported as a conflict, never
  stored twice.
- If the audit store fails after a change, the change stays and the result says
  that its record is pending. If the record still can't be written at the next
  change of the item, that change is refused. Archiving an archived item again
  changes nothing and writes a missing record.
- An item that doesn't exist gives a fixed "not found" code.

## Requirements

### Functional Requirements

- **FR-001**: Editors can create, save and archive items. Every save adds one
  version that can't be changed or deleted. There is no working copy.
- **FR-002**: Saving and archiving name the version they start from. If it
  isn't the latest one, or the item is archived, nothing changes.
- **FR-003**: Editors and testers can list items, count them, list the versions
  of one item (date, author, number of cases) and read any version. Lists show
  what the three pages need without loading every version.
- **FR-004**: The module itself checks the role on every operation: editor is
  `Configuration.Manager`, tester is the configured test role.
- **FR-005**: The module enforces the fields and limits under *Key Entities*.
  A refusal carries only field names and fixed codes.
- **FR-006**: Only made-up text is accepted. A dataset marked as real personal
  data is refused, and so is text that looks like a secret.
- **FR-007**: Every create, save and archive has exactly one audit record with
  action, kind, item, version, author and time. Logs and audit records never
  hold names or content.
- **FR-008**: The capability is off unless the evaluation setting is present,
  and it is set in no environment. This holds for a missing or invalid setting, an upgrade and a rollback.
- **FR-009**: `docs/architecture.md` describes the module and no longer
  announces a separate evaluation service.
- **FR-010**: A caller can only be saved with judges that exist and aren't archived.
- **FR-011**: The only personal data stored is about the editor: the name and ID in items and
  versions, and the ID in audit records. Editors and testers see the name, never the ID. No screen
  or operation shows audit records.

### Key Entities

Names have at most 128 characters. Other short texts have at most 200
characters, unless a row says otherwise.

| Item | Fields | Limits |
| --- | --- | --- |
| Caller | Name, summary, channel (voice, text or both), instructions, persona (language and accent, background, mood, interruptions), limits, success criteria, judges | 200 callers; instructions 4,096 bytes; 1 to 10 minutes; 1 to 50 turns; 1 to 10 criteria; at least one judge |
| Dataset | Name, source (synthetic, simulated callers, chats), intended use (quality gate, judges, exploratory), made-up or real, text cases | 100 datasets; 200 cases per version |
| Case | Name, scenario tag, channel, text turns, expected outcome (text of 1,000 characters and optional expected agent) | 1 to 50 turns of 4,096 bytes |
| Judge | Name, type, scale (pass or fail, 1 to 5), rubric, model name, what it reads (transcript, trace, case), where it applies (datasets, callers or both), channels, gate switch, gate threshold, "unsure verdicts go to people" switch | 50 judges; rubric 8 KiB; threshold 80 to 100 % |

A judge is one of three types. *Model judge* uses a rubric and a model name.
*Correct handover* has a highest number of handovers (0 to 10) instead, and *Tool
use* has a fixed rule. Neither has a rubric or a model.

One version has at most 1 MB. Archived items don't count towards the limits.

## Success Criteria

### Measurable Outcomes

- **SC-001**: For all three kinds, every saved version reads back unchanged after later saves and after archiving.
- **SC-002**: When two editors save from the same version, exactly one save succeeds.
- **SC-003**: All changes by a tester and all operations by a user with neither role are refused.
- **SC-004**: Without the setting, the app opens no evaluation container and its reviewed fingerprint is unchanged.

## Assumptions

- The app runs as one instance, as Terraform enforces today, so the number of items is checked inside the app.
- Nothing is deleted. The name and ID of an editor stay as long as the version does, also after
  the editor has left, and the app can't remove them. #130 shows the author of every version. Audit records don't
  need to stay forever: #273 sets their expiry in Terraform, as for the other audit containers, before switching on.
- Names don't have to be unique.
- A caller points to judges, not to judge versions. A run (#126) records the versions it used. If
  a judge is archived later, the caller stays readable, and its next save must drop that judge.
- Audio cases and real personal data come with #318, ratings by people with
  #157, runs with #126 and running judges with #139. Whether a model judge may
  block a release is the rule of #131 and #157. Access rights and switching on belong to #273.
