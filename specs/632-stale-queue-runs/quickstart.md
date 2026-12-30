# Verification

From the repository root, after `ci.py prepare`:

```text
uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_ci_policy.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
```

Before the change, the new tests fail because the workflow doesn't exist and the ruleset
says 60. After it, all three commands pass.

**After the merge**, by a maintainer, because it can't be tried earlier:

1. Wait until the queue is rebuilt while tests run.
2. Open **Actions → Queue cleanup** and its newest run. It names the runs that it stopped.
3. Open one of them 5 minutes later: no job runs any more, except perhaps `Project checks`,
   which waits (SC-001).
4. Check that the newest run of each pull request in the queue still goes on (SC-002).
5. Compare the live waiting time with the file (SC-003):

   ```text
   gh api repos/PerfectThymeTech/allegro/rules/branches/main --jq '.[] | select(.type == "merge_queue").parameters.check_response_timeout_minutes'
   ```

If a run was stopped by mistake, disable **Queue cleanup** in the Actions list, queue the
pull request again and report it in issue #632.
