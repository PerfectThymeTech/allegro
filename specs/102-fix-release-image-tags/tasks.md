# Tasks: immutable release tags (#102)

**Inputs:** [Spec](spec.md), [plan](plan.md), [research](research.md),
[state](data-model.md), [contract](contracts/publication.md) and
[quickstart](quickstart.md). Start only after recorded approval.

## Separate child proposal — not executable on #196

The sole proposed early increment is [O1–O3](spec.md#offline-increment-boundary)
(US3, P1). After a human accepts the parent boundary at an exact revision,
release tooling takes this work to a separate child of #102 on clean `main`.
Use its own spec, plan, tasks, ledger and PR. Require fresh human approval
there. This handoff is **not** a new parent checkbox: the parent runner
must not select this work or skip T038.

| Child work in dependency order | Acceptance before completing that step |
| --- | --- |
| First push: write assertions first, then the finite test-local model in `code/tools/tests/test_publication_claim_replay.py`. Project [data-model.md](data-model.md#offline-projection) `Destination.key` and `Pair.ready`; compare the unsafe absence-only control with retained claims. | [Focused offline pytest](quickstart.md#offline-child-only) passes O1 and O2 for both packages, same and moved commits, late settlement, incomplete and fresh pairs and unrelated keys. A model that admits B or a partial pair fails. |
| Second push: record the [O3 comparisons](quickstart.md#offline-child-only), exact revisions and observed results via `gates.py log` in the child's `gates.md`. No other executable files. | No operational callers or configuration changes; offline removal restores baseline. Normal `ci.py check` includes the replay and existing tools regressions. No new lane. |

No parallel steps or parent code dependencies. CI and release owners must
prove the hold covers the child's merge and rollback triggers before merge;
the child cannot supply that proof. No deferred reviews, activation, real
clearance or repair. Release engineering retains activation responsibility.
Everything below is **parent-only**.

## Phase 1: Setup — reproduce both bugs

- [X] T001 In `code/tools/tests/test_verify_published_images.py`, add failing regressions against `.github/workflows/images.yml` for both matrix images: a version release must not require a free commit tag, and main and tag pushes for the same SHA must share a group. Demonstrate failure on today's dual-tag list and ref key, not a missing future module (FR-001, FR-004, FR-008).

## Phase 2: Foundation — test boundaries

- [X] T002 [P] In `code/tools/tests/test_publish_release.py`, prepare HTTPX fake registry responses for two distinct digests, a Docker recorder with controllable failures, ordered operation history and temporary step summaries. Disallow live network and Docker calls (FR-008).
- [X] T003 [P] In `code/tools/tests/test_verify_published_images.py`, test commit tag checks for both images: positive package access plus explicit manifest absence, existing tag, 401/403, bare or ambiguous 404, unreadable package, contradictory evidence and timeout. Assert failure before build for the affected job. The original role assertions covered the pre-round-13 permissions only; extend them in the dedicated CI-owner PR under T038 to cover protected publisher OIDC permissions, fail-closed hold cases and unprivileged PR/classifier/smoke jobs. Retain both repository-ID and organization-path guards, no deletion, pins, timeouts, independent build through anonymous verification and digest reporting, and unrelated checks (FR-005–008, FR-010, SC-004, SC-007).

**Checkpoint:** Both defects are reproducible and the two test boundaries are ready. Keep failing workflow assertions enabled until wiring in Phase 4.

## Phase 3: User Story 1 — release the existing pair (P1)

**Goal and independent test:** Run the coordinator against two published
commit digests. Verify exactly two version writes after both scans, or zero
writes on any preflight blocker. Simulate a partial write separately.

- [X] T004 [US1] In `code/tools/tests/test_publish_release.py`, test success, two versions on one SHA, duplicates including equal digests, denied and ambiguous absence including malformed 404s, unreadable packages and invalid inputs on either image. Exercise synthetic reports for both local builds and remote digests of each image: block every secret including LOW and UNKNOWN, HIGH/CRITICAL vulnerabilities, mixed blockers, failed and incomplete scans; allow a MEDIUM vulnerability alone. Assert scan arguments, ordering, no raw matches or diagnostics in output or summaries, zero writes on pair failure and no release builds or commit writes (FR-001, FR-002, FR-005, FR-007, FR-008, FR-011, FR-012, SC-004).
- [X] T005 [US1] In `code/tools/tests/test_publish_release.py`, cover copy errors before and after a write, lost responses, failed anonymous pull and changed or mismatched digests for each image. Assert failure status, per-image evidence, redaction, no further writes and rejection of a partial rerun (FR-002, FR-006, FR-008, FR-013).
- [X] T006 [US1] In `code/tools/scripts/verify_published_images.py`, enforce the [shared absence rule](contracts/publication.md#shared-publication-checks) for both `tag-free` and release reads. In `code/tools/scripts/publish_release.py`, validate inputs, check both sources and destinations and collect blockers per [data-model.md](data-model.md) `Run.ref`, `Run.commit`, `Run.mode`, `Run.version`, `Image.name`, `Image.repository`, `Candidate.image`, `Candidate.source`, `Candidate.digest`, `Candidate.destination`, `Candidate.lookup`, `Candidate.blockers` and `Pair.candidates` (FR-002, FR-005, FR-007, FR-012).
- [X] T007 [US1] In `code/tools/scripts/scan_publication.py`, share the bounded pinned scan for local builds and remote digests. Evaluate unfiltered JSON privately, block every secret and HIGH/CRITICAL vulnerabilities, fail on errors or incomplete coverage and emit only redacted categories. In `code/tools/scripts/publish_release.py`, scan both candidates and enforce the pair barrier per [data-model.md](data-model.md) `Candidate.scan` and `Pair.ready` (FR-005, FR-011, FR-012, SC-004).
- [X] T008 [US1] In `code/tools/scripts/publish_release.py`, report both expected digests before copying, apply each version by digest with Buildx, verify anonymous access and three-way digest equality, reconcile uncertain writes without retries and emit the contracted exit status and summary per [data-model.md](data-model.md) `Outcome.expected`, `Outcome.write`, `Outcome.verified` and `Outcome.observed` (FR-001, FR-006, FR-013).
- [X] T009 [P] [US1] In `docs/runbooks/image-publishing.md`, replace implicit bootstrap with separate maintainer setup and access verification for unreadable new packages. Document conclusive absence, shared scan thresholds, redaction and pair preflight. Give the repair owner concrete inspection, rescan, missing-only copy and verification steps using the original evidence, with stop conditions for conflicting or unknown results and no overwrite or deletion (FR-009, FR-013).

## Phase 4: User Story 3 — serialize conflicting publications (P1)

**Goal and independent test:** Show that the workflow groups protect all
registry operations for either shared key but not disjoint runs. Run workflow
contracts without invoking the real publishers.

- [X] T010 [P] [US3] In `code/tools/tests/test_verify_published_images.py`, exercise the classifier for main, manual branch/tag, exact and malformed tags, hostile refs and deletion. Assert both concurrency scopes, distinct prefixes, non-cancellation, same-SHA and moved-version exclusion and disjoint keys. Verify both images use the shared absence check, Trivy pin and redacted policy (all secrets, HIGH/CRITICAL vulnerabilities). A synthetic LOW secret must block the local push without exposing the match. Reject global severity filtering or raw report output. Only the guarded release job invokes the coordinator (FR-004, FR-005, FR-008, FR-010, FR-011, SC-004).
- [X] T011 [P] [US3] In `code/tools/tests/test_publish_release.py`, replay consecutive releases against the same fake version on different commits after full and partial publication. Assert fresh lookups and at most one write per image and tag (FR-002, FR-004, FR-008).
- [X] T012 [US3] Historical implementation in `.github/workflows/images.yml` added commit grouping, read-only classification and version grouping per [data-model.md](data-model.md) `Run.ref`, `Run.mode`, `Run.commit` and `Run.version`, plus the original role guards and publisher wiring. This shared workflow diff MUST NOT be retained in the final feature PR: after T038 proves the protected hold, transfer it to the dedicated CI-owner PR and apply current FR-010 permissions there. The checkbox records prior work, not authorization to retain or activate the workflow here (FR-001, FR-004–007, FR-010–012, FR-019, SC-004, SC-007).
- [X] T013 [P] [US3] In `docs/runbooks/image-publishing.md`, replace manual overlap prevention for normal runs with both group rules, moved-tag behavior, cutover from historical workflows and how to find and rerun a displaced waiter on the intended SHA. Preserve the separate int-copy precautions (FR-004, FR-009).

## Phase 5: User Story 2 — unpublished commit (P2)

**Goal and independent test:** Remove either or both source manifests,
assert the actionable summary and zero writes, restore them and rerun.

- [X] T014 [US2] In `code/tools/tests/test_publish_release.py`, test each missing-source combination and successful rerun after main publishes. Require all missing image names, the recovery instruction and no build or push; distinguish denial and network errors from absence (FR-003, FR-008, FR-012).
- [X] T015 [P] [US2] In `code/tools/scripts/publish_release.py`, specialize the preflight failure summary for confirmed missing sources per [data-model.md](data-model.md) `Candidate.blockers`. Tell the operator to let main publish the commit and rerun, with no build fallback (FR-003, FR-012).
- [X] T016 [P] [US2] In `docs/runbooks/image-publishing.md`, describe release-first ordering and rerun after the missing main publication, including recovery of a single failed matrix leg without rewriting the other (FR-003, FR-009).

## Phase 6: Cross-cutting validation

- [X] T017 Run [quickstart.md](quickstart.md) against `code/tools/tests/test_verify_published_images.py`, `code/tools/tests/test_publish_release.py` and `.github/workflows/images.yml`. Check the runbook against the recovery cases, validate action pins, project checks and Mermaid, and record results in the PR without publishing (FR-008, FR-009, SC-001–004).

## Review fixes

- [X] T018 [US1] Enforce complete scan coverage in release preflight and missing-tag repair: accept only verifiable single image manifests, fail closed on indexes, lists and ambiguous responses for either image, and cover both paths offline (FR-008, FR-011–013).
- [X] T019 [US3] Test the 128/129-character registry tag boundary and reject overlength versions in the read-only classifier before either output, retaining coordinator validation (FR-008, FR-010).
- [X] T020 [US1] Reject duplicate JSON members at any depth in Trivy reports. Exercise both local scans and paired releases with synthetic conflicting findings, fixed redacted failures and no release writes (FR-005, FR-008, FR-011–012).
- [X] T021 [US1] Reject duplicate JSON members in registry evidence, including nested 404 errors and tag lists. Verify offline that neither image can proceed on ambiguous evidence and errors remain redacted (FR-002, FR-005, FR-008, FR-012).
- [X] T022 [US1] Require a nonempty Alpine package inventory in the pinned scanner report and test incomplete inventories on both publication paths for each image (FR-005, FR-008, FR-011–012).
- [X] T023 [US1] Use one strict publication JSON decoder for registry evidence and scans. Reject nonstandard numeric constants and duplicate members at any depth with redacted errors on both paths (FR-005, FR-008, FR-011–012).
- [X] T024 [US1] Verify anonymous access to the manifest, configuration and every layer with bounded reads. Test unavailable content on both images and paths, partial release reporting and no further writes, preserving historical int-copy verification (FR-006, FR-008, FR-013).
- [X] T025 [US1] Preserve validated manifest evidence on failed anonymous reads in both publication paths. Report the observed digest separately from verification status; retain failure, partial publication and stop-on-error behavior (FR-006, FR-008, FR-013).
- [X] T026 [US1] Apply one five-minute verification deadline from anonymous authorization through content reads and release digest rechecks. Test slow authorization and late reads offline, including redacted partial reporting and stopped writes (FR-006, FR-008, FR-013).
- [X] T027 [US1] Require the pinned Trivy scanner to keep cached findings in memory. Check both local and remote invocations for each image without exposing reports (FR-005, FR-008, FR-011).
- [X] T028 [US1] Validate both post-copy tag manifests against their bytes and the single-manifest policy under the existing verification deadline. Preserve validated evidence and stop on either invalid recheck (FR-001, FR-006, FR-008, FR-013).
- [X] T029 [US1] Bound failed-copy readback time and body size separately from verification, preserving summary time. For either image, leave inconclusive writes unknown, redact failures and never retry or continue writing (FR-008, FR-013).
- [X] T030 [US1] Report the exact digest from the successful anonymous commit pull without another tag lookup. Verify both matrix images against a changed tag and preserve failed-pull evidence (FR-005, FR-006, FR-008).
- [X] T031 [US1] Stream and bound commit package and destination reads under one deadline from authorization. Test expiry and oversized responses for each image, with redacted inconclusive failures before build or write (FR-005, FR-008, SC-004).
- [X] T032 [US1] Charge setup and every publication phase to one release-job deadline, reserving time for the redacted summary. Exercise expiry before and after writes offline, preserving both outcomes and stopping further writes without retries (FR-008, FR-013).
- [X] T033 [US1] Check each version destination even after its source fails. Report confirmed duplicates alongside source blockers, never infer absence without a verified source, and test both packages with the existing release deadline and zero writes (FR-002, FR-003, FR-008, FR-012).
- [X] T034 [US1] Run every ambiguous-source regression for runtime and management with image-specific media and digest mismatches. Require a named blocker, no scan and zero writes for each case (FR-008, FR-012, T018).
- [X] T035 [US1] Stop and wait for the owned copy process group before reconciling a timeout. Test a launcher with a late-writing child and retain uncertainty when termination or the remote write cannot be confirmed (FR-008, FR-013).
- [X] T036 [US1] Require an unambiguous JSON error envelope before accepting a missing manifest. Cover contradictory media types and manifest fields on both commit checks, release preflight and failed-copy readback (FR-005, FR-008, FR-012, FR-013).
- [X] T037 [US1] Export and publish a single linux/amd64 manifest for each commit image, verify it against the scanned local build, and retain minimal Buildx provenance separately per image under Actions retention. Reject missing or mismatched evidence; preserve historical int-copy index support and existing scan, audit and permission gates (FR-001, FR-005–008, FR-010).

## Dependencies and execution order

`T001 → (T002 + T003) → US1 → US3 → US2 → T017`. The two P1 stories
share workflow wiring; keep the coordinator offline until both guards are
in place. US2 extends the common fail-closed path, not the write logic.
Run tests before their implementation and again at each checkpoint.

- **US1:** after T004–T005, T009 can proceed alongside T006 → T007 → T008.
- **US3:** T010 and T011 can run together, then T012 and T013 touch different files.
- **US2:** after T014, T015 and T016 can run together.

## Parent implementation strategy

The first demonstrable increment is US1 against the fake registry. Do not
ship it separately. Complete all phases, converge, pass CI and obtain the
separate reviews before maintainer merge. No task requires a live release.

## Phase 7: Reopened design — prerequisites

T001–T037 record the earlier work, not approval of the revision. **Stop
before T038** until the [analysis decisions](questions.md), independent
domain reviews and renewed approval of this design and task revision are
recorded in [gates.md](gates.md). Hold affected retries, repairs and
releases. No task here authorizes shared YAML, live infrastructure or
permission changes. For each future parent push run
`uv run --project code/tools --locked python code/tools/scripts/ci.py check`
(native CI): require all applicable checks and tools regressions to pass,
including the [focused cases](quickstart.md#parent-validation) for that
task. Record results via `gates.py log`, not in this list. Write behavior
tests first within the same push as their fix. Keep interim runbook
instructions read-only with the first affected change; do not wait for
T046 to withdraw unsafe operating guidance.

- [ ] T038 Record the trust model, independent review evidence and linked, separately owned platform and CI work in `specs/102-fix-release-image-tags/gates.md`. Require CI and release proof of a protected hold for both writers and direct manual copies including old refs, historical reruns and absent/invalid settings. Only then coordinate the dedicated CI-owner transfer of the existing workflow diff with its dependent workflow assertions in `code/tools/tests/test_verify_published_images.py`. Verify exact roles and hold coverage there, no lost tests or shared YAML in the final parent diff, and green checks on both sides. Stop if a safe transfer sequence is not proved. Replace write recovery guidance in `docs/runbooks/image-publishing.md` with read-only escalation; inspect for any remaining bypass. No live action or workflow edits authorized here (FR-009–010, FR-019, FR-017–018, SC-007).

## Phase 8: US1 — interrupted copies and content proof (P1)

**Independent test:** terminate a local launcher that has a child and
verify valid and corrupt synthetic images without registry access. Never
report a complete pull on matching stored hashes alone.

- [ ] T039 [P] [US1] In `code/tools/tests/test_copy_process.py` demonstrate a signalled disposable launcher can leave a child able to write a delayed marker. Require a deterministic handshake and bounded fixture cleanup. Test the real cleanup guarantee in T041 (FR-014, SC-005).
- [ ] T040 [P] [US1] In `code/tools/tests/publication_fixtures.py` and `code/tools/tests/test_verify_published_images.py` add valid tar/config fixtures and matching-hash corrupt variants for each supported encoding. Independently verify fixture hashes, sizes and intended corruption without requiring the future verifier (FR-015, SC-006).
- [ ] T041 [US1] After T039, test signals in `code/tools/tests/test_copy_process.py` and `code/tools/tests/test_publish_release.py` then update `code/tools/scripts/copy_process.py` and `code/tools/scripts/publish_release.py` to retain group ownership through signal cleanup and distinguish positive failures, timeouts and interrupted outcomes. For both images require no delayed marker, readback only after confirmed stop, unknown on 404 or unconfirmed stop, matching evidence, no retry, both summary rows and reporting reserve. Preserve [data-model.md](data-model.md) `Outcome.write`, `Outcome.observed` and `Outcome.verified` (FR-013–014, SC-005).
- [ ] T042 [US1] After T040 and T041, switch to valid fixtures and add failing cases for wrong encoding, ordered DiffIDs, malformed input, time and size limits in `code/tools/tests/test_verify_published_images.py`, `code/tools/tests/test_publish_release.py` and `code/tools/tests/test_copy_int_images.py`, then implement the [content proof](contracts/publication.md#content-proof) in `code/tools/scripts/verify_published_images.py`. Cover both paths, partial status, no later writes, safe redaction and historical child verification (FR-005–008, FR-013, FR-015, SC-006).

## Phase 9: US3 — block late writes across runs (P1)

**Independent test:** let A settle after B observes a missing tag. Assert
one total write and zero B writes with a shared fake primary; a separate
unrelated destination remains available.

- [ ] T043 [US3] In `code/tools/tests/test_publish_release.py` and `code/tools/tests/test_verify_published_images.py` verify the offline registry recorder can return absence before a delayed write settles, for both packages, commit and moved version. Require the trace to distinguish pending from confirmed writes. This tests the fixture only; no dependence on the proposed child (FR-002, FR-004–005, FR-012–014, FR-017–018, SC-003, SC-005).
- [ ] T044 [US3] Implement the approved insert-only adapter in `code/tools/scripts/publication_state.py` and its isolated tests in `code/tools/tests/test_publication_state.py`. Map [data-model.md](data-model.md#persistent-evidence) `Destination.key`, `Claim.slot`, `Claim.identity`, `Claim.expected`, `Decision.binding`, `Decision.disposition` and `Decision.audit`. Verify conditional conflicts, record limits, epoch and complete reads, redaction, no fallback, publisher read/insert-claim/read-decision permissions, and denied decision writes or claim clearing (FR-017–018).
- [ ] T045 [US3] Integrate T044 with `code/tools/scripts/publish_release.py` and commit/repair entry points under `code/tools/scripts/`. Require both exclusive claims before either release write, independent commit guards, no replay after failure, and the same guarded missing-only repair. Cover [data-model.md](data-model.md) `Pair.ready`, `Candidate.blockers` and `Outcome.write`. Block integration until the protected hold and dedicated CI/platform prerequisites are independently reviewed and approved (FR-001–005, FR-010, FR-014, FR-017–019).
  First use T043 in `code/tools/tests/test_publish_release.py` and `code/tools/tests/test_verify_published_images.py` against the actual guarded logic with fake dependencies. Require zero successor writes on both paths and packages after cancellation, lost acknowledgement, simultaneous inserts, partial reservations, stale or unauthorized clearance, prior publication or inaccessible state. Include manual repair. No live dispatch.

## Phase 10: US2 — recovery and continuity (P2)

**Independent test:** first block on a missing source, then restore it.
An unresolved write still blocks; authorized clearance only permits a
fresh preflight.

- [ ] T046 [US2] In `code/tools/tests/test_publish_release.py` cover simultaneous missing-source and hold diagnostics, false clearance, proven non-dispatch and partial recovery. Keep interim `docs/runbooks/image-publishing.md` recovery read-only; after separately authorized activation, document missing-only repair with audited clearance, fresh checks and a new exclusive claim, plus owner escalation, cutover inventory, no blind reruns, incident evidence and rollback without removing holds (FR-003, FR-009, FR-013, FR-017–019).

## Phase 11: Integration and closure

- [ ] T047 [US1] In `code/tools/scripts/test_images.py` and `code/tools/tests/test_image_scans.py` exercise the [isolated Linux round trip](quickstart.md#isolated-linux-round-trip) for both canonical exports and real `code/tools/scripts/commit_provenance.py` checks. Assert usable content and unchanged digests, negative evidence, loopback-only destinations, owned cleanup, unchanged health/browser and audit gates. Coordinate any shared workflow edits separately; missing actual CI evidence blocks completion (FR-001, FR-005–008, FR-016, SC-001, SC-006).
- [ ] T048 Run `specs/102-fix-release-image-tags/quickstart.md` including the new state tests and require both real smoke proofs on the reviewed head. Update `docs/testing.md`, `docs/runbooks/image-publishing.md` and `specs/102-fix-release-image-tags/gates.md` with evidence, limitations, independent reviews and pending activation owner. Keep recovery read-only until protected cutover evidence is complete. Do not activate or publish (FR-008–010, FR-014–019, SC-001–007).

**Dependencies:** T038 precedes all new parent work. T039 and T040 can run in
parallel, then T041 → T042 (shared release tests). T043 → T044 → T045 depends on those
outcomes; T046 follows T045. T047 requires T041–T042, approved CI
coordination and a test-only state boundary; it can run alongside T046.
T048 follows both. No partial rollout of an unguarded publisher.
