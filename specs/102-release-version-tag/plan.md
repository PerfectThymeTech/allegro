# Implementation Plan: A release adds its version to the published images

**Branch**: `copilot/fix-release-version-tag-issue` | **Date**: 2026-12-30 | **Spec**: [#102](spec.md)

## Summary

A release no longer builds. It looks up the images that `main` published for the commit,
scans them and adds the version to the same digest. Runs are grouped by commit instead of by
branch or tag. All of it stays in the one job of `images.yml` and its check script. See
[decisions](research.md) and [data](data-model.md).

Rationale: A few conditions and new steps in the existing job close both gaps. The script already reads the registry, and `docker buildx imagetools create` already copies images by digest in this repository. No new workflow, action, permission, dependency or storage is needed.

Checks: The regression test fails without the fix, because a release still runs the check for a free commit tag, and passes with it. Each task adds its tests first. `ci.py check` runs the linters and repository checks. In CI, actionlint checks the workflow, and Project checks run the complete suite. See [quickstart](quickstart.md).

Evidence: {"track":"standard","reason":"intentChanged","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

A GitHub Actions workflow with Bash steps, and a Python script with httpx in `code/tools`,
tested with pytest and a fake registry. The runner brings Docker and Buildx. The images stay
in GitHub's container registry. No new language, framework or dependency.

## Design

1. **Check before a release (FR-002 to FR-004, FR-006)**,
   `code/tools/scripts/verify_published_images.py`: the new operation `release-check` gets
   the image, the version and, with the new argument `--source`, the tag `sha-<commit>`. It
   only reads. For **both** images it looks up the commit's tag and the version. Only the
   answer 404 means that a tag is missing. Every other answer than 200 with a valid digest
   fails with `published_image_lookup_failed`.

   | What it finds | Result |
   | --- | --- |
   | The commit's tag is missing for an image | Fails with `published_image_commit_missing` and this error in the run: "This commit has no published image yet for runtime: publish the commit from main first, then run the release again." It names each image that is missing |
   | An image has the version with another digest | Fails with `published_image_tag_exists` |
   | This image misses the version | Passes, `missing=true` |
   | This image has the version with the right digest | Passes, `missing=false` |

   It writes `digest` and `missing` to the outputs of the step.
2. **Same digest (FR-001)**, same script: `digest` also accepts `--source`. It then fails with
   `published_image_digest_mismatch` if the two tags have different digests. Without
   `--source` it works as today.
3. **Steps of the job (FR-001, FR-004, FR-007, FR-009)**, `.github/workflows/images.yml`.
   "Work out the immutable tags" also gives out `version`, which is empty if the run is no
   release.

   | Step | Other runs | Release |
   | --- | --- | --- |
   | Fail when a tag already exists | as today | skipped |
   | **New:** check the published images | skipped | `release-check` |
   | Build the image | as today | skipped |
   | **New:** get the published image | skipped | if the version is missing: pull by digest and give it the local name `sha-<commit>` |
   | Scan | as today | the same command, if the version is missing |
   | Sign in to the registry | as today | as today |
   | Publish the immutable tags | as today | skipped |
   | **New:** add the version | skipped | if the version is missing: `docker buildx imagetools create --prefer-index=false` from the digest |
   | Pull without credentials, digest report | as today | as today, for both tags. The report passes `--source` in every run |

   A failed step ends the job, so a finding of the scan stops the version for this image.
4. **Overlapping runs (FR-005)**, `images.yml`: the concurrency group becomes `images-` and
   `github.sha`. `cancel-in-progress: false` stays. As a result, runs of `main` for different
   commits no longer wait for or replace each other either.
5. **Documentation (FR-008)**: "Tags and immutability", "The workflow" and "First publication"
   in `docs/runbooks/image-publishing.md`, with what to do for each failure of a release, and
   the sentences about `v*` tags and about rerunning the first publication in
   `docs/runbooks/environment-bring-up.md`.

**Known limit**: the two images have separate jobs. Each looks at both images, so a missing
commit or another digest stops both. If the registry fails for only one job, or the scan stops
only one image, the other image can still get the version.

**Undo**: revert the pull request. Published tags stay as they are.

## Constitution Check

Before design: no violation. After design: no violation.

- The scan, sign-in, permissions and pinned versions stay. The version comes from a strict
  pattern, and the new steps get values through the environment, not in the script text (II, XV).
- A tag is never overwritten: the check comes before every write, and runs for the same commit
  don't overlap (XV).
- The failing test comes first (IX), and the guides change with the workflow (III).
- `.github/` changes here because this workflow is what the feature is about
  (`docs/process.md`, *Working in parallel*). No other shared asset and no directory of another
  feature changes (XIII).
- No new service, store or workflow (XVI). A person approves before any code is written.

## Project Structure

Changed: `.github/workflows/images.yml`, `code/tools/scripts/verify_published_images.py`,
`code/tools/tests/test_verify_published_images.py` and the two guides. No new file outside
this directory.
