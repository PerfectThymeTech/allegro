# Feature Specification: Move a published version from stage to stage with GitHub Actions

**Feature Branch**: `copilot/move-version-between-stages`

**Issue**: #721 · Builds on #720

**Created**: 2027-01-02

**Status**: Draft

**Observed**: A published version moves to another stage only by hand: an editor
exports a file, imports it there and publishes it. Nothing ensures that the
target was checked, that someone approved it, or that it is done the same way
each time.

**Expected**: A maintainer starts one workflow in GitHub, sees what would change
in the target, and the version is published there after an approval, if the
target asks for one. The same workflow goes back to the version before.

```sdd-scope
{
  "repair": false,
  "expected": "A maintainer moves a published version to another stage with one GitHub workflow that checks it in the target, waits for the approval of that stage, publishes it and confirms that it is live.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Issue #721 adds a workflow for maintainers and a new entry in Releases that editors see."},
    "intentChanged": {"value": "yes", "fact": "A version can newly be published without an editor in the console."},
    "interaction": {"value": "yes", "fact": "The workflow has inputs, a summary and an approval, and Releases names the run."},
    "interface": {"value": "yes", "fact": "The console gets access for the workflow to export, check and publish a version."},
    "data": {"value": "yes", "fact": "A published version newly keeps which run published it."},
    "access": {"value": "yes", "fact": "A new narrow role lets a workflow from outside export, check and publish."},
    "security": {"value": "yes", "fact": "A sign-in from GitHub can change what callers hear in a stage."},
    "privacy": {"value": "yes", "fact": "The repository is public, so everybody can read the summary and the logs of a run."},
    "breaking": {"value": "yes", "fact": "An earlier release of the console refuses a version with a field it doesn't know, so going back to that release needs a plan."},
    "destructive": {"value": "no", "fact": "Published versions stay, and drafts of people are never replaced."},
    "irreversible": {"value": "no", "fact": "The version before can be published again with the same workflow."}
  }
}
```

Acceptance scenarios: check only; publish with and without an approval; live and an older version; going back; nothing would change; a problem in the target; something missing there; a quality check that is required and not passed; live changes while the run waits; a rejected approval; a stage that can't be reached; a refused sign-in; each action outside the role.

Visual decision: The summary of the run is the only new view. It reads from top to bottom: source, version and target in the heading, then the changes as a list, then notes, then what is missing for a publish, and last either that the version is live or why the run stopped and what to do. In **Releases**, a link to the run follows the origin on the same line, for example "From TST, R28 · Workflow run".

Diagram decision: required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See what would change (Priority: P1)

A maintainer checks a version against a stage before anything changes there.

**Independent Test**: Run **check only** between two local instances that differ
in one prompt. Compare the summary with the page **Releases** of the target, and
confirm that the target is unchanged.

1. **Given** the workflow **Move a version**, **When** the maintainer chooses
   source, version and target, **Then** the version is exported, the target
   checks it, and the summary shows the changes and what is missing there.
2. **Given** no version is entered, **Then** the live version of the source is used.
3. **Given** **check only**, **Then** the run ends after the summary, and nothing
   is stored in the target except the record of the check.
4. **Given** the check finds a problem, **Then** nothing is published, and the run
   fails with one plain sentence that names the problem.
5. **Given** the version is the same as live in the target, **Then** the run ends
   successfully and says that nothing would change.

### User Story 2 - Publish it after an approval (Priority: P1)

A maintainer approves the publish to a higher stage in GitHub.

**Independent Test**: Move a version between two local instances, then open the
version on **Releases** in the target.

1. **Given** the check is fine and the target has an approval, **Then** the run
   waits for it, and the summary can be read before the decision.
2. **Given** the approval, **Then** the version is published in the target, and the
   run checks that exactly this version is live.
3. **Given** the target has no approval, **Then** the publish follows the check
   without a pause.
4. **Given** the approval is rejected or expires, **Then** nothing is published.
5. **Given** the target requires a passed quality check, **Then** the run stops
   before the publish and says in one sentence that an editor has to check and
   publish the version there.
6. **Given** the published version, **Then** its entry in **Releases** says where it
   came from and which run published it.
7. **Given** live in the target changed after the check, **Then** nothing is
   published, and the run asks to start again.

### User Story 3 - Go back to the version before (Priority: P1)

A maintainer undoes a move with the same workflow.

**Independent Test**: Publish two versions in one local instance. Choose this
instance as source and target with the number of the first one.

1. **Given** a stage with an earlier version, **When** the maintainer chooses this
   stage as source and target with that version, **Then** the same steps publish
   its content again as a new version.
2. **Given** the run fails after the publish was sent, **Then** the run says whether
   the version is live, and starting it again never publishes it twice.

### User Story 4 - Access that can do nothing else (Priority: P1)

The owner trusts the workflow with a stage without giving it more than it needs.

**Independent Test**: With the access of the workflow, call every other action of
the console and the conversation service.

1. **Given** the access of the workflow, **Then** it uses no password and no stored
   key.
2. **Given** this access, **When** it tries to read conversations, recordings,
   drafts of people or logs, or to change access, **Then** it is refused without
   content.
3. **Given** a stage where the access isn't switched on, **Then** every call of the
   workflow is refused, as it is today.

### Edge Cases

- The version doesn't exist in the source: the run fails and says so.
- Two runs for the same target: checks may run at the same time. Publishes run one after
  the other, in the order in which they begin to wait for the target, and none is dropped
  while at most 100 wait, which is GitHub's limit (Q16). If live changed in the meantime,
  the later one publishes nothing.
- An editor has a draft in the target: it stays as it is.
- The source or the target can't be reached, or answers too late: the run fails
  with a sentence that names the stage.
- The target runs an older release that can't read the file: one sentence says
  that the images have to be moved first.
- The file is damaged on the way: nothing is published.
- The audit record can't be written: nothing is exported or published.
- Names or texts of a version contain code or markup: the summary shows them as
  plain text, and the workflow never runs them.
- A new version of the workflow on another branch can't use the access.

## Clarifications

### Session 2027-01-02

The answers Q1 to Q5 and the instructions are in [this comment](https://github.com/PerfectThymeTech/allegro/pull/773#issuecomment-8311412561).

- Q: What may the public summary show? → A: Names and kinds of changes, for example
  "Agent Billing: prompt changed", and no texts (Q1, FR-004).
- Q: Which passed quality check counts? → A: The latest check of exactly the same
  content in the target, whoever started it. If this makes the feature larger than
  500 new lines, the workflow stops wherever a stage requires a check, and the plan
  says so (Q2, FR-009). The measured design had 526 lines with this rule, so the
  second part of the answer applies: see [New lines](plan.md#new-lines).
- Q: What if something that the version uses is missing in the target? → A: The run
  fails and names it (Q3, FR-005).
- Q: Is the access divided? → A: Yes. One access only exports and checks, without an
  approval. The other can publish and works only in the GitHub environment with the
  approval. Both work only from the main branch. An independent agent reviews the
  design before the approval (Q4, FR-006, FR-012, FR-013).
- Q: Does the approval in GitHub count for the confirmations of the console? → A: For
  platform rules, and the summary names them. If a stage requires a second person,
  the run stops and an editor publishes there (Q5, FR-010).
- Q: What does **check only** do if the publish would stop later, for example without a
  quality check? → A: It ends successfully and the summary says what is still needed.
  Otherwise the run fails before anyone is asked for an approval (agent decision Q6).
- Q: Which release note does the published version get? → A: The one of the moved
  version, as the import suggests it. The summary doesn't show it, because it is a
  text (agent decision Q7).

The answers Q11 to Q15 and the approval are in [this comment](https://github.com/PerfectThymeTech/allegro/pull/773#issuecomment-8312221750).

- Q: What happens with a wrong value of the setting that switches the access on? → A: It
  stops the start of the console, like its other settings (Q11, FR-013).
- Q: Is the owner's review of security and privacy deferred? → A: Yes, to #297, with
  @marvinbuss as owner of both areas. Before a stage is switched on in `int`, an independent
  agent reviews the built code, and its result goes into #297 (Q12, FR-013).
- Q: Is it enough that the runbook confirms what GitHub names in its sign-in, before a stage
  is switched on? → A: Yes (Q13, FR-012, FR-017).
- Q: When does a move count as live? → A: Only if the last check finds no change and nothing
  missing (Q14, FR-008).
- Q: How many new lines may the product code have? → A: 580 instead of 500, as room for the
  findings of the reviews, not for the other option of Q2 (SC-007).

The answers Q16 to Q18 and the approval are in [this comment](https://github.com/PerfectThymeTech/allegro/pull/773#issuecomment-8312513669).

- Q: May checks for the same target run at the same time? → A: Yes, only the publishes wait for
  each other (Q16).
- Q: What if the access is on, but Console v2 or its stored drafts are off? → A: The console
  doesn't start, and Terraform refuses it before that (Q17, FR-013).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Start**: Only a person starts the workflow, only from the main branch.
  It has four inputs: source, version (empty means live), target and **check
  only**, which is on by default. Source and target may be the same stage.
- **FR-002 Same file**: The workflow uses the file of #720 unchanged and as a
  whole. It doesn't read or change single parts of it, so later additions to
  the format need no change here.
- **FR-003 Check**: The target checks the version with the same rules as an import
  and a publish. Addresses, sign-ins, models and other values that differ between
  stages come from the target.
- **FR-004 Summary**: Before any publish, the summary names source, version and
  target, the changes compared with live in the target, and what is missing
  there. This repository is public, so it shows names and kinds of changes and no
  texts of the version (Q1).
- **FR-005 Problem**: If the check finds a problem, the run fails with one plain
  sentence and publishes nothing. A part that is missing in the target is a problem,
  and the run names each one. A tool with another address or sign-in there isn't
  missing: the target uses its own, and the summary names the tool (Q3).
- **FR-006 Approval**: The publish waits for the approval of the target in GitHub,
  if one is set up. The check never waits for it. Nobody is asked for an approval if
  the publish would stop anyway. A run without the approval can't publish, even if
  the workflow has a mistake (Q4, Q6).
- **FR-007 Publish**: The target publishes exactly the version that was checked. If
  live, the version or the result of the check changed since then, nothing is
  published. Drafts of people are never read or changed.
- **FR-008 Live**: After the publish, the run reads the live version of the target
  and succeeds only if it is the one it published and nothing is missing (Q14).
- **FR-009 Quality**: If the target requires a passed quality check, the run stops
  before the publish and says that an editor has to check and publish the version
  there. It never starts a check, and a check in the console doesn't count for the
  workflow (Q2, second part of the answer).
- **FR-010 Rules of the console**: The run can't skip a rule that holds for editors.
  The approval in GitHub confirms a change of platform rules, and the summary names it
  clearly. If the target requires a second person in the console, the run stops and
  says that an editor has to publish there (Q5).
- **FR-011 Origin and run**: The published version keeps the source, its number and
  the run, and the release note of the moved version (Q7). **Releases** shows source,
  number and a link to the run. It doesn't name the person who started or approved it, because GitHub has this.
- **FR-012 Access**: The workflow signs in with GitHub's sign-in to Entra, without a
  password or stored key. Each stage has two accesses, both apart from the one that
  deploys Azure resources: one can only export and check a version and read which one
  is live, the other can only publish. Both work only for this workflow on the main
  branch of this repository, and the second one only in the GitHub environment of its
  stage. The server checks the access for each call (Q4).
- **FR-013 Off by default**: A stage accepts the workflow only after it is switched on
  there. A wrong value of the setting stops the start of the console (Q11), and so does the
  access without Console v2 or its stored drafts (Q17). An independent agent reviews the design of the accesses before the
  implementation is approved and the built code before a stage is switched on in `int`
  (Q12). This feature switches nothing on.
- **FR-014 Setup**: The identity script and Terraform set up the access. Running them
  again changes nothing, and a preview shows what they would change.
- **FR-015 Audit**: Each completed export, check and publish is recorded in its stage
  with the access, the run, the time and the version, without content, and each refused
  sign-in as today. Without the record there is no file and no publish.
- **FR-016 Nothing left behind**: The file isn't stored in the repository, in the logs
  or as a download of the run.
- **FR-017 Runbook**: One runbook says how to set up the access, move a version, go
  back, read each refusal, and switch the access off. It names each step that an
  administrator does once.

### Key Entities

- **Run**: one start of the workflow with source, version, target and result. GitHub
  keeps it.
- **Access of the workflow**: two narrow roles in a stage, off by default.
- **Origin**: source and number from #720, newly with the run that published it.

## Success Criteria *(mandatory)*

- **SC-001**: In CI, a version moves between two local instances, and both then have
  the same content, except for values that belong to a stage.
- **SC-002**: In `int`, **check only** with the live version says that nothing would
  change, and with an older version shows the same changes as **Releases**.
- **SC-003**: In every test with a problem, a missing approval or a changed live
  version, the live version of the target stays the same.
- **SC-004**: The access of the workflow is refused for every other action of the
  console and the conversation service in a test that covers all of them.
- **SC-005**: A maintainer goes back to the version before with one start of the
  workflow and, where set up, one approval.
- **SC-006**: No summary, log or download of a run in the tests contains a secret or
  the exported file.
- **SC-007**: The product code has at most 580 new lines, without tests and
  documents. The plan counts them file by file.

## Assumptions

- Only `int` exists, so a real move between stages isn't tested before a second
  stage is there. Until then CI uses two local instances, and `int` uses **check
  only**.
- Other stages can't take a version yet: Console v2 and with it **Releases** is
  only open in `int`. The points in #297 come first. The stages document of #765
  says what moves and what stays. This feature links it and doesn't repeat it.
- Whoever may start workflows in the repository may start this one. The approval of a
  stage decides who can publish there.
- Going back follows the same rules as going forward. Where a stage requires a
  quality check, an editor therefore goes back in the console. No stage requires one today.
- After the merge, a person switches the access on in `int`. The pull request
  changes nothing there.
- Out of scope: creating stages, moving images, conversations, datasets, callers or
  rights, starting a quality check, and publishing on a schedule.
