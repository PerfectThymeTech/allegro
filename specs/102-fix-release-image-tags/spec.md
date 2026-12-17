# Feature Specification: Publish Images adds release tags to published commits and never double-writes a tag

**Feature Branch**: `copilot/fix-publish-images-release-tag`

**Created**: 2026-12-15

**Issue**: #102

**Status**: Design only, 2026-12-17. **Enhanced**: irreversible writes
and a cross-run trust boundary. [#102](https://github.com/PerfectThymeTech/allegro/issues/102)
remains the parent. **#196 is not inactive** and cannot use a disabled
increment approval. Hold publication, retries and write repairs. The
only proposed early work is the separate [offline replay](#offline-increment-boundary).

**Restores**: FR-036 of `specs/004-int-environment-setup` (published versions MUST NOT be overwritten) and FR-002 of `specs/098-fix-image-publish-path` (published tags stay immutable), which today hold only while operators prevent overlapping publishers. It also makes the release path of User Story 1, scenario 2 of `specs/098-fix-image-publish-path` work for the normal case, a release of a commit that `main` already published.

**Input**: User description: "Issue #102: [Bug]: Publish Images can't add a release tag to a published commit, and overlapping runs can write the same tag. (1) For a `v*` tag, the workflow checks that both `sha-<commit>` and `v<major>.<minor>.<patch>` are free before any push. When the release commit was already published from `main` (the normal case), `sha-<commit>` exists, so both jobs fail and the version tag is never published. (2) The concurrency group is per Git ref, so a `main` run and a `v*` run for the same commit run in parallel; both can find `sha-<commit>` free before either pushes it, and then both write it. Expected: a release of a commit that `main` already published adds only the version tag, pointing at the same digest as `sha-<commit>`, and never rewrites `sha-<commit>`; a duplicate version tag still fails before any push; a policy for a release of a commit that `main` never published; two publications of the same commit never both write the same tag; regression tests for both cases, for the runtime and management images."

## Clarifications

### Session 2026-12-15

- Q: When a release tag `vX.Y.Z` is pushed on a commit for which `sha-<commit>` does not exist yet, what should **Publish Images** do? → A: Option A. If the commit image is still missing once the run's turn comes (after any earlier run for the same commit has finished), fail before any push with a clear reason in the job summary. The maintainer lets `main` publish the commit, then reruns the release. The release path never builds (FR-003, User Story 2; @marvinbuss, PR #196 comment 7733573768).
- Q: Before a release adds `vX.Y.Z` to an image that `sha-<commit>` already names, should the run scan that published image again and fail on findings? → A: Option A. Rescan the exact published image by its digest, with the same pinned scanner and policy as a `main` run, and block the version tag on any secret or HIGH or CRITICAL finding. The version tag and the commit tag must identify the same digest (FR-011, FR-001; @marvinbuss, PR #196 comment 7733573768).
- Q: How should **Publish Images** keep two runs from writing the same tag at the same time? → A: Option A. Serialize `main`, release and manual publications by commit; publications of different commits may run in parallel. Never cancel a running publication, and document how to rerun a waiting release run that another pending run displaced (FR-004, FR-009, User Story 3; @marvinbuss, PR #196 comment 7733573768).
- Q: When a release run finds that one image is ready for `vX.Y.Z` but the other is not, should the ready image still get the version tag? → A: Option A. Preflight the runtime and management pair before pushing either version tag: both commit images must exist, both version tags must be free and both rescans must be clean. Otherwise the release fails before any push and names the blocking image. A registry failure between the two pushes is reported as a partial publication, distinct from a preflight failure, and the runbook documents a recovery that never overwrites an existing tag (FR-012, FR-013, FR-007, User Stories 1 and 2; @marvinbuss, PR #196 comment 7737158882).
- Q: If a release Git tag `vX.Y.Z` is moved to a different commit while the first run for it is still in progress, should the second run wait for the first one? → A: Option A. In addition to the per-commit rule, release runs for the same version tag run one at a time, even on different commits; if an earlier run published the version tag, the later one fails before any push. Unrelated commits and versions stay parallel, and a running publication is never cancelled (FR-004, User Story 3; @marvinbuss, PR #196 comment 7737158882).

- Q: What proves a destination tag is free? → A: Require conclusive absence on both paths for both images. Denial or ambiguity stops publication; unreadable new packages need separate maintainer setup (FR-005, FR-009, FR-012; analysis I1, @marvinbuss, [PR #196](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7742596503)).
- Q: Which findings block publication? → A: On both paths block every secret regardless of severity and HIGH or CRITICAL vulnerabilities. Redact reports and test with synthetic cases (FR-005, FR-008, FR-011; analysis I2, @marvinbuss, PR #196 comment 7742596503).
- Q: May tests adapt to the job layout? → A: Yes, only to check exact permissions per role for the read-only classifier and guarded publishers. Retain repository ID, path, no-deletion and unrelated checks (FR-010, SC-004; analysis I3, @marvinbuss, PR #196 comment 7742596503).

### Session 2026-12-17

Maintainer decisions on PR #196 are **design direction only**, not permission to implement, activate or close the findings:

- Q: What if a signal ends the copy launcher but a child survives? → A: [Stop and wait for its owned group](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4955821846). Unless authoritative readback proves the expected write, keep the outcome unknown, including after a 404 (FR-014).
- Q: What demonstrates pullability beyond matching downloaded bytes? → A: [Validate the configuration, declared layer encoding and ordered digests of the uncompressed layers](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4955821860) within existing bounds. Test valid images and invalid contents whose stored hashes match (FR-015).
- Q: Where should real export-to-release compatibility be proven? → A: [Extend the existing Linux image smoke job](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4955821848). Exercise both real builds, provenance and unchanged-digest promotion in an isolated local registry, not a new lane or public publication (FR-016).
- Q: What protects a destination after its run ends? → A: [Durable per-destination uncertainty](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4955821865) blocks later writers until authoritative reconciliation or audited maintainer clearance. Neither elapsed time nor another missing-tag response suffices (FR-017–018).
- Q: Who owns the durable journal and what access may trusted publishers have? → A: Azure platform owns journal storage and restore; release engineering owns recovery; security reviews short-lived, table-scoped federation for trusted publishing jobs only. Publishers may read and insert claims and read decisions, but cannot clear uncertainty. A separately authenticated maintainer appends audited decisions with independent registry-owner evidence. PRs, classification and smoke remain unprivileged (FR-010, SC-004, FR-017–018; @marvinbuss, PR #196 comment 7799683748).
- Q: How should owners prevent legacy writers and direct repairs from bypassing the destination hold? → A: CI and release owners first establish and prove a protected hold for both writers, including old refs, historical reruns, missing or invalid activation settings and direct manual copies. Only then may the existing workflow changes move to a dedicated CI-owner PR. Interim recovery is read-only; a future missing-only repair requires audited clearance, fresh checks and a new exclusive claim (FR-009–010, FR-013, FR-017–019; @marvinbuss, PR #196 comment 7799683748).

## Offline increment boundary

The new request is to separate inactive implementation from activation
where feasible, without revisiting [Q1/Q2](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7799683748).
The release tooling owner can prepare one independent child of #102 from
clean current `main`: a test-only, in-memory replay of a delayed tag write.
Its user is a maintainer who needs a repeatable example of why a second
missing-tag response cannot safely permit a successor. It does not fix the
live publisher. No implementation is requested on this branch.

| Child acceptance | Required observation |
| --- | --- |
| O1 — late settlement (FR-004, FR-017, SC-005) | For each package, A reserves a destination and loses confirmation. B observes a simulated 404 for the same version, including after a commit change. A settles late. B never dispatches; exactly one simulated write occurred. |
| O2 — scope and pair barrier (FR-007, FR-012, FR-017) | An unacknowledged, partial or conflicting reservation on either side prevents both simulated copies. Only two fresh acknowledgements for the same attempt make the pair ready. An unrelated destination is independent. |
| O3 — isolation and removal | Synthetic data only. No real identities, storage, credentials, writes, side effects outside the test process or operational callers in any environment. Removing the child leaves existing behavior and configuration unchanged. |

Exclude actual verification, fixtures imported by existing publishers,
process control, real persistence, access grants, workflow or smoke
changes, clearance, repair, recovery, infrastructure and all live actions.
Those remain under the parent requirements below and the existing owner
gates. The child cannot close #102, satisfy T038, or authorize a merge.
The child has no activation switch; any reuse outside tests is new scope.

## Background

**Publish Images** runs on a push to `main`, on a `v*` Git tag and by hand. Each run publishes two application images, runtime and management. A `main` run publishes `sha-<commit>`; a release run adds `v<major>.<minor>.<patch>`. Tags are immutable: a run checks that its tags are free before it builds and fails when one exists.

Two gaps exist on `main` today:

1. A release run checks `sha-<commit>` too. When `main` already published the commit, the check fails, so the release can never be published for that commit.
2. Runs are grouped per Git ref, so a `main` run and a release run for the same commit can overlap. The free-tag check and the push are separate steps, and the registry has no write that refuses to replace a tag, so both runs can find `sha-<commit>` free and both write it. The image publishing runbook currently asks operators to prevent this overlap by hand.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Release a commit that main already published (Priority: P1)

A maintainer pushes a release tag `vX.Y.Z` on a commit that **Publish Images** already published from `main`. Before writing anything, the run checks both images: each has its `sha-<commit>` image, neither has the version tag yet, and the rescan of each published image is clean. Only then do both images gain the version tag, which points at exactly the image that `sha-<commit>` already names. Nothing is built on the release path, and `sha-<commit>` is never rewritten.

**Why this priority**: This is the normal release flow and today it always fails, so no version tag can be published.

**Independent Test**: For each image, simulate a registry where `sha-<commit>` exists and `vX.Y.Z` does not, run the release publication, and check that the image named by `sha-<commit>` is scanned by its digest, that only `vX.Y.Z` is written, with that digest, and that it is written only after both images passed the preflight.

**Acceptance Scenarios**:

1. **Given** both commit images exist, both version destinations are free of tags and unresolved attempts, and both scans pass, **When** the approved publication path runs, **Then** it adds only `vX.Y.Z` to each image at the scanned digest, proves anonymous pullability and reports both digests.
2. **Given** `vX.Y.Z` already exists for either image, **When** **Publish Images** runs for the release tag, **Then** the release fails before any push for both images, its job summary names the image whose version tag exists, and every existing tag is left unchanged.
3. **Given** a release run, **When** it publishes, **Then** it never builds an image and never writes `sha-<commit>`.
4. **Given** the scan of either published image by its digest finds a secret of any severity or a HIGH or CRITICAL vulnerability, **When** **Publish Images** runs for the release tag, **Then** neither image gets `vX.Y.Z`, the summary identifies the image and finding category without exposing the match, and `sha-<commit>` is unchanged.
5. **Given** a confirmed first write, **When** the second write or either verification fails, **Then** report partial publication and each known or uncertain outcome. Repair only a proven gap after resolving any hold, at the original digest and without rewriting a tag.
6. **Given** a signalled launcher with a surviving child, **When** cleanup ends or its budget expires, **Then** no successor copy starts, no readback precedes proven group shutdown, and a 404 never clears the hold.
7. **Given** matching stored hashes but malformed configuration, wrong compression, invalid archive or wrong uncompressed digest, **When** either package is verified, **Then** the commit check fails or the release reports partial, records validated evidence only and stops all later writes.
8. **Given** the two actual commit exports, **When** the existing isolated Linux check promotes them, **Then** both provenance bindings hold and both promoted digests equal the scanned sources. A mismatch, skipped image or cleanup failure fails the check.

---

### User Story 2 - Release a commit that main has not published (Priority: P2)

A maintainer pushes a release tag on a commit for which `sha-<commit>` does not exist yet, for one image or both, when the release run's turn comes, for example because the commit never reached `main` or its `main` publication failed. The release fails before any push for both images and its job summary names the image whose commit image is missing. The maintainer lets `main` publish the commit, then reruns the release run, which follows User Story 1.

**Why this priority**: Less common than User Story 1, but without a defined outcome the run either fails confusingly or publishes a build that `main` never published.

**Independent Test**: For each image, simulate a registry where that image's `sha-<commit>` is missing (alone, and together with the other image's), run the release publication, and check that it fails before any build or push for both images and names the missing commit image in the job summary.

**Acceptance Scenarios**:

1. **Given** `sha-<commit>` is missing for one or both images when the release run's turn comes, **When** **Publish Images** runs for the release tag, **Then** the release fails before any build or push for both images, its job summary names the image whose commit image is missing and says how to recover, and no tag is written.
2. **Given** that failed release run, **When** `main` has published the commit and the maintainer reruns the release run, **Then** it follows User Story 1.

---

### User Story 3 - Overlapping publications never write the same tag twice (Priority: P1)

A maintainer pushes a release tag while the `main` run for the same commit is still running, or starts a manual run while another run for the same commit is in progress. Runs for the same commit take turns: a later run waits until the earlier one has finished, then sees the tags the earlier run published. Release runs for the same version tag also take turns, even on different commits (for example when a release Git tag is deleted and pushed again on another commit). Runs that share neither the commit nor the version tag do not wait for each other.

**Why this priority**: Tag immutability is a published guarantee (FR-036 of feature 004); today it depends on operators preventing overlap by hand.

**Independent Test**: Check that the workflow's run grouping keeps every run for the same commit (from `main`, a release tag or a manual start), and every release run for the same version tag, from running its tag checks, scans and pushes at the same time as another, never cancels a running publication, lets runs that share neither the commit nor the version tag proceed independently, and that this holds for both images.

**Acceptance Scenarios**:

1. **Given** a `main` run for a commit is in progress, **When** a release run for the same commit starts, **Then** it does not check, scan or write any tag until the `main` run has finished, and then follows User Story 1 or User Story 2.
2. **Given** two runs for the same commit, **When** both have finished, **Then** each tag of each image was written at most once.
3. **Given** runs for different commits that do not publish the same version tag, **When** they start together, **Then** they are not delayed by each other.
4. **Given** a release run is waiting for its turn, **When** another run for the same commit or version tag is queued and the waiting release run is displaced without running, **Then** no tag was written by the displaced run and the runbook tells the maintainer how to rerun it.
5. **Given** a release run for `vX.Y.Z` on one commit is in progress, **When** a release run for `vX.Y.Z` on a different commit starts (the release Git tag was moved), **Then** it does not check, scan or write any tag until the first run has finished, and then fails before any push if the first run published `vX.Y.Z` for either image.
6. **Given** a write that may still complete, **When** a new run sees a missing tag and the first write settles afterwards, **Then** the second run writes nothing, even on a different commit. A matching settled tag stays taken; a conflict stays blocked.
7. **Given** a stale, unauthorised or incomplete clearance, **When** a retry or repair starts, **Then** the hold remains. Only a decision for that exact attempt, supported by proof that it cannot settle, permits fresh checks; it never authorizes a write by itself.

---

### Edge Cases

- A rerun of a successful `main` run for the same commit still fails before any push, because `sha-<commit>` exists (FR-002 of feature 098 is unchanged for `main` runs).
- A rerun of a successful release run fails before any push, because the version tag exists.
- Two release tags on the same commit (for example `v1.0.0` and `v1.0.1`) each rescan the published image and add only their own version tag, both pointing at the `sha-<commit>` digest.
- `sha-<commit>` exists for one image but not the other (for example a `main` run where one job failed). A `main` run still decides per image, from its own tags. A release of that commit fails before any push for both images and names the image without a commit image; once `main` has published that image, the release run can be rerun.
- A moved release waits for its predecessor. A taken or unresolved destination blocks the pair. Otherwise repeat the entire preflight for the new commit.
- After a partial publication, the version tag exists for one image only. A new release run for that version, on any commit, fails before any push because a version tag exists (FR-002); the documented recovery (FR-013) completes the pair.
- The release tag is pushed before the `main` run for the same commit has started (for example together with the commit). The release run goes first, finds no commit image and fails (User Story 2); after the `main` run has published the commit, the maintainer reruns the release run.
- Denial, an unreadable package, an ambiguous missing-tag response or a network failure cannot prove absence. On `main` the affected image stops before build; on release neither image is published. An unreadable new package requires separate maintainer setup, not a bypass.
- A low-severity secret still blocks publication; a lower-than-HIGH vulnerability alone does not. Logs and summaries identify the affected image and reason without disclosing secret values or raw scan output.
- A Git tag that does not match `v<major>.<minor>.<patch>` (for example `v1.2` or `v1.2.3-rc1`) publishes no version tag; this is today's behaviour and does not change.
- A manual run started on a release Git tag is a release run; any other manual run follows the `main` rules (today's tag selection).
- While a run is in progress and another run that shares its commit or version tag is waiting, a third such run is queued. The run grouping can displace the waiting run without running it; a displaced run writes no tag, and the runbook says how to find and rerun it (a displaced release run in particular).
- The image named by `sha-<commit>` was published some time ago, and new vulnerabilities may have been found since. The release rescans it by its digest; a blocking finding under FR-011 prevents publishing the version tag. The fix is a new commit published from `main` and a release of that commit.
- The rescan cannot complete for one or both images (for example the published image cannot be pulled or the scanner fails). The release fails before adding the version tag to either image.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: For a release tag `v<major>.<minor>.<patch>` on a commit whose `sha-<commit>` image already exists, **Publish Images** MUST publish only the version tag for each image, only after the FR-012 preflight has passed for both images, pointing at the exact digest that `sha-<commit>` names and that the FR-011 scan checked, and MUST NOT build an image or push or otherwise rewrite `sha-<commit>`. After publishing, the run MUST verify that the version tag and `sha-<commit>` report the same digest.
- **FR-002**: A release run MUST fail before any push, for both images, when the version tag already exists for either image, leaving every existing tag unchanged.
- **FR-003**: When a release run's turn comes (FR-004) and the `sha-<commit>` image of the release commit is missing for one or both images, the release MUST fail before any build or push for both images, write no tag, and say in its job summary which image's commit image is missing and that the release run can be rerun after `main` has published the commit. The release path MUST NOT build an image.
- **FR-004**: Publications of the same commit (from `main`, a release tag or a manual start) MUST run one at a time, and so MUST release publications of the same version tag, even on different commits: a later run MUST NOT check, scan or push tags until the earlier run has finished, and a running publication MUST NOT be cancelled by a later run. A later release run whose version tag an earlier run published fails before any push (FR-002). Publications that share neither the commit nor the version tag MUST NOT wait for each other.
- **FR-005**: For each image independently, `main` MUST prove `sha-<commit>` absent in a readable package before building. An existing tag, denial or ambiguous result MUST stop that image before build or push. Scan the build with the pinned scanner; block every secret regardless of severity, HIGH or CRITICAL vulnerabilities and failed or incomplete scans. Report only redacted results. On success publish only the commit tag, prove anonymous pull and report its digest.
- **FR-006**: Every published tag MUST be proven pullable without credentials and its digest MUST be reported in the job summary, for both `main` publications and release publications.
- **FR-007**: The runtime and management images MUST follow the same rules. A `main` publication MUST keep deciding per image, from that image's own tags; a release publication MUST decide for the pair (FR-012).
- **FR-008**: Automated regression tests MUST cover both images on both paths (SC-004), successful release of the scanned digest without rebuilding or rewriting the commit tag, duplicate versions, missing sources and recovery, every pair preflight blocker independently on each image (zero writes and a named blocker), partial-publication reporting and all FR-004 grouping and cancellation rules.
- **FR-009**: The image publishing runbook MUST describe conclusive absence checks, separate maintainer setup for unreadable new packages, shared scan thresholds and redaction, release pair preflight, missing-source and partial-publication recovery, both serialization rules (including moved Git tags), and how to find and rerun displaced waiters, especially releases. Until the protected hold and authorized cutover are proven, recovery guidance MUST remain read-only inspection and escalation. Any later missing-only repair MUST require audited clearance, fresh checks and a new exclusive claim. Remove manual overlap prevention for ordinary workflow runs.
- **FR-010**: The workflow and classifier MUST have only `contents: read`; a trusted publisher MUST have exactly `contents: read`, `packages: write` and `id-token: write`, and only after the protected hold and activation prerequisites in FR-019 pass. PR, classification and smoke jobs MUST NOT receive package-write or OIDC permissions. Preserve the repository ID and organization image-path guards. No job may delete or prune package versions.
- **FR-011**: Before adding a version tag, a release MUST scan each published commit image by its exact digest with the same pinned scanner, thresholds and redaction as FR-005. Any secret regardless of severity, HIGH or CRITICAL vulnerability, failed or incomplete scan on either image MUST block both version tags.
- **FR-012**: Before either push, a release MUST confirm for both images that `sha-<commit>` exists (FR-003), the version tag is conclusively absent in the readable package (FR-002) and the FR-011 rescan passed. Any failed or inconclusive check, including denial or ambiguous absence, MUST block both pushes. Name the blocking images and reasons in the redacted job summary.
- **FR-013**: When the preflight has passed but the publication fails after a version tag was pushed (for example a registry error between the two pushes, or a failed anonymous-pull or digest check afterwards), the run MUST fail and its job summary MUST report a partial publication, distinct from a preflight failure, that says for each image whether its version tag was written and verified. Until FR-019's protected hold and cutover are independently proven and activated, recovery MUST be read-only inspection and escalation. A later missing-only repair may complete the publication at the digest the preflight checked only after audited clearance, fresh checks and a new exclusive claim; it MUST never rewrite or delete an existing tag.
- **FR-014**: On timeout or signal termination of the copy launcher, stop and wait for the owned group within the copy budget before readback. Unconfirmed shutdown skips readback. Unless the expected write is confirmed, preserve `unknown`, stop writing and retain the reporting reserve.
- **FR-015**: For both images and publication paths, check the configuration, platform, declared layer encoding, archive integrity and one ordered uncompressed digest (DiffID) per layer as well as the existing transfer hashes and limits. Fail closed on malformed, unsupported, excessive or incomplete content. Do not extract, execute, persist or log image content.
- **FR-016**: The existing Linux smoke job MUST exercise both real commit exports, scan and provenance binding, single-manifest promotion and verified digest equality in an isolated registry without public writes, publication credentials or relaxed health, browser, audit or cleanup checks.
- **FR-017**: Record an exclusive durable intent for each exact package and destination tag **before** dispatching a write. Include commit publication, releases and missing-only repair. Check both release destinations before either write. State loss, denied access, conflicts, ambiguous acknowledgements, cancellation and unresolved prior attempts block the affected commit job or release pair. Keep unrelated destinations independent. Publishers may read and insert claims and read decisions, but MUST NOT clear or modify their own uncertainty. Never infer settlement from time, job completion, artifact retention or a 404.
- **FR-018**: The release maintainer owns recovery. A proven expected publication permanently consumes the destination; never republish it. Otherwise require authoritative proof of non-commit or an audited, authorized maintainer decision for the exact attempt that excludes a future write, with independent registry-owner evidence. Keep conflicts or missing proof on hold. Record owner, action, evidence, time and outcome without credentials, raw errors or caller data. Until guarded activation, recovery is read-only. Any later missing-only repair requires audited clearance, fresh checks and a new exclusive claim. Document cutover, recovery and rollback before activation.
- **FR-019**: Before transferring or enabling any image-writing workflow, CI and release owners MUST establish and independently prove a protected, fail-closed hold covering both current writers and direct manual copies. Evidence MUST show that old refs, historical reruns, missing or invalid activation settings and unguarded manual copies cannot write. The existing workflow changes MUST move to a separately owned CI-owner PR only after that proof and without an unheld transition. This feature MUST NOT claim that the hold is enforced until evidence is recorded.

### Key Entities

- **Published image**: an application image (runtime or management) in the container registry, identified by its path and an immutable tag, with a digest. Public.
- **Commit tag** (`sha-<40 hex>`): the tag a `main` publication writes for the commit it built. Written at most once, only by a non-release publication that built the commit.
- **Version tag** (`v<major>.<minor>.<patch>`): the tag a release publication writes. Written at most once per image, for both images or neither (until the recovery of a partial publication completes the pair), and names the same digest as the commit tag of the release commit.
- **Release preflight**: both sources valid, destinations absent and unheld, rescans clean and both write intents exclusively reserved before the first copy.
- **Destination hold**: durable claim on one registry, package and tag independent of the initiating commit. An unresolved claim outlives the run. Authoritative settlement or audited clearance is tied to that exact claim.
- **Publication run**: one **Publish Images** run for one Git ref (`main`, a release tag, or a manual start) and one commit. Runs for the same commit take turns, and so do release runs for the same version tag.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A release of a commit that `main` already published succeeds for 2 of 2 images, and for each image the version tag and `sha-<commit>` report the same digest, which is the digest the release scanned.
- **SC-002**: In 100% of regression test cases, for both images, no existing tag is written a second time, a duplicate version tag fails before any push, and a blocking scan result under FR-011, a missing commit image or an existing version tag for either image leaves the version tag unwritten for both images.
- **SC-003**: Two runs for the same commit, or two release runs for the same version tag, started within the same minute never run their tag check, scan and push steps at the same time, and each tag of each image is written at most once; runs that share neither the commit nor the version tag are never delayed by each other.
- **SC-004**: For both images, automated tests prove that both paths require conclusive absence, reject denied and ambiguous lookups, block synthetic secrets at every severity and HIGH/CRITICAL vulnerabilities, allow a lower-severity vulnerability alone, and redact reports. Preserve the independent `main` flow. Check exact per-role permissions: workflow, classifier, PR and smoke jobs have `contents: read` only; trusted publishers have `contents: read`, `packages: write` and `id-token: write` only after the protected hold and activation pass. Journal role tests prove publishers may read/insert claims and read decisions but cannot clear them or append decisions. Retain repository ID and path guards, no deletion and all unrelated tests and project checks.

- **SC-005**: For each image, all signal, cancellation and late-settlement replays leave zero successor writes and zero retries. Wrong-attempt clearance never reopens the destination. A cleared, proven non-write permits only a new preflight.
- **SC-006**: For each image on each path, valid fixtures pass and every matching-hash invalid-content case fails within the existing time and transfer ceilings. The existing Linux lane proves two real, unchanged digests and two matching provenance records with zero public writes.
- **SC-007**: Before any workflow transfer or activation, recorded independent evidence proves the protected hold blocks both writers across old refs, historical reruns, absent or invalid activation settings and direct manual copies. Role tests prove publishers can read/insert claims and read decisions but cannot clear them, while PR, classifier and smoke identities have no package-write or OIDC permission.

## Scope and assumptions

- These changes concern publication only. No change to call handling, package visibility, tag deletion, deployment, or historical migration policy. The journal access model is design direction only; no permission or OIDC grant is made here. Shared workflow and infrastructure changes, if required, need dedicated review and separate authorization. The hold is an operating instruction, not an enforced control, and the four earlier design choices are not a restart instruction.

- Release tags are normally cut on commits that `main` already published, so User Story 1 is the main path.
- A release names one version of the whole application, and environments pin both images together, so a version tag belongs on both images or neither. Pushes to two packages cannot be atomic: the pair preflight makes a release all-or-nothing up to the first push, and FR-013 covers a failure after it.
- Registry lookup alone cannot exclude an in-flight write. Immutability requires serialization, conclusive checks and durable destination holds across every participating writer. Uncoordinated external writers must be excluded before activation.
- Adding a version tag to an existing image does not need the image's build inputs again; it reuses the registry content of `sha-<commit>`.
- The published-image checks keep accepting only the organization path and the `sha-<40 hex>` and `v<major>.<minor>.<patch>` tag forms (feature 098).
- Deleting or moving a published tag stays a manual maintainer decision outside this workflow.
