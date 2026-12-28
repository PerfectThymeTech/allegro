# Tasks: Console v2 Conversations - export events

After approval, run T001 → T002 → T003. Each is one commit that leaves every check green,
with its tests written first. Paths are under `code/management/` unless they start with
`docs/` or `code/`. Commands run there unless the task says otherwise, and `ci.py` as in the
[quickstart](quickstart.md), which has the expected results. Merge `main` before T001 and
before the last push.

## Phase 1: US2 — A record of every export (P1)

Independent test: an export record is stored with exactly its fields, and all other audit
records stay as they are.

- [X] T001 [US2] Add the export record to `management_app/services/audit.py` with
  `data-model.md` `ExportAudit.action`, `ExportAudit.reason_code`,
  `ExportAudit.filter_names` and `ExportAudit.conversation_count` (FR-007), and the log event
  to `management_app/observability.py` with `data-model.md` `ExportEvent.outcome`,
  `ExportEvent.duration_ms` and `ExportEvent.count`, and its row in
  `docs/runbooks/monitoring.md` (FR-010).
  Cover in `tests/unit/test_configuration_bootstrap_audit.py` and
  `tests/unit/test_observability.py`: a stored export record, one that lacks a new field, a
  value instead of a filter name, a count of 0 and 1,001, another action that carries a new
  field, a stored older record that is byte for byte the same, and a log event that refuses
  anything but outcome, duration and count.
  Check: `uv run --no-sync python -m pytest -q
  tests/unit/test_configuration_bootstrap_audit.py tests/unit/test_observability.py
  tests/integration/test_audit_privacy.py` passes; the new cases fail before the change.

## Phase 2: US1 — Download matching conversations (P1)

Independent test: a known set of conversations gives a file that holds each of them once,
and no failure or missing role gives a file.

- [X] T002 [US1] Add `management_app/state/conversation_export.py` as in
  [How an export runs](plan.md#how-an-export-runs), with the file of
  [the contract](contracts/export-file.md) and the messages of the spec (FR-002 to FR-009).
  Fill the record as in `data-model.md` `ExportAudit.id`, `ExportAudit.timestamp`,
  `ExportAudit.outcome`, `ExportAudit.actor_ref`, `ExportAudit.revision_id` and
  `ExportAudit.correlation_id`. Connect it in `management_app/composition.py` for v2 only.
  Describe the threat and its controls in `docs/security.md`. Cover in
  `tests/unit/test_conversation_export.py`, with the synthetic records of
  `tests/conversation_records.py`, the cases of
  [What the tests prove](research.md#what-the-tests-prove), among them US3 (a tester, no role
  and a role lost during an export). For no content in the file, use the real `RecordClient`
  with a fake HTTP answer, as in `tests/contract/test_record_client.py`: an answer with an
  unknown field gives no file. Also cover no record client and a refused read as proof that the
  export is inactive while records are off, and no service in the legacy composition.
  Check: `uv run --no-sync python -m pytest -q tests/unit/test_conversation_export.py
  tests/unit/test_conversations_state.py` passes with `state/conversations.py` unchanged; the
  new cases fail before the change. `uv run --project code/tools --no-sync python -m pytest -q
  code/tools/tests/test_application_settings_contract.py` from the repository root still
  proves that records are off in every environment.
- [X] T003 [US1] Place **Export events** and the message line in
  `management_app/pages/conversations.py`, for editors only (FR-001, FR-002, FR-006, FR-009,
  FR-011, US3), and connect the export in `tests/editor_app.py`. Describe the export, its
  limits, large files on a slow connection and what happens to the file afterwards in
  `docs/management-frontend.md`, and update the row of the browser test in `docs/testing.md`.
  Extend `tests/browser/test_conversations.py` with one keyboard journey in both themes and at
  320 px: an editor saves a file and reads its count, sees the limit, and gets "Export failed"
  and a file after **Retry**; the button is disabled without rows and while an id is
  searched; leaving the page during an export saves nothing; a tester sees no button.
  Check: `uv run --no-sync python -m pytest -q tests/browser/test_conversations.py`, `ci.py
  quick` and `ci.py check` pass; the new cases fail before the change. The header matches the
  images of #133.

## Phase 3: US1 — Points of the independent review (P1)

Independent test: a match that tested a draft doesn't fail an export, and no file is larger
than its limit.

- [ ] T004 [US1] In `management_app/state/conversation_export.py`, look up names only for ids
  that start with `revision-`, and stop with the message of FR-003 as soon as the lines are
  larger than 10 MB. Add one test for each to `tests/unit/test_conversation_export.py`, and
  the new message to `tests/browser/test_conversations.py`. Correct `docs/security.md`,
  `docs/management-frontend.md` and `docs/runbooks/monitoring.md`: what the file holds beyond
  the page, the sizes, what the limits cover, "as the runtime returns it", how long the audit
  record stays, and that paging through the list writes none.
  Check: `uv run --no-sync python -m pytest -q tests/unit/test_conversation_export.py
  tests/unit/test_conversations_state.py tests/browser/test_conversations.py` and `ci.py
  check` pass; the two new tests fail before the change.
