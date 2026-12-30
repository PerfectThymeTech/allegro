# Tasks: Going back always means both apps, to the same commit

**Input**: [spec](spec.md) and [plan](plan.md)

## Phase 1: User Story 1 and User Story 2 - One rule for going back

**Goal**: *Roll back* starts with the rule, nothing contradicts it, and the other two guides link to it.

**Independent test**: the new test of T001, and reading *Roll back* once from top to bottom.

- [X] T001 [US1] [US2] Write the test first in `code/tools/tests/test_static_checks.py`, then change `docs/runbooks/image-publishing.md`, `docs/runbooks/environment-bring-up.md` and `docs/runbooks/recordings.md` as the plan describes (FR-001 to FR-008)
  - The new test `test_rollback_returns_both_apps_to_one_commit` checks that the first paragraph of *Roll back* has the rule (both apps, same commit, one deployment) and that the two runbooks state it only there; that "independently" and the two sentences of FR-004 are gone and the rest of their paragraphs is still there; that step 1 asks for both images of that commit; that *Rollback* in `environment-bring-up.md` is only the link; and that the sentence in `recordings.md` says both apps go back together, with its link.
  - In `test_int_copy_and_rollback_share_anonymous_pulls`, remove only the check for "independently".
  - Leave the text about the one-time copy unchanged (FR-006).

  Check: before the text changes, `uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_static_checks.py -k rollback` fails only in the new test, because the rule is missing. After them it passes, and so does `uv run --project code/tools --locked python code/tools/scripts/ci.py check`. The changes of the three guides contain only the planned sentences. Record both results with `gates.py log`.
