# Validation — #721

From the repository root with [prepared environments](../../docs/development-setup.md) and
made-up data only.

```sh
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_move_access.py
uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_version_move.py
uv run --directory code/tools --no-sync python -m pytest -q tests/test_move_version_workflow.py
```

- **Check** (US1): two local consoles that differ in one prompt give the same changes as
  **Releases**; only the audit record is new in the target. Live gives "nothing changes".
- **Publish** (US2): the version is live, **Releases** has source and run, the next check
  finds no change and nothing missing. A changed live version, version or result publishes nothing. A required
  quality check or second person stops before the publish job.
- **Going back** (US3): one console as source and target publishes the first version again.
  A run after a publish whose answer got lost changes nothing. After a move, publishing live
  again in the console leaves a version that an older console can read.
- **Access** (US4): each access is refused on every other route of the console and by the
  conversation service. Refused, too: a person's token, both roles at once, a token of
  another stage, one older than 30 minutes, a cookie, a stage that isn't switched
  on (403, as today).
- **Workflow file**: start by hand only, permissions, pinned actions, the condition on
  repository and branch, the environment of the publish job, inputs only through `env`.
- **Output**: names with markup, percent signs and line breaks stay text. No summary, log or
  output has a text of the version, the file or a token.
- **Terraform and identity script**: without `version_move` the plan and the calls are the
  same as before; with it there are two identities, two conditions and two role assignments,
  and a second run changes nothing.

**In `int` after the merge**, by a person and only when wanted: switch on with the runbook,
run **check only** with live ("nothing changes") and with an older version, and compare the
list with **Releases**. This pull request does none of it.
