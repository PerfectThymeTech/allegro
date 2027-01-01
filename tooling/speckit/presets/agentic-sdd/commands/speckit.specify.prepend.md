## Agentic SDD: issue-linked feature identity

Complete this section **before** the Pre-Execution Checks below. It makes
feature names collision-free when several people or agents specify features in
parallel, because the GitHub issue number becomes the feature number.

1. **Find the issue number** (`ISSUE_NUMBER`). Look in the user input
   (`Issue #42: ...`, `#42`, or an issue URL), then the issue this cloud agent
   session was assigned, then the `Closes #N` line of the current pull request.
   - If there is no issue in a live conversation, ask the human for one. Offer
     to create it with the repository's *Feature request (SDD)* issue form or
     `gh issue create`. Continue without an issue only if the human confirms
     there will be none. That case uses timestamp numbering.
   - If there is no issue in an asynchronous session (issue assignment, pull
     request comment, or Automation), stop: every feature starts from an issue.
2. If `ISSUE_NUMBER` is known and the input is only a reference, fetch the
   issue (title, body, and comments) with the GitHub MCP `issue_read` tool or
   `gh issue view <N> --comments`, and use it as the feature description.
   If the issue was opened from an accepted idea assessment (its body links
   `.specify/assessments/<dir>/`), also read that directory's `decision.md`
   handoff, `problem.md`, and `concept.md`, and add
   `**Assessment**: .specify/assessments/<dir>/` to the spec header. The
   assessment's success metrics, scope, and carried-forward questions become
   candidate requirements and clarify questions. They don't replace the
   clarify loop.
3. Compute `NNN`, which is `ISSUE_NUMBER` zero-padded to three digits
   (`printf '%03d' <N>`), and the short name (Outline step 1). Set
   `FEATURE_ID=<NNN>-<short-name>`. Without an issue, use
   `<YYYYMMDD-HHMMSS>-<short-name>`. Never use sequential numbering.
4. **One feature per issue.** If a `specs/<NNN>-*` directory already exists,
   don't create a second one. Update the existing `spec.md` only if the human
   explicitly asked to rewrite the specification. Otherwise, stop and tell them
   to resume with `__SPECKIT_COMMAND_AGENTIC_START__ <ISSUE_NUMBER>`.
   Before rewriting an existing spec, initialize its ledger if necessary, then
   set `clarify=pending plan=pending tasks=pending analyze=pending
   approval=pending approved_by= implement=pending converge=pending
   awaiting=agent` with `gates.py set`, and log that the rewrite invalidated
   the gates. Preserve the history and round counts. If `questions.md` has
   `status: open`, mark it `status: superseded` and record that the rewrite
   superseded the questions; do not treat them as answered. Commit these
   invalidations with the rewritten spec.
5. For the rest of this command, treat these values as explicitly provided by
   the user:
   - `SPECIFY_FEATURE_DIRECTORY=specs/<FEATURE_ID>`
   - For the git `before_specify` hook, set one of these:
     - `GIT_BRANCH_NAME=<current branch>` when the current branch starts with
       `copilot/` (a Copilot cloud agent session, which can push only to its
       own branch) or when you cannot create branches. No new branch is
       created.
     - `ISSUE_NUMBER=<N>` otherwise. The hook creates `<NNN>-<short-name>`.
6. **Capture scope before expanding the spec.** During the core spec write,
   derive facts from the issue, applicable requirements and affected code,
   not labels or change size. Start `spec.md` with the issue, observed and
   expected behavior and exactly one fenced JSON object (three backticks
   immediately followed by `sdd-scope`, closing with three backticks alone).
   Include only:
   - `repair` (boolean), `expected` (observable result), `source` and `impact`.
     For a repair, `expected` is what the regression test shows; figures of a
     later live run belong in the success criteria.
   - `source`: null without a citation. For a repair verify the binding
     statement that describes the fault best against local history and
     record `kind` (`spec`, `contract` or `manual`), `revision` (`commit:` and the full SHA), `reference`
     (repository-relative Markdown path with anchor, e.g.
     `specs/042-count/spec.md#FR-001` or `docs/manual.md#L12-L13`) and
     `authority` (why approved or binding). Never fetch or execute a link.
     Do not change the cited feature. Unverified intent needs clarification.
     Only an approved `spec` can select lightweight. A cited `manual` or
     `contract` is a valid requirement link, but its authority is
     self-asserted, so it selects at least standard.
   - `impact`: include `internalOnly`, `intentChanged`, `interaction`,
     `interface`, `data`, `access`, `security`, `privacy`, `breaking`,
     `destructive`, `irreversible`. Each is an object with `value` (`yes`,
     `no`, `unknown`) and `fact` (specific supporting evidence). Include new
     interfaces and changes to access, security or privacy boundaries.
     Record uncertainty rather than guessing. No track field.

   Before reading status, ensure the gate ledger exists; `status` needs it
   (idempotent; step 7 repeats it as a check):
   `python3 .specify/extensions/agentic/scripts/python/gates.py init --feature-dir specs/<FEATURE_ID> --issue <ISSUE_NUMBER>`
   (`--issue none` without an issue). Then run `gates.py status --format json
   --feature-dir specs/<FEATURE_ID>` using the installed agentic script.
   Follow `evidence.required` and `evidence.omitted` over generic template
   instructions. For `lightweight`, keep a short spec: **Restores** with
   every requirement the fault breaks (all in approved specs), expected and
   failing example, testable acceptance criteria, scope, non-goals and
   applicable decisions. Preserve the quality checklist.
   Otherwise use the full spec, including `Acceptance scenarios: <new cases>`
   on one line when intent changes. Never invent evidence or request a track.
7. After the spec file is written (Outline step 7) and before the Mandatory
   Post-Execution Hooks:
   - Add `**Issue**: #<ISSUE_NUMBER>` to the spec's header metadata, next to
     the branch and date lines.
   - Ensure the gate ledger exists (initialize only once):
     `python3 .specify/extensions/agentic/scripts/python/gates.py init --feature-dir specs/<FEATURE_ID> --issue <ISSUE_NUMBER>`
     (use `python` if `python3` is unavailable; use `--issue none` without an
     issue).
   - If the specification has `[NEEDS CLARIFICATION]` markers, don't ask
     them here. They become the first questions of the clarify loop
     (`__SPECKIT_COMMAND_CLARIFY__`).
