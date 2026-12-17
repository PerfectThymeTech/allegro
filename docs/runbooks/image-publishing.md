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

`main` publishes `sha-<40 lowercase hex>` once per image. A release adds only `v<major>.<minor>.<patch>`
at the corresponding commit digest. Several versions can name the same commit. An existing destination
always blocks publication, even if it has the expected digest. Never overwrite or delete it.

Absence requires **both** read access to the exact package and a manifest lookup returning HTTP 404 with
one `MANIFEST_UNKNOWN` error in a JSON envelope. Its optional `message` and `detail` fields must
be strings; any other type makes the result inconclusive, including after a failed copy. A manifest
media type, digest header or manifest fields also prevent a finding of absence. For a commit,
`verify_published_images.py --operation tag-free` checks the package's tag list first. Authorization
and both reads share 30 seconds; a listing or manifest
response larger than 4 MiB stops the job before build. A listed tag blocks the write; omission
alone proves nothing. For a release,
the readable public commit manifest proves package access. Denial, an unreadable package, a bare 404,
`NAME_UNKNOWN`, conflicting evidence or a timeout means **stop**. A registry response with duplicate
JSON keys or nonstandard numbers such as `NaN` cannot prove a tag is missing. Restore access or
resolve the registry problem before trying again.

## The workflow

The [images workflow](../../.github/workflows/images.yml) runs on a push to `main`, on a `v*` tag and manually.
Only an exact `refs/tags/v<major>.<minor>.<patch>` selects a release, including on a manual run.
If that version exceeds 128 characters including `v`, classification fails before either publisher
starts. Use a shorter version; the workflow does not fall back to a commit build.
Other eligible refs, including `v1.2`, prereleases and branches named like versions, select commit
publication. Deleting a ref publishes nothing.

- **Commit:** each image independently needs a free commit tag before building. Export one
  `linux/amd64` image to the Docker store, check its build evidence, scan it locally and push
  only the platform manifest to the commit tag. A failure stops that image, not its sibling.
- **Release:** `publish_release.py` resolves **both** public commit digests, checks both version tags
  are free and rescans each `image@digest`. A blocker on either image stops both writes. The summary
  names the blocker. The coordinator never rebuilds or writes the commit tag. It records both scanned
  digests before copying runtime, then management, and verifies each before proceeding.

Release and repair support **single Docker schema 2 or OCI image manifests only**. One scan can
cover just one platform, but a copy can preserve a whole index. An OCI index or Docker manifest
list (even with one platform), an ambiguous manifest or a digest that does not match its bytes
blocks publication. Do not select a child digest or rewrite the source. For an unsupported source,
publish a new commit with single manifests from `main` and release that commit instead.

Both paths use `scan_publication.py` with the same digest-pinned Trivy. **Every secret** blocks,
including LOW and UNKNOWN. HIGH and CRITICAL vulnerabilities block; MEDIUM alone does not. A failed,
incomplete or unreadable scan blocks publication. A successful Trivy exit without an Alpine package
inventory counts as `incomplete scan`, not as a clean image. Duplicate JSON keys and nonstandard
numbers anywhere in the report produce `scan failed`. Only redacted results belong in logs and summaries.
Both paths keep Trivy's scan cache and report in memory and disable Docker container logging.
Do not print the JSON, matched content or registry credentials. Fix findings in a new commit.

Each new tag must pass `--operation anonymous-pull` and report its digest in the job summary.
On `main`, `verified=yes` identifies the exact digest pulled and checked. The workflow does
not look up the commit tag again to populate the summary.
The check streams the public manifest, configuration and every layer without Docker login or
cached content. It verifies SHA-256 digests and declared sizes without saving the blobs. The
five-minute limit per image includes anonymous authorization, all content reads and the release
digest rechecks. Blob downloads are capped at 4 GiB per image. Missing, corrupt or inaccessible
content fails verification even if the tag is visible. If a blob fails, the summary retains
the observed manifest digest with `verified=no`. This identifies the tag but does not prove
pullability. Restore access and verify again; do not republish a written tag.
For releases, the coordinator validates the single manifest and hashes the bytes again for both
the version and commit tags. Both must match the original scanned digest. An invalid recheck
leaves the last validated observation in the summary and stops the release. All actions are
pinned by commit. The workflow has no delete or prune step.

## Commit provenance

An inline attestation would require an index. Instead, Buildx writes minimal build provenance
separately. The workflow checks the local configuration, platform and commit/run labels before
scanning. After the single-platform push it verifies the actual manifest, configuration and layers
anonymously. A missing or inconsistent build record, unexpected index, digest mismatch or failed
artifact upload fails that matrix job. Do not overwrite a tag if the push already succeeded.

In the **Publish Images** run, download `provenance-<image>-<commit>-<run ID>-<attempt>`.
Each image has its own `provenance.json`, retained under the repository's existing Actions
artifact retention policy. Compare the commit, run, attempt, image and verified manifest digest
to the job summary. The file records the configuration digest, BuildKit build type, platform and
input material digests. It is not a signed registry attestation. Raw metadata, source URLs,
arguments, environment values and scanner reports are not uploaded. If evidence is missing or
expired, withhold release pending maintainer review; do not recreate the tag.

## Concurrent publications and displaced runs

GitHub Actions groups the whole workflow by `images-commit-<SHA>`. Pushes and manual runs for the
same commit take turns, even across branches and tags. A release also holds `images-version-<version>`
for **both** images from before the first lookup through verification. Runs sharing neither key can
proceed in parallel. Neither group cancels running work. Admission order is not guaranteed.

Moving a Git tag does not change a queued run's event SHA. Releases for the same version on different
commits still take turns. If the first publishes either version tag, the next fails preflight without
writing. Moving the Git tag cannot move an existing image tag.

**Cutover:** Before enabling new publications, let older **Publish Images** runs finish and clear any
pending runs using the old per-ref groups. Those groups do not coordinate with the new ones. Do not
rerun historical workflows or publish from refs that still contain the old workflow. Use a reviewed
commit containing both new groups. Separate manual repairs and the one-time int copy still require
exclusive control of their destinations.

GitHub can replace a pending run or release job when another waiter arrives for the same group.
To recover a displaced publication:

1. In **Actions → Publish Images**, filter by **Cancelled** and check the original event, ref and
   full SHA. Open the run and its job timeline. A publisher cancelled while still waiting made no
   writes. If it started or you cannot tell, inspect the registry first; for a release, follow
   [Recover a failed release](#recover-a-failed-release).
2. Wait for competing runs to finish. Check their summaries and both public repositories. If the
   intended tags already match, verify them rather than republishing. Stop on conflicting or unknown
   state. For a partial release use the recovery procedure, not a rerun.
3. If publication is still needed, confirm the intended SHA and, for a release, that the Git version
   still names that SHA and both version destinations are free. Choose **Re-run all jobs** on the
   original run to preserve its ref and SHA, not **Run workflow** on today's branch tip. If the ref
   moved or a rerun is unavailable, stop and confirm the intended target with the release maintainer.
   Check the new attempt's SHA and both digest summaries before deploying.

## First publication

The workflow cannot bootstrap a missing or unreadable package. Have an organization maintainer arrange
separate, owner-approved setup for both addresses above. For a new package, use only a reviewed, scanned
application image under a distinct, unused setup reference. Do not claim a production commit or release
tag. For an existing package, repair access instead of seeding it again.

In each package's settings, grant the repository Actions write access and confirm public visibility.
Public visibility exposes all image content; record the owner's approval (see [Security](../security.md)).
Check anonymous access to a known manifest and confirm that the workflow can list the correct package
and prove the proposed commit tag absent. Do not bypass the guard or broaden workflow permissions.
Publish a new `main` commit and confirm both anonymous checks and reported digests before copying int tags.

## When the release runs before main

The commit group prevents overlap but does not guarantee that `main` runs first. If the summary says
**missing commit image**, it names each missing image and the exact `sha-<commit>` tag. The release built nothing and
wrote neither version tag. A denied or inconclusive lookup is different: restore access or resolve the
registry problem before deciding that an image is missing.

The summary can also report **version already exists** for the same image. Publishing the missing
commit will not free that version. [Inspect the pair](#recover-a-failed-release) rather than
rerunning a duplicate. Without a verified source, even a destination 404 is inconclusive.

1. In **Actions → Publish Images**, find the `main` push for that exact SHA. Let it finish. If there
   is no such run, have the maintainer arrange publication of that commit through `main`; do not
   substitute a newer branch tip or build from the release.
2. If only one matrix job failed, inspect its commit tag first. If the tag is conclusively absent,
   fix the cause and choose **Re-run failed jobs** on the original `main` run. Leave the successful
   image alone. If the failed job already pushed its tag, verify anonymous access and the digest
   against the original publication evidence instead of pushing again. Stop on conflicting or
   uncertain state.
3. Once both commit images are public and verified, confirm the release Git tag still points to
   that SHA and both version tags are free. Resolve any other blockers, then choose **Re-run all
   jobs** on the original **release** run. It repeats both lookups and scans before copying either
   digest. If a version tag already exists, [inspect the pair](#recover-a-failed-release) instead.

## Recover a failed release

**Withhold deployment.** The two registry writes are not atomic. A preflight failure wrote nothing.
A failed copy can leave a tag even after a timeout. A partial publication includes a successful write
followed by a verification failure, even when both versions exist. Do not retry a copy based on its exit code.

The 45-minute release job starts its clock before checkout. Setup and login count toward the
43-minute work budget. The last two minutes are for reporting and runner overhead. If the release
deadline stops publication, check **both** outcomes in the summary. A confirmed write remains
`written` even if verification ran out of time. A copy that timed out without conclusive readback
is `unknown`, not safe to repeat. No further copy starts after expiry.

On timeout the coordinator stops the Docker launcher and its Buildx process group before
checking the destination. If shutdown cannot be confirmed, it skips that check. A 404 after
a timeout still means `unknown`: a registry request may already be in flight.

After a copy error, the coordinator spends at most 30 seconds checking the destination, including
anonymous authorization. An expired, oversized, invalid or conflicting response leaves the write
`unknown`. Inspect both tags before taking any action; `unknown` does not mean absent.

1. Take the original commit, version and **both** scanned digests from the failed job summary, not the
   current Git tag. Stop if evidence is missing. From a reviewed checkout with the locked tools environment,
   leave `GITHUB_TOKEN` unset. Set `commit` to the full SHA and `version` to the original `vX.Y.Z`.
   Repeat these reads with `image` set to each full address in the table:

   ```bash
   verify=(uv run --project code/tools --locked python code/tools/scripts/verify_published_images.py)
   "${verify[@]}" --image "$image" --operation release-digest --tag "sha-$commit"
   "${verify[@]}" --image "$image" --operation release-digest --tag "$version"
   ```

   Require `release-digest` to confirm a single manifest for **both** sources before any repair.
   Compare each source and each present version with **that image's** scanned digest. A failed digest
   lookup does not prove absence. For a missing version require a successful
   `"${verify[@]}" --image "$image" --operation tag-free --tag "$version"`.
   Stop on a changed source, conflicting digest or any uncertainty.
2. If neither version exists, resolve the cause and rerun the original release with the same inputs.
   If both match, skip to verification. If only one matches, verify it first as in step 4. An ordinary
   rerun will reject the duplicate. Assign **one** release maintainer to repair the missing tag and
   ensure exclusive control of that destination until verification finishes.
3. For that missing image only, set `image` to its full address, `expected` to its original scanned
   `sha256:…` digest and export `TRIVY` from the reviewed workflow pin. Use short-lived package write
   access, Docker login via password stdin and a temporary memory-backed Docker configuration. The
   scan command checks the original digest against the public single manifest before running Trivy.
   Recheck absence immediately before the single copy. Stop if any command fails:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/scan_publication.py "$image@$expected" &&
     "${verify[@]}" --image "$image" --operation tag-free --tag "$version" &&
     docker buildx imagetools create --prefer-index=false --tag "$image:$version" "$image@$expected"
   ```

   Sign out and discard the temporary configuration on success or failure. On error return to read-only
   inspection, never a blind retry.
4. For **each** image, run `"${verify[@]}" --image "$image" --operation anonymous-pull --tag "$version"`
   and repeat both digest reads from step 1. Record the results. Release only when both images are public
   and both pairs still match the original evidence.

## One-time copy of the int tags

int pins a tag (`sha-3d585e3ad303d7553d425da22de721312fb3670e`) that was published before the move, so it exists
only under the old path. A maintainer copies it once to the new path, with the same digest. Until the copy is done,
**do not deploy int**. Because the tag stays the same, `images-running` can pass even if the new image fails to
pull and the previous revision is still serving.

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

   Only this historical copy can verify an existing index and its child manifests. The script
   copies missing tags by source digest without wrapping single manifests in a new index. It skips
   matching tags, checks both destination digests and performs anonymous registry checks. Record its verified
   references and digests. A conflict or inconclusive lookup stops preflight without writing either image.
   If a copy or verification fails partway, do not deploy: investigate access, availability or the conflicting
   tag, then preview and rerun. Matching tags are skipped; never overwrite a conflicting tag.
4. In a clean Docker session with no registry credentials and no cached image layers, pull **both** exact
   references from `int.tfvars.json` and compare the reported digests to the script's verified source digests.
   Only deploy int after both match. After deploying, [verify and record both serving references](#verify-the-deployment).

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
