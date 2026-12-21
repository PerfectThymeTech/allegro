# Tasks: Conversation-records qualification

Use the [plan](plan.md) and [contract](contracts/qualification.md) after
independent domain reviews and human intent approval. No live operations.
Write the tests first within each change. **Tools** below means
`uv run --locked --project code/tools pytest code/tools/tests -q`
(`code/tools/scripts/ci.py` check). For workflow changes also run
`python3 tooling/ci/check_action_pins.py` and the workflow lint step from
`.github/workflows/ci.yml`; expect no errors. Retain all required CI.

## Phase 1: Setup — identify the protected boundaries

- [ ] T001 Inventory actual defaults, checks, publisher, dispatch, reusable, direct and alternate write routes against pinned #182 and #291 inputs in `specs/287-records-qualification/research.md` (FR-001, FR-008). Check manually against `code/infra/environments/`, `.github/workflows/` and `code/tools/scripts/terraform_delivery.py`; identify each enforcement point or denial and external owner evidence. Stop on missing coverage, not on outstanding timing alone.

## Phase 2: Foundation — one safe-off decision

- [ ] T002 Test fresh and populated state, unknowns, invalid settings, enabling changes and destructive disablement in `code/tools/tests/test_records_qualification.py`, then implement the effective-input and effect comparison in `code/tools/scripts/records_qualification.py` (FR-003–004). Tools: only proven inactive or non-destructive return to off avoids qualification; ambiguous or destructive effects stop.

## Phase 3: US1 — prove inactive merge (P1)

Independent test: a changed environment, loss count or caller response must
block while an unchanged inactive candidate retains all existing checks.

- [ ] T003 [US1] Exercise [data-model.md](data-model.md) Inactivity evidence in required `code/tools/tests/test_records_qualification.py` against all checked-in environments including `int`, runtime defaults and effective Terraform inputs. Cover absent/false, invalid, upgrade and rollback, preserving admission, history, ordering, retention, status, resources, grants, costs and independent audio (FR-002–004). Document evidence ownership in `docs/testing.md`. Tools: reject any new metadata effect, environment omission or unrecognized state; distinguish pre-#182 absence from an incomplete integration.
- [ ] T004 [US1] Guard full suite selection in `code/tools/tests/test_static_checks.py` against `.github/workflows/ci.yml` and `code/tools/scripts/ci.py` (FR-001–002). Tools: catch exclusions, skipped checks or weakened timing requirements; verify the integrated caller, privacy, security, compatibility, rollback and non-timing loss assertions in T009. Never waive a failing check.

## Phase 4: US2 — qualify, authorize and recheck (P1)

Independent test: valid fixtures at both limits pass verification only.
Every route refuses enabling without a subsequent matching owner decision.

- [ ] T005 [P] [US2] Test immutable runtime receipt creation in `code/tools/tests/test_verify_published_images.py`, then emit and retain the verified source/digest binding from `code/tools/scripts/verify_published_images.py` and `.github/workflows/images.yml` (FR-007; [data-model.md](data-model.md) Candidate). Tools: no receipt for missing or inconsistent provenance; preserve scans, holds, immutability and privileges.
- [ ] T006 [P] [US2] Use offline fixtures independently of #182 to add contract tests in `code/tools/tests/test_records_qualification.py` and verification in `code/tools/scripts/records_qualification.py` for [data-model.md](data-model.md) Candidate and Qualification (FR-005–007). Tools: recompute all 20 groups, accept exact limits and reject a single bad group, incomplete native run, wrong boundary, parity/loss error, insufficient resolution, hostile report, replay, fixture in trusted delivery or changed identity. Assert sanitized refusals.
- [ ] T007 [US2] Require the pinned, reviewed #182 test-only exporter and passing matching contract tests per [quickstart step 1](quickstart.md). Test job isolation, origin and completeness in `code/tools/tests/test_records_qualification.py`, then wire protected `.github/workflows/records-qualification.yml` to that exporter and trusted aggregation in `code/tools/scripts/records_qualification.py`. Document conditions and retention in `docs/testing.md` (FR-005–007). Tools: require both native jobs, 25 real caller pairs each and verified publisher inputs; missing or changed exporter, skipped work or changed policy cannot yield success. No log parsing, PR credentials or deployment.
- [ ] T008 [US2] Test all T001 paths in `code/tools/tests/test_terraform_delivery.py`, then enforce [data-model.md](data-model.md) Authorization and Apply in `.github/workflows/terraform-app-environment.yml`, `.github/workflows/terraform-deploy.yml` and `code/tools/scripts/terraform_delivery.py` (FR-004, FR-007–010). Add the confirmed two-branch Mermaid flow, separate reviews/live evidence, owner, refusal and recovery instructions in `docs/runbooks/terraform-delivery.md`; link from `docs/testing.md`. Tools: fake apply only after exact verification then owner authorization for that environment and audience, or proven safe off. Deny drift, substitution, bypass, stale upgrade/rollback, replay and unavailable evidence before effects. Trace both branches manually to shared recovery and merge to “Recording still off”.
  At plan and apply derive the [full runtime audience](data-model.md) independently and match it to the qualified candidate, owner decision and saved plan. Test unknown routes, narrower approval and routing drift at each checkpoint; expect zero enabling effects.

## Phase 5: Integrated proof — both stories required

- [ ] T009 Recheck T007's pinned, reviewed #182 test-only exporter and passing matching contract tests before rehearsing [quickstart.md](quickstart.md) on pinned combined sources with the actual #182 caller and infrastructure tests (FR-001–010, SC-001–004). Run both documented commands; record pins, results including timing failures, route coverage, actual-state comparison links and remaining obligations in `specs/287-records-qualification/research.md`. Verify zero enabling effects on refusals, correct simulated pass, safe recovery and unchanged merge protections. Missing controls, proof or owner evidence block cutover; restore original timing on regression. Keep #287 open until enforced. Leave T065 and any approved linked handoff to #118.

## Dependencies and delivery

T001 → T002 → US1 (T003 then T004) → US2 (T005 and T006 in parallel,
then T007 → T008) → T009. US1 is the first testable checkpoint, not a
cutover. Its environment and suite checks can run concurrently. US2's
publisher and verifier tasks have disjoint files and share the contract.
Neither story alone permits latency deferral or activation.
