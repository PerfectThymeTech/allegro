# Image publishing

Both applications run from public images in GitHub's container registry. This guide covers tags, immutability,
the scans, making the packages public, rolling back and the retention rule.

| Image | Source | Address |
|-------|--------|---------|
| Runtime | `code/backend/Dockerfile` | `ghcr.io/perfectthymetech/allegro/runtime` |
| Management | `code/management/Dockerfile` | `ghcr.io/perfectthymetech/allegro/management` |

The packages belong to the `PerfectThymeTech` organization, which owns the repository. Before the repository
moved there, the images were published under the former owner's `marvinbuss` account (the old path).
The workflow token of a repository can only write packages its own organization owns, so publishing to the old path
failed after the move (feature 098). Tags published under the old path stay there unchanged; the tag that int
pinned until 2026-12-28 was copied once to the new path. The `images`
workflow sets the package path itself and is guarded by the repository ID (see
[Renaming the repository](terraform-delivery.md#renaming-the-repository)).

Nothing environment-specific is built into an image. Environments differ only in the settings the deployment
gives the containers (see [Application live mode](application-live-mode.md)).

## Tags and immutability

Every published image has the immutable tag `sha-<40 hex>` (the commit) and, for a release tag `v<major>.<minor>.<patch>`,
the tag `v<semver>`. A tag is published once and never overwritten. Before building, the workflow checks that
the tag is free with `verify_published_images.py --operation tag-free`; an existing tag stops the run.
A release adds its version to the image that `main` published, so both tags have the same digest.
Never move a release tag to another commit: publish a new version instead.

Runs for the same commit wait for each other, so two of them never write the same tag. A release that you push
while `main` still publishes the commit waits for it. Only one run can wait: if a third run for the same commit
starts, it replaces the waiting one, which GitHub shows as canceled. Run the canceled one again. A run that has
started is never canceled, and runs for different commits don't affect each other.

## The workflow

The [images workflow](../../.github/workflows/images.yml) runs on a push to `main`, on a `v*` tag and manually.
A tag `v<major>.<minor>.<patch>` is a [release](#release-a-version). In every other run, for each image it:

1. checks that the tags are free;
2. builds the image from the repository's Dockerfile;
3. scans the built image with the digest-pinned Trivy for secrets and HIGH or CRITICAL vulnerabilities; a
   finding stops the run before anything is published;
4. signs in to the registry with the workflow token (`packages: write`, nothing else) and pushes the tags;
5. proves the image can be pulled **without credentials** with `--operation anonymous-pull`;
6. prints the digest of every tag in the job summary (`--operation digest`).

All actions are pinned by commit. The workflow has no delete or prune step.

## Release a version

Push the tag `v<major>.<minor>.<patch>` on a commit of `main` whose images are published. The release builds
nothing. For each image it:

1. looks up both images with `--operation release-check` and stops before writing if one of them can't get the
   version;
2. pulls the published image by its digest and scans it with the same rules as above;
3. adds the version to that digest;
4. repeats the anonymous pull and the digest report for both tags, and fails if their digests differ.

An image that already has the version with the right digest stays as it is, without a new scan. So a release
can be run again at any time.

| A release fails with | What to do |
|----------------------|------------|
| `published_image_commit_missing` | Publish the commit from `main` first, then run the release again |
| `published_image_tag_exists` | The version belongs to another image. Leave it and release a new version |
| `published_image_lookup_failed` | The registry gave no clear answer. Run the release again |
| A finding of the scan | Fix it on `main` and release that commit as a new version |
| Any other error, or only one image has the version | Run the release again: it adds only what is missing |
| `published_image_digest_mismatch` | Don't deploy the version. Find out who changed a tag, then release a new version |

## First publication

The first run creates both packages private and pushes its `sha-<commit>` tags; the anonymous pull checks fail
as expected. Open each package's settings in GitHub and make both public. Publish a **new** `main` commit and
confirm both jobs pass their anonymous checks and report their digests. Do not rerun
the bootstrap SHA: it fails with `published_image_tag_exists`; never overwrite its tags. Making a package public
exposes the image content, so only the scanned application images belong here and the owner approves the decision
once (see [Security](../security.md)).

## Use a tag in an environment

Copy the `sha-<40 hex>` tag of each image into `app_environment.container_apps` in the environment's
`<env>.tfvars.json`, validate the files, and run `terraform-app-environment`. A digest may be used instead of a
tag. [Verify the deployment](#verify-the-deployment) after the apply.

## Verify the deployment

After the apply, find **Environment check** in the deployment job summary. Require both checks to pass:

- `revisions-healthy` checks the health of each app's latest revision.
- `images-running` compares the full image reference (registry, repository and tag or digest) in the reviewed
  `<env>.tfvars.json` with the app template and every revision receiving traffic. Each app must have at least
  one serving revision, and every serving revision must be active and healthy.

For runtime and management, copy each serving revision's name and full image reference from the passing
`images-running` result's `detail` field into the deployment record. If traffic is split, record each
revision even when the references are identical.

If any check fails, do not declare the deployment complete. Investigate the reported app and reason or
[roll back](#roll-back) if needed.

## One-time follow-up: historical traffic weights

**Pending — owner: deployment maintainer.** Both stable `Single` apps reported integer `100` for the
serving revision. Neither returned historical revisions, so their weights are unverified, not zero.
This is separate from routine image verification. Do not deploy, create a revision or change traffic
for this check.

1. After the next regular authorized deployment stabilizes, identify serving and historical revisions
   from the app's traffic routing and deployment record, independently of revision age and weight.
2. Read every page of the unfiltered `2024-03-01` revision list. Check `properties.trafficWeight`
   for a positive integer on the serving revision and explicit integer `0` on **each** historical
   revision. Record only field presence and values by role, without identifiers, raw responses,
   settings or credentials.
3. If no history is available, leave this pending until a regular deployment provides it. If roles
   or pages are inconclusive, keep it open. For missing or contradictory weights, investigate,
   revise and retest. Never interpret a missing field as zero.

## Roll back

Both apps always go back to the same commit, in one deployment. The console always sends `requestStatus`, and an
older runtime answers it with `settings_not_supported`, so every voice test in Test Lab is refused.

The int deployment maintainer owns the rollback. Use the configuration from the last known-good int deployment
to identify the image for each app; do not assume that a tag exists in both namespaces.

**Limit for the management app:** Once the evaluation setting (`CALLER_EVALUATION_STORAGE`) has been switched on
in an environment ([#273](https://github.com/PerfectThymeTech/allegro/issues/273)), only go back to a management
image that has the [check of socket events](../security.md#malformed-socket-events). An older image can write
pieces of a file that someone is importing to the log, even if the setting is off again. To see whether an image
has the check, search `code/management/management_app/reflex_security.py` for `reflex_event_refused` in the commit
that the image was built from. Until the setting has been switched on once, every earlier image is safe.

While the setting is on, also don't go back to a management image from before
[#480](https://github.com/PerfectThymeTech/allegro/issues/480). It can't read the marked counter of the runs, so it
shows runs but can't start one. If you have to, [switch evaluation off](evaluation.md#switch-it-off) first.

Before you go back to a management image without the
[calls of voice callers in runs](https://github.com/PerfectThymeTech/allegro/issues/513), cancel a run that has
calls on the **Quality** page or let it end. Only its owner can cancel a run on a draft. The old image can't
read a run with calls, so an unfinished one stops every new run. If the newest run of a draft or of the live
version has calls, **Quality** also says there that the storage can't be reached, until the newer image is back
or another version is live. Nothing is lost.

Before you go back to images without the [recorded calls of simulated
callers](https://github.com/PerfectThymeTech/allegro/issues/549), end or cancel recorded calls and runs. The
old console can't read calls and runs that were started
with **Record the calls**, until the newer image is back. Never edit or delete these records. Often it is
enough to switch recording off: the choice disappears, and existing recordings still play and expire.

A management image from before the [Speech and tone
judge](https://github.com/PerfectThymeTech/allegro/issues/373) can't read a stored judge of this type. Once
someone has added one, [switch evaluation off](evaluation.md#switch-it-off) before you go back to such an
image. If the [release gate](platform.md#release-gate-of-the-console) is on, switch it off in the same change,
because the console doesn't start with the gate and without evaluation. Archiving the judge isn't enough,
because its versions stay stored.

1. Select both images of that commit, each with its complete reference (repository and tag or digest):
   - **If the target is available under the new path**, select the app's organization repository from the address
     table above and the target tag or digest. Select that repository even if an earlier rollback left the app
     on the old path. This also works for the tag that int pinned before the move, because it
     was copied.
   - **If the target is available only under the old path**, take its repository and tag or digest together
     from the known-good deployment's version of `int.tfvars.json`.
2. Before proposing the rollback, pull both images from step 1 without a sign-in, as `int` does.
   Replace both names with the complete references:

   ```sh
   docker logout ghcr.io
   docker pull RUNTIME_REFERENCE
   docker pull MANAGEMENT_REFERENCE
   ```

   Compare each `Digest:` with the deployment record where available. Stop if a pull fails or a
   recorded digest differs. Use those verified references in the reviewed rollback
   change to `code/infra/environments/int/int.tfvars.json`. Keep an app's current repository only if it matches
   the verified reference. Do not revert the publishing workflow, republish old tags, or change either package.
   The published-image verifier intentionally rejects the old path, so use the credential-free pull for those
   references rather than changing the verifier.
3. Run the [protected Terraform app-environment deployment](terraform-delivery.md#what-a-run-does) from `main`.
   Confirm the plan selects the intended image for each app before approving. After the apply,
   [verify the deployment](#verify-the-deployment) against the selected rollback references.

## Retention

Published tags are never deleted or overwritten, and the workflow has no step that deletes or prunes package
versions. A test enforces that no such step exists. If storage or a vulnerable old image becomes a concern,
supersede it with a new tag; removal is a manual maintainer decision outside this workflow.
