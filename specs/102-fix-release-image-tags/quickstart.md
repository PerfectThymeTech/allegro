# Validate release publication without publishing

## Offline child only

Planned checks for a **separate approved child**, not commands to run on
#196. Use the prepared locked tools environment without network access.

```bash
uv run --offline --project code/tools --locked pytest -q code/tools/tests/test_publication_claim_replay.py
```

1. O1: for each package and same/moved commit, demonstrate the unsafe
   absence-only control would admit B. Retain A's claim after lost reply,
   observe absence, then settle A. Assert one dispatch for that destination
   by A and none by B, before and after settlement. Repeat in reverse case
   order to detect leaked state.
2. O2: with other checks satisfied, omit, lose or conflict either
   acknowledgement, including a stale attempt. Require zero pair dispatches.
   Both fresh acknowledgements permit one per destination; another version
   remains independent. Reject the wrong package and duplicate acknowledgements
   as substitutes for the missing sibling.
3. O3: on the exact child base and candidate compare tracked trees and
   callers. Allow only the new test module and child's own SDD artifacts.
   Require unchanged imports outside tests, build contexts, entry points,
   workflows, grants, locks, Terraform, defaults and every environment
   (including `int` and any additional targets). Verify no collection-time
   work, environment reads, external I/O or retained state in the replay.
   Compare absent, invalid and existing settings, fresh checkout and
   upgrade: no operational difference. In a disposable offline tree remove
   only the child additions and require the base tree and prior tests back.
   Do not push a rollback as a test.
4. Record revisions, diff, case counts, tooling results and rollback proof
   in the child ledger. Require normal CI including `ci.py check`, reviews
   and scans. Separately require CI/release evidence of the protected hold
   before any `main` push; a comparison of unchanged YAML cannot prove it.
   Missing evidence stops merge. No live operation is part of this exercise.

## Parent validation

After implementation, use the [prepared development environment](../../docs/development-setup.md)
with Python 3.14, uv, Bash and the locked tools project. Run from the repository
root. No Git tag, credentials, Docker daemon or live GHCR writes are needed
for the focused tests. Use fake manifests with distinct digests for the two
images, recorded subprocess calls and a temporary summary.

```bash
uv run --project code/tools --locked pytest -q \
  code/tools/tests/test_verify_published_images.py \
  code/tools/tests/test_publish_release.py \
  code/tools/tests/test_copy_process.py \
  code/tools/tests/test_copy_int_images.py
```

| Scenario | Expected evidence |
| --- | --- |
| US1 / SC-001: release a published commit, then a second version | Each time both digest scans precede the first write. Only the two new version destinations are written. Public checks and both digest comparisons pass. |
| US1 / SC-002: duplicate, finding or scan error on either side | Failure names the blocker; neither image is written. Repeat with a malformed digest, denied access and an ambiguous 404. |
| US1 / FR-008: ambiguous commit sources | Run each malformed, media-type and digest/body conflict against runtime and management. Require the affected name, no scan and zero writes. With a failed source, an existing version is still reported and a 404 cannot establish absence. |
| US1: fail second copy, lose a reply or fail verification on either side | Failed summary distinguishes written, unknown and verified states for both images. Replaying a partial release writes nothing. Model the [interim recovery procedure](contracts/publication.md#partial-publication) as read-only; test future guarded repair only after separate activation. |
| US1: expire the shared clock during setup, lookup, scan, copy, verification or readback | No write after expiry. After the first write, the summary preserves both outcomes, including any unverified or unknown state. No retry uses the reporting reserve. |
| US1: time out a launcher with a late-writing child | The child stops before readback. A timed-out copy plus a 404 is unknown, not absent. Unconfirmed shutdown prevents readback. |
| SC-004: contradictory 404 and single-platform publication | Test both images with conflicting HTTP and JSON manifest evidence. Check the workflow export, both Docker store metadata shapes, redacted per-image proof and rejection of indexes. Historical int-copy verification still accepts valid indexes. |
| US2 / SC-002: one or both commit tags missing | No build or write. Summary names each missing image and gives the `main` recovery. Populate the fake sources and rerun successfully. |
| US3 / SC-003: push and manual dispatch, same commit or moved version | Inspect the actual workflow keys and non-cancellation flags. Model simultaneous admissions: shared commit or version excludes overlap through verification, disjoint pairs share no group. A second admitted release reads the first write and fails. |
| SC-004: each image on both paths | Require package access plus explicit manifest absence. Simulate 401/403, ambiguous 404, unreadable new package, conflicting evidence and timeout. Stop the affected commit job before build or both release writes. Restore access and rerun all checks. |
| SC-004: synthetic local and remote scan reports | Test secrets at every severity, including LOW and UNKNOWN, HIGH/CRITICAL vulnerabilities, a MEDIUM vulnerability alone, mixed results, malformed reports and scanner failures. Only the lower-severity vulnerability alone and clean reports pass. No synthetic match or raw diagnostic reaches logs or summaries. |
| SC-004/SC-007: routing, hold and permissions | Require exactly `contents: read` on workflow and classifier; trusted publishers may receive only `contents: read`, `packages: write` and `id-token: write` after hold/activation. PR, classifier and smoke have no package-write or OIDC permission. The dedicated CI-owner PR must prove both writers fail closed for old refs, historical reruns, missing/invalid activation and direct manual copies. Retain both repository-ID guards, fixed organization paths, no deletion, independent commit jobs, pinned scan, anonymous pull and digest reporting. Deletion events publish nothing. |

Run the existing checks with the prerequisites from [Testing](../../docs/testing.md):

```bash
python3 tooling/ci/check_action_pins.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
```

Require green checks and rendered diagrams. Workflow contracts test the
configuration, not the hosted scheduler. At the next authorized publication,
compare run timelines for shared keys and confirm both public digests from
the summaries. Do not move a real tag to induce a collision.

## Round 12–13 acceptance plan

Future tests after renewed approval only. Until then, do not publish,
dispatch a live run, create state or clear a destination. The current workflow
and manual recovery path remain capable of writes; this plan does not enforce
the requested hold.

1. **Signals (FR-014).** Launch a disposable process that leaves a child
   waiting to write a marker. Signal the launcher, not the test host.
   Assert no late marker, bounded cleanup before any readback, and no
   later copy. Simulate failure to prove group death: skip readback.
   After confirmed shutdown check 404, matching and conflicting results,
   redaction and both outcome lines. Repeat for each copy position.
2. **Content (FR-015/SC-006).** Generate valid Docker gzip and OCI raw,
   gzip and zstd tar layers with matching configs. Run each package on
   both paths. Corrupt JSON, platform, rootfs type, layer count/order,
   encoding, checksum, tar, DiffID, EOF and expanded-size limits one at a
   time, recomputing stored digests and sizes. Prove exact boundary,
   one-over and expired reads. Commit fails unverified; a written release
   is partial, preserves observations, has no further copy and reveals
   no body. Verify historical children independently.
3. **Durable replay (FR-017–018/SC-005).** Use two independent coordinator
   instances with a shared fake primary and registry. Reserve A, lose its
   reply and terminate it. Give B the same destination on the same and
   a moved commit. Stage a negative lookup for B, then complete A after
   the negative observation. Even if B consults the registry before
   admission, assert zero B writes and exactly one total write. A journal
   rejection before lookup is also required on an already-visible hold.
   Repeat for both packages, commit tags, version tags and missing-only
   repair. Disjoint keys still progress. Include concurrent inserts,
   cancellation before dispatch, lost acknowledgement, second claim
   failure, missing tables, denied access, stale epoch, corrupted or
   partial history, expired budget and recovery from a restored store.
4. **Recovery proof.** A matching publication stays consumed. Conflicting
   evidence or an unsupported decision stays held. Reject clearance by
   the writer, for an old generation, without proof or while a process
   can still write. With authoritative non-write evidence and a recorded
   decision, permit only new admission and fresh registry/scan checks.
   Never replay an acknowledged claim or the successful sibling.
5. **Protected hold and access proof (FR-010, FR-019, SC-007).** In a
   separately owned CI/platform qualification, demonstrate that the hold
   blocks both current writers across old refs, historical reruns, absent or
   invalid activation settings and direct manual copies. Verify trusted
   publishers can read/insert claims and read decisions but cannot clear them;
   PR, classifier and smoke identities have no OIDC or package-write access.
   Do not transfer or enable workflow changes before independent evidence.

## Isolated Linux round trip

CI owner, after approval: use the existing `images` job and `test_images.py`
entry point. No additional lane, public registry writes, cloud credentials,
publication journal access or new job permissions.

1. Start one digest-pinned disposable registry on an ephemeral loopback
   port with a run-specific namespace, private temporary Docker config,
   empty auth and storage. Verify ownership and readiness before use.
   Restrict test writes and redirects to this endpoint. Production
   allowlists stay fixed: no dispatch input or environment switch to
   redirect an actual publisher.
2. Build both real contexts using the exact reviewed Buildx export
   arguments, platform, revision/run labels and minimal metadata settings.
   Use the checked-out SHA. Share the command construction or compare
   it with the parsed production steps; isolate only the destination and
   local test identity. Validate real inspect and metadata, run existing
   vulnerability checks and the publication secret/vulnerability gate
   before local push. Keep the separate management URL smoke variant
   if necessary; never silently substitute it for the canonical export.
3. Push each single manifest only to loopback, anonymously verify config,
   layers and DiffIDs, and record the same filtered provenance fields
   using the actual verified config/manifest. Scan the frozen digests,
   then execute the actual same-repository single-source promotion for
   both images. Assert equality of scanned, source, promoted and pulled
   digests, and commit/run/config binding for **both** records. Missing,
   mismatched or index output fails. No fabricated registry responses or
   unchecked fallback if Buildx cannot talk to the isolated endpoint.
4. Preserve non-root, health, readiness, browser, offline-start and
   management start-address checks and the existing downstream image
   audit. Clean owned images, temporary config, storage, registry and
   network in `finally`, including on interruption. Record only revision,
   tool versions, image identities, digests, timings and pass/fail counts.
   A skip, timeout, cleanup failure or lost audit is a failed gate.
   Stay within the existing 30 minutes; return measured overrun for a
   separate CI-owner decision, never extend or weaken checks here.
