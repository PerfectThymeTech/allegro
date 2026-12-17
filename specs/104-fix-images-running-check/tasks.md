# Tasks: verify configured and serving images (#104)

**Inputs:** [Spec](spec.md), [plan](plan.md), [research](research.md),
[observations](data-model.md), [report contract](contracts/images-running.md)
and [validation guide](quickstart.md). Paths below start at the repository root.
Start only after human approval. Keep every regression enabled throughout.

## Phase 1: Setup — reproduce both false passes

- [X] T001 In `code/tools/tests/test_check_environment.py`, add failing `images_running` cases for a wrong repository with the right tag and an expected template with an older serving image. Supply fake reviewed pins and revision lists for both apps, use zero wait, and demonstrate the old checker returns `pass` in both cases (FR-002, FR-003, FR-007, SC-001).

## Phase 2: Foundation — establish the regression baseline

- [X] T002 Extend `case`, `good_world` and `Fake` in `code/tools/tests/test_check_environment.py` with independent template and revision images, consistent named and list reads, request recording, scripted traffic changes and an advancing fake clock/sleep. Preserve the existing good report and failed-pull tests. Cover the single-mode response shape from `research.md` with synthetic data; distinguish simulated from observed evidence.
- [X] T003 Before editing production code, parameterize `images_running` regressions in `code/tools/tests/test_check_environment.py` for wrong host, same digest in a different repository (template and serving revision separately), inactive and unhealthy recipients on the expected image, a stale minority split and no traffic. Record which assertions fail on the old checker in the PR (FR-002, FR-003, FR-007, SC-001).

## Phase 3: US1 — reject a wrong configured reference (P1)

**Independent test:** matching tag and digest pins pass the template comparison;
wrong registry, repository or version fails immediately with both references.

- [X] T004 [US1] In `code/tools/tests/test_check_environment.py`, test correct tags and digests, a stale manifest version, host versus path case, path prefixes, extra digest suffixes, missing pins/apps/containers and wrong versions. Assert no sleep, app identity, expected and actual values and the newest pull reason on mismatch (FR-001, FR-002, FR-004, FR-005, FR-009).
- [X] T005 [US1] In `code/tools/scripts/check_environment.py`, join both apps and construct expected references per `data-model.md` (Expected pin: `image.repository`, `image.tag`, `image.digest`; App: `manifest.container_apps[key].name`, `manifest.container_apps[key].id`). Fail closed for incomplete input without trusting the manifest suffix (FR-001, FR-005).
- [X] T006 [US1] Replace suffix matching in `code/tools/scripts/check_environment.py` with one reusable reference comparison per `data-model.md` (App: `properties.template.containers[0].image`, `properties.latestRevisionName`). Report wrong templates immediately with safe app, expected, actual and newest failure details; run US1 tests (FR-002, FR-004, FR-009).

## Phase 4: US2 — verify every serving revision (P1)

**Independent test:** with a correct template, stale traffic fails at expiry
and a timely move passes. A healthy newest revision cannot hide a bad recipient.

- [X] T007 [US2] In `code/tools/tests/test_check_environment.py`, test the ARM contract in `contracts/images-running.md`: split across pages, zero weights, missing/invalid fields, detail lookup, failed reads and unsafe or cyclic continuation links. Assert fixed app-specific failures and no requests outside the collection (FR-003, FR-005).
- [X] T008 [US2] In `code/tools/tests/test_check_environment.py`, assert both apps' pass details, correct served digest pins, multiple simultaneous failures, newest and served reasons, health parity including max scale, and exclusion of synthetic secrets from settings, malformed fields, free text and exceptions in `run_checks` (FR-003–FR-007, SC-002, SC-003).
- [X] T009 [US2] Drive both checks in sequence in `code/tools/tests/test_check_environment.py`. Assert elapsed time, sleeps and per-app reads for partial and exhausted windows, failed health, expiry during a read, a successful move, two stale apps, mixed immediate failures and a template change during retry. Verify one final observation and no new timer (FR-007, FR-009, SC-004).
- [X] T010 [US2] Add bounded paged revision reads in `code/tools/scripts/check_environment.py` per `contracts/images-running.md` and `data-model.md` (Revision: `name`, `properties.trafficWeight`). Select all recipients before health checks, complete partial serving detail by name and translate incomplete reads to fixed failures (FR-003, FR-005).
- [X] T011 [US2] Share the health and safe reason logic with `revision_state` in `code/tools/scripts/check_environment.py`. Apply `data-model.md` (Serving state: `properties.template.containers[0].image`, `properties.active`, `properties.healthState`, `properties.runningState`, `properties.runningStateDetails`) and the US1 comparator to each recipient. Aggregate all failures, including unhealthy newest reasons, or every served reference in one unchanged `Check` envelope (FR-003–FR-006).
- [X] T012 [US2] In `code/tools/scripts/check_environment.py`, share the rollout deadline per `data-model.md` (Rollout: `Context.wait_seconds`, monotonic deadline). Cap both sleeps, re-read only apps waiting on stale traffic, and preserve immediate decisions, latest-health behavior and check order. Run the complete checker tests (FR-007, FR-009, SC-001, SC-004).

## Phase 5: US3 — replace manual inspection with report evidence (P2)

**Independent test:** follow verification using only a passing two-app report.
Every reference requested by the runbook is present without opening the portal.

- [X] T013 [P] [US3] Update both “One-time copy of the int tags” and “Verify the deployment” in `docs/runbooks/image-publishing.md`. Preserve exact pulls, both required checks and rollback; replace the suffix warning and portal inspection with recording every served reference from pass detail (FR-006, FR-008, SC-003).
- [X] T014 [P] [US3] Describe both comparisons, activity and health, the shared window, failure handling and the runbook link in `docs/environments.md`. Distinguish rollout waiting from CI and apply duration (FR-008, FR-009, SC-002).

## Phase 6: Cross-cutting verification

- [X] T015 Run `specs/104-fix-images-running-check/quickstart.md` offline checks and the existing `code/tools/scripts/verify_docs.py` documentation check. Compare the fake report with the runbook, record before/after regression results and check the unchanged deployment workflow contract. Before merge, use the two accepted `Single` serving observations (integer `100` each), verify automated coverage for explicit zero, missing and invalid historical weights, and confirm the deployment maintainer's pending one-time follow-up in `docs/runbooks/image-publishing.md`. Only live historical evidence is deferred: neither list returned history, so historical weights remain unverified. Do not deploy, create revisions or change traffic (FR-003, FR-005, FR-007, FR-008, SC-001–SC-004).

## Dependencies and delivery

`T001 → T002–T003 → US1 → US2 → US3 → T015`. The first testable
increment is US1; it is not sufficient to ship. US1 and US2 share the
comparator, checker and test file, so serialize edits. After each story,
its independent cases can run alongside the existing report-format tests.
For US3, T013 and T014 can run in parallel in separate files. Validate the
whole change before convergence, independent review and human merge.
