
Generate a concise short name (2-4 words) for the branch:
- Analyze the feature description and extract the most meaningful keywords
- Use action-noun format when possible (e.g., "add-user-auth", "fix-payment-bug")
- Preserve technical terms and acronyms (OAuth2, API, JWT, etc.)

Choose exactly one invocation. The `agentic-sdd` preset replaces sequential
numbering with issue-linked numbering, so features built in parallel never get
the same number:

1. **Stay on the current branch.** Use this when `GIT_BRANCH_NAME` is set,
   for example in a Copilot cloud agent session that can push only to its own
   `copilot/*` branch. No new branch is created.
   - **Bash**: `GIT_BRANCH_NAME="<current-branch>" .specify/extensions/git/scripts/bash/create-new-feature-branch.sh --json --allow-existing-branch --short-name "<short-name>" "<feature description>"`
   - **PowerShell**: `$env:GIT_BRANCH_NAME = "<current-branch>"; .specify/extensions/git/scripts/powershell/create-new-feature-branch.ps1 -Json -AllowExistingBranch -ShortName "<short-name>" "<feature description>"`
2. **Issue number known.** Use this when `ISSUE_NUMBER` is set. The branch
   becomes `<NNN>-<short-name>`, for example `042-photo-albums` for issue #42.
   - **Bash**: `.specify/extensions/git/scripts/bash/create-new-feature-branch.sh --json --number <ISSUE_NUMBER> --short-name "<short-name>" "<feature description>"`
   - **PowerShell**: `.specify/extensions/git/scripts/powershell/create-new-feature-branch.ps1 -Json -Number <ISSUE_NUMBER> -ShortName "<short-name>" "<feature description>"`
   - When resuming and the branch already exists, add `--allow-existing-branch`
     (Bash) or `-AllowExistingBranch` (PowerShell).
3. **No issue.** Use this only when the human confirmed there is none.
   - **Bash**: add `--timestamp`. **PowerShell**: add `-Timestamp`.

**IMPORTANT**:
- Never run the script without one of the options above. The default
  sequential numbering collides when several people specify features in
  parallel.
- Always include the JSON flag (`--json` for Bash, `-Json` for PowerShell) so
  the output can be parsed reliably.
- Run this script only once per feature.
- The JSON output contains `BRANCH_NAME` and `FEATURE_NUM`.
- Do not manually expand `branch_template`; the script reads the git extension
  config and applies it consistently.

