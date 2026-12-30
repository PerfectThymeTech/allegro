# Tasks: A release adds its version to the published images

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root, after
`uv run --project code/tools --locked python code/tools/scripts/ci.py prepare` once. Record
observed results in the ledger, not here. `<pytest>` is
`uv run --directory code/tools --no-sync python -m pytest -q tests/test_verify_published_images.py`,
`<check>` is `uv run --project code/tools --locked python code/tools/scripts/ci.py check`, and
`<lint>` is `go run github.com/rhysd/actionlint/cmd/actionlint@<revision> .github/workflows/images.yml`
with the revision `ACTIONLINT_REF` from `.github/workflows/ci.yml`.

## Phase 1: User Story 1 - Release a published commit (Priority: P1)

**Goal**: A release adds only its version, to the digest that `main` published.

**Independent test**: Run the release check against a fake registry in every state, and list the
workflow steps that run for a release and for other runs.

- [X] T001 [US1] Reproduce `specs/098-fix-image-publish-path/spec.md#FR-002` with `code/tools/tests/test_verify_published_images.py::test_a_release_of_a_published_commit_only_adds_its_version`; expected failure: a release still runs the check for a free commit tag and the build; fix task T003
  The test reads `.github/workflows/images.yml` and lists the steps that run, from their `if` conditions. It covers a release with a missing version, a release with nothing to add, and a run that is no release, as in the table in step 3 of the plan.
  Check: `<pytest> -k only_adds_its_version` fails for this reason, and the other tests pass.
- [X] T002 [US1] Add `release-check` and `--source` to `code/tools/scripts/verify_published_images.py`, steps 1 and 2 of the plan (FR-001 to FR-004, FR-006)
  Tests first, in `code/tools/tests/test_verify_published_images.py`, as one table with a fake registry for both images: every row of the states in `data-model.md`, a missing commit for one and for both images with the exact sentence, and 401, 403, 500, a network error and an invalid digest as unclear answers. The fake registry fails on any request that writes. For `digest`: equal tags, different tags, and no `--source` as today. The arguments and outputs follow `data-model.md` `Release.version`, `data-model.md` `Release.source`, `data-model.md` `ReleaseCheck.digest` and `data-model.md` `ReleaseCheck.missing`.
  Check: `<pytest>` passes except for the T001 test. `<pytest>` with `tests/test_copy_int_images.py` instead of its file passes too, because `copy_int_images.py` uses `digest`. `<check>` passes.
- [X] T003 [US1] Fix `specs/098-fix-image-publish-path/spec.md#FR-002` in `.github/workflows/images.yml`, step 3 of the plan (FR-001, FR-004, FR-007, FR-009); rerun `code/tools/tests/test_verify_published_images.py::test_a_release_of_a_published_commit_only_adds_its_version`
  First extend the tests: the scan comes before the version is added and uses the same command for all runs, the new steps get their values through `env`, and permissions and sign-in are unchanged. `version` and `missing` follow `data-model.md` `Release.version` and `data-model.md` `ReleaseCheck.missing`. In the same commit, describe the release and what to do for each failure in `docs/runbooks/image-publishing.md`, say there that a release tag is never moved, and in step 2 of `docs/runbooks/environment-bring-up.md` correct the sentences about `v*` tags and about the first run, which can't be run again because its tags exist (FR-008).
  Check: the T001 command passes, then `<pytest>`, `<check>` and `<lint>`. Run the new shell lines once against a local registry as in `quickstart.md`: both tags have the same digest. Log the result with `gates.py log`.

## Phase 2: User Story 2 - Overlapping runs (Priority: P2)

**Goal**: Two runs for the same commit never write at the same time.

**Independent test**: Read the concurrency group of the workflow.

- [X] T004 [US2] Group the runs by commit in `.github/workflows/images.yml`, step 4 of the plan (FR-005)
  Test first, in `code/tools/tests/test_verify_published_images.py`: the group uses `github.sha` and not `github.ref`, and `cancel-in-progress` is false. In "Tags and immutability" of `docs/runbooks/image-publishing.md`, replace the advice to prevent overlaps by hand with how runs wait, including a waiting run that a third one replaces (FR-008).
  Check: the new test fails before the change. Afterwards `<pytest>`, `<check>` and `<lint>` pass.

## Dependencies and execution order

T001 to T004, one after the other: they share the workflow, its tests and the guide. T001 to T003
are pushed close together, because the T001 test fails until T003. T003 already makes a release
possible. T004 closes the second gap.

## Phase 3: Convergence

- [X] T005 Run the step "Work out the immutable tags" of `.github/workflows/images.yml` in a test per SC-001 (partial)
  In `code/tools/tests/test_ci_policy.py`, next to the test that already runs a workflow step with Bash: a branch, a release tag, and tags that are no version, such as `v1.2` and `v1.2.3-rc.1`. The step's outputs `tags` and `version` are compared exactly. No change to the workflow.
  Check: the new test fails when the line that writes `version` is removed from the workflow, and passes with the unchanged workflow. `ci.py check` passes. Record the result with `gates.py log`.
