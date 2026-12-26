# Release tag publication decisions

## Parent reassessment under Constitution 6.0.0

At [65024149](https://github.com/PerfectThymeTech/allegro/commit/65024149aadea22c5b4a31684ffcc7a67e9e2336),
the merge of [931e6302](https://github.com/PerfectThymeTech/allegro/commit/931e6302a8c2f4965a27ec2462c7a03e74ca3854)
changed the policy, not the parent commitments or the publishing controls.
The [constitution](../../.specify/memory/constitution.md) distinguishes
distribution from activation. The earlier assessment of a `main` trigger
alone is not a reason to classify distribution as a live operation.
The [explicit hold](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7810330740)
still applies to both writers. No review deferral or new scope follows.

| Operation | Decision at this revision |
| --- | --- |
| Source proposal, build or offline scan | XV permits routine distribution without extra domain approval. It does not approve implementation or replace CI, independent reviews or human merge. |
| Immutable `sha-<commit>` distribution | No extra publication approval **if** the trusted publisher enforces scans, integrity, source provenance, overwrite and conflict prevention, and all holds. A disabled feature may ship this way. Stop on any unverified control. A separate effect needs authorization before its trigger. |
| Actual commit path here (FR-005–008, FR-014–019) | Not cleared. `main` groups by ref. The PR changes grouping, export, scan and provenance, but [both publishers](../../.github/workflows/images.yml) can still write without an enforced hold. A group ends with the run. Neither the absence check nor an expiring summary excludes an earlier write settling late. Real export and content verification remain unproved. |
| Version promotion, reruns and repair | A version tag is not routine, even at an unchanged digest. Neither a rerun nor the direct copy in the [runbook](../../docs/runbooks/image-publishing.md) may bypass a claim. A signal, lost response or later 404 cannot clear uncertainty. Keep recovery read-only. Any future missing-only repair needs audited clearance for that attempt, fresh checks and a new exclusive claim. |
| Journal and cutover | X and VIII do not exempt the proposed shared write authority, new federation or irreversible effects as routine development infrastructure. The parent is Enhanced and reachable, not disabled. No Azure action, new access, deployment or release follows from XV. |

**Path forward without changing the design.** CI and release owners must
independently substantiate the [FR-019 protected hold](contracts/publication.md#protected-hold-and-legacy-cutover-fr-009010-fr-019).
Record the reviewed revision, protected scope, responsible owners and
redacted evidence that both packages deny both writers, old refs, historical
reruns, absent/invalid settings and direct manual copies. Separate proof
of denial from a decision to lift a hold. A ledger entry, a failed workflow
or a new branch guard alone cannot establish either. If there is no such
proof, keep the hold and route the gap to those owners; do not test a live
write. Only after proof may CI transfer the shared diff and its assertions
under separate ownership without an unprotected interval.

The [four independent reviews](plan.md#independent-reviews-and-current-status)
can proceed in parallel with collecting existing evidence. Keep the parent
blocked before T038 pending that evidence, completed analysis and fresh
human approval. The seven [review findings](questions.md#disposition-and-coverage)
still require individual dispositions and implementation evidence; the
real Linux round trip is a later completion check, not evidence to invent
before coding. Only the hold owners can lift their holds. Retain the
separate activation and release decisions.

## Inactive boundary

Historical v5 assessment only. [Option B](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7810330740)
parked the replay; the proposal below is not an active work item.

Compared [main at 04be7209](https://github.com/PerfectThymeTech/allegro/tree/04be7209139035cbe09bc5db921cf7137f403905)
with [the existing PR implementation](https://github.com/PerfectThymeTech/allegro/tree/0abaf9dbfc389c7f797f5f112a3f082617133845).
A clean integration preview still differs in `.github/workflows/images.yml`.
No workflow was moved or disabled by this assessment.

| Path | Reachability and consequence |
| --- | --- |
| `main` → `images.yml` | Every push to `main`, `v*` tags and manual dispatch qualify without a path filter. The repository-ID check passes here. Both matrix jobs can build and push with package write access. No activation setting is required. Even merging or reverting tests can start this workflow. |
| PR → `images.yml` | Classification selects an active commit push or `publish_release.py` with package write access. The latter calls `scan_publication`, `copy_process` and the shared verifier; the commit flow also runs provenance and scan checks. This is not an inert workflow diff. |
| Shared verifier and manual routes | Both revisions call `verify_published_images.py` directly; `copy_int_images.py` imports it and can apply historical copies. The PR runbook still describes reruns and direct `imagetools create` repair outside the coordinator. Treat these as blocked routes, not instructions to execute. |
| Clean child → `ci.py check` | Existing native CI discovers `code/tools/tests` with pytest. Neither image context (`code/backend`, `code/management`) contains it. `Project checks` also requires images, Terraform, e2e and candidate history. No CI edit or production import is needed. |

**Parked proposal:** use one test-only replay on clean `main`. A helper added to
the shared verifier would change reachable code; even an unused helper on
#196 would leave active changes in the same merge. Reusing branch-only
fixtures would couple the child to that implementation. A feature flag
cannot govern old refs or a manual copy. Removing or transferring the
workflow first violates Q2. A store, live registry or new lane would add
effects without improving this counterexample. Recheck all callers and
defaults on the actual child base; this audit is not that proof.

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

**Decision.** Record both expected digests and reserve both destinations
before the first write. Reconcile the failed attempt if safe, and inspect
both destinations before recovery. Use a separate maintainer runbook procedure
for a confirmed partial publication, not a new mode of normal release.

**Rationale.** One existing version blocks all ordinary attempts, including
on a different commit. It anchors the repair to the original release. A
single designated maintainer can verify matching tags without writing them
and complete only a confirmed gap. Unknown state is not permission to write.

**Rejected.** A whole-job retry hits FR-002. Retrying a timed-out push blindly
can overwrite a successful write. Rollback by deleting a tag breaks retention.
An extra dispatch input that bypasses duplicate checks would weaken the release
contract for every run.

## Round 12: feasibility and rejected alternatives (2026-12-17)

These are design proposals for the [maintainer decisions](spec.md#session-2026-12-17),
not evidence of live qualification.

**Signal death.** `copy_process.run_copy` stops the group on timeout but
raises a generic process error after `wait()` on a signalled launcher.
`publish_release.reconcile` can then classify a 404 as absent. A launcher
exit is neither proof of descendant exit nor confirmation of a remote
write. On the Linux publisher, observe signal status without reaping the
leader first (for example [waitid with WNOWAIT](https://docs.python.org/3/library/os.html#os.waitid)),
retain group ownership, stop remaining members, reap and verify quiescence
inside the existing budget. Do not reuse a bare PID after reaping. Where
ownership cannot be established, hold rather than claim cleanup. Do not
collapse every ordinary command error into signal death.

**Content.** The [OCI configuration](https://github.com/opencontainers/image-spec/blob/v1.1.1/config.md#layer-diffid)
defines DiffID over uncompressed tar, not stored blob bytes. The
[layer specification](https://github.com/opencontainers/image-spec/blob/v1.1.1/layer.md)
defines raw, gzip and zstd encodings. Current fixtures contain an ID-only
config and plain bytes declared compressed. Recompute descriptor hashes
after each intentional corruption so the semantic checks, not a hash
error, reject it. Use bounded streaming decoding (including Python 3.14
[zstd](https://docs.python.org/3/library/compression.zstd.html)) and
structural tar checks without extracting. A cached Docker pull could skip
the very reads under test. Enforce the proposed decoded-size limits in
the smoke experiment; incompatibility is a blocker, not a waiver.

**Exporter.** The existing `ci.yml` `images` job runs `test_images.py`
before `audit_dependencies.py --images`. The smoke script currently builds
different tags, uses a management URL override and exercises health and
browser behavior; its scan is vulnerability-only. Do not replace those
checks with mocks or treat them as proof of canonical export. Reuse the
existing lane and [actual release flow](quickstart.md#isolated-linux-round-trip).
Docker's [single-platform push](https://docs.docker.com/reference/cli/docker/image/push/)
omits inline attestations. Test the separate filtered metadata and actual
config/manifest binding rather than disabling provenance. Defer any
shared invocation or timeout change to its own reviewed work.

**Durability.** The race is reproducible without a live write: time out
A, let B see 404, then settle A. Concurrency ends at job exit. Another
404, a lease timeout, cache or finite-retention summaries cannot rule out
A. Propose [Azure Table insert](https://learn.microsoft.com/en-us/rest/api/storageservices/insert-entity)
with a deterministic slot and unique attempt: a competing create receives
[EntityAlreadyExists](https://learn.microsoft.com/en-us/rest/api/storageservices/table-service-error-codes).
The [authorization matrix](https://learn.microsoft.com/en-us/rest/api/storageservices/authorize-with-azure-active-directory)
distinguishes entity `add/action` from update or write. Use read plus add
only at [individual table scope](https://learn.microsoft.com/en-us/azure/storage/tables/assign-azure-role-data-access).
No upsert, shared key, expiring job credential stored in the journal,
or access to application/Terraform state. Verify forbidden operations
using a separately approved isolated platform test before use.

An 8 KiB record and a 64-character partition hash are below published
[Table limits](https://learn.microsoft.com/en-us/azure/storage/tables/scalability-targets)
(1 MiB per entity, 1,024-character key). This is not a quota reservation.
The [GitHub OIDC trust boundary](https://docs.github.com/en/actions/reference/security/oidc)
needs independent identity review. The round-13 decision revises FR-010 with
design direction for short-lived, table-scoped federation on trusted publisher
jobs only; it grants no token permission or Azure role. PRs, classification
and smoke remain unprivileged. No platform, access, billing or workflow change
has been approved. The current PR cannot assert a durable hold is active, and
the existing workflow and manual repair path remain capable of writes.
