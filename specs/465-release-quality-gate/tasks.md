# Tasks: Console v2 · Releases: check the quality result before publishing

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [the contract](contracts/quality-gate.md)

Each task is one pushed commit with its tests first. `main` is merged with #466 before T001, and again
before the last push. Models and runtime are stand-ins in all tests, and browser tests wait for what the
page shows, never for a time. Results go into the ledger history (`gates.py log`), never into this file.

## Phase 1: Foundation

- [ ] T001 Move the answer about a draft or a version into the one reader, the new `code/management/management_app/services/quality_result.py`, without a change of the Quality page: which run counts and whether it is out of date from `code/management/management_app/services/quality_runs.py`, which state that is from `code/management/management_app/state/quality.py`, and the fingerprint of a loaded draft from `code/management/management_app/services/test_revisions.py`. Add the last result of a dataset: its query in `code/management/management_app/adapters/evaluation_run_store.py` and its count in `code/management/management_app/services/run_summary.py`. States and rules are under "Quality result" in [data-model.md](data-model.md) (FR-002, FR-003, FR-005, FR-014, FR-016)
  - The tests of #466 aren't changed. They prove that the page stays the same.
  - Tests first in the new `code/management/tests/integration/test_quality_gate.py`: one row for each state of the reader, for a draft and for a version; a draft that is changed and changed back; the last result of a dataset for its starter, another editor and a tester, where a newer cancelled or stopped run and a run on another person's draft don't count. In `code/management/tests/unit/test_run_summary.py`: rows for the count of a dataset.
  - Check: `uv run --locked pytest tests/integration/test_quality_gate.py tests/integration/test_quality_runs.py tests/unit/test_run_summary.py tests/browser/test_quality.py` ([quickstart.md](quickstart.md)) passes in `code/management`, and `git diff` shows no change in the existing tests of the Quality page.

## Phase 2: User Story 2 — Require the result (P1)

**Goal**: In an environment that requires the gate, only content that passed goes live. **Independent test**: require the gate and send publish requests directly to the server.

- [ ] T002 [US2] Add the setting and the check on publishing: `CALLER_QUALITY_GATE` with its rule under "Setting" in [data-model.md](data-model.md) in `code/management/management_app/settings.py`, `code/management/management_app/live.py` and `code/management/management_app/services/apply_default_prompts.py`, the wiring in `code/management/management_app/composition.py`, the condition in `code/management/management_app/adapters/configuration_repository.py` and `code/management/management_app/adapters/draft_repository.py`, the question for the result in `code/management/management_app/services/drafts.py`, the codes of [the contract](contracts/quality-gate.md) in `code/management/management_app/api/configuration.py` and their sentences in `code/management/management_app/services/issue_wording.py`. Describe the setting, its start conditions, what an environment needs before it and every refusal in `docs/configuration-guide.md`, and the check in `docs/security.md` (FR-003, FR-004, FR-007, FR-009 to FR-011, FR-016 to FR-018, FR-021)
  - Tests first in `code/management/tests/integration/test_quality_gate.py`: one table with every row of "Publishing where the gate is required", sent directly to the server, each with the gate required and not required; a refusal leaves the live version and the draft as they were. A draft that changes after its run, also after the page has read "passed", is refused, and published once it is changed back. A draft that uses a newer field for the first time passes and is published. Another editor's draft with the same content is "not run". With the approval of #355 required too, each unmet condition gives its own reason. Session, access token and the command are refused without a draft, and the first configuration works. A tester and someone without a role are refused as before, and no result is read for them. Known text is in no log, trace or audit record.
  - `code/management/tests/unit/test_live_settings.py`: the start is refused without drafts, without evaluation and for another value, and without the setting the reviewed fingerprint is the one of today. Add the setting to `code/tools/tests/test_application_settings_contract.py`, and to the assertion in `code/infra/terraform/app_environment/tests/composition.tftest.hcl` that no environment sets it.
  - Check: `uv run --locked pytest tests/integration/test_quality_gate.py tests/integration/test_release_approval.py tests/integration/test_audit_privacy.py tests/integration/test_live_composition.py tests/contract/test_drafts.py tests/unit/test_live_settings.py` ([quickstart.md](quickstart.md)) passes in `code/management`, and `uv run --project code/tools --locked pytest code/tools/tests/test_application_settings_contract.py` from the repository root. The `terraform` job of `Project checks` runs the changed assertion (`verify_terraform.py check`, `docs/testing.md`).

## Phase 3: User Stories 1 and 4 — See the result (P1, P3)

**Goal**: Editors see the result where they publish, and find a failed run from the Overview. **Independent test**: finish a failed run on a draft and one on the live version, and open the three pages.

Releases and the Overview read the same answer of the server, so both stories are built together.

- [ ] T003 [US1] Show the result: the field `quality` of [the contract](contracts/quality-gate.md) in `code/management/management_app/services/drafts.py`; the row, the warning, the reason at the button and the fix of `_reset()` in `code/management/management_app/state/release_card.py` and `code/management/management_app/components/release_card.py`; the rule in `code/management/management_app/services/attention.py`, handed over with `_look` in `code/management/management_app/state/overview.py`; **Last result** in `code/management/management_app/state/datasets.py`. Describe the three places in `docs/management-frontend.md` (FR-001, FR-004, FR-006, FR-008, FR-014 to FR-017, FR-019 to FR-021)
  - Tests first in `code/management/tests/integration/test_quality_gate.py`: the review of a draft has the result for its owner, comes without delay beyond 5 seconds when the result can't be read, and has no such field without the evaluation setting; another editor and a tester learn nothing of a run on a draft from the review, the drafts, the datasets or the Overview.
  - Tests first in `code/management/tests/unit/test_release_card_state.py`: required and not required for a passed and a failed result, the order of the reasons, and no revision number after a failed check. In `code/management/tests/unit/test_attention.py` and `code/management/tests/unit/test_overview_state.py`: the live version, the draft, both and neither; one of them can't be read; without the evaluation setting the card doesn't keep loading. In `code/management/tests/unit/test_datasets_state.py`: passed, not run, scores missing, not readable.
  - Tests first in `code/management/tests/browser/test_release_card.py`: the one keyboard journey of [quickstart.md](quickstart.md) in both themes; axe finds nothing, and nothing overlaps at 1440 and 320 px.
  - Check: `uv run --locked pytest tests/integration/test_quality_gate.py tests/unit/test_release_card_state.py tests/unit/test_attention.py tests/unit/test_overview_state.py tests/unit/test_datasets_state.py tests/browser/test_release_card.py` ([quickstart.md](quickstart.md)) passes in `code/management`.

## Phase 4: User Story 3 — Hear that a run has finished (P2), and proof

**Goal**: The person who started a run hears how it ended. **Independent test**: finish and stop a run as one editor and read the notifications of two editors.

- [ ] T004 [US3] Send the notification: the type with the rules of `quality-run.id`, `quality-run.audience`, `quality-run.onlyFor`, `quality-run.person`, `quality-run.revision`, `quality-run.tested` and `quality-run.outcome` in `data-model.md`, in `code/management/management_app/models/notifications.py`; its two titles in `code/management/management_app/services/notifications.py`; and the two places that send it in `code/management/management_app/services/evaluation_runs.py` and `code/management/management_app/services/judging.py`. Add the diagram of the plan under "Evaluation Module" in `docs/architecture.md` with a link to it from `docs/management-frontend.md`, and the new tests to `docs/testing.md`. Merge `main`, and run all checks and the tests of [quickstart.md](quickstart.md) (FR-012, FR-013, FR-016, FR-018 to FR-021)
  - Tests first in `code/management/tests/unit/test_notifications.py`: only this type takes the two fields, and events of today keep their exact form.
  - Tests first in `code/management/tests/integration/test_quality_gate.py`: a scored run, a run without judges and one for each reason of a stop send one event to their starter only, also when the end is handled twice; a cancelled run and one of the Simulated callers page send none; a notification that can't be stored changes nothing of the run; known text is in no event or log. One test compares the answer of the Quality page, the review, the dataset, the Overview's rule and the event for a passed, a failed and an unscored run.
  - Search `code/infra` and `.github` for `CALLER_QUALITY_GATE`. Expected: only the assertion that no environment sets it.
  - Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py check` (`docs/testing.md`) passes from the repository root, and so do the tests in [quickstart.md](quickstart.md).

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-006, FR-008, FR-015, FR-020, SC-001, SC-007 | T003, T004 |
| FR-002, FR-005 | T001 |
| FR-003 | T001, T002 |
| FR-004 | T002, T003 |
| FR-007, FR-009, FR-010, FR-011, SC-002, SC-003 | T002 |
| FR-012, FR-013, SC-004 | T004 |
| FR-014 | T001, T003 |
| FR-016, SC-005 | T001, T002, T003, T004 |
| FR-017 | T002, T003 |
| FR-018, SC-006 | T002, T004 |
| FR-019 | T003, T004 |
| FR-021 | T002, T003, T004 |

Tasks run in order, and none runs beside another: T002 to T004 all need the reader of T001 and share its
test file. T001 and T002 give the server everything it needs to refuse a publish. T003 makes it visible.
