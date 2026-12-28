# Tasks: Records: fair reading, longest storage time and corrected documentation

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/storage-time.md](contracts/storage-time.md), [quickstart.md](quickstart.md)

Each task is one pushed commit with its tests and documents. The tasks don't need each other and run in this order,
because several of them change the same documents. Merge `main` before T001 and before the last push. Results go into the ledger history (`gates.py log`), never into this file.

## Phase 1: User Story 1 — Everybody can read (P1)

**Goal**: One longer read per person, and shorter waits for calls. **Independent test**: five tabs of one person read slowly, then a second person reads.

- [X] T001 [US1] Limit each person to one longer read in `code/management/management_app/state/conversations.py`, `state/overview.py` and `composition.py` by the plan's section "Console: one longer read per person", and pause every 10 records in `code/backend/src/caller_runtime/adapters/record_repository.py`.
  - Tests first in `code/management/tests/unit/test_conversations_state.py`, with a stand-in for the runtime that has four places: five tabs of one person take one place and a second person's list and number are read without a refusal; the second person's read goes on when the first starts another one; an older tab shows the failed message for its list, its number and "Show 50 more", isn't loading and doesn't read again by itself; trying again works; changed filters end the same tab's read without a message; the list and the number of one load don't end each other; a late answer of an ended read isn't shown; after a sign-out during a read, the read ends by its deadline and frees its place; no person is remembered after the reads; no log holds the person's id.
  - Tests first in `code/management/tests/unit/test_overview_state.py`: `person` returns the id of the signed-in person for an editor and a tester, and refuses everyone else as `authorize` does.
  - Tests first in `code/backend/tests/unit/test_record_repository.py`: while summaries and whole records are read, other work gets a turn after at most 10 records.
  - `code/management/tests/editor_app.py` and the tests that build `ConversationsServices` pass the person too.
  - Documents: the section "Conversations" of `docs/management-frontend.md` says that one person has one longer read at a time, what an older tab shows and what doesn't count. The row `conversations.read` in `docs/runbooks/monitoring.md` says that an ended read counts as `failure`.
  - Unchanged: the runtime's four places, the Overview, live now, a single record and the export.
  - Check: the first two commands of [quickstart.md](quickstart.md) pass, and so does the browser test `code/management/tests/browser/test_conversations.py` as part of `ci.py test`.

## Phase 2: User Story 2 — Names of colleagues stay with editors (P2)

**Goal**: Testers don't get the starter's name. **Independent test**: read the same try as a tester and as an editor.

- [X] T002 [US2] Fill in the starter's name only for editors in `code/management/management_app/state/caller_try.py`, and leave the fact out in `components/caller_try.py` when it is empty, by the plan's section "Console: the starter's name".
  - Tests first in `code/management/tests/unit/test_callers_state.py`: the state of a tester's page holds the name nowhere; an editor's and that of a person with both roles hold it; after the editor role is lost, the next read leaves it out.
  - Tests first in `code/management/tests/browser/test_callers.py`: a tester sees Caller, Live version and Started, and no "Started by"; an editor sees all four in this order.
  - Documents: the section "Simulated callers" of `docs/management-frontend.md` says that only editors see who started a conversation.
  - Unchanged: the try service, and other names on the page.
  - Check: the first command of [quickstart.md](quickstart.md) passes, and so does `code/management/tests/browser/test_callers.py` as part of `ci.py test`.

## Phase 3: User Story 3 — No storage time above the limit (P2)

**Goal**: Three places refuse more than 30 and 90 days. **Independent test**: each limit, and one second more, in each place.

- [X] T003 [US3] Set the limits of [contracts/storage-time.md](contracts/storage-time.md) in `code/infra/terraform/app_environment/variables.tf`, in `settings.py` and `composition.py` of `code/backend/src/caller_runtime/`, and in `code/tools/scripts/check_environment.py`.
  - Tests first in `code/infra/terraform/app_environment/tests/records.tftest.hcl`: a plan with both limits works, and one second more, zero and a fraction are refused for each value through `expect_failures`.
  - Tests first in `code/backend/tests/unit/test_live_settings.py`: both limits are taken over; one second more for either value starts the runtime with records off and logs `record_settings_invalid` without the value. The options in `composition.py` accept both limits and refuse one second more.
  - Tests first in `code/tools/tests/test_check_environment.py`: the check passes with both limits, and fails for one second more of either value without showing it.
  - Documents: the paragraph on the storage time in `docs/runbooks/conversation-records.md` names both limits instead of 2147483647.
  - A test in `code/backend/tests/unit/test_record_repository.py` reads a stored record with a longer time than the limit, so that reading stays as it is.
  - Unchanged: every file under `code/infra/environments/` and the defaults.
  - Check: the second, third and fourth command of [quickstart.md](quickstart.md) pass, and `git diff origin/main -- code/infra/environments` is empty.

## Phase 4: User Story 4 — The documentation and the start order can be trusted (P3)

**Goal**: The start order can't get lost, and `docs/security.md` is right. **Independent test**: take the start order out in a scratch copy, and compare the text with the stored items.

- [X] T004 [US4] Add the test of the plan's section "Start order" to `code/tools/tests/test_application_settings_contract.py`, and correct "Collection" and "Deletion" under "Conversation records and model last calls" in `docs/security.md` by the plan's section on that file, including that 90 and 30 days are the longest times.
  - The rule of the test is one function, so a second test can give it a made-up text without `module.data_store` and expect a failure.
  - Compare the text with `ReleasedTurn` and `with_releases` in `code/backend/src/caller_runtime/domain/conversation.py`, with the entries of a run and a try in `code/management/management_app/services/`, and with `docs/conversation-endpoints.md#record-fields-and-compatibility`: each sentence matches.
  - Unchanged: `container_apps.tf` and the module `data-store`.
  - Check: the fourth command of [quickstart.md](quickstart.md) passes. Search `docs/` for "2147483647", "Opaque evaluation" and "who started": no text contradicts the new behavior. Then the last two commands of the quickstart, `ci.py check` and `ci.py test`, pass.

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-002, FR-003, SC-001 | T001 |
| FR-004, SC-002 | T002 |
| FR-007, FR-008, SC-003, SC-004 | T003 |
| FR-005, FR-006, FR-009, SC-005 | T004 |
| FR-010, FR-011 | T001 to T004 |
