
## Agentic SDD: ledger update

After `tasks.md` is written successfully:

1. Run
   `python3 .specify/extensions/agentic/scripts/python/gates.py set --feature-dir <FEATURE_DIR> tasks=done`
   (use `python` if `python3` is unavailable).
2. Check whether `<FEATURE_DIR>/questions.md` has both `gate: analyze` and
   `status: open` in its front matter. If there are open analyze questions,
   the ledger shows `analyze=in-progress` or `analyze=passed`, or the ledger
   shows `approval=approved`, set `analyze=pending approval=pending approved_by=`
   so analysis and approval run again on the new task list. Open analyze
   questions trigger this reset even if `analyze=pending` after a previous
   task rewrite. Mark those open analyze questions `status: superseded` and
   record that the tasks changed; do not treat them as answered. Set
   `awaiting=agent` when those questions are superseded,
   so nothing waits for answers about the old task list.
   If `implement` is not `pending`, also set
   `implement=pending converge=pending`, so the changed tasks are implemented
   and converged again.
3. Run `gates.py log --feature-dir <FEATURE_DIR> "tasks created or updated"`.
4. For large features that several people or agents will build in parallel,
   suggest `/speckit-github-taskstoissues` to turn independent `[P]` task
   groups into sub-issues. Each sub-issue then gets its own branch and pull
   request against the default branch and merges independently.
