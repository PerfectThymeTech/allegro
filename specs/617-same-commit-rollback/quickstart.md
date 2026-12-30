# Quickstart: Going back always means both apps, to the same commit

Run from the repository root. In a new environment, run `uv run --project code/tools --locked python code/tools/scripts/ci.py prepare` once first.

1. `uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_static_checks.py -k rollback` passes. Before the text changes, the new test fails because the rule is missing.
2. Read *Roll back* from top to bottom: the rule comes first, and every step leads to two images of one commit.
3. Follow the links under *Rollback* in `docs/runbooks/environment-bring-up.md` and in `docs/runbooks/recordings.md`: both open *Roll back*.
