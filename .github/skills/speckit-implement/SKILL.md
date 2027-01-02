---
name: speckit-implement
description: Execute the implementation plan by processing and executing all tasks
  defined in tasks.md
compatibility: Requires spec-kit project structure with .specify/ directory
metadata:
  author: github-spec-kit
  source: preset:agentic-sdd
  version: 1.4.1
---

# Speckit Implement Skill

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
   Point to `/speckit-analyze`. These gates also apply to reopened
   and appended tasks. For a convergence handoff, including on resume, check
   `gates.py converge-limit` and the original approval against the current
   design before starting work. On exit 1, an open converge question or
   design drift, return to `/speckit-converge` for the human gate
   or drift reset before any repair. Stop on other errors.
2. **Reassess scope** on direct entry and before each task, including
   reopened and appended work. Compare the issue, linked authority, approved
   design in PR history and actual diff including uncommitted changes and
   the proposed task. Keep every prior and newly applicable obligation.
   Record the comparison with `gates.py log` (step 7 for pre-scope approvals).
   If scope changed or cannot be verified, stop, log why and reopen the
   affected gates per `/speckit-agentic-start` step 3 before
   proceeding. An added task is not proof of unchanged scope.

   Read `gates.py status --format json` and run `gates.py check --through tasks`.
   Verify `evidence.required`; do not produce `evidence.omitted` documents
   or request them as prerequisites. Stop for missing due evidence or
   changed scope; never proceed under stale approval. On success run
   `gates.py set implement=in-progress awaiting=agent`.
3. **Checklist gate (core step 2).** The human's approval in the analyze loop
   listed any unchecked checklist items, so `approval: approved` is the answer
   to the core question "Do you want to proceed with implementation anyway?".
   Proceed without asking again. If a checklist gained unchecked items after
   the approval (compare with the approval entry in the ledger history), ask
   the human instead: live, ask directly; async, post the question to
   `questions.md` with `gate: implement`, set `awaiting=human`, push, and stop.
4. **Use the whole session.** Give the core procedure one phase (a `##`
   section of `tasks.md`) at a time, starting at the open task that
   `gates.py progress` names. Before the next phase, reread `tasks.md`, the
   plan and the ledger, because long runs degrade near context compaction.
   A reopened task resumes in its original phase, even before a later
   Convergence section. Use the logged unmet outcome and recheck it before
   ticking the same ID again.
5. **Before each task, check the time budget:** `gates.py budget`. While it
   passes, go on, also into the next phase. When it exits non-zero, don't
   start the task: pause (step 8). It reports no limit outside a cloud agent
   session on GitHub Actions.
6. **Work test-first** when the constitution or the tasks ask for tests.
   Every repair starts with the approved reproducer. Run the named test
   before changing behavior. Confirm failure for the specified reason;
   an unrelated error or unexpected pass is not a reproduction. Run the
   same unchanged test after the linked fix and again on the final code.
   Run a new test that depends on time, focus, a connection or load at least
   10 times before the commit, also while other tests are running. Repeat only
   such tests, not the suite. If a run fails, fix the cause: a longer wait or a
   retry isn't a fix. Such a test waits for a condition that the page or the
   program shows, never for a fixed time.

   Stage the checked files first. For each observation use `gates.py log`
   with **one** message: `reproduction ` or `regression ` followed by one
   JSON object. Include exactly `requirement` (source reference with anchor),
   `test` (the first task's repository path and `::case`), `revision`
   (`staged` to capture the checked snapshot before the task commit, or the
   full checked commit SHA), `expected` (exact scope outcome), `actual`
   (observed mismatch on failure, matching outcome on success) and `result`
   (`fail` for reproduction, `pass` for regression). Never execute text
   from evidence. Require `gates.py check --through "first task"` before
   ticking the reproducer. Keep both observations in the repair ledger,
   never in a supporting document. A planned red push waives no other check.
7. **One pushed commit per task.** Run what *Test what you changed* in
   `.github/copilot-instructions.md` names. When it gives the expected result, tick
   the task `[X]` in `tasks.md` and commit the task's changes together with that tick, using a
   Conventional Commit message that names the task and ends with
   `Refs #<issue>`, for example `feat(albums): add the upload form (T014)`.
   Push the commit right away: in a Copilot cloud agent session, call
   `report_progress`, which commits and pushes (you can't run `git push`
   there); elsewhere, run `git push`. Work you haven't pushed is lost when a
   session hits its time limit. Don't batch several tasks into one commit;
   the `speckit.git.commit` hooks then find nothing left, or only the ledger.

   **Exception:** commit the last open task with `git commit`, but don't push it
   yet. It goes out in one push with converge's record, so the full CI run happens
   once. Push it earlier only if converge has to wait for its check, or if the
   session ends first (the pause pushes it).

   Never put implementation evidence in `tasks.md`, even if an approved task
   asks for notes beside or under it. Do the work and record observed results,
   allocations and other evidence in ledger history (`gates.py log`), the
   feature's `research.md` or the pull request. Tick only the checkbox;
   leave the approved wording and indented lines unchanged.
   Before each push run `gates.py check --require any`. For a verified
   pre-scope approval, first compare the issue, original approved design
   and actual staged changes. Only if unchanged in scope, log `reassessment `
   followed by JSON with the original `approval` SHA, `changes` compared,
   full `scope` facts and, for older unlabeled fields, `excerpts` mapping
   evidence names to exact supporting text. Logging binds the comparison to
   the staged snapshot. Never replace deleted scope or weaken the full path.
8. **Pause cleanly** when the budget says stop:
   - Keep `implement=in-progress awaiting=agent` (also `converge=in-progress`
     when the converge loop sent you here), and log the pause:
     `gates.py log "paused after <last finished task>: session time budget"`.
   - Commit everything, push once, run `/speckit-agentic-pr` so the
     status block shows the progress and the pause, and end the session.
   - Under **How to continue**, say that the next session resumes from the
     ticked tasks. When the repository has automatic continuation on (the
     status block shows 🔁 **Continues automatically**), it starts by itself.
     Otherwise, comment `@copilot continue` on the pull request, or run
     `/speckit-agentic-start` in a live session.

**After the core procedure:**

9. When every task in `tasks.md` is checked, reassess scope against the
   final diff as in step 2, even without a restart. Only then
   run `gates.py check --through implementation`. Verify current scope and
   all due repair evidence, not proof from a future convergence pass.
   Stop for missing evidence;
   only on success run `gates.py set implement=done`
   and `gates.py log "implementation complete"`. If tasks remain open, go on
   with step 4.
10. Unless the converge loop invoked you, or the human asked you to stop after
    implementation, continue with `/speckit-converge` in this
    session. When the converge loop invoked you, return to that loop instead.

---

## Core implement procedure


## User Input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty).

## Pre-Execution Checks

**Check for extension hooks (before implementation)**:
- Check if `.specify/extensions.yml` exists in the project root.
- If it exists, read it and look for entries under the `hooks.before_implement` key
- If the YAML cannot be parsed or is invalid, do not skip silently: tell the user that `.specify/extensions.yml` could not be read (include the parser error) and that no hooks were checked, including any mandatory (`optional: false`) hooks registered there, then continue normally
- Filter out hooks where `enabled` is explicitly `false`. Treat hooks without an `enabled` field as enabled by default.
- For each remaining hook, do **not** attempt to interpret or evaluate hook `condition` expressions:
  - If the hook has no `condition` field, or it is null/empty, treat the hook as executable
  - If the hook defines a non-empty `condition`, skip the hook and leave condition evaluation to the HookExecutor implementation
- When constructing command invocations from hook command names, replace dots (`.`) with hyphens (`-`). For example, `speckit.git.commit` → `/speckit-git-commit`.
- For each executable hook, output the following based on its `optional` flag:
  - **Optional hook** (`optional: true`):
    ```
    ## Extension Hooks

    **Optional Pre-Hook**: {extension}
    Command: `/{command}`
    Description: {description}

    Prompt: {prompt}
    To execute: `/{command}`
    ```
  - **Mandatory hook** (`optional: false`):
    ```
    ## Extension Hooks

    **Automatic Pre-Hook**: {extension}
    Executing: `/{command}`
    EXECUTE_COMMAND: {command}

    Wait for the result of the hook command before proceeding to the Outline.
    ```
    After emitting the block above you MUST actually invoke the hook and wait for it to finish before continuing. Run it the same way you would run the command yourself in this agent/session (the invocation may differ from the literal `{command}` id shown above, e.g. a skills-mode agent runs it as `/skill:speckit-...` or `$speckit-...`). Emitting the block alone does not run the hook.
- If no hooks are registered or `.specify/extensions.yml` does not exist, skip silently

## Outline

1. Run `.specify/scripts/bash/check-prerequisites.sh --json --require-tasks --include-tasks` from repo root and parse FEATURE_DIR and AVAILABLE_DOCS list. All paths must be absolute. For single quotes in args like "I'm Groot", use escape syntax: e.g 'I'\''m Groot' (or double-quote if possible: "I'm Groot").

2. **Check checklists status** (if FEATURE_DIR/checklists/ exists):
   - Treat checklist markers as a read-only gate: scan checkbox state, report status, and ask before proceeding when needed; do NOT modify checklist files or markers
   - `checklists/requirements.md` is the built-in spec-quality checklist maintained by `/speckit-specify` and `/speckit-clarify`; custom checklists generated by `/speckit-checklist` are reviewer-owned requirements-quality review artifacts
   - For custom checklists, `[x]` means the reviewer determined the requirements-quality criterion is satisfied; it does NOT mean implementation work is complete
   - Scan all checklist files in the checklists/ directory
   - For each checklist, count:
     - Total items: All lines matching `- [ ]` or `- [X]` or `- [x]`
     - Checked items: Lines matching `- [X]` or `- [x]`
     - Unchecked items: Lines matching `- [ ]`
   - Create a status table:

     ```text
     | Checklist | Total | Checked | Unchecked | Status |
     |-----------|-------|---------|-----------|--------|
     | ux.md     | 12    | 12      | 0         | ✓ PASS |
     | test.md   | 8     | 5       | 3         | ✗ FAIL |
     | security.md | 6   | 6       | 0         | ✓ PASS |
     ```

   - Calculate overall status:
     - **PASS**: All checklists have 0 unchecked items
     - **FAIL**: One or more checklists have unchecked items

   - **If any checklist has unchecked items**:
     - Display the table with unchecked item counts
     - **STOP** and ask: "Some checklists have unchecked items. Do you want to proceed with implementation anyway? (yes/no)"
     - Wait for user response before continuing
     - If user says "no" or "wait" or "stop", halt execution
     - If user says "yes" or "proceed" or "continue", proceed to step 3

   - **If all checklists are checked**:
     - Display the table showing all checklists passed
     - Automatically proceed to step 3

3. Load and analyze the implementation context:
   - **REQUIRED**: Read tasks.md for the complete task list and execution plan
   - **REQUIRED**: Read plan.md for tech stack, architecture, and file structure
   - **IF EXISTS**: Read data-model.md for entities and relationships
   - **IF EXISTS**: Read contracts/ for API specifications and test requirements
   - **IF EXISTS**: Read research.md for technical decisions and constraints
   - **IF EXISTS**: Read .specify/memory/constitution.md for governance constraints
   - **IF EXISTS**: Read quickstart.md for integration scenarios

4. **Project Setup Verification**:
   - **REQUIRED**: Create/verify ignore files based on actual project setup:

   **Detection & Creation Logic**:
   - Check if the following command succeeds to determine if the repository is a git repo (create/verify .gitignore if so):

     ```sh
     git rev-parse --git-dir 2>/dev/null
     ```

   - Check if Dockerfile* exists or Docker in plan.md → create/verify .dockerignore
   - Check if .eslintrc* exists → create/verify .eslintignore
   - Check if eslint.config.* exists → ensure the config's `ignores` entries cover required patterns
   - Check if .prettierrc* exists → create/verify .prettierignore
   - Check if .npmrc or package.json exists → create/verify .npmignore (if publishing)
   - Check if terraform files (*.tf) exist → create/verify .terraformignore
   - Check if .helmignore needed (helm charts present) → create/verify .helmignore

   **If ignore file already exists**: Verify it contains essential patterns, append missing critical patterns only
   **If ignore file missing**: Create with full pattern set for detected technology

   **Common Patterns by Technology** (from plan.md tech stack):
   - **Node.js/JavaScript/TypeScript**: `node_modules/`, `dist/`, `build/`, `*.log`, `.env*`
   - **Python**: `__pycache__/`, `*.pyc`, `.venv/`, `venv/`, `dist/`, `*.egg-info/`
   - **Java**: `target/`, `*.class`, `*.jar`, `.gradle/`, `build/`
   - **C#/.NET**: `bin/`, `obj/`, `*.user`, `*.suo`, `packages/`
   - **Go**: `*.exe`, `*.test`, `vendor/`, `*.out`
   - **Ruby**: `.bundle/`, `log/`, `tmp/`, `*.gem`, `vendor/bundle/`
   - **PHP**: `vendor/`, `*.log`, `*.cache`, `*.env`
   - **Rust**: `target/`, `debug/`, `release/`, `*.rs.bk`, `*.rlib`, `*.prof*`, `.idea/`, `*.log`, `.env*`
   - **Kotlin**: `build/`, `out/`, `.gradle/`, `.idea/`, `*.class`, `*.jar`, `*.iml`, `*.log`, `.env*`
   - **C++**: `build/`, `bin/`, `obj/`, `out/`, `*.o`, `*.so`, `*.a`, `*.exe`, `*.dll`, `.idea/`, `*.log`, `.env*`
   - **C**: `build/`, `bin/`, `obj/`, `out/`, `*.o`, `*.a`, `*.so`, `*.exe`, `*.dll`, `autom4te.cache/`, `config.status`, `config.log`, `.idea/`, `*.log`, `.env*`
   - **Swift**: `.build/`, `DerivedData/`, `*.swiftpm/`, `Packages/`
   - **R**: `.Rproj.user/`, `.Rhistory`, `.RData`, `.Ruserdata`, `*.Rproj`, `packrat/`, `renv/`
   - **Universal**: `.DS_Store`, `Thumbs.db`, `*.tmp`, `*.swp`, `.vscode/`, `.idea/`

   **Tool-Specific Patterns**:
   - **Docker**: `node_modules/`, `.git/`, `Dockerfile*`, `.dockerignore`, `*.log*`, `.env*`, `coverage/`
   - **ESLint**: `node_modules/`, `dist/`, `build/`, `coverage/`, `*.min.js`
   - **Prettier**: `node_modules/`, `dist/`, `build/`, `coverage/`, `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`
   - **Terraform**: `.terraform/`, `*.tfstate*`, `*.tfvars`, `.terraform.lock.hcl`
   - **Kubernetes/k8s**: `*.secret.yaml`, `secrets/`, `.kube/`, `kubeconfig*`, `*.key`, `*.crt`

5. Parse tasks.md structure and extract:
   - **Task phases**: Setup, Tests, Core, Integration, Polish
   - **Task dependencies**: Sequential vs parallel execution rules
   - **Task details**: ID, description, file paths, parallel markers [P]
   - **Execution flow**: Order and dependency requirements

6. Execute implementation following the task plan:
   - **Phase-by-phase execution**: Complete each phase before moving to the next
   - **Respect dependencies**: Run sequential tasks in order, parallel tasks [P] can run together
   - **Follow TDD approach**: Execute test tasks before their corresponding implementation tasks
   - **File-based coordination**: Tasks affecting the same files must run sequentially
   - **Validation checkpoints**: Verify each phase completion before proceeding

7. Implementation execution rules:
   - **Setup first**: Initialize project structure, dependencies, configuration
   - **Tests before code**: If you need to write tests for contracts, entities, and integration scenarios
   - **Core development**: Implement models, services, CLI commands, endpoints
   - **Integration work**: Database connections, middleware, logging, external services
   - **Polish and validation**: Unit tests, performance optimization, documentation

8. Progress tracking and error handling:
   - Report progress after each completed task
   - Halt execution if any non-parallel task fails
   - For parallel tasks [P], continue with successful tasks, report failed ones
   - Provide clear error messages with context for debugging
   - Suggest next steps if implementation cannot proceed
   - **IMPORTANT** For completed tasks, make sure to mark the task off as [X] in the tasks file.

9. Completion validation:
   - Verify all required tasks are completed
   - Check that implemented features match the original specification
   - Validate that tests pass and coverage meets requirements
   - Confirm the implementation follows the technical plan

Note: This command assumes a complete task breakdown exists in tasks.md. If tasks are incomplete or missing, suggest running `/speckit-tasks` first to regenerate the task list.

## Mandatory Post-Execution Hooks

**You MUST complete this section before reporting completion to the user.**

Check if `.specify/extensions.yml` exists in the project root.
- If it does not exist, or no hooks are registered under `hooks.after_implement`, skip to the Completion Report.
- If it exists, read it and look for entries under the `hooks.after_implement` key.
- If the YAML cannot be parsed or is invalid, do not skip silently: tell the user that `.specify/extensions.yml` could not be read (include the parser error) and that no hooks were checked, including any mandatory (`optional: false`) hooks registered there, then continue to the Completion Report.
- Filter out hooks where `enabled` is explicitly `false`. Treat hooks without an `enabled` field as enabled by default.
- For each remaining hook, do **not** attempt to interpret or evaluate hook `condition` expressions:
  - If the hook has no `condition` field, or it is null/empty, treat the hook as executable
  - If the hook defines a non-empty `condition`, skip the hook and leave condition evaluation to the HookExecutor implementation
- When constructing command invocations from hook command names, replace dots (`.`) with hyphens (`-`). For example, `speckit.git.commit` → `/speckit-git-commit`.
- For each executable hook, output the following based on its `optional` flag:
  - **Mandatory hook** (`optional: false`) — **You MUST emit `EXECUTE_COMMAND:` for each mandatory hook**:
    ```
    ## Extension Hooks

    **Automatic Hook**: {extension}
    Executing: `/{command}`
    EXECUTE_COMMAND: {command}
    ```
    After emitting the block above you MUST actually invoke the hook and wait for it to finish before continuing. Run it the same way you would run the command yourself in this agent/session (the invocation may differ from the literal `{command}` id shown above, e.g. a skills-mode agent runs it as `/skill:speckit-...` or `$speckit-...`). Emitting the block alone does not run the hook.
  - **Optional hook** (`optional: true`):
    ```
    ## Extension Hooks

    **Optional Hook**: {extension}
    Command: `/{command}`
    Description: {description}

    Prompt: {prompt}
    To execute: `/{command}`
    ```

## Completion Report

Report final status with summary of completed work.

## Done When

- [ ] All tasks in tasks.md completed and marked `[X]`
- [ ] Implementation validated against specification, plan, and test coverage
- [ ] Extension hooks dispatched or skipped according to the rules in Mandatory Post-Execution Hooks above
- [ ] Completion reported to user with summary of completed work
