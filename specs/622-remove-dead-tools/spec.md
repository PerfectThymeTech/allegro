# Feature Specification: Remove tools that can only say "blocked", or are done

**Issue**: [#622](https://github.com/PerfectThymeTech/allegro/issues/622)

**Observed behavior**: Five scripts and one workflow do nothing useful any more. Three scripts
always end with "blocked" or "pending", one replays invented cases, and one did its only job. Their
tests run in every CI, and agents that search the repository read them. In the image guide, more
than half of the lines describe the finished copy and stand before the rollback instructions.

**Expected behavior**: The tools, their tests, the workflow and the guide text about them are gone.
The rollback guide works without them, with two plain `docker pull` lines.

```sdd-scope
{
  "repair": false,
  "expected": "The tools named in issue 622, their tests, the release workflow and the text about them are removed, the rollback guide stands on its own, and CI is green.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Maintainers and contributors read the guides that change. Both applications stay as they are."},
    "intentChanged": {"value": "yes", "fact": "Earlier features asked for these tools: 001, 002, 098, 113 and 229. This issue retires them."},
    "interaction": {"value": "no", "fact": "No page or call changes."},
    "interface": {"value": "no", "fact": "No route, event, setting or deployment input changes. The removed commands have no caller besides their tests and release.yml."},
    "data": {"value": "no", "fact": "Nothing stored changes."},
    "access": {"value": "no", "fact": "No identity gains or loses a right. release.yml only had read access."},
    "security": {"value": "no", "fact": "The removed scripts guard nothing that runs. Image publishing, its checks and the deployment stay."},
    "privacy": {"value": "no", "fact": "No personal data is involved."},
    "breaking": {"value": "no", "fact": "The workflow was never started and the scripts end with exit code 2, replay invented cases or have done their job."},
    "destructive": {"value": "no", "fact": "Only files under version control are deleted; no image, package or stored data is touched."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores every file."}
  }
}
```

Acceptance scenarios: a rollback without the copy section, a search for the old names, and the docs check after the deletion.

**Feature Branch**: `copilot/remove-blocked-tools-and-tests` | **Created**: 2026-12-30 | **Status**: Draft

**Input**: "Remove about 5,000 lines of tools that can only say 'blocked', or are done"

**Visual decision:** No visual. Text is deleted, and one step of a list becomes shorter.

**Diagram decision: not required**

## Clarifications

### Session 2026-12-30

Answers to round 1 (`P622-1`) by @marvinbuss in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/636#issuecomment-8228192841):

- Q: How should the docs check treat links in finished specs that point to a file or section we
  delete? → A: In `specs/`, it no longer fails when a link to something outside `specs/` has lost its
  target. Links between specs and all links in `docs/` stay strict, and a test covers this. If it
  takes no more than a line or two, the check still prints such a link as a note. (Q1: A, FR-006)
- Q: Should `verify_release.py` and the recording in `check_environment.py` go, too? → A: Yes, both,
  with their tests. (Q2: A, FR-005)
- Q: Should the text about the later test with real devices and the real model go, too? → A: Yes, all
  of it. (Q3: A, FR-004)
- Q: Should the rollback guide say to sign out of `ghcr.io` first? → A: Yes, one line
  `docker logout ghcr.io` before the two pulls. (Q4: A, FR-003)

## What was checked

| Place | Finding |
| --- | --- |
| The five scripts, their five test files and `release.yml` | 5,226 lines in total |
| `docs/runbooks/image-publishing.md` | The copy section is 380 of 561 lines. *Roll back* already sends both apps to the same commit (#617), but its step 2 uses *Anonymous pulls* inside the copy section |
| `code/tools/tests/test_release.py` | 6 of its 9 test functions cover `verify_release.py`, which the issue doesn't name. That script always reports the release as blocked, too. Its local profile only runs the test suites that `ci.py test` runs |
| `code/tools/scripts/check_environment.py` | Records extra details that only `rollout_report.py` reads |
| `docs/development-setup.md` | About 200 lines describe `verify_multimodal.py` and its private input file. The limits for the later device test also stand in the clarifications of `specs/002-multimodal-agent-management/spec.md` |
| Links to deleted files and sections | The docs check fails on five links in `specs/113-fix-int-copy-runbook` and one in `specs/192-azure-synthetic-evaluation`. A pull request may not edit another feature's directory. Two acceptance records and several guides also need a change |
| `test_verify_multimodal.py`, first test | Starts four tests of the two apps that their own suites already run, so nothing is lost |

## User Scenarios & Testing

### User Story 1 - Roll back without the copy section (Priority: P1)

The maintainer who rolls back `int` finds every step in *Roll back*.

**Why this priority**: This is the only text about the tools that someone still needs.

**Independent Test**: Follow *Roll back* from top to bottom without opening another section for the pulls.

**Acceptance Scenarios**:

1. **Given** the images of the last good deployment, **When** the maintainer reaches step 2,
   **Then** two `docker pull` lines, one for each app, are right there, and the step says to compare
   the digests and to stop if a pull fails.
2. **Given** a target that exists only under the old path, **When** the maintainer selects it,
   **Then** the guide still says where to take the reference from.

### User Story 2 - Search and CI without dead tools (Priority: P1)

A contributor or an agent finds only tools that do something, and CI no longer tests the others.

**Why this priority**: This is the reason for the issue.

**Independent Test**: Search for the names of the removed files and run CI.

**Acceptance Scenarios**:

1. **Given** the finished change, **When** someone searches for the names, **Then** only `specs/`
   and old acceptance records contain them.
2. **Given** the finished change, **When** CI runs, **Then** it is green, including the docs check,
   and no file in another feature's directory has changed. The log names the six links in specs 113
   and 192 that lost their target.
3. **Given** a tool that stays, **When** its tests run, **Then** everything it still does is tested as before.

### Edge Cases

- A test file for a removed tool also covers something that stays: that test moves.
- A shared test file (`test_static_checks.py`) mixes tests of the copy with others: only those of
  the copy go. The rollback test from #617 stays.
- The tests of a removed tool are the only ones that run a branch of a tool that stays: a test of
  that branch is kept or added.
- A new spec contains a mistyped link to a guide: the check doesn't fail, but prints it.
- A guide links to a removed section: the link goes, or points to where the fact now stands.

## Requirements

- **FR-001**: `release_checks.py`, `verify_multimodal.py`, `qualify_environment.py`,
  `rollout_report.py`, `copy_int_images.py`, their tests and `.github/workflows/release.yml` MUST be deleted.
- **FR-002**: The section *One-time copy of the int tags* MUST be deleted from
  `docs/runbooks/image-publishing.md`. One sentence MUST still say that the pinned tag was copied once.
- **FR-003**: Step 2 of *Roll back* MUST contain two plain `docker pull` lines and need no other
  section for them. One line `docker logout ghcr.io` MUST stand before them, with the reason: `int`
  pulls without a sign-in. The step MUST keep comparing the digests and stopping on a failed pull.
- **FR-004**: The guides in `docs/` MUST no longer describe or link the removed tools. Old acceptance
  records keep their text; only a link that would break becomes plain text.
  In `docs/development-setup.md`, everything from *Device and Endurance Scope Validation* to the end
  of *Concrete Azure Deployment Metadata Probe* MUST go.
- **FR-005**: `verify_release.py` and its tests MUST be deleted. The recording that only
  `rollout_report.py` reads MUST be removed from `check_environment.py`; what that tool checks,
  prints and returns MUST stay the same.
- **FR-006**: The docs check MUST pass without a change in another feature's directory.
  For a document in `specs/`, a link whose target is inside the repository but outside `specs/` MUST
  NOT fail the check when the file or heading is gone; the check MUST print the document and the link
  as a note instead. Every other broken link MUST still fail it: in `docs/`, the README and
  `code/contracts/`, from one spec to another, and to a place outside the repository.
- **FR-007**: Every behavior of a tool that stays MUST keep its test.
- **FR-008**: `management_profile.py`, `ci.py` and the publishing of images MUST NOT change.

## Success Criteria

- **SC-001**: A search for the names of the removed files finds only `specs/` and `docs/acceptance/`.
  `release.yml` counts as the workflow's path, `.github/workflows/release.yml`.
- **SC-002**: The repository has at least 5,000 fewer lines, not counting this feature's directory.
- **SC-003**: CI is green for the finished change.
- **SC-004**: A maintainer can do the rollback check of both images with the commands in *Roll back* alone.

## Assumptions

- "Correct the rollback guide first" is done: #617 is merged, and #102 is, too.
- Deleting `release.yml` is what this issue is about, so it doesn't need a pull request of its own
  (`docs/process.md`, *Working in parallel*).
- The GitHub environment `release-review` is used only by `release.yml`. Only a maintainer can
  delete it, in the repository settings; nothing depends on that.
- The unfinished tasks in `specs/001` and `specs/002` that name these tools stay as history.
