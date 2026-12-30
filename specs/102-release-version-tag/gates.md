---
feature: 102-release-version-tag
issue: 102
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 2
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: in-progress
converge_passes: 1
converge_gap_passes: 1
updated: 2026-12-30
---

# Gate ledger: 102-release-version-tag

This file records the human-gated loops for this feature. Agents update the
front matter with `.specify/extensions/agentic/scripts/python/gates.py`, and
the `SDD gates` CI check reads it before merge. Mark a gate as passed only
after its requirements are met. *Who decided* in `REVIEW.md` says what counts
as a person's answer or approval.

| Key | Meaning |
| --- | --- |
| `awaiting` | Who must act next: `human` (open questions), `agent`, or `none` |
| `clarify` | `passed` only when a fresh clarify scan finds **no** remaining questions |
| `analyze` | `passed` only when a fresh analyze pass reports **no** unresolved findings |
| `accepted_risks` | LOW/MEDIUM analyze findings that the human explicitly accepted (listed below) |
| `approval` | The human approved the plan and tasks for implementation |
| `converge` | `/speckit-converge` reported `Converged` |
| `converge_gap_passes` | Nonconverging passes since the last explicit answer to the converge gate, across sessions |

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-30 — specified from the restarted issue text; the answers in the closed pull request 196 are background, not decisions, because the issue text was replaced
- 2026-12-30 — clarify round 1: 3 questions asked as P102C1, waiting for answers
- 2026-12-30 — clarify round 1 answered by marvinbuss: Q1 A, Q2 A, Q3 A (https://github.com/PerfectThymeTech/allegro/pull/631#issuecomment-8220066928); a release tag is never moved, no new workflow or action, int keeps the commit tags
- 2026-12-30 — agent decision Q4: a run that a person starts by hand on a release tag is a release — the tag decides today as well, so this keeps the behavior
- 2026-12-30 — clarify passed: a fresh scan of the updated spec found no open question
- 2026-12-30 — clarify reopened while planning: FR-005 and FR-006 promised more than the issue asks and than two jobs can keep
- 2026-12-30 — agent decision Q5: an unclear registry answer stops only the job that gets it — a shared check job would add a stage to the workflow, and the issue already lets a new run complete a half release
- 2026-12-30 — agent decision Q6: a third run for the same commit replaces the waiting one — keeping all waiting runs needs an exception in the actionlint configuration, which is outside the limits of the issue
- 2026-12-30 — clarify passed again: a fresh scan of the corrected spec found no open question
- 2026-12-30 — plan created or updated
- 2026-12-30 — tasks created or updated
- 2026-12-30 — analyze pass 1: 2 findings, one MEDIUM and one LOW, both settled by the agent
- 2026-12-30 — agent decision Q7 (E1, MEDIUM): T002 also runs the tests of the copy script — that script uses the digest function that T002 changes
- 2026-12-30 — agent decision Q8 (C1, LOW): T003 also corrects the advice to run the first publication again — that run fails because its tags exist, and the image guide says so
- 2026-12-30 — analyze pass 2: no finding
- 2026-12-30 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-30 — approved for implementation by @marvinbuss: the design at 1b2367a with the agent decisions Q4 to Q8 (https://github.com/PerfectThymeTech/allegro/pull/631#issuecomment-8220463176); CI runs of drafts with open tasks are cancelled on purpose, Project checks is recorded as pending and not waited for, and the pull request stays a draft
- 2026-12-30 — scope compared before implementation: the issue text, the cited spec of issue 98 and the approved design at 1b2367a are unchanged, and the diff holds only the artifacts of this feature
- 2026-12-30 — reproduction {"requirement":"specs/098-fix-image-publish-path/spec.md#FR-002","test":"code/tools/tests/test_verify_published_images.py::test_a_release_of_a_published_commit_only_adds_its_version","revision":"snapshot:81b22f376550e4d6e8f0d91baf1ba93ee1095d35fdd9a170216755053c3992e5","expected":"Releasing a commit that main has published adds the version tag to both images with the digest they already have, and runs for the same commit never write at the same time.","actual":"A release still runs the check for a free commit tag and builds the image, and no step adds only the version.","result":"fail"}
- 2026-12-30 — T002: the new tests failed before the change and pass after it, together with the tests of the int copy script. The quick check passes up to its last step, the tools tests: 1755 passed and only the planned T001 test failed. It passes in full only after T003. Scope compared with the approved design and unchanged.
- 2026-12-30 — reproduction {"requirement":"specs/098-fix-image-publish-path/spec.md#FR-002","test":"code/tools/tests/test_verify_published_images.py::test_a_release_of_a_published_commit_only_adds_its_version","revision":"snapshot:19ad100ee9225fb2aec9537a2fb6f972ae5ef6b26735446630b0e85cb73fe70d","expected":"Releasing a commit that main has published adds the version tag to both images with the digest they already have, and runs for the same commit never write at the same time.","actual":"A release still runs the check for a free commit tag and builds the image, and no step adds only the version.","result":"fail"}
- 2026-12-30 — reproduction {"requirement":"specs/098-fix-image-publish-path/spec.md#FR-002","test":"code/tools/tests/test_verify_published_images.py::test_a_release_of_a_published_commit_only_adds_its_version","revision":"snapshot:24597268d2587ea54910880566c38d61cab856051f0431ec5501e6e91b2aa4d4","expected":"Releasing a commit that main has published adds the version tag to both images with the digest they already have, and runs for the same commit never write at the same time.","actual":"A release still runs the check for a free commit tag and builds the image, and no step adds only the version.","result":"fail"}
- 2026-12-30 — The tests of T003 and T004 are pushed first, in one commit, so that the failing and the passing run use the same test file. All three new workflow tests fail without the workflow change.
- 2026-12-30 — regression {"requirement":"specs/098-fix-image-publish-path/spec.md#FR-002","test":"code/tools/tests/test_verify_published_images.py::test_a_release_of_a_published_commit_only_adds_its_version","revision":"snapshot:975037ad0d9093bc4051927aeb81a9889dcf3134d17dfe0b0e404bb85391c6ee","expected":"Releasing a commit that main has published adds the version tag to both images with the digest they already have, and runs for the same commit never write at the same time.","actual":"Releasing a commit that main has published adds the version tag to both images with the digest they already have, and runs for the same commit never write at the same time.","result":"pass"}
- 2026-12-30 — T003: the T001 test passes, actionlint passes, and the quick check passes except for the planned test of T004, with 1757 tools tests passed. The shell lines that get the image and add the version ran against a local registry: both tags had the same digest. The read-only check also ran against the real registry: a published commit passed and the unpublished branch commit failed with the sentence of the spec. Scope compared with the approved design and unchanged.
- 2026-12-30 — regression {"requirement":"specs/098-fix-image-publish-path/spec.md#FR-002","test":"code/tools/tests/test_verify_published_images.py::test_a_release_of_a_published_commit_only_adds_its_version","revision":"snapshot:5bdf320be873041958c5e56338c58e90d8f450ac7b82062936525ad20d06240d","expected":"Releasing a commit that main has published adds the version tag to both images with the digest they already have, and runs for the same commit never write at the same time.","actual":"Releasing a commit that main has published adds the version tag to both images with the digest they already have, and runs for the same commit never write at the same time.","result":"pass"}
- 2026-12-30 — T004: the grouping test failed before the change and passes after it. All 51 tests of the file, actionlint and the complete quick check pass.
- 2026-12-30 — implementation complete. Final diff compared with the issue and the approved design: only the workflow, its check script, their tests, two guides and this directory changed. Scope unchanged.
- 2026-12-30 — converge pass 1, full, on commit f5a52510, all 45 keys compared: one gap, HIGH, for SC-001. No test runs the step that recognizes a release tag: with its version output removed, all 171 tests still passed and a release would behave as before the fix. Next: repair with the new task T005. The other keys have no gap. The check line of the workflow ran read-only against the real registry: the published commit passed, the unpublished one failed with the sentence of the spec.
- 2026-12-30 — scope compared before adding T005: it only adds a test that SC-001 already asks for, no approved text or behavior changes. The test goes to the file of the CI policy tests, because the pattern for running a workflow step is there. The test file of the recorded reproduction also stays as it is.
- 2026-12-30 — regression {"requirement":"specs/098-fix-image-publish-path/spec.md#FR-002","test":"code/tools/tests/test_verify_published_images.py::test_a_release_of_a_published_commit_only_adds_its_version","revision":"snapshot:146496a11d3710645d8aa2d117d6a1adc20ff970150b4898f525a6eb6ad91a44","expected":"Releasing a commit that main has published adds the version tag to both images with the digest they already have, and runs for the same commit never write at the same time.","actual":"Releasing a commit that main has published adds the version tag to both images with the digest they already have, and runs for the same commit never write at the same time.","result":"pass"}
- 2026-12-30 — T005: the new test fails in all five cases without the version output of the step and passes with the unchanged workflow. The complete quick check passes, with 1763 tools tests. Scope compared with the approved design and unchanged.
