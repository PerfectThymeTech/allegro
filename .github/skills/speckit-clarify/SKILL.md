---
name: speckit-clarify
description: Identify underspecified areas in the current feature spec by asking up
  to 5 highly targeted clarification questions and encoding answers back into the
  spec.
compatibility: Requires spec-kit project structure with .specify/ directory
metadata:
  author: github-spec-kit
  source: preset:agentic-sdd
  version: 1.4.1
---

# Speckit Clarify Skill

## Agentic SDD: repeat-until-clean clarify loop

In this repository, clarification is a **loop of rounds**. It ends only when a
fresh scan of the updated spec finds nothing left to ask. The core procedure
at the end of this command defines **one round**. Where these rules differ from
the core text, these rules take precedence:

- **Shared policy.** Read `.specify/extensions/agentic/templates/questions-template.md`
  before every round or resumption. Follow its source verification, record
  and reconciliation protocol. Groups of five are for display only. Override
  the core queue, sequential questioning, validation and total question
  limits; never hide the rest of the queue or defer because of a quota.
- **Scope coverage.** On every scan read `gates.py status --format json`.
  Verify the cited statement, authority and impact facts. Compare
  `evidence.required` with the issue, observed failure and expected outcome.
  Never ask solely about `evidence.omitted` or for a track choice. Keep
  scope questions, including conflicting intent or unknown impacts, open for
  the human. Update `sdd-scope` with verified answers before rescanning.
- **The human answers the first round.** Ask everything in it. After that,
  settle what the shared policy's *Agent decisions* allow and ask only about
  the rest. Never treat silence as an answer. `yes`, `recommended`, or
  `suggested` accepts your recommendation.
- **Early stop.** If the human says `done`, `stop`, or `proceed` while
  candidate questions remain, don't stop silently. List the remaining items
  and ask whether to defer them. Only low-impact items can be deferred
  (terminology, minor UX copy, observability detail). Items that affect
  scope, security or privacy, the data model, acceptance criteria, or the
  structure of visual output can't be deferred: the gate stays open. Record each deferral in the spec's
  `## Clarifications` section as `- Deferred: <item> (reason: <reason>)`.
- **Visual output.** Add a category to the core coverage scan: *Visual
  structure and intended reading*. It applies when the feature produces
  diagrams, UI, or other visual output, including documentation with
  diagrams. Then the loop must ask at least one question about the
  structure (what the parts are and how they connect), the layout, and what
  a reader should see at a glance. The category stays Partial until a human
  has answered such a question (a session bullet under `## Clarifications`).
  Put the question in the first round, ahead of lower-impact categories.
  When the issue's *Expected visuals or UX* section describes the visuals,
  ask to confirm that reading, with it as the **Recommended** option and
  structural alternatives as the other options; don't treat the description
  as already confirmed. This question can't be deferred. For interaction
  evidence also put `Visual decision: <answer and decision ID>` on its own
  line in the spec, tracing the actual human answer and reading order.
  Ask whether a diagram is required and record the human's answer as one
  `Diagram decision: required` or `Diagram decision: not required` line.
  Never write that line without the human answer; a missing, duplicate or
  unknown decision keeps the diagram and its index entry required.

### Interaction mode

- **Live**: a human is in this conversation and can reply, or you have a tool
  that asks the user and waits. Show the same complete list as async.
- **Async**: you were started by an issue assignment, an `@copilot` pull
  request comment, an Automation, or a headless run. Post the round's
  questions to `questions.md` and end the session (step 2). If unsure, use
  async.

### Loop

0. **Set up.**
   - Resolve the feature:
     `.specify/extensions/agentic/scripts/bash/resolve-feature.sh --json`
     (PowerShell: `.specify/extensions/agentic/scripts/powershell/resolve-feature.ps1 -Json`).
     Use its `FEATURE_DIR`. In this section, `gates.py <subcommand>` means
     `python3 .specify/extensions/agentic/scripts/python/gates.py <subcommand> --feature-dir <FEATURE_DIR>`
     (use `python` if `python3` is unavailable).
   - Run `gates.py init`, then `gates.py set clarify=in-progress awaiting=agent`.
   - On **every** entry path (direct, resumed or sent back by analysis),
     before pushing a changed spec, log why and run
     `gates.py set plan=pending tasks=pending analyze=pending approval=pending approved_by=`.
     If implementation started, also set `implement=pending converge=pending`.
     Supersede obsolete analyze prompts. Keep clarification in progress
     until the updated spec passes a fresh scan.

1. **Ingest pending answers.** If `<FEATURE_DIR>/questions.md` has
   `gate: clarify` and `status: open`, collect answers from the user input or
   the triggering pull request comment (`P42 Q1: B`, `Q2: yes`, `Q3: <short text>`,
   `defer Q4: <reason>`). Verify sources, reload the presented list and run
   `decisions.py` before applying any reply. Require the displayed presentation
   ID, surface `reply_issues`, and never guess a missing or stale ID. Preserve partial answers and
   links per the shared policy. Integrate each valid answer like core step 6
   (a session bullet under `## Clarifications`, then update the affected
   sections, saving after each answer). Cite Q ID, coverage and provenance.
   Keep unresolved items open; only mark `status: answered` when all are
   resolved. After integrating any answers, re-validate the requirements
   checklist (core step 9), commit and push right away (`report_progress` in
   a Copilot cloud agent session, `git push` elsewhere), then go to step 3.
   Otherwise continue at step 2.

2. **Run one round** (core steps 1-9). First check the time budget:
   `gates.py budget`. When it exits non-zero, pause instead: commit and push
   everything, merge the default branch (`git fetch origin <default>` and
   `git merge --no-edit origin/<default>`), keep
   `clarify=in-progress awaiting=agent`, run
   `gates.py log "paused before clarify round <n>: session time budget"`, push,
   run `/speckit-agentic-pr`, and end the session. Under **How to
   continue**, say: comment `@copilot continue` on the pull request.
   Complete core steps 1–4 for **all** candidates. Verify original sources
   and run `decisions.py` after the full scan. Integrate applicable settled
   decisions with citations, not new answers, and apply the allowed agent
   decisions; if the spec changes, save, push and rescan (step 4) before
   asking. If nothing remains, run core step 9 and go to step 4. Otherwise write the complete decision list
   to `<FEATURE_DIR>/questions.md` with `gate: clarify`,
   `round: <n>` and `status: open`. For new or changed prompts choose n
   above both `clarify_rounds` and the highest published clarify round,
   including open or superseded rounds. An unchanged presentation keeps
   its number; use that number when recording its answers. Retain core question
   quality, recommendations and alternatives. For a dependency error ask
   for the missing prerequisite or correction first.
   - **Live**: present the list and wait for one reply across any ready
     groups. Return to step 1.
   - **Async**: run
     `gates.py set awaiting=human`, run
     `gates.py log "clarify round <n>: <k> question(s) posted"`, commit and push, and
     run `/speckit-agentic-pr` so the questions show on the pull
     request. **End the session** with the "How to answer" instructions. Don't
     run the remaining steps.

3. **Record the round.** Run `gates.py set clarify_rounds=<n>` and
   `gates.py log "clarify round <n>: <answered> answered, <deferred> deferred"`.

4. **Re-scan.** Repeat core step 3 (coverage scan) and core step 4 (queue
   generation) on the **updated** spec. Verify sources and run `decisions.py`
   again on the full scan. Also count `[NEEDS CLARIFICATION`
   markers and ambiguity-related unchecked items in
   `<FEATURE_DIR>/checklists/requirements.md`.
   - If anything remains, start the next round (go to step 2). In live mode,
     announce `Clarify round <n+1>` and continue.
     If the queue is empty but a marker or unchecked ambiguity item remains,
     formulate a question about that item rather than looping on an empty
     queue.
   - If nothing remains (all categories are Clear, or Outstanding items were
     explicitly deferred as low impact), close the gate.

5. **Close the gate.** Run `gates.py check --through clarify`. On failure,
   correct structural errors or reopen the material questions and rescan.
   Only on success run `gates.py set clarify=passed awaiting=agent` and
   `gates.py log "clarify passed after <n> round(s); fresh scan found no remaining questions"`.
   Then give the core Completion Report and state that the clarify gate is
   closed. Suggest `/speckit-plan`, or
   `/speckit-agentic-start` to continue automatically.

---

## Core clarify procedure (one round)


## User Input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty).

## Pre-Execution Checks

**Check for extension hooks (before clarification)**:
- Check if `.specify/extensions.yml` exists in the project root.
- If it exists, read it and look for entries under the `hooks.before_clarify` key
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

Goal: Detect and reduce ambiguity or missing decision points in the active feature specification and record the clarifications directly in the spec file.

Note: This clarification workflow is expected to run (and be completed) BEFORE invoking `/speckit-plan`. If the user explicitly states they are skipping clarification (e.g., exploratory spike), you may proceed, but must warn that downstream rework risk increases.

Execution steps:

1. Run `.specify/scripts/bash/check-prerequisites.sh --json --paths-only` from repo root **once** (combined `--json --paths-only` mode / `-Json -PathsOnly`). Parse minimal JSON payload fields:
   - `FEATURE_DIR`
   - `FEATURE_SPEC`
   - (Optionally capture `IMPL_PLAN`, `TASKS` for future chained flows.)
   - If JSON parsing fails, abort and instruct user to re-run `/speckit-specify` or verify feature branch environment.
   - For single quotes in args like "I'm Groot", use escape syntax: e.g 'I'\''m Groot' (or double-quote if possible: "I'm Groot").

2. **IF EXISTS**: Load `.specify/memory/constitution.md` for project principles and governance constraints.

3. Load the current spec file. Perform a structured ambiguity & coverage scan using this taxonomy. For each category, mark status: Clear / Partial / Missing. Produce an internal coverage map used for prioritization (do not output raw map unless no questions will be asked).

   Functional Scope & Behavior:
   - Core user goals & success criteria
   - Explicit out-of-scope declarations
   - User roles / personas differentiation

   Domain & Data Model:
   - Entities, attributes, relationships
   - Identity & uniqueness rules
   - Lifecycle/state transitions
   - Data volume / scale assumptions

   Interaction & UX Flow:
   - Critical user journeys / sequences
   - Error/empty/loading states
   - Accessibility or localization notes

   Non-Functional Quality Attributes:
   - Performance (latency, throughput targets)
   - Scalability (horizontal/vertical, limits)
   - Reliability & availability (uptime, recovery expectations)
   - Observability (logging, metrics, tracing signals)
   - Security & privacy (authN/Z, data protection, threat assumptions)
   - Compliance / regulatory constraints (if any)

   Integration & External Dependencies:
   - External services/APIs and failure modes
   - Data import/export formats
   - Protocol/versioning assumptions

   Edge Cases & Failure Handling:
   - Negative scenarios
   - Rate limiting / throttling
   - Conflict resolution (e.g., concurrent edits)

   Constraints & Tradeoffs:
   - Technical constraints (language, storage, hosting)
   - Explicit tradeoffs or rejected alternatives

   Terminology & Consistency:
   - Canonical glossary terms
   - Avoided synonyms / deprecated terms

   Completion Signals:
   - Acceptance criteria testability
   - Measurable Definition of Done style indicators

   Misc / Placeholders:
   - TODO markers / unresolved decisions
   - Ambiguous adjectives ("robust", "intuitive") lacking quantification

   For each category with Partial or Missing status, add a candidate question opportunity unless:
   - Clarification would not materially change implementation or validation strategy
   - The item is specifically about implementation method, tech-stack comparison, or task breakdown (note internally)

4. Generate (internally) a prioritized queue of candidate clarification questions (maximum 5). Do NOT output them all at once. Apply these constraints:
    - Maximum of 5 total questions across the whole session.
    - Each question must be answerable with EITHER:
       - A short multiple‑choice selection (2–5 distinct, mutually exclusive options), OR
       - A one-word / short‑phrase answer (explicitly constrain: "Answer in <=5 words").
    - Only include questions whose answers materially impact architecture, data modeling, task decomposition, test design, UX behavior, operational readiness, or compliance validation.
    - Ensure category coverage balance: attempt to cover the highest impact unresolved categories first; avoid asking two low-impact questions when a single high-impact area (e.g., security posture) is unresolved.
    - Exclude questions already answered, trivial stylistic preferences, or plan-level execution details (unless blocking correctness).
    - Favor clarifications that reduce downstream rework risk or prevent misaligned acceptance tests.
    - If more than 5 categories remain unresolved, select the top 5 by (Impact * Uncertainty) heuristic.

5. Sequential questioning loop (interactive):
    - Present EXACTLY ONE question at a time.
    - **Question writing quality (applies to every question, MC or short-answer):**
       - Lead with `**Question:**` followed by a full interrogative that ends with `?`. The question text before the `?` must make sense on its own.
       - NEVER use a topic label, section heading, or requirement id as the question itself. For example, `Acceptance device/runtime matrix (FR-023)` is INVALID — it is a label, not a question.
       - After the `?`, the only permitted suffix is an optional parenthesized requirement/question id. Exact format: `**Question:** <interrogative>?` or `**Question:** <interrogative>? (FR-023)`. Never put the id before the `?`, and never use the id (alone or with a topic label) as the whole prompt.
       - Immediately after the question line, add one plain-language "Why it matters" sentence (the stake for acceptance or shipping) before the recommendation/options.
       - Use everyday wording; introduce jargon only if defined in the same sentence. Self-check: a reader who does not know Spec Kit must be able to answer from the Question line alone. Terse is fine; cryptic labels are not.
    - For multiple‑choice questions:
       - **Analyze all options** and determine the **most suitable option** based on:
          - Best practices for the project type
          - Common patterns in similar implementations
          - Risk reduction (security, performance, maintainability)
          - Alignment with any explicit project goals or constraints visible in the spec
       - Present your **recommended option prominently** at the top with clear reasoning (1-2 sentences explaining why this is the best choice).
       - Format as: `**Recommended:** Option [X] - <reasoning>`
       - Then render all options as a Markdown table:

       | Option | Description |
       |--------|-------------|
       | A | <Option A description> |
       | B | <Option B description> |
       | C | <Option C description> (add D/E as needed up to 5) |
       | Short | Provide a different short answer (<=5 words) (Include only if free-form alternative is appropriate) |

       - After the table, add: `You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.`
    - For short‑answer style (no meaningful discrete options):
       - Provide your **suggested answer** based on best practices and context.
       - Format as: `**Suggested:** <your proposed answer> - <brief reasoning>`
       - Then output: `Format: Short answer (<=5 words). You can accept the suggestion by saying "yes" or "suggested", or provide your own answer.`
    - After the user answers:
       - If the user replies with "yes", "recommended", or "suggested", use your previously stated recommendation/suggestion as the answer.
       - Otherwise, validate the answer maps to one option or fits the <=5 word constraint.
       - If ambiguous, ask for a quick disambiguation (count still belongs to same question; do not advance).
       - Once satisfactory, record it in working memory (do not yet write to disk) and move to the next queued question.
    - Stop asking further questions when:
       - All critical ambiguities resolved early (remaining queued items become unnecessary), OR
       - User signals completion ("done", "good", "no more"), OR
       - You reach 5 asked questions.
    - Never reveal future queued questions in advance.
    - If no valid questions exist at start, immediately report no critical ambiguities.

6. Integration after EACH accepted answer (incremental update approach):
    - Maintain in-memory representation of the spec (loaded once at start) plus the raw file contents.
    - For the first integrated answer in this session:
       - Ensure a `## Clarifications` section exists (create it just after the highest-level contextual/overview section per the spec template if missing).
       - Under it, create (if not present) a `### Session YYYY-MM-DD` subheading for today.
    - Append a bullet line immediately after acceptance: `- Q: <question> → A: <final answer>`.
    - Then immediately apply the clarification to the most appropriate section(s):
       - Functional ambiguity → Update or add a bullet in Functional Requirements.
       - User interaction / actor distinction → Update User Stories or Actors subsection (if present) with clarified role, constraint, or scenario.
       - Data shape / entities → Update Data Model (add fields, types, relationships) preserving ordering; note added constraints succinctly.
       - Non-functional constraint → Add/modify measurable criteria in Success Criteria > Measurable Outcomes (convert vague adjective to metric or explicit target).
       - Edge case / negative flow → Add a new bullet under Edge Cases / Error Handling (or create such subsection if template provides placeholder for it).
       - Terminology conflict → Normalize term across spec; retain original only if necessary by adding `(formerly referred to as "X")` once.
    - If the clarification invalidates an earlier ambiguous statement, replace that statement instead of duplicating; leave no obsolete contradictory text.
    - Save the spec file AFTER each integration to minimize risk of context loss (atomic overwrite).
    - Preserve formatting: do not reorder unrelated sections; keep heading hierarchy intact.
    - Keep each inserted clarification minimal and testable (avoid narrative drift).

7. Validation (performed after EACH write plus final pass):
   - Clarifications session contains exactly one bullet per accepted answer (no duplicates).
   - Total asked (accepted) questions ≤ 5.
   - Updated sections contain no lingering vague placeholders the new answer was meant to resolve.
   - No contradictory earlier statement remains (scan for now-invalid alternative choices removed).
   - Markdown structure valid; only allowed new headings: `## Clarifications`, `### Session YYYY-MM-DD`.
   - Terminology consistency: same canonical term used across all updated sections.

8. Write the updated spec back to `FEATURE_SPEC`.

9. **Re-validate Spec Quality Checklist** (if it exists):
   - Check if `FEATURE_DIR/checklists/requirements.md` exists.
   - If it does NOT exist, skip this step silently.
   - If it exists:
     1. Read the checklist file.
     2. Identify all GitHub task-list checkbox lines — lines matching `- [ ]`, `- [x]`, or `- [X]` (case-insensitive, tolerant of leading whitespace for nested items) outside of code fences. Ignore all other content (headings, notes, non-checkbox bullets, metadata).
     3. For each checkbox line, record its current marker state (checked or unchecked) and item text into a before-snapshot list.
     4. Re-evaluate each checkbox item against the **updated** spec (the version just saved in step 7).
     5. For each checkbox item, update only if the checked/unchecked state actually changes:
        - If the item now passes and was unchecked: change `[ ]` to `[x]`.
        - If the item now fails and was checked: change `[x]`/`[X]` to `[ ]`.
        - If the state is unchanged: leave the marker as-is (preserve existing case to avoid cosmetic diffs).
     6. Save the updated checklist file. **Only toggle the `[ ]`/`[x]` marker portion of checkbox lines whose state changed.** All other file content — headings, metadata, notes, line ordering, whitespace — must remain unchanged to avoid noisy diffs.
     7. Compare the before-snapshot with the current state to compute three lists for the Completion Report:
        - **Newly passing**: items that changed from unchecked to checked.
        - **Regressions**: items that changed from checked to unchecked.
        - **Still unchecked**: items that remain unchecked.
     8. Record the before/after pass counts as checked/total checkbox items (e.g., "12/16 → 15/16 items passing").

Behavior rules:

- If no meaningful ambiguities found (or all potential questions would be low-impact), respond: "No critical ambiguities detected worth formal clarification." and suggest proceeding.
- If spec file missing, instruct user to run `/speckit-specify` first (do not create a new spec here).
- Never exceed 5 total asked questions (clarification retries for a single question do not count as new questions).
- Avoid speculative tech stack questions unless the absence blocks functional clarity.
- Respect user early termination signals ("stop", "done", "proceed").
- If no questions asked due to full coverage, output a compact coverage summary (all categories Clear) then suggest advancing.
- If quota reached with unresolved high-impact categories remaining, explicitly flag them under Deferred with rationale.

Context for prioritization: $ARGUMENTS

## Mandatory Post-Execution Hooks

**You MUST complete this section before reporting completion to the user.**

Check if `.specify/extensions.yml` exists in the project root.
- If it does not exist, or no hooks are registered under `hooks.after_clarify`, skip to the Completion Report.
- If it exists, read it and look for entries under the `hooks.after_clarify` key.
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

Report completion (after questioning loop ends or early termination):
- Number of questions asked & answered.
- Path to updated spec.
- Sections touched (list names).
- Spec quality checklist status (if `FEATURE_DIR/checklists/requirements.md` was re-validated): show before/after pass counts (e.g., "Spec Quality Checklist: 12/16 → 15/16 items passing") and list any items that changed state — both newly checked (unchecked → checked) and any regressions (checked → unchecked). If any items remain unchecked, list them as areas needing attention.
- Coverage summary table listing each taxonomy category with Status: Resolved (was Partial/Missing and addressed), Deferred (exceeds question quota, or remaining item is specifically implementation method, tech-stack comparison, or task breakdown), Clear (already sufficient), Outstanding (still Partial/Missing but low impact).
- If any Outstanding or Deferred remain, recommend whether to proceed to `/speckit-plan` or run `/speckit-clarify` again later post-plan.
- Suggested next command.

## Done When

- [ ] Spec ambiguities identified and clarifications integrated into spec file
- [ ] Spec quality checklist re-validated against updated spec (if `FEATURE_DIR/checklists/requirements.md` exists)
- [ ] Extension hooks dispatched or skipped according to the rules in Mandatory Post-Execution Hooks above
- [ ] Completion reported to user with questions answered, sections touched, checklist status, and coverage summary
