# Feature Specification: Going back always means both apps, to the same commit

**Feature Branch**: `copilot/fix-rollback-guide-issue`

**Issue**: #617

**Created**: 2026-12-30

**Status**: Draft

**Input**: [The rollback guide leads to a Test Lab without voice tests](https://github.com/PerfectThymeTech/allegro/issues/617)

**Observed today**: *Roll back* in `docs/runbooks/image-publishing.md` tells the maintainer to select the image "independently for each app". Since #591 the console asks for `requestStatus` in every voice test. A runtime from before that answers `settings_not_supported`. So if only the runtime goes back, Test Lab refuses every voice test. The short *Rollback* in `docs/runbooks/environment-bring-up.md` doesn't warn about it.

**Expected**: the guide states one rule at the top: both apps go back to the same commit, in one deployment. The other runbook links to it.

```sdd-scope
{
  "repair": false,
  "expected": "A maintainer who follows the rollback guide puts both apps back to the same commit in one deployment, so voice tests in Test Lab start",
  "source": {
    "kind": "manual",
    "revision": "commit:c55097730a74ef184be53b5e8f7d8c9c5f47b077",
    "reference": "docs/management-frontend.md#L2048-L2054",
    "authority": "Maintained product documentation, reviewed and merged with #591: the console needs a runtime that knows requestStatus, and an older runtime refuses the test"
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "The maintainers of the int deployment get other instructions for going back"},
    "intentChanged": {"value": "yes", "fact": "The guide allows a separate image for each app today, and one paragraph asks for two deployments in an order; the issue replaces this with one rule"},
    "interaction": {"value": "no", "fact": "No page or control of the product changes"},
    "interface": {"value": "no", "fact": "No request, setting or command changes"},
    "data": {"value": "no", "fact": "Nothing stored is read or written differently"},
    "access": {"value": "no", "fact": "Who may deploy and approve stays the same"},
    "security": {"value": "no", "fact": "The limits for older management images and the checks of the pulled images stay in the guide"},
    "privacy": {"value": "no", "fact": "The warning about pieces of imported files in the log stays in the guide"},
    "breaking": {"value": "no", "fact": "The heading and its link target stay, so existing links keep working"},
    "destructive": {"value": "no", "fact": "Nothing is deleted from an environment or a registry"},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the earlier text"}
  }
}
```

Acceptance scenarios: both apps go back together; the short section leads to the rule; no sentence of the guide contradicts the rule

Visual decision: text only. The rule is the first thing below the heading *Roll back*; the limits and the steps follow.

Diagram decision: not required

## Clarifications

### Session 2026-12-30

- Q: What should happen to the three sentences that still treat the two apps separately when going back? → A: Remove the two in *Roll back* and correct the one in `docs/runbooks/recordings.md`, so that it says both apps go back together. The rest of the two paragraphs stays, and the rule holds without exceptions (Q1, FR-004, FR-008, [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/626#issuecomment-8218719428))

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Go back without breaking Test Lab (Priority: P1)

Something is wrong after a deployment. The maintainer opens *Roll back*, reads the rule first and puts both apps back to the same commit in one deployment. Voice tests work afterwards.

**Why this priority**: people read this guide when something has already gone wrong. Today it leads to a second fault.

**Independent Test**: read *Roll back* from top to bottom and write down the images it leads to.

**Acceptance Scenarios**:

1. **Given** a deployment that has to be undone, **When** the maintainer opens *Roll back*, **Then** the first statement says that both apps go back to the same commit, in one deployment.
2. **Given** step 1 of the guide, **When** the maintainer selects the images, **Then** it asks for both images of that one commit, and the word "independently" is gone.
3. **Given** the whole section, **When** the maintainer reads the limits below the rule, **Then** none of them asks for or allows going back with one app alone.

---

### User Story 2 - Find the rule from the setup guide (Priority: P2)

The maintainer looks for the way back in the guide for setting up an environment and gets to the same rule.

**Why this priority**: the short section says how to go back but doesn't name the danger.

**Independent Test**: follow the link under *Rollback* in `docs/runbooks/environment-bring-up.md`.

**Acceptance Scenarios**:

1. **Given** *Rollback* in `docs/runbooks/environment-bring-up.md`, **When** the maintainer reads it, **Then** it only links to *Roll back* in `docs/runbooks/image-publishing.md` and has no instructions of its own.
2. **Given** the order for recorded calls in `docs/runbooks/recordings.md`, **When** the maintainer reads about the way back, **Then** it says that both apps go back together and links to *Roll back*.

### Edge Cases

- The image of one app is missing for the chosen commit, or can't be pulled: the existing stop in step 2 applies. The maintainer chooses another commit for both apps.
- The images of the chosen commit are only under the old address: the existing choice of address stays, for both apps.
- During the one deployment the two apps don't change in the same second. A voice test in that moment can fail, and it works once both are back.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: *Roll back* MUST start with the rule that both apps go back to the same commit, in one deployment. The two runbooks MUST state the rule only there.
- **FR-002**: Step 1 MUST ask for both images of that commit and MUST NOT contain the word "independently".
- **FR-003**: *Rollback* in `docs/runbooks/environment-bring-up.md` MUST be only a link to *Roll back*.
- **FR-004**: No sentence in *Roll back* may ask for or allow going back with one app alone. The two that do MUST go: "Then deploy the runtime first and the console second." and "The runtime image can go back at any time: the judge's results then become **Error**." The rest of their paragraphs MUST stay.
- **FR-005**: The other limits, the choice of address, the checks of the images and the heading *Roll back* MUST stay.
- **FR-006**: The part about the finished copy MUST stay unchanged. #622 removes it.
- **FR-007**: An automated check MUST fail when the rule is missing from the top of *Roll back* or the word "independently" comes back.
- **FR-008**: In `docs/runbooks/recordings.md`, the sentence about the way back MUST say that both apps go back together and link to *Roll back*. Nothing else in that guide changes.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A reader who follows *Roll back* gets two images of one commit in 100% of cases.
- **SC-002**: The two runbooks state the rule exactly once.
- **SC-003**: No instruction in *Roll back* contradicts the rule.

## Assumptions

- "Only the two runbooks change" is about the guides, and Q1 adds one sentence in `docs/runbooks/recordings.md`. One existing test, `test_int_copy_and_rollback_share_anonymous_pulls`, requires the word "independently" in *Roll back*. It has to change with the text, otherwise the project checks fail.
- Every change of `int` so far has set both apps to the same commit, so the rule describes what already happens.

## Out of scope

- The runtime and the console themselves, and the order when going forward.
- `docs/management-frontend.md`, which already has the warning.
- The older orders in `docs/runbooks/configuration.md` for going back past schema 2.2.0 and 2.3.0, and in `docs/runbooks/scaling.md` for going back past feature 008.
