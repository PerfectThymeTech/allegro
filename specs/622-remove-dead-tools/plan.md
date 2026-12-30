# Implementation Plan: Remove tools that can only say "blocked", or are done

**Branch**: `copilot/remove-blocked-tools-and-tests` | **Date**: 2026-12-30 | **Spec**: [#622](spec.md)

## Summary

Six scripts, their five test files and one workflow are deleted, together with the text about them and
the recording that only one of them reads. Before that, the docs check learns to accept links in specs
that lost their target, and the rollback guide gets its two pull lines. See [decisions](research.md),
[data](data-model.md) and [how to verify](quickstart.md).

Rationale: Deleting is the smallest change that ends the upkeep, and version control keeps the old tools. The docs check comes first, because the later steps break links in finished specs. Keeping the tools without their tests was rejected, because agents would still find and read them.

Checks: Each step runs `ci.py check` (Ruff, mypy, module and repository checks), the docs check `verify_docs.py`, which `ci.py check` doesn't include, and the pytest files it touches. `Project checks` runs the complete suite in CI. The quickstart searches for the old names and counts the lines.

Evidence: {"track":"standard","reason":"intentChanged","required":["spec","ledger","scope","expected outcome","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","tasks","current scope"]}

## Technical Context

Python 3.14 tools in `code/tools` with pytest, Ruff and mypy; Markdown guides; one GitHub Actions
workflow. No dependency, lock, hosting, storage or application code changes.

## Constitution Check

Before design: no violation.

- Principle III: the guides change together with the tools.
- Principle IX: the docs check and the rollback step get a test that fails first. No behavior that
  stays loses its test ([research](research.md#1-which-behavior-only-the-removed-tests-protect)).
- Principle XIII: no other feature's directory changes. `.github/workflows/release.yml` is a shared
  asset. Its deletion is what this issue is about, which `docs/process.md`, *Working in parallel*,
  allows. The approval question says so.

After design: no violation, for the same reasons.

## Steps

Line numbers are those of `2a888961`. Each step is one commit and leaves the checks green.

### 1. Docs check (FR-006)

`validate_documents` in `code/tools/scripts/verify_docs.py`, lines 480 to 492: a missing file and a
missing heading keep their reasons. If the document is under `specs/` and the target is inside the
repository but outside `specs/`, the check prints the
[note](data-model.md#note-of-the-docs-check) and goes on; otherwise it raises as today. A target that
can't be read still raises. The note takes two lines, one that builds it and one that prints it. If it
needs more after formatting, it is left out, as the answer to Q1 says. The description at the top of the
file gets one sentence about this.

Tests in `code/tools/tests/test_verify_docs.py`, in one table:

| Document | Target | Result |
| --- | --- | --- |
| Spec | Missing file or missing heading outside `specs/` | Passes, prints document and link |
| Spec | Missing file or missing heading in a spec | Fails |
| Spec | Outside the repository | Fails |
| Guide | Missing file or missing heading | Fails |

### 2. Rollback guide and copy tool (FR-001, FR-002, FR-003, FR-004)

`docs/runbooks/image-publishing.md`:

- Lines 14 to 16: "was copied once to the new path" stays, the link behind it goes.
- *First publication*, line 77: the sentence ends after "report their digests".
- Lines 82 to 461, *One-time copy of the int tags*, go.
- *Roll back*, step 1, line 543: "This also works for the tag that int pinned before the move, because
  it was copied."
- *Roll back*, step 2, up to "differs.", becomes:

  > 2. Before proposing the rollback, pull both images from step 1 without a sign-in, as `int` does.
  >    Replace both names with the complete references:
  >
  >    ```sh
  >    docker logout ghcr.io
  >    docker pull RUNTIME_REFERENCE
  >    docker pull MANAGEMENT_REFERENCE
  >    ```
  >
  >    Compare each `Digest:` with the deployment record where available. Stop if a pull fails or a
  >    recorded digest differs.

  The rest of the step stays.

`docs/runbooks/terraform-delivery.md`: row 165 goes. `copy_int_images.py` and its tests go.

`code/tools/tests/test_static_checks.py`: the tests, fixtures and constants of the copy (lines 778 to
1122 and 1159 to 1229) go, and so do imports without a use. A new test replaces
`test_int_copy_and_rollback_share_anonymous_pulls`: step 2 has the sign-out, then exactly two pulls,
the digest comparison and the stop. `test_rollback_returns_both_apps_to_one_commit` stays unchanged.

### 3. Rollout report and recording (FR-001, FR-004, FR-005, FR-007)

- First the new test in `test_check_environment.py`: a failing revision without an image in the list
  keeps its listed reason when the read by name gives another one. It passes before and after,
  because it protects what exists.
- `rollout_report.py`, its tests and *Offline rollout report for `int`* in `docs/environments.md`
  (lines 200 to 241) go.
- `check_environment.py` loses the [recording](data-model.md#recording-in-check_environmentpy), and
  `test_check_environment.py` loses `compare_rollout_capture` and the four `test_rollout_capture_*` tests.

### 4. Release tools (FR-001, FR-004, FR-005)

- `release_checks.py`, `verify_release.py`, `test_release.py` and `.github/workflows/release.yml` go.
- `docs/development-setup.md`, *Current Verification Profiles* (lines 267 to 278): the commands and
  their old results go. "See release gates and runbooks. Default apps still keep business/live routes
  disabled." and the paragraphs after it stay. In lines 60 and 61, the sentence "The earlier profiles
  below retain ..." goes, because those profiles are deleted.
- `code/management/tests/integration/test_configuration_persistence.py`, lines 56 and 57: `runner` and
  `runnerImplementedBy` go.

### 5. Multimodal and environment qualification (FR-001, FR-004)

- `verify_multimodal.py`, `qualify_environment.py` and their tests go.
- `docs/development-setup.md`, lines 63 to 264, go: from *Device and Endurance Scope Validation* to the
  end of *Concrete Azure Deployment Metadata Probe*.
- `docs/configuration-guide.md`, lines 447 to 460, go.
- `docs/runbooks/monitoring.md`, lines 23 to 25: the link to the device and endurance section goes. The
  links to configuration recovery and published-test cleanup stay.
- Links that would break become plain text: `docs/acceptance/live-environment.md:10`, and in
  `docs/acceptance/multimodal-agent-management.md` lines 217 and 220 and the five uses of
  `[qualifier]`, whose definition in line 689 goes.

### 6. Final check (SC-001 to SC-004)

Follow the [quickstart](quickstart.md).

## Project Structure

Only files in `code/tools/`, `docs/`, `code/management/tests/` and `.github/workflows/release.yml`
change. `management_profile.py`, `ci.py`, `verify_published_images.py` and
`.github/workflows/images.yml` stay as they are (FR-008).
