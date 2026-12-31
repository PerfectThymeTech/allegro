# Quickstart: A revision published from a draft names its publisher

Run from the repository root. In a new environment, run
`uv run --project code/tools --locked python code/tools/scripts/ci.py prepare` once first.

1. `uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_draft_review.py tests/integration/test_draft_recovery.py tests/integration/test_draft_partition.py tests/integration/test_release_approval.py` passes.
2. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes.

After the deployment to `int`, with made-up data:

1. Change one agent in a draft and publish it on Releases. The new revision
   shows your name, also after a reload.
2. Open this agent in Agent Studio. "Last published" and the newest entry of its
   history show your name. An agent that you didn't change shows what it showed before.
3. R16 still says "Author not recorded".
