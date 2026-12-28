# Tasks: Console v2 · Drafts in the live console

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [the contract](contracts/live-drafts.md), [quickstart.md](quickstart.md)

Each task is one pushed commit with its tests first. `main` is merged before T001 and again before the last
push. The store, the identity service, the models and the runtime are stand-ins in all tests, and nothing is
deployed. Results go into the ledger history (`gates.py log`), never into this file.

Some existing tests are about things that only the test host has: its index of waiting receipts in memory, its
limit for them, its scan through the memory, its disposal, and the check that keeps its builder separate. These stay on the memory partition
only. Every other draft test runs on both, unchanged in what it expects unless a task below names the change or
the rule for expired items in T001 applies.

## Phase 1: Foundation

- [X] T001 Add the partition on the real container: the new `code/management/management_app/adapters/draft_partition.py` with `DraftPartition`, its queries and limits from "A partition on the real container" in [plan.md](plan.md). Make its questions async methods that `SyntheticPartition` in `code/management/management_app/adapters/configuration_repository.py` answers too, and use them in `code/management/management_app/adapters/draft_repository.py`, `code/management/management_app/adapters/draft_reader.py`, `code/management/management_app/services/drafts.py`, `code/management/management_app/services/draft_review.py`, `code/management/management_app/services/draft_recovery.py` and `code/management/management_app/api/draft_review.py`, which awaits the list. `GuardedConfigurationRepository` and `DraftRecovery` accept both partitions. The extra second of `draft-v1.ttl` and its check, the rules for waiting receipts (`draft-command-v1.acknowledged`), their order and the key of a view's version, which is built here, are in [data-model.md](data-model.md) (FR-004, FR-010, FR-011, FR-017)
  - The memory partition behaves as before. `compose_synthetic_drafts` and its check aren't changed.
  - Tests first in the shared fixtures: a plain Cosmos stand-in in `code/management/tests/conftest.py` that knows ETags, batches, `_ts` with `ttl`, the store's other own fields on every item it returns, and exactly the queries of the module, and refuses any other. The fixtures `draft_store` in `code/management/tests/integration/test_drafts.py`, `recovery_store` and `recovery_host` in `code/management/tests/integration/test_draft_recovery.py`, and `draft_api` in `code/management/tests/contract/test_drafts.py` get `DraftPartition` over it as one more parameter. The builder of the test host refuses this partition, so a helper in `code/management/tests/conftest.py` assembles service, routes and recovery from the same parts for it.
  - Rule for expired items: an expired item must be unusable on both partitions, and only the tests of the memory partition may expect it to be still stored or already deleted. One example is `test_a_changed_or_expired_copy_is_not_read` in `code/management/tests/integration/test_test_copies.py`, another the next test.
  - `test_store_keeps_a_draft_until_its_exact_deadline_within_a_second` in `code/management/tests/integration/test_drafts.py` checks on both partitions that the draft is there half a second before the deadline and can't be used from the deadline on. Only the memory partition has deleted it by then. On the new partition the first read at the deadline deletes it and gives the known conflict, and the next one gives a page without a draft.
  - Tests first in the new `code/management/tests/integration/test_draft_partition.py`: each query has the partition key and its limit, and the one for overlaps never asks for content. The 101st open draft makes the list unavailable but no save, and a history longer than its limit still shows how the draft ended. A draft that expires, an action whose retention ends and a session that is revoked during a query aren't used. A slow and a failed overlap query leave out only the hint, and a save doesn't ask. A damaged receipt doesn't hold up the 25th. All kinds of draft items lie beside revisions, and the list of revisions, history, restore, the live version and the start never return one. Known text is in no log.
  - Check: the first two lines of `pytest` commands in [quickstart.md](quickstart.md) pass in `code/management`, together with `uv run --locked pytest -q tests/contract/test_drafts.py tests/contract/test_draft_review.py tests/integration/test_audit_privacy.py tests/integration/test_configuration_publication.py tests/integration/test_test_copies.py`, which use the same fixture.

## Phase 2: User Stories 2 and 3 — Come back later, lose nothing in a conflict (P1)

**Goal**: A draft survives a restart, ends 30 days after its last change, and no writer overwrites another. **Independent test**: replace every object but the container, and move the clock to both sides of the expiry.

- [X] T002 [US2] Make drafts last: `draft-v1.expires` renewed by each change of the content, carried by the loaded draft and used by every check of the deadline, `draft-v1.ttl` that follows it, the lifetime of `draft-owner-v1.ttl`, all in [data-model.md](data-model.md), in `code/management/management_app/adapters/draft_repository.py`, `code/management/management_app/adapters/draft_reader.py` and `code/management/management_app/adapters/draft_partition.py`; the repair of the marker from "Who writes with what" in [plan.md](plan.md) in `code/management/management_app/adapters/configuration_repository.py`, for `DraftPartition` only. Change the sentences about the lifetime in `docs/configuration-guide.md` and `docs/security.md` (FR-005 to FR-008, FR-011, FR-015)
  - `test_owner_versions_survive_delete_and_deadlines_do_not_slide` in `code/management/tests/integration/test_drafts.py` changes with the rule: the deadline moves with a change of the content, and not when the draft is read, tested or sent for approval. Two more tests change for the same reason: `test_store_deletes_drafts_stamps_and_receipts_at_their_deadlines_without_an_owner_read` in the same file, which is about the index in memory and stays there, counts the first draft's end from its second save; and `test_loading_starts_or_replaces_my_draft_and_only_publishing_changes_live` in `code/management/tests/integration/test_draft_review.py` expects the same draft and `created`, and an `expires` that counts from the load.
  - Tests first in `code/management/tests/integration/test_draft_partition.py`: a fresh partition and repository with the same signing key find the draft, accept a page from before (the key of T001) and deliver a waiting receipt. A stop before the batch, after it and with a lost answer leaves a whole state for save, discard and publish. A draft is there one second before the 30 days and gone after them, also if the store still returns it; a change on day 29 renews it for save, discard of a part, update and load, and on day 31 it can still be tested, checked and published. An empty page from before the end can't bring a draft back.
  - Tests first in the same file: of two repositories on one container exactly one wins, for two saves, two publishes, and a publish against the direct request. A save that is held after its reads while a direct publish goes live is stored, callers get nothing of it, and the next save or publish gets the known message. With the marker missing, and behind after the direct request, the default prompts or a time without drafts, the next draft works and an open one gets the conflict. A marker that changes again after each repair ends in the conflict after three tries. The memory partition still refuses a marker that is behind.
  - Check: `uv run --locked pytest -q tests/integration/test_draft_partition.py tests/integration/test_drafts.py tests/integration/test_draft_review.py tests/integration/test_draft_recovery.py tests/integration/test_configuration_persistence.py tests/contract/test_drafts.py tests/contract/test_draft_review.py` ([quickstart.md](quickstart.md)) passes in `code/management`.

## Phase 3: User Story 4 — Keep my draft mine (P1)

**Goal**: With the roles of the real sign-in, only the owner changes a draft, and testers keep their pages. **Independent test**: try every action as the owner, a colleague, a tester and without a session.

- [X] T003 [US4] Add the live builder `compose_live_drafts` beside the one of the test host in `code/management/management_app/composition.py`, with the parts from "The live builder" in [plan.md](plan.md) and the lifetime of receipts (`draft-command-v1.ttl` in [data-model.md](data-model.md)) from the audit retention of the environment; the authority from the roles of the sign-in in `code/management/management_app/security.py`; and the event guard that asks for the editor role only for drafts in `code/management/management_app/reflex_security.py`. Nothing calls the builder yet (FR-004, FR-009, FR-012, FR-016)
  - Tests first in the new `code/management/tests/integration/test_live_drafts.py`, with the builder on `DraftPartition`: a table of read, save, discard, test, check and publish for the owner, another editor, a tester, a person without a role and no session. A colleague reads the open draft with the author's name and changes nothing. After a sign-in without the editor role the owner gets no draft, and the draft is still stored. A tester's page events pass the guard, and one for a draft is refused without closing the connection. A receipt ends with its audit record. Publishing sends the same notification as a direct publish.
  - Check: `uv run --locked pytest -q tests/integration/test_live_drafts.py tests/integration/test_draft_recovery.py tests/integration/test_live_tester_access.py tests/unit/test_security.py` passes in `code/management`.

## Phase 4: User Story 5 — Leave drafts off (P1)

**Goal**: One setting switches drafts on in the live composition; without it nothing changes. **Independent test**: start the live composition without the setting, with it, with another value, and without it again.

- [X] T004 [US5] Add the setting of [the contract](contracts/live-drafts.md) and its use: `CALLER_DRAFT_STORAGE` in `code/management/management_app/settings.py` and `code/management/management_app/live.py`; the wiring in `code/management/management_app/composition.py`, with the frozen copies for the route of named versions, the tested version and the gateway for tools, and with the recovery in `ManagedStartup`; and `drafts_enabled` in `code/infra/terraform/app_environment/variables.tf` and `code/infra/terraform/app_environment/container_apps.tf`. Describe the setting, switching on and off with the check for waiting audit records before switching off, what is stored and for how long, and that the reviews of #298 come first, in `docs/configuration-guide.md`, `docs/security.md` and `docs/runbooks/platform.md`. Add the section "Drafts in the live console" with the diagram of the plan to `docs/architecture.md` and link to it from the first two (FR-001, FR-002, FR-004, FR-010, FR-013, FR-014)
  - Tests first in `code/management/tests/unit/test_live_settings.py`: missing keeps the fingerprint of today, `enabled` changes it, an empty and another value stop the start, and approval and the quality gate still stop it.
  - Tests first in `code/management/tests/integration/test_live_drafts.py`, with the whole live composition: without the setting no draft route, task or query, the guard of today, and a save publishes at once. With it a save stays a draft; Test Lab, Quality and **Run this case** start with the frozen copy, Quality marks which failures of the draft are new compared with the live version ("what got worse in your draft"), and the runtime reads that copy and nothing else (`test-copy.ttl` in [data-model.md](data-model.md)). The composition is stopped and started on the same container, and the draft is there. Without the setting again the draft is neither shown nor used, and with it once more its owner finds it. From outside, a change below `/draft/v1` is refused as today, and a read without an editor's session gets no draft. After an interrupted step and a time without the setting, the waiting audit record is delivered when drafts are on again.
  - Tests first for the infrastructure: `code/infra/terraform/app_environment/tests/composition.tftest.hcl` has a run where `drafts_enabled` changes only this one app setting and no resource, and the assertion that no environment sets it. `code/tools/tests/test_application_settings_contract.py` knows the setting.
  - Check: the third `pytest` line of [quickstart.md](quickstart.md) and `uv run --locked pytest -q tests/unit/test_live_settings.py tests/contract/test_entrypoint.py` pass in `code/management`; `uv run --project code/tools --locked pytest code/tools/tests/test_application_settings_contract.py` and `terraform -chdir=code/infra/terraform/app_environment test` pass from the repository root.

## Phase 5: User Story 1 — Work on a draft and publish it (P1), and proof

**Goal**: An editor goes the whole way in the browser. **Independent test**: the keyboard journey.

- [X] T005 [US1] Prove the whole way and finish the documents: a live variant in `code/management/tests/editor_app.py` that uses the live builder, the live guard and `DraftPartition`, and the journey in the new `code/management/tests/browser/test_live_drafts.py` as in [quickstart.md](quickstart.md). Update where drafts work in `docs/management-frontend.md` and `docs/conversation-endpoints.md`; in `docs/runbooks/configuration-updates.md` how a maintainer finds and deletes one draft that can't be used, and what a conflict after a direct update means; the open points of #298 from [research.md](research.md) in `docs/security.md`; and the new tests in `docs/testing.md`. Merge `main`, and run all checks (FR-003, FR-004, FR-013, FR-014, SC-001)
  - Tests first: the journey with the keyboard alone in both themes. The live version is compared before and after each step. Axe finds nothing on any page of the journey. The test waits for what the page shows, never for a time.
  - Search `code/infra` and `.github` for `CALLER_DRAFT_STORAGE` and `drafts_enabled`. Expected: only the optional value, the app setting it writes, and their tests.
  - Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py check` (`docs/testing.md`) passes from the repository root, and so do all commands in [quickstart.md](quickstart.md).

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-002, SC-007 | T004 |
| FR-003, SC-001 | T004, T005 |
| FR-004 | T001, T003, T004, T005 |
| FR-005, SC-002 | T002, T004 |
| FR-006, SC-004 | T002 |
| FR-007, FR-008, FR-015, SC-003 | T002 |
| FR-009, FR-016, SC-005 | T003 |
| FR-010 | T001, T004 |
| FR-011 | T001, T002 |
| FR-012 | T003 |
| FR-013, FR-014 | T004, T005 |
| FR-017, SC-006 | T001 |

## Order

T001 → T002 → T003 → T004 → T005. They share files, so none runs in parallel. After each task the console
works as today, because nothing uses the live builder before T004 and no environment has the setting. The
smallest useful part is T001 to T004; T005 proves it in the browser.

## Phase 6: Convergence

- [X] T006 Pass the Quality result to the drafts of the live console in `code/management/management_app/composition.py`, without making it a condition for publishing, and remove the leftover comment above `CONFLICTS` in `adapters/draft_repository.py`, per FR-004 (partial). Check: a failing test first in `tests/integration/test_live_drafts.py`; expected: the review of a draft names the failed run and publishing stays possible.
- [X] T007 Correct `docs/configuration-guide.md` and `docs/security.md`, which still say that only the disposable host has drafts and that every request needs an editor, and add the owner's item and the publication marker to the table in `docs/runbooks/platform.md`, per FR-014 (contradicts). Check: `ci.py check`; expected: it passes and no maintained document contradicts the live console.
- [ ] T008 Test the default prompts command while drafts are on, in `tests/integration/test_draft_partition.py`, per FR-015 (partial). Check: that file; expected: the command publishes once and a stored draft is kept.
- [ ] T009 Test that a tester uses the pages while drafts are on and gets no draft, in `tests/integration/test_live_drafts.py`, per FR-009 (partial). Check: that file; expected: the pages load for the tester and no draft reaches them.
