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
failed after the move (feature 098). Tags published under the old path stay there unchanged; the tag that int pins
is copied once to the new path (see [One-time copy of the int tags](#one-time-copy-of-the-int-tags)). The `images`
workflow sets the package path itself and is guarded by the repository ID (see
[Renaming the repository](terraform-delivery.md#renaming-the-repository)).

Nothing environment-specific is built into an image. Environments differ only in the settings the deployment
gives the containers (see [Application live mode](application-live-mode.md)).

## Tags and immutability

Every published image has the immutable tag `sha-<40 hex>` (the commit) and, for a release tag `v<major>.<minor>.<patch>`,
the tag `v<semver>`. A tag is published once and never overwritten. Before building, the workflow checks that
the tag is free with `verify_published_images.py --operation tag-free`; an existing tag stops the run.
Operators must prevent overlapping publishers for the same tag: the check and push are not atomic, and `main`
and release runs can overlap. Publishing an already-published commit as a release and coordinating overlapping
runs are tracked in [#102](https://github.com/PerfectThymeTech/allegro/issues/102).

## The workflow

The [images workflow](../../.github/workflows/images.yml) runs on a push to `main`, on a `v*` tag and manually.
For each image it:

1. checks that the tags are free;
2. builds the image from the repository's Dockerfile;
3. scans the built image with the digest-pinned Trivy for secrets and HIGH or CRITICAL vulnerabilities; a
   finding stops the run before anything is published;
4. signs in to the registry with the workflow token (`packages: write`, nothing else) and pushes the tags;
5. proves the image can be pulled **without credentials** with `--operation anonymous-pull`;
6. prints the digest of every tag in the job summary (`--operation digest`).

All actions are pinned by commit. The workflow has no delete or prune step.

## First publication

The first run creates both packages private and pushes its `sha-<commit>` tags; the anonymous pull checks fail
as expected. Open each package's settings in GitHub and make both public. Publish a **new** `main` commit and
confirm both jobs pass their anonymous checks and report their digests before copying the int tags. Do not rerun
the bootstrap SHA: it fails with `published_image_tag_exists`; never overwrite its tags. Making a package public
exposes the image content, so only the scanned application images belong here and the owner approves the decision
once (see [Security](../security.md)).

## One-time copy of the int tags

int pins a tag (`sha-3d585e3ad303d7553d425da22de721312fb3670e`) that was published before the move, so it exists
only under the old path. A maintainer copies it once to the new path, with the same digest. Until the copy is done,
**do not deploy int**. The tag stays the same, but the repository changes. Verify that both images can be
pulled from the new path before deploying.

- **Owner and rights**: a maintainer with read access to the old `ghcr.io/marvinbuss/caller-ai` images and
  write access to both new packages.
- **Preconditions**: both new packages are public and a new-main-commit publication has passed both anonymous
  checks and reported both digests (see [First publication](#first-publication)). Ensure exclusive control of
  both pinned destination tags throughout the copy and stop other publishers of these tags. Stop the copy if
  exclusivity cannot be ensured: GHCR does not provide an atomic create-if-absent operation.
- **Inputs**: the script fixes the two image names and the historical int tag above; confirm they match the
  reviewed `code/infra/environments/int/int.tfvars.json`. Run from the repository root with Docker Buildx and
  the locked tools environment available.

1. Sign Docker in to GHCR using your own short-lived registry credentials and an ephemeral, memory-backed Docker
   configuration or credential helper; do not save credentials in the repository or on disk. Sign out and discard
   the ephemeral configuration after the operation.
2. Preview first; this performs lookups and prints source digests, destination references and planned copy/skip
   actions but makes no changes:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/copy_int_images.py
   ```

3. If both preflights succeed, add `--apply` to run the copy:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/copy_int_images.py --apply
   ```

   The script copies missing tags by source digest without wrapping single manifests in a new index. It skips
   matching tags, checks both destination digests and performs anonymous registry checks. Record its verified
   references and digests. A conflict or inconclusive lookup stops preflight without writing either image.
   If a copy or verification fails partway, do not deploy: investigate access, availability or the conflicting
   tag, then preview and rerun. Matching tags are skipped; never overwrite a conflicting tag.
4. In a clean Docker session with no registry credentials and no cached image layers, pull **both** exact
   references from `int.tfvars.json` and compare the reported digests to the script's verified source digests.
   Only deploy int after both match. After deploying, [verify and record every served reference](#verify-the-deployment).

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

The int deployment maintainer owns the rollback. Use the configuration from the last known-good int deployment
to identify the image for each app; do not assume that a tag exists in both namespaces.

1. Select the complete image reference (repository and tag or digest) independently for each app:
   - **If the target is available under the new path**, select the app's organization repository from the address
     table above and the target tag or digest. Select that repository even if an earlier rollback left the app
     on the old path. This also works for the migrated int pin after the one-time copy has been verified.
   - **If the target is available only under the old path**, take its repository and tag or digest together
     from the known-good deployment's version of `int.tfvars.json`.
2. Before proposing the rollback, pull both complete selected references from a Docker session with no registry
   credentials and check their digests against the deployment record where available.
   Stop if a pull fails or a recorded digest differs. Use those verified references in the reviewed rollback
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
