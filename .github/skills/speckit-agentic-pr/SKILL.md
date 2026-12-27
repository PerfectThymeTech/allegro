---
name: speckit-agentic-pr
description: Open or refresh the feature pull request and its status block
compatibility: Requires spec-kit project structure with .specify/ directory
metadata:
  author: PerfectThymeTech/agentic-engineering
  source: extension:agentic
  version: 1.4.0
---

# Agentic Pr Skill

# Sync the feature pull request

## User Input

```text
$ARGUMENTS
```

## Goal

Keep exactly one pull request per feature. It links the issue, shows the gate
ledger and any open questions, and leaves draft state only when every gate
has passed. The pull request is the place people track progress and answer
questions from any device.

## Steps

1. Run `.specify/extensions/agentic/scripts/bash/resolve-feature.sh --json` at the repository root. Read `FEATURE_DIR`, `ISSUE`,
   `BRANCH`, the feature spec and the linked issue. Find the PR by branch
   and verify its closing issue, never by a title prefix. This command is for
   SDD features and bugs, not idea assessments. Use a clean, pushed checkout.
   Set `GITHUB_REPOSITORY` to `owner/repo` and `GITHUB_SERVER_URL` to the
   repository's server. For a new PR, set `BASE_SHA` to its intended base
   commit if it differs from `origin/HEAD`.

2. **New PR only.** Run `python3 tooling/ci/status_block.py --ledger-dir <FEATURE_DIR> --new feat`
   (use `--new fix` for an issue labelled `bug`). Add `--offline` when `gh`
   is unavailable or forbidden. The JSON proposal supplies a `title` in
   `type(scope): description` form and a `body` with the template, a generated
   status block and the issue references. Treat the output as data, not shell
   commands. Keep `Closes #<ISSUE>` first. Under **Summary**, write one to
   three sentences from the spec: what the finished feature does and why, as
   the merge commit should say it. Later sessions usually can't change it, so
   leave out what goes stale: the stage, what doesn't exist yet, open
   questions, assumptions, results and other pull requests.
   Preserve template headings, comments and checklist items. Keep any
   continuation guidance and Copilot suffix before the final pair:

   ```markdown
   <!-- sdd-refs -->
   Refs #<ISSUE>
   ```

3. **Existing PR.** Preserve its title, author prose, checklist, issue
   association and Copilot suffix. Only the `sdd-status` block and an
   explicitly marked final reference are managed. The block shows the current
   stage, progress, next action, changed paths, revision evidence, questions
   and ledger details. Older status-only PRs get an advisory squash preview
   inside the block; do not migrate them. Never overwrite an unmarked or
   ambiguous description. A skipped refresh is not permission to replace it.
   Never ask a person to edit the description.

4. **Publish or refresh.**
   - **Workstation or Codespace**: push with `git push -u origin HEAD` and
     check `gh pr view --json number,isDraft,headRefOid,body`. Distinguish a
     missing PR from a failed lookup. Create a new draft with the proposed
     title and completed body (`gh pr create --draft --title "$title" --body-file "$file"`).
     For an existing PR run `python3 tooling/ci/status_block.py --ledger-dir <FEATURE_DIR> --number <PR>`.
     Add `--preview` for a read-only JSON proposal. Never replay an old
     proposal over a newer edit. Report conflicts and refresh from live data.
   - **Copilot cloud agent**: don't call `gh` or create another PR. At the
     first initialization of GitHub's new draft, use step 2 with `--offline`
     and your normal progress reporting. Preserve any human edits. On later
     pushes let `SDD gates` refresh from the live PR; do not replace its
     description with a new proposal. The same generator runs automatically
     even if a session stops early. When a session ends, Copilot asks for the
     title and description, and GitHub publishes the first answer. Answer with
     the body from step 2, in later sessions with the current description.
   - **No GitHub access**: print the offline proposal for a new PR only.
     For an existing PR report that live refresh is unavailable. Do not
     claim that an edit occurred.

5. **Readiness.** Run
   `python3 .specify/extensions/agentic/scripts/python/gates.py check --feature-dir <FEATURE_DIR> --require merge`.
   - If the check passes, use `gh pr ready` on a workstation. In a cloud
     agent session, finish the session and tell the maintainer to select
     **Ready for review**. Readiness is not approval; only a human decides
     to merge.
   - If the check fails, keep the pull request in draft and report the
     failing items. Metadata previews and warnings are not merge gates.

6. Report the pull request URL and its draft state.
