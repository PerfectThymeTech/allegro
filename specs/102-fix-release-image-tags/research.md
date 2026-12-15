# Release tag publication decisions

## Which runs can collide? (FR-004, FR-009)

**Decision.** Hold `images-commit-${{ github.sha }}` for the workflow and
`images-version-${{ needs.classify.outputs.version }}` for the single release job.
Set `cancel-in-progress: false` on both. Use a read-only job to classify the event
once, without registry access. Do not publish on a ref deletion. Classify the
full Git ref, not the event name: a manual dispatch on a release tag also releases.

**Rationale.** [Actions concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)
supports workflow and job groups. Only the job needs the classifier output.
The two prefixes prevent self-contention. All publishers acquire the commit first;
only releases wait for a version. No publisher holds a version while requesting
another lock. Neither ordering by push time nor preservation of pending runs is
guaranteed. See [push and workflow_dispatch](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)
for ref and SHA semantics. Use the event commit, never re-resolve a movable tag.

**Rejected.** A ref, SHA alone or composite SHA/version key misses at least one
collision. A global group delays unrelated releases. Locking two release matrix
legs separately cannot protect a pair preflight through both writes.

## What makes a tag free? (FR-002, FR-003, FR-005, FR-012)

**Decision.** Tighten `tag_free` in `code/tools/scripts/verify_published_images.py`
and reuse its decision on both paths. Require independent evidence of access
to the exact package and an explicit `MANIFEST_UNKNOWN` for the destination.
Unreadable new packages require separate maintainer setup (I1).

**Rationale.** The existing check accepts HTTP 401 or any 404. Neither proves
absence. As in `code/tools/scripts/copy_int_images.py`, validate the package
before interpreting a missing manifest. A successful, correctly named tag
listing proves access on `main`; the verified public source proves it on release.

**Rejected.** Treating any lookup failure as absence can overwrite a tag.
A tag listing can be incomplete. Skipping an equal version on a normal release
would make a duplicate succeed contrary to FR-002.

## Why not copy the current Trivy flags? (FR-005, FR-008, FR-011)

**Decision.** Use a shared policy for local and remote scans. Capture all
severities privately, reject every secret and HIGH/CRITICAL vulnerabilities,
and fail on incomplete scans. Use synthetic reports to test both paths (I2).

**Rationale.** The pinned [Trivy filter](https://github.com/aquasecurity/trivy/blob/v0.76.2/pkg/result/filter.go)
passes the same severity list to `filterSecrets` and `filterVulnerabilities`.
Applying thresholds after scanning preserves lower-severity secret findings
without treating a lower-severity vulnerability alone as a blocker.

**Rejected.** `--severity HIGH,CRITICAL` on the combined scan misses secrets;
printing the full report can expose matched content. Separate scans cost two
invocations per image and risk policy drift.

## How to scan and tag the same content? (FR-001, FR-006, FR-011)

**Decision.** Resolve each commit tag once for the scan and copy. Scan the
public `image@sha256:…` with the workflow's digest-pinned Trivy. Use
`docker buildx imagetools create --prefer-index=false --tag IMAGE:VERSION IMAGE@DIGEST`
with one source, no annotations, no platform filter and no append. Verify
both tag digests against the scanned value, not merely against each other.

**Rationale.** [Buildx create](https://docs.docker.com/reference/cli/docker/buildx/imagetools/create/)
copies an existing index and can preserve a single manifest rather than
wrapping it. The int-copy tool already uses this option. The
[OCI manifest protocol](https://github.com/opencontainers/distribution-spec/blob/main/spec.md#pulling-manifests)
supports digest references and `Docker-Content-Digest`. Check the actual
registry result even after a successful command.

**Rejected.** A rebuild can change bytes and needs build inputs; a local
pull/tag/push may publish only one platform or change manifest format.
Direct registry writes would duplicate authentication and transfer logic.
The CI smoke scanner in `code/tools/scripts/test_images.py` checks only
vulnerabilities, not the publication secret policy.

## What if the second write fails? (FR-013)

**Decision.** Record both expected digests before the first write. Reconcile
both destinations on failure. Use a separate maintainer runbook procedure
for a confirmed partial publication, not a new mode of normal release.

**Rationale.** One existing version blocks all ordinary attempts, including
on a different commit. It anchors the repair to the original release. A
single designated maintainer can verify matching tags without writing them
and complete only a confirmed gap. Unknown state is not permission to write.

**Rejected.** A whole-job retry hits FR-002. Retrying a timed-out push blindly
can overwrite a successful write. Rollback by deleting a tag breaks retention.
An extra dispatch input that bypasses duplicate checks would weaken the release
contract for every run.
