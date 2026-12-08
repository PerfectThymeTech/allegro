## Agentic SDD: implementation gate

In this section, `gates.py <subcommand>` means
`python3 .specify/extensions/agentic/scripts/python/gates.py <subcommand> --feature-dir <FEATURE_DIR>`
(use `python` if `python3` is unavailable). Resolve `FEATURE_DIR` with
`.specify/extensions/agentic/scripts/bash/resolve-feature.sh --json`
(PowerShell: `.specify/extensions/agentic/scripts/powershell/resolve-feature.ps1 -Json`).

**Before the core procedure:**

0. **Ingest pending answers.** If `<FEATURE_DIR>/questions.md` has
   `gate: implement` and `status: open`, read the human's answer from the user
   input or the triggering pull request comment (`proceed`, `stop`, or
   specific direction). Apply it, set `status: answered` in `questions.md`,
   and log it with `gates.py log`. If the answer is `stop` or there is no
   answer yet, stop.
1. The ledger must show `analyze=passed` and `approval=approved`. Otherwise,
   **stop**: implementation needs a clean analyze loop and human approval.
   Point to `__SPECKIT_COMMAND_ANALYZE__`. The only exception is a converge
   loop that sends you here to implement appended Convergence tasks; that
   exception requires approval too.
2. Run `gates.py set implement=in-progress awaiting=agent`.
3. **Checklist gate (core step 2).** The human's approval in the analyze loop
   listed any unchecked checklist items, so `approval: approved` is the answer
   to the core question "Do you want to proceed with implementation anyway?".
   Proceed without asking again. If a checklist gained unchecked items after
   the approval (compare with the approval entry in the ledger history), ask
   the human instead: live, ask directly; async, post the question to
   `questions.md` with `gate: implement`, set `awaiting=human`, push, and stop.
4. Work test-first when the constitution or the tasks ask for tests. Commit at
   the end of each task phase through the `speckit.git.commit` hooks, using
   Conventional Commit messages that end with `Refs #<issue>`.

**After the core procedure:**

5. When every task in `tasks.md` is checked, run `gates.py set implement=done`
   and `gates.py log "implementation complete"`. If tasks remain open, keep
   `implement=in-progress`, log which tasks remain and why, and stop.
6. Unless the converge loop invoked you, or the human asked you to stop after
   implementation, continue with `__SPECKIT_COMMAND_CONVERGE__`. When the
   converge loop invoked you, return to that loop instead.

---

## Core implement procedure

{CORE_TEMPLATE}
