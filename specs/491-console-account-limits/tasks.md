# Tasks: Limits per account, and removing saved evaluation content

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md)

Each task is one pushed commit with its tests first and its documents. Merge `main` with #483 before T001 and
with #482 before T003, and merge `main` again before the last push. All tests use a clock that the test sets.
Results go into the ledger history (`gates.py log`), never into this file.

## Phase 1: User Story 1 — Signing in always works (P1)

**Goal**: Nobody can use up the places for signing in. **Independent test**: fill each list and sign in as somebody else.

- [X] T001 [US1] Change the list of unfinished sign-ins and add the limit of finished ones in `code/management/management_app/security.py`, and keep only the flow data in `code/management/management_app/adapters/entra_oidc.py`, by the plan's section "Sign-ins" and the first two parts of [data-model.md](data-model.md). Describe both limits in `docs/security.md`.
  - Tests first in `code/management/tests/unit/test_security.py`: with 10,000 unfinished sign-ins, another one is started and finished, the answer of the first one leads back to the sign-in page, and the second one still works. An entry ends after 300 seconds, and a finished one works only once. The existing test with 105 starts at the same time stays as it is: 100 work and 5 are refused.
  - Tests first in the same file: the 21st sign-in of an account ends its first one and no other, also after the first one was extended. The sign-ins of another account stay. With the total reached, an account that has 20 can sign in again, and an account with none is refused.
  - A sign-in is finished with the flow data alone, by an application that is built for it. The fake flow in the same file that holds an application changes with it. No log has the cookie, the state or a name of a dropped sign-in.
  - Check: `uv run --locked pytest -q tests/unit/test_security.py tests/unit/test_entra_login_settings.py` ([quickstart.md](quickstart.md)) passes in `code/management`.

## Phase 2: User Stories 2 and 3 — Closed pages are forgotten, and one account can't take all places (P1)

**Goal**: The list of pages holds only what is needed, and nobody can fill it alone. **Independent test**: open and close pages with a clock, and fill one account's places.

- [ ] T002 [US2] [US3] Forget pages and count them per account in `ReflexEventGuard`, `DraftEventGuard` and `install_reflex_security` in `code/management/management_app/reflex_security.py`, by the plan's section "Pages" and "Remembered page" in [data-model.md](data-model.md). Describe it in `docs/security.md`.
  - Tests first in `code/management/tests/unit/test_security.py`: a closed page is forgotten when the next page connects after the time from the configuration, and not before. A page with a connection stays. A page whose state is still in Reflex's real `StateManagerMemory` stays, and another account can't use its token. After it is gone, the page is forgotten.
  - Tests first in the same file: an account with 100 connections, and one with 500 pages, can't open another page and its open ones keep working, while another account can. A known page can connect again at 500, and a place is free again after a disconnect or after a page is forgotten. The totals of 5,000 and 2,000 still refuse. No log has a token, name or address.
  - Tests first in `code/management/tests/contract/test_drafts.py`: a person who is denied while an old page is forgotten at the same time leaves no page behind, and a known page stays.
  - Check: `uv run --locked pytest -q tests/unit/test_security.py tests/contract/test_drafts.py` ([quickstart.md](quickstart.md)) passes in `code/management`.

## Phase 3: User Story 4 — Removing saved content (P1), and proof

**Goal**: The operator can remove one item and prove it. **Independent test**: follow the section on paper, as in [quickstart.md](quickstart.md).

- [ ] T003 [US4] Add the section "Remove a dataset, judge or simulated caller" to `docs/runbooks/evaluation.md` next to "Audio clips", with the six parts of the plan's section "Runbook" and the table "Where the content of an item is" of [data-model.md](data-model.md).
  - Compare each container, partition, field and ID with `code/management/management_app/adapters/evaluation_store.py`, and the times with the code and the Terraform that set them, after #482 is merged.
  - Check: both ways through the section in [quickstart.md](quickstart.md) end with an empty result. Then `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and `ci.py test` (`docs/testing.md`) pass from the repository root.

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-002, FR-010, SC-001 | T001 |
| FR-003, FR-004, FR-005, FR-006, SC-002 | T002 |
| FR-007, FR-008, FR-011, SC-003 | T001, T002 |
| FR-009, SC-004 | T003 |
