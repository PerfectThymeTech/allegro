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
**do not deploy int**. Because the tag stays the same, `images-running` can pass even if the new image fails to
pull and the previous revision is still serving.

- **Owner**: an organization member with write access to both packages.
- **Preconditions**: the first **Publish Images** run under the new path succeeded, and both packages are public
  (see [First publication](#first-publication)).

Steps, for each image (`runtime` and `management`) and the tag in `code/infra/environments/int/int.tfvars.json`:

1. Sign in with your own short-lived credentials. Never store them in the repository:

   ```bash
   gh auth refresh --scopes write:packages
   gh auth token | docker login ghcr.io --username <your-login> --password-stdin
   ```

2. Copy the manifest by reference. Nothing is rebuilt, so the digest stays the same:

   ```bash
   docker buildx imagetools create \
     --tag ghcr.io/perfectthymetech/allegro/<image>:<tag> \
     ghcr.io/marvinbuss/caller-ai/<image>:<tag>
   ```

3. Verify that both references show the same digest:

   ```bash
   docker buildx imagetools inspect ghcr.io/marvinbuss/caller-ai/<image>:<tag>
   docker buildx imagetools inspect ghcr.io/perfectthymetech/allegro/<image>:<tag>
   ```

4. Sign out (`docker logout ghcr.io`). Verify the new reference with the anonymous manifest and digest checks:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/verify_published_images.py --operation anonymous-pull --image ghcr.io/perfectthymetech/allegro/<image> --tag <tag>
   uv run --project code/tools --locked python code/tools/scripts/verify_published_images.py --operation digest --image ghcr.io/perfectthymetech/allegro/<image> --tag <tag>
   ```

5. In a clean Docker session with no registry credentials and no cached image layers, pull the exact new
   reference from `int.tfvars.json`. Substitute the image and tag in the command below. Check that the digest
   reported by the pull matches the old reference's digest from step 3:

   ```bash
   docker pull ghcr.io/perfectthymetech/allegro/<image>:<tag>
   ```

Only deploy int once **both** images pass all checks, including the credential-free pulls and digest comparisons.
After deploying, [verify the deployment](#verify-the-deployment) before declaring the cutover complete.

The copy adds a tag that did not exist under the new path and changes nothing under the old path. Tags stay
immutable: the copy is never repeated for a tag that already exists under the new path.

## Use a tag in an environment

Copy the `sha-<40 hex>` tag of each image into `app_environment.container_apps` in the environment's
`<env>.tfvars.json`, validate the files, and run `terraform-app-environment`. A digest may be used instead of a
tag. [Verify the deployment](#verify-the-deployment) after the apply.

## Verify the deployment

Require both `revisions-healthy` and `images-running` to pass. `revisions-healthy` checks the health of each app's
latest revision; `images-running` checks only the tag or digest suffix in the app template, not the repository or
which revision is serving. For both runtime and management, open the Container App's revisions in Azure and
confirm that the latest revision is active and healthy and that its container uses the full image reference
(repository plus tag or digest) from the reviewed environment file. Record the full reference of each serving
revision. If any check fails, do not declare the
deployment complete; investigate the revision failure or [roll back](#roll-back) if needed.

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
