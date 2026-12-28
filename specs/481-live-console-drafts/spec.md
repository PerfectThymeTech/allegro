# Feature Specification: Console v2 · Drafts in the live console

**Feature Branch**: `copilot/feature-console-v2-drafts`

**Issue**: #481

**Created**: 2026-12-28

**Status**: Draft

**Input**: [Console v2 · Drafts in the live console](https://github.com/PerfectThymeTech/allegro/issues/481): let an environment switch on personal drafts, so that the finished draft features work in the real console.

**Observed**: Personal drafts exist only in the disposable test host. In the real console a save goes live at once, and testing, checking and publishing a draft can't be used.

**Expected**: Where an environment switches drafts on, an editor's save stays their own draft until they publish or discard it, or it expires. Everywhere else the console works as today.

```sdd-scope
{
  "repair": false,
  "expected": "In an environment that switches drafts on, editors save, test, check, publish and discard their own drafts in the real console, and a draft survives a restart for up to 30 days after its last change",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors of the real console get personal drafts where the environment switches them on"},
    "intentChanged": {"value": "yes", "fact": "A save in the v2 console publishes at once today; with drafts on it changes nothing for callers. The lifetime also counts from the last change instead of the start of the draft"},
    "interaction": {"value": "yes", "fact": "The existing draft pages, texts and messages of the test host appear in the real console; none is new"},
    "interface": {"value": "yes", "fact": "Adds one optional setting for each environment and serves the existing private draft requests in the real console"},
    "data": {"value": "yes", "fact": "Unpublished content and the author's name are stored durably beside the live configuration, with their own expiry"},
    "access": {"value": "yes", "fact": "No new role or grant, but every editor can read colleagues' drafts, and only the owner can change one"},
    "security": {"value": "yes", "fact": "The real console enforces who owns a draft for the first time, and every publish must keep the draft and the live version consistent"},
    "privacy": {"value": "yes", "fact": "Stores the author's sign-in name and unpublished prompts, and deletes them after 30 days without a change"},
    "breaking": {"value": "no", "fact": "Without the setting nothing changes, and no environment sets it here"},
    "destructive": {"value": "yes", "fact": "An unpublished draft is deleted for good 30 days after its last change"},
    "irreversible": {"value": "no", "fact": "Removing the setting restores today's behavior, and stored drafts then stay unused until they expire"}
  }
}
```

Acceptance scenarios: new cases for saving, returning after a restart, expiry, two windows, a changed live version, another editor, publishing as one step, and the setting missing, invalid or removed, listed under the user stories below.

Visual decision: no new visuals. The real console shows the existing draft pages and messages of the test host, unchanged.

Diagram decision: required

## Clarifications

### Session 2026-12-28

Answers from the account of @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/483#issuecomment-8144975096). Copilot decided them under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685); they aren't
personal decisions of his.

- Q1: May every editor of the real console read colleagues' open drafts, with the author's sign-in name? → A: Yes, as in the test host (FR-009)
- Q2: Can this be planned, built and merged switched off, with the reviews of #298 done before anyone switches drafts on? → A: Yes. The reviews stay open in #298 (FR-013)
- Q3: May the direct update request and the default prompts command still change the live version while drafts are on? → A: Yes, both keep working as today (FR-015)
- Q4: Is it enough that a removed editor role ends draft access when the current sign-in expires? → A: Yes, as everywhere in the real console (FR-016)
- Given for the plan in the same comment: a slow or failed overlap check only leaves out the hint and never blocks saving (FR-017)
- Q: Which existing draft tests can't run against the real console's way of storing drafts? → A: Only those of parts that the test host alone has: its index and limit in memory, its disposal and its separate builder (SC-006) (agent decision Q5)
- Q: What happens when a direct update goes live in the very moment of a save? → A: The save counts as done just before it. The draft is kept, callers get nothing of it, and the message for a changed live version comes at the next step (FR-008, FR-015) (agent decision Q13)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Work on a draft and publish it (Priority: P1)

An editor changes a prompt, saves it as a draft, tests it, checks its quality and publishes it when it is good.

**Why this priority**: It is the purpose of the change. All of these features are finished but can't be used.

**Independent Test**: Switch drafts on, save a change, use each draft feature and publish. Compare the live version before and after each step.

**Acceptance Scenarios**:

1. **Given** drafts are on, **When** an editor saves a change, **Then** it is kept as their own draft and callers still get the live version.
2. **Given** a saved draft, **When** the editor opens **Review and publish**, Test Lab or Quality, or uses **Run this case**, **Then** each works with the draft as in the test host.
3. **Given** a saved draft, **When** the editor publishes it, **Then** the new live version, with its changes and release note, and the end of the draft happen together or not at all.
4. **Given** a saved draft, **When** the editor discards it, **Then** it is gone and the live version is unchanged.

### User Story 2 - Come back later (Priority: P1)

An editor returns the next day, or after the console was restarted or updated, and the draft is still there.

**Why this priority**: A draft that a restart can lose isn't safe to work with.

**Independent Test**: Save a draft, replace the running console with a fresh one and open the draft. Repeat with the clock moved to both sides of the expiry.

**Acceptance Scenarios**:

1. **Given** a saved draft, **When** the console restarts or a new version of it starts, **Then** the editor finds the draft unchanged and can go on working after signing in again if needed.
2. **Given** the console stops in the middle of a save, publish or discard, **When** it starts again, **Then** the step has happened completely or not at all, and its audit record is still delivered.
3. **Given** a draft whose last change was less than 30 days ago, **When** the editor opens it, **Then** it is there. After 30 days it is gone and can't be read, changed, tested or published.
4. **Given** a draft that is 29 days old, **When** the editor changes it, **Then** it is kept for 30 days from that change.

### User Story 3 - Lose nothing in a conflict (Priority: P1)

The live version or the draft changed somewhere else, and the editor is told.

**Why this priority**: Silent overwriting would lose work or publish the wrong content.

**Independent Test**: Change the live version, and separately the same draft in a second window, then save and publish from the first window.

**Acceptance Scenarios**:

1. **Given** the live version changed since the draft was started, **When** the editor saves or publishes, **Then** they get the message that the test host shows today, and the draft and their unsaved edits are kept.
2. **Given** the draft was changed in another window, **When** the editor saves or publishes from the first, **Then** the same applies and the later change isn't overwritten.
3. **Given** two writers at the same moment, **When** both try to change the same draft or the live version, **Then** exactly one succeeds.

### User Story 4 - Keep my draft mine (Priority: P1)

Nobody else can change, test or publish an editor's draft.

**Why this priority**: Unpublished content must not go live through someone else.

**Independent Test**: Try each action on a colleague's draft as another editor, as a tester and without a session.

**Acceptance Scenarios**:

1. **Given** a colleague's draft, **When** another editor opens it from Releases, **Then** they can read it with the author's name, as in the test host.
2. **Given** a colleague's draft, **When** another editor tries to change, discard, test, check or publish it, **Then** the console refuses and the draft is unchanged.
3. **Given** a draft, **When** a tester or a person without a session asks for it, **Then** they get no draft content.

### User Story 5 - Leave drafts off (Priority: P1)

An environment that doesn't switch drafts on notices nothing.

**Why this priority**: The change must be safe to merge before anyone activates it.

**Independent Test**: Run the existing checks without the setting, and compare the reviewed configuration and the stored data before and after.

**Acceptance Scenarios**:

1. **Given** the setting is missing, **When** the console is used, **Then** it works as today, stores no draft data and needs no new review.
2. **Given** an invalid value, **When** the console starts, **Then** it refuses with the existing reason for an invalid setting.
3. **Given** the setting is removed again, **When** the console is used, **Then** stored drafts are neither shown nor used, and they expire on time.
4. **Given** the setting returns while a draft hasn't expired, **When** its owner opens it, **Then** it is there again, and the message for a changed live version appears if one went live meanwhile.

### Edge Cases

- The draft expires while its page is open, or in the last second before a save: the console never says that something was saved when it wasn't, and unsaved edits stay in the page.
- The first start with drafts on, or a start after versions went live without drafts, works without a manual repair.
- An old page that was opened before a draft was discarded, published or expired can't bring that draft back.
- The list of revisions, history, restore, the runtime and the start of the console ignore stored draft items.
- The live version changes through the direct request or the default prompts command: open drafts are kept, and their owners get the message for a changed live version. A save in the same moment counts as done just before: the draft is stored, and its owner gets the message at the next step.
- The store can't be reached: the existing message for unavailable drafts appears, and nothing is half done.
- A stored draft that no longer passes today's checks behaves as in the test host.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: An environment MUST be able to switch personal drafts on for its v2 console with the one setting `CALLER_DRAFT_STORAGE`, whose only valid value is `enabled`.
- **FR-002**: Without the setting, the console MUST behave as today: no draft data is written or read, no page changes, and the reviewed configuration keeps its fingerprint. Switching drafts on MUST require a new review.
- **FR-003**: With drafts on, a save in the v2 console MUST change only the editor's own draft and never what callers get.
- **FR-004**: **Review and publish** with its changes and release note, **Discard**, Test Lab, Quality, **Run this case** and "what got worse in your draft" MUST work in the real console as in the test host, with the same texts.
- **FR-005**: A draft MUST survive a restart and a new version of the console, including one in the middle of a change. Pages that were open before stay valid.
- **FR-006**: A draft MUST be deleted 30 days after its last change. Every change to its content counts, including discarding a part of it and updating it to a new live version. Opening, testing or checking it doesn't.
- **FR-007**: Publishing MUST change the live version and end the draft in one step, or change neither.
- **FR-008**: A change based on an older draft or an older live version MUST be refused with the message of the test host, and MUST lose neither the stored draft nor the unsaved edits. This MUST also hold for a second console or another writer at the same moment.
- **FR-009**: Only its owner MUST be able to change, discard, test, check or publish a draft. Every editor of the same environment MUST be able to read colleagues' open drafts, read-only and with the author's sign-in name. Testers and people without an editor's session MUST get no draft content.
- **FR-010**: Everything that reads the live configuration or its history MUST ignore draft items.
- **FR-011**: Logs, metrics and audit records MUST contain no draft content. Draft actions MUST leave the same audit records as in the test host, also when the console stops between the action and its record.
- **FR-012**: When an environment has notifications, publishing a draft MUST notify colleagues as publishing does in the real console today.
- **FR-013**: The change MUST need no new container, role or account, and MUST NOT switch drafts on in any environment. The documents MUST say that the reviews of #298 are due before anyone does.
- **FR-014**: The documents MUST describe the setting, how to switch it on and off, what is stored and for how long, and MUST say for each open point of #298 whether this change settles it or why it doesn't matter while one person uses `int`.
- **FR-015**: The direct update request and the default prompts command MUST keep working while drafts are on. An editor whose draft started earlier then gets the message for a changed live version, and the next draft works without a repair.
- **FR-016**: Someone who loses the editor role MUST lose draft access at the latest when their current sign-in expires, as on every page of the real console. Their draft stays until it expires.
- **FR-017**: When the check for colleagues' overlapping changes is slow or fails, the console MUST leave out the hint, as the test host does, and MUST NOT block a save.

### Key Entities

- **Draft**: one editor's unpublished changes, with the live version they started from, the author's sign-in name, and its last change and expiry. Each editor has at most one.
- **Live version**: the revision that callers get. Publishing a draft creates a new one.
- **Draft record**: who did what with which draft and when, without content. It is kept as long as its audit record, because the draft's history is read from it.
- **Test copy**: the frozen copy of a draft that a test or a quality run uses, with its existing short lifetime.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An editor completes the whole path of save, test, quality check and publish in the real console without leaving it, and callers get the change only after the publish.
- **SC-002**: In every tested interruption of a save, publish or discard, no draft is lost or half published, and no audit record is missing afterwards.
- **SC-003**: In all tested conflicts exactly one writer succeeds, and the other keeps all unsaved edits.
- **SC-004**: A draft is available until 30 days after its last change and in no case later.
- **SC-005**: No tested attempt by another person changes, tests or publishes a draft.
- **SC-006**: Every existing draft test passes against the real console's way of storing drafts as well as the test host's. Only the tests of parts that the test host alone has are excepted.
- **SC-007**: Without the setting, all existing checks pass unchanged, no draft item is written, and the reviewed fingerprint stays the same.

## Out of Scope

- Switching drafts on in `int` or anywhere else, and any deployment.
- Approval by a second person (#435) and the enforced quality gate. The console still refuses to start when an environment requires either.
- New pages or texts.

## Assumptions

- One replica of the console runs, as deployed today. Conditional writes still protect against a second writer, for example during an update.
- The older console ignores the setting, as it does for notifications.
- "Deleted" means that the console and the store no longer return the draft. Database backups can hold it until they age out, seven days by default, as for all other data there.
- The publish notification is included because the real console already sends it for every publish. Without it, switching drafts on would silently end it. It is also an open point of #298.
- If the plan shows that the whole is too large for one review, the plan proposes a split with the recommended first part, and a person decides.
