# Tasks: Distinct stacked chart names

## Phase 1: US1 — Identify each series by name (P1)

After approval, run T001 → T002 in order. This single story needs no new
setup or parallel work. Use the [prepared test runner](quickstart.md).

- [X] T001 [US1] Reproduce FR-001 in `code/management/tests/unit/test_charts.py`.
  Exercise `legend` and `stacked_area` with identical and whitespace-padded
  duplicates and otherwise valid input. Expect `ValueError` without the
  supplied names. Include a distinct pair with surrounding whitespace
  to verify original display text (FR-002).
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick`
  ([testing guide](../../docs/testing.md)). Only duplicate cases should fail
  because no error is raised. T002 must restore green.
- [X] T002 [US1] Enforce [Series.name](data-model.md) in `legend` in
  `code/management/management_app/components/charts.py` per the [contract](contracts/chart.md).
  Preserve [Series.tone and Series.counts](data-model.md) and document the
  rejection rule in `docs/management-frontend.md`. Rerun T001's quick check:
  all tests must pass, including existing peak and tie cases. Then run
  `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
  ([testing guide](../../docs/testing.md)). Require a passing suite including
  `test_traffic_gallery` in `code/management/tests/browser/test_display.py`
  for FR-002 and FR-003. Verify SC-002 and SC-003 once there, without
  changing the fixture. Record results in ledger history.
