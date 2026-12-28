# Feature Specification: Console v2 · Releases: check the quality result before publishing

**Feature Branch**: `copilot/feature-console-v2-check-quality-result`

**Issue**: #465

**Created**: 2026-12-27

**Status**: Draft

**Input**: [Console v2 · Releases: check the quality result before publishing](https://github.com/PerfectThymeTech/allegro/issues/465): show the result of the Quality page where someone publishes, and let an environment require it.

```sdd-scope
{
  "repair": false,
  "expected": "Editors see on Releases whether exactly their draft passed the quality gate, an environment can make that a condition for publishing, and the result also shows on Datasets, on the Overview and as a notification",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers see new information on Releases, Datasets, the Overview and in the notifications"},
    "intentChanged": {"value": "yes", "fact": "A publish never depended on a quality result; now an environment can require it"},
    "interaction": {"value": "yes", "fact": "Adds the result to Ready to publish?, a line to the dataset's detail, a line to Needs attention and a notification"},
    "interface": {"value": "yes", "fact": "A publish can be refused for a new reason, and there is a new optional setting for each environment"},
    "data": {"value": "yes", "fact": "Adds one kind of stored notification; runs, drafts and revisions are stored as before"},
    "access": {"value": "yes", "fact": "The roles stay the same, but where the gate is required an editor can't publish a draft that didn't pass"},
    "security": {"value": "yes", "fact": "Adds a check on the server that decides whether a publish is allowed, and it must not be possible to go around it"},
    "privacy": {"value": "yes", "fact": "Results of runs on an unpublished draft show in more places and must stay with the draft's owner"},
    "breaking": {"value": "no", "fact": "The gate is off by default and no environment sets it here, so publishing works as before"},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten"},
    "irreversible": {"value": "no", "fact": "Removing the setting ends the requirement, and reverting the change removes the rest"}
  }
}
```

Acceptance scenarios: new cases for publishing with the gate required and not required, a draft that changed after its run, another person's draft, publishing without a draft, a result that can't be read, the notification, the Overview, the dataset and the roles, listed under the user stories below.

Visual decision: only additions to existing v2 components. In **Ready to publish?**, a row for the quality result stands above the button: icon and word for the result first, then "178 of 180 conversations", then the link to Quality. When the gate is required and not met, the reason stands at the disabled button. In a dataset's detail, "Last result" is the last of the labeled rows above the cases, as in the issue's image. The line in **Needs attention** and the notification look like the ones that exist.

Diagram decision: required

## Clarifications

### Session 2026-12-27

Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), in [this comment](https://github.com/PerfectThymeTech/allegro/pull/470#issuecomment-8132405594). They aren't personal decisions of the maintainer.

- Q: Where the gate is required, does the server also refuse a publish that doesn't come from a draft? → A: Yes, every one except the first configuration of a new environment. It is the rule of the approval in #355, at the same place. The console doesn't start when the gate is required without drafts or without the evaluation setting (Q1, FR-010, FR-011)
- Q: Does the editor get a notification when their run stops before its end without anyone cancelling it? → A: Yes, "Quality run stopped" with the reason, as a second wording of the same notification (Q2, FR-013)
- Given with the answers, not asked: after publishing, the new version shows the draft's result only if comparing the fingerprint is enough. It isn't, so this is left out: publishing can raise the format version of the content, and then the same content gets another fingerprint ([research.md](research.md)) (FR-005)
- Q: Does **Needs attention** get one line for each failed target? → A: No, one line that names the live version, the draft or both, because each rule there gives one line and the issue asks for a line (agent decision Q3) (FR-015)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See the result before publishing (Priority: P1)

An editor sees on the Releases page whether their draft passed.

**Why this priority**: This is where the decision to publish is made.

**Independent Test**: Finish a run on a draft, open Releases, change the draft and open it again.

**Acceptance Scenarios**:

1. **Given** a finished run on my draft, **When** I open Releases, **Then** **Ready to publish?** says passed or failed with "178 of 180 conversations" and links to the Quality page.
2. **Given** my draft changed after its run, **When** I open Releases, **Then** the result is out of date. When I change it back to the tested content, the result counts again.
3. **Given** no complete run on my draft, **When** I open Releases, **Then** it says that the draft was not run.
4. **Given** an environment that doesn't require the gate, **When** my draft has no passed result, **Then** I see a warning and can still publish.
5. **Given** a failed check of the draft, **When** I look at the disabled button, **Then** it doesn't name a revision number.

### User Story 2 - Require the result (Priority: P1)

In an environment that requires the gate, only content that passed goes live.

**Why this priority**: A warning alone doesn't stop a draft that failed.

**Independent Test**: Require the gate and send publish requests directly to the server for a draft that passed, failed, changed after its run or was never run.

**Acceptance Scenarios**:

1. **Given** the gate is required, **When** exactly this content passed, **Then** the publish works as before.
2. **Given** the gate is required, **When** the content failed, is out of date, was not run, has no verdict yet or no verdict at all, **Then** the server refuses the publish, nothing changes, and the page says why.
3. **Given** a page that still shows a passed result, **When** the draft changed in the meantime, **Then** the server refuses the publish.
4. **Given** the gate is required, **When** the server can't read the result, **Then** it refuses the publish and the page says to try again.
5. **Given** the gate is required, **When** someone publishes without a draft, for example on an older editing page or with a command, **Then** the server refuses it and says that only a draft with a passed result can be published. Only the first configuration of a new environment is possible without a result.
6. **Given** a tester or someone without a role, **When** they try to publish, **Then** they are refused as before, whatever the result is.

### User Story 3 - Hear that a run has finished (Priority: P2)

The editor who started a run gets a notification with the result.

**Why this priority**: A run with many conversations can take hours.

**Independent Test**: Finish one run as one editor and read the notifications of two editors.

**Acceptance Scenarios**:

1. **Given** a run that I started, **When** all its conversations are done and scored, **Then** I get "Quality run finished" once, with the result and a link to the Quality page. Nobody else gets it.
2. **Given** a run that I started, **When** it stops before its end without anyone cancelling it, **Then** I get "Quality run stopped" once, with the reason and without a result. A run that someone cancels sends nothing.
3. **Given** the notification can't be stored, **When** the run finishes, **Then** the result is still there.

### User Story 4 - See the result elsewhere (Priority: P3)

Editors and testers see the last result of a dataset, and the Overview points to a failed run.

**Why this priority**: It saves a visit to the Quality page but decides nothing.

**Independent Test**: Finish a failed run with two datasets on the live version, and open Datasets and the Overview.

**Acceptance Scenarios**:

1. **Given** a dataset in a finished Quality run, **When** someone opens its detail, **Then** it shows the last result, for example "5 of 5 passed on R14" or, for my own draft, "5 of 5 passed on Draft R14".
2. **Given** a dataset without a finished run that I may read, **When** I open its detail, **Then** it says that it was not run.
3. **Given** the live version or my draft fails the gate, **When** I open the Overview, **Then** **Needs attention** has a line that names what fails, with a link to the Quality page. If both fail, one line names both.
4. **Given** a run on another person's draft, **When** an editor or tester opens Releases, Datasets or the Overview, **Then** nothing shows that this run exists.

### Edge Cases

- A run on the same content is going on, or its scores are missing: the page says so, and there is no passed result yet.
- The newest run on the draft was cancelled or stopped: the draft was not run, also when an earlier run passed. This is what the Quality page says too.
- No conversation has a judge that can block a release: "No verdict", which doesn't count as passed.
- The approval of a second person (#355) is required too: both conditions must be met.
- Another version goes live first: the draft must be updated before the publish, as today. If that changes its content, it needs a new run.
- The dataset has a newer version than the one in the last run: the line names the version that was run.
- Conversations with errors count as conversations that didn't pass.
- The result on Releases, Datasets or the Overview can't be read: that part says so, and the rest of the page works.

## Requirements *(mandatory)*

### Functional Requirements

**Result on Releases**

- **FR-001 Result**: **Ready to publish?** shows the result for the person's own draft: passed, failed, out of date, not run, no verdict or still going on. For passed and failed it adds how many conversations passed, for example "178 of 180 conversations". It links to the Quality page.
- **FR-002 One answer**: What passed, what is out of date and which run counts is decided only where the Quality page decides it. No page counts or judges a run itself.
- **FR-003 Same content**: Content is the same when its fingerprint is the same.
- **FR-004 Warning**: Where the gate isn't required, everything but a passed result is a warning and never prevents the publish.
- **FR-005 After publishing**: A newly published version is "Not run" until it has a run of its own, as on the Quality page. It doesn't take over the draft's result, because comparing the fingerprint isn't enough for that.
- **FR-006 Label**: While no check of the draft has succeeded, the publish button names no revision number.

**Gate**

- **FR-007 Refusal**: Where the gate is required, the server refuses to publish a draft unless the newest run for exactly the published content passed. It checks this for the content that it stores, not for what the page shows. The refusal changes nothing.
- **FR-008 Reason**: The page says why the publish isn't possible and offers the way to the Quality page.
- **FR-009 Result can't be read**: Where the gate is required and the result can't be read, the publish is refused.
- **FR-010 Other ways to publish**: Where the gate is required, the server also refuses every publish that doesn't come from a draft. The only exception is the first configuration of a new environment.
- **FR-011 Setting**: One setting for each environment makes the gate required. It is off by default, and no environment sets it with this change. The console doesn't start when the gate is required without the evaluation setting or without drafts, because then nothing could ever pass.

**Notification, Datasets and Overview**

- **FR-012 Notification**: When a Quality run is finished and scored, the person who started it gets "Quality run finished" once, with the result. Runs of the Simulated callers page send none. A cancelled run sends none. A notification that can't be sent changes neither the run nor its result.
- **FR-013 Stopped run**: A Quality run that stops before its end without anyone cancelling it sends "Quality run stopped" once to the person who started it, with the reason and without a result.
- **FR-014 Dataset**: A dataset's detail shows how many of its conversations passed in the newest finished Quality run that contained it and that the person may read, and on which version or draft.
- **FR-015 Overview**: **Needs attention** has one line while the Quality page would say "fails the gate" for the live version, for the person's own draft or for both. It names which of them. The line disappears when a newer run counts or the result is out of date.

**Operation**

- **FR-016 Draft results**: Results of a run on a draft show only to its owner, in all of these places.
- **FR-017 Roles**: Editors and testers read results of the live version. The right to publish stays as it is. Everyone else is refused on the server.
- **FR-018 No content in logs**: Logs, traces, audit records and notifications hold no conversation text or reasons. A refused publish is recorded like other refused ones.
- **FR-019 Availability**: Everything exists only in v2 and only with the evaluation setting. Without it, these pages look as they do today. Where there are no drafts, the parts about drafts stay out of sight.
- **FR-020 Accessibility**: Everything works with the keyboard, in both themes and at 320 px. Results never rely on color alone.
- **FR-021 Documentation**: The maintained documentation describes the gate, its setting and what a refused publish means, with a diagram.

### Key Entities

- **Quality result**: The answer of the Quality page about a draft or the live version. This feature only reads it.
- **Quality gate setting**: Whether an environment requires a passed result.
- **Notification of a run**: One message to the person who started the run, "Quality run finished" with the result or "Quality run stopped" with the reason. It has no content of the conversations.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: On Releases, an editor sees the result for their draft without opening another page.
- **SC-002**: With the gate required, every tested publish of content that didn't pass is refused, also when it is sent directly to the server, and every one of content that passed works.
- **SC-003**: Without the setting, every publish that works today still works.
- **SC-004**: Releases, Datasets, the Overview, the notification and the Quality page give the same answer for every tested run.
- **SC-005**: In every test, a run on a draft shows only to the draft's owner.
- **SC-006**: Known test text from conversations and reasons appears in no log, trace, audit record or notification.
- **SC-007**: With the keyboard alone, an editor reads the result on Releases, follows the link to Quality and publishes a draft that passed.

## Assumptions

- [#169](https://github.com/PerfectThymeTech/allegro/issues/169) is merged before the first code change. If its rules change in review, this spec follows them.
- "Exactly this content" is about the draft. A result stays valid when a dataset, a caller or a judge changes after the run.
- One person works with Allegro for now, so nothing is built for several people.
- Drafts exist only in the test host today. Everything about drafts is proven there.
- An environment can only pass the gate if it has test cases or callers and a judge that can block a release.

### Out of scope

- The run and its verdict (#169), running a single case (#368), numbers over time (#172, #374) and the approval of a second person (#355).
- Requiring the gate or switching on the evaluation setting in an environment.
- A way to publish in an emergency although the gate isn't met.
- Taking over a draft's result for the version that was published from it.
