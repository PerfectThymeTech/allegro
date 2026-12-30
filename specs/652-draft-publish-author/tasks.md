# Tasks: A revision published from a draft names its publisher

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md)

Test files are in `code/management/tests/integration/`. Observed results go to
the history of the gate ledger with `gates.py log`.

## Phase 1: User Story 1 - See who published a draft (P1), and User Story 2 - Earlier names stay (P2)

**Goal**: A publish from a draft records the publisher's name, and nothing else changes.

**Independent test**: The reproducer of T001 and step 1 of [quickstart.md](quickstart.md).

- [ ] T001 [US1] Reproduce the missing author of FR-002 in `specs/138-releases-history/spec.md#FR-002` with the new test `code/management/tests/integration/test_draft_review.py::test_a_published_draft_names_its_publisher`; expected failure: the revision and the changed agent have an empty name; fix task T002
  - The test publishes a draft that changes one agent. It expects the publisher's name in the revision and in the stamp of this agent.
  - Check: `uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_draft_review.py` fails only in this test, because the name is empty.
- [ ] T002 [US1] [US2] Fix FR-002 of `specs/138-releases-history/spec.md#FR-002`: pass the publisher's name in `code/management/management_app/adapters/draft_repository.py` and `configuration_repository.py`, extend the tests, change the three documents and two comments in `code/management/management_app/security.py`, and rerun `code/management/tests/integration/test_draft_review.py::test_a_published_draft_names_its_publisher`
  - `test_draft_review.py`, new cases: when another editor publishes, and when an earlier revision is loaded and published, an unchanged agent and all existing revisions keep their names. Without a name in the sign-in the name stays empty.
  - `test_draft_review.py`, `test_ending_a_draft_is_recorded_without_the_authors_name`: the draft also changes an agent, and logs are captured from level DEBUG. After a publish only `publication` of the new revision has the name. The rest of the store, the audit records, the logs and `runtime_projection` of the revision don't. After a discard nothing has it.
  - `test_draft_partition.py`, `test_an_interrupted_step_leaves_all_of_it_or_nothing`: after a publish whose answer is lost, the revision has the name and the receipt doesn't.
  - `test_release_approval.py`: after Ben approves Ada's draft and Ada publishes it, the revision has Ada's name.
  - `docs/security.md`, `docs/configuration-guide.md` and `docs/runbooks/platform.md` as the plan describes. The existing contract tests of Releases and of the agent history already prove that these places show the two fields.
  - Check: steps 1 and 2 of [quickstart.md](quickstart.md) pass.
