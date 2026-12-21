# Tasks: Offline rollout evidence for `int`

## Phase 1: Setup

Use the existing prepared tools environment per [quickstart](quickstart.md).
No scaffolding, downloads, live credentials or environment changes. Tests come
first within each change; push only with its checks passing.

## Phase 2: Foundation — capture without changing delivery

- [X] T001 Add parity tests in `code/tools/tests/test_check_environment.py`, then optional structured capture in `code/tools/scripts/check_environment.py` at the existing health, snapshot and recipient decisions (FR-003–004; [data-model.md](data-model.md) `App.snapshot`, `App.recipients`). Include split failures, later-page recipients, explicit zeros, unreadable pages and retry replacement without extra reads or a second selector.
  Check: `uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_check_environment.py code/tools/tests/test_terraform_delivery.py` (existing suites in [quickstart](quickstart.md)); results, check details, request sequence and shared deadline stay unchanged with capture on or off.

## Phase 3: US1 — Find a stale rollout (P1)

Goal: replay both apps without live access. Test the internal result without a renderer.

- [X] T002 [US1] In `code/tools/tests/test_rollout_report.py`, first test binding and isolation, then add the named cases and in-memory access with simulated clock to `code/tools/scripts/rollout_report.py` with a purpose docstring (FR-001–002; [data-model.md](data-model.md) `Case.binding`, `Case.later_failure`, `Replay.samples`). Include missing, mismatched, mixed, superseded and out-of-window evidence; make live clients, network, credentials and deployment inputs fail the tests if touched.
  Check: run the pytest command in [quickstart](quickstart.md) and `uv run --project code/tools --no-sync python code/tools/scripts/check_modules.py --strict --only tools` (strict module hook in `code/.pre-commit-config.yaml`); invalid fixtures rejected, no external calls or module findings.
- [X] T003 [US1] Extend `code/tools/tests/test_rollout_report.py` first, then connect `code/tools/scripts/rollout_report.py` to both rollout checks on one context (FR-003–004; [data-model.md](data-model.md) `Replay.samples`, `App.snapshot`, `App.recipients`). Cover tag and digest matches, wrong repository/template, persistent and recovered 1% splits, failed pull, inactive or unhealthy recipients, invalid totals, duplicate or missing pages, denied reads and conflicting named reads.
  Check: `uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_rollout_report.py code/tools/tests/test_check_environment.py code/tools/tests/test_terraform_delivery.py` ([quickstart](quickstart.md)); only complete matches pass, one simulated deadline including health waits, no stale rows or fallback on errors.

## Phase 4: US2 — Cite the right result safely (P1)

Goal: verify presentation independently with synthetic results, then exercise the command.

- [X] T004 [US2] Write output and argument tests in `code/tools/tests/test_rollout_report.py` before exposing the [report command](contracts/report.md) in `code/tools/scripts/rollout_report.py` (FR-001–002, FR-005–006; [data-model.md](data-model.md) `Case.later_failure`, `Report.result`). Check the headline, grouped rows and column order, absent versus explicit zero history, skipped probes, later failure precedence, reason/action pairs and exit codes. Inject private markers and hostile text into inputs and failures; check stdout, stderr and logs. Add invocation, citation, interpretation, recovery and control-plane limits to `docs/environments.md` in the same commit (FR-007).
  Check: run the pytest and `rollout_report.py --case healthy` commands in [quickstart](quickstart.md), then repeat for its full case table and an invalid argument; expect the listed statuses, no unsafe output and guidance for each failure.

## Phase 5: Cross-cutting validation

- [X] T005 Check `docs/environments.md` against [the contract](contracts/report.md) and all [quickstart](quickstart.md) cases (SC-001–003). Repeat the quickstart pytest command; require passing checker, delivery and report suites. Manually compare `git diff origin/main...HEAD -- .github code/infra` with the planned empty diff and confirm no live invocation was introduced. Record results in gate history, not this file.

## Dependencies and delivery

T001 → T002 → T003 (offline comparison MVP) → T004 → T005. No parallel
commits: US1 shares the replay code and US2 consumes its final state. Within
US1, healthy and adverse fixtures can be exercised independently; within US2,
check layout and leakage separately. Both stories are required before merge.

## Phase 6: Convergence

- [X] T006 [US1] Preserve a failed latest revision on the final traffic retry even at 0% per FR-003–004 and SC-001 (partial). First add a regression in `code/tools/tests/test_rollout_report.py`: at 300s in `recovered`, the latest runtime revision has `ErrImagePull` at 0% while two healthy matching recipients serve 99% and 1%. Use existing observations in offline replay/capture without extra reads, another selector or delivery changes.
  Check: run the [quickstart](quickstart.md) pytest command. Expect exit 1 with `pull_failed` for the latest revision, both matching recipient rows intact, and unchanged healthy recovery and delivery parity.
- [X] T007 [US1] Reject out-of-range weights on named reads before health retries per FR-003–004 and SC-001 (partial). First test an initially unhealthy named revision with `trafficWeight` −1 or 101 followed by a healthy sample at 10s in `code/tools/tests/test_rollout_report.py`. Enforce the integer 0–100 range when present in `code/tools/scripts/rollout_report.py` without changing delivery checks.
  Check: run the [quickstart](quickstart.md) pytest command. Both malformed cases must exit 1 with `invalid_evidence`, never a recovered pass; valid boundary weights and legitimate health retries still work.
