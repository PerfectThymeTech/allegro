## Agentic SDD: select evidence before setup

Resolve the feature with `.specify/extensions/agentic/scripts/bash/resolve-feature.sh --json`.
Here `gates.py` means `python3 .specify/extensions/agentic/scripts/python/gates.py`
with `--feature-dir <FEATURE_DIR>` after the subcommand. Require a passed
clarify gate and run `gates.py check --through clarify` and
`gates.py status --format json` **before** setup or writing any files.
Stop for unresolved scope. Use `evidence.required` and `evidence.omitted`,
not the current missing list. These rules override core output lists:

- **lightweight**: instead of the core planning template, setup copy and
  Phases 0–1, write only a short `plan.md` for the restored requirements,
  bounded change, alternatives and test-first verification. Keep core hooks
  and both Constitution Checks; do not create research, data model,
  quickstart, contracts or diagrams, even temporarily; do not delete authored
  work. No placeholder sections or questions about omitted evidence.
- **standard** and **high-risk**: follow the full procedure with `research.md`,
  `data-model.md` and `quickstart.md`. Add all applicable designs together:
  `Compatibility:` in a populated `contracts/*.md` for an interface;
  `Integrity:` and `Transition:` in the model for data; `Flow:`, `Layout:`,
  `Reading order:` and `Accessible use:` in the plan for interactions.
  Follow the visual decision. Unless the spec's `Diagram decision:`
  line says `not required`, add substantive `Diagram:` and `Diagram index:`
  lines to the plan.
  For high risk also include `Impact:`, `Rollout:`, `Success and failure checks:`
  and `Recovery:` (rollback or recovery) in the plan.

For every track retain the Constitution Check before and after design. A
principle that sets its own level, review or proof gets its own line there: the
result, and what is due before approval and before the merge. The track doesn't
replace it.
Justify language, framework, hosting, storage and rejected alternatives.
Name test and lint tools and applicable CI commands. Use each requested
label at the start of a separate line with substantive text after the colon;
include `Rationale:` and `Checks:` in the plan. Also write `Evidence: ` plus
one line of JSON copied from the decision with only `track`, `reason` and
`required` (in returned order). Complete the common ledger update below
before post-execution hooks and the completion report.

## Core plan procedure

{CORE_TEMPLATE}

## Agentic SDD: ledger update

After `plan.md` is written successfully, run `gates.py check --through plan`
before claiming completion. On failure keep the plan pending and correct
missing evidence; still invalidate stale approvals for changed plans.
On success:

1. Run
   `python3 .specify/extensions/agentic/scripts/python/gates.py set --feature-dir <FEATURE_DIR> plan=done`
   (use `python` if `python3` is unavailable).
2. If the plan changed, set `tasks=pending analyze=pending approval=pending
   approved_by=` even if analysis is still in progress. If `implement` is not
   `pending`, also set `implement=pending converge=pending`, so the changed
   plan is implemented and converged again. If `questions.md` has open
   analyze questions, mark them `status: superseded` and record that the plan
   changed; do not treat them as answered. Set `awaiting=agent` when those
   questions are superseded. Regenerate tasks and repeat analysis and approval.
3. Run `gates.py log --feature-dir <FEATURE_DIR> "plan created or updated"`.
