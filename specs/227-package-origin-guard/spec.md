# Feature Specification: CI: prevent local package origins from entering generated locks and PR history

**Feature Branch**: `copilot/ci-prevent-local-package-origins`

**Created**: 2026-12-16

**Issue**: #227

**Status**: Draft

**Input**: User description: "Issue #227: CI: prevent local package origins from entering generated locks and PR history"

## Context

Allegro's workstations download Python and frontend packages through approved
private mirrors, while every committed file must name only the public
registries (`docs/development-setup.md`, *Feed Publication Update* in
`docs/security.md`). An always-on publication guard rejects private package
origins and prints only fixed codes. It runs as a pre-commit hook and inside
the repository's check command, and it scans the working copy, the index and
the locally available history.

In #193 and #194 a private origin still reached a pushed commit: once in an
image definition and once in the generated frontend lock. Restoring the
files in a later commit did not clean the earlier commits, and both branches
needed exceptional, maintainer-approved history repair. A first inspection of
the code at `8fdd950e` shows these gaps:

- **Cloud-agent checkpoints omit the guard.** The agent's progress
  checkpoints commit and push without running the repository's guard: the
  cloud-agent setup does not install any hook, and the agent's own Git
  configuration redirects hooks to a directory that chains only the
  commit-message hook, so a conventionally installed pre-commit or pre-push
  hook would be skipped as well.
- **Frontend generation races commits.** The frontend tooling saves the
  frontend lock, lets the framework rewrite it in place (through the private
  mirror) for the duration of a build or a long test suite, and restores it
  afterwards. A commit taken during that window can include the private
  origin. The restore also overwrites any edit a contributor made to those
  files during the run.
- **History coverage depends on the checkout.** The guard already checks
  the index separately from the working copy when invoked. Its history scan
  covers only locally available commits. A shallow checkout of the merge
  result can miss an introduction followed by a clean revert.

## Clarifications

### Session 2026-12-16

[Round 1 answers from @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/235#issuecomment-7777615611)
clarify the requirements only; they do not approve implementation.

- Q: How should contributors and cloud agents enforce the guard? → A: Dedicated guard-only commit and push hooks, including through the redirected cloud-agent hook chain (Q1: A).
- Q: Where should frontend generation and management tests run? → A: Both run in ignored, disposable locations so the tracked lock stays byte-identical (Q2: A).
- Q: Does a reverted private origin block a pull request? → A: Yes. Fail the required history check on drafts and ready PRs alike, naming the commit and linking recovery without printing the origin (Q3: A).

[Round 2 answers from @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/235#issuecomment-7778595432)
also clarify requirements only, not implementation approval.

- Q: How should readers see the publication boundary? → A: One left-to-right staging-to-review flow with isolated disposable generation alongside it and no write-back to the tracked lock (Q4: A).
- Q: Should an unrelated branch block a clean PR? → A: No. Run the unchanged guard on complete base, PR head and merge candidate history only. Separately report and fail repository-wide contamination. Missing ancestry never passes (Q5: A).
- Q: What should the guard scan on a first push without a verified destination baseline? → A: Scan every commit reachable from the new tip. Missing required ancestry still blocks the push ([Q6: A, analysis finding I1](https://github.com/PerfectThymeTech/allegro/pull/235#issuecomment-7779161768)).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The exact commit is checked before it leaves the workspace (Priority: P1)

A contributor or an agent prepares an unrelated commit while locked checks or
frontend generation run. The commit hook checks the exact staged content;
the push hook checks every commit the push would add to the remote. If a
private origin is present, the operation stops with a fixed diagnostic that
names the affected path or commit position but never the origin.

**Why this priority**: Prevention before the first push is the only outcome
that avoids history repair. Everything else is detection after the fact.

**Independent Test**: In isolated repositories, exercise both contributor
and redirected agent hooks. A contaminated index hidden by a clean working
copy must fail the check command and block the commit. Separately, pushing
a fixture history with a synthetic origin followed by a revert must fail
before the receiving repository changes. Clean controls must succeed.

**Acceptance Scenarios**:

1. **Given** a staged file that contains a synthetic private origin and a
   clean working copy of the same file, **When** a commit is attempted,
   **Then** the commit is rejected with a fixed index diagnostic naming the
   path and the output never contains the origin or any raw setting.
2. **Given** a local commit that introduced a synthetic private origin and a
   later local commit that reverted it, **When** a push of the branch is
   attempted, **Then** the push is rejected with a fixed history diagnostic
   that identifies the contaminated commit and points to the recovery
   procedure.
3. **Given** a clone whose outbound history reaches commits that are not
   available locally (missing ancestry), **When** the outbound check runs,
   **Then** it reports a fixed "history incomplete" diagnostic with the
   command that makes the history available, instead of a pass.
4. **Given** a cloud agent with redirected Git hooks, **When** the agent
   creates a checkpoint, **Then** the guard runs through the active hook
   chain before commit and before push, just as for a contributor.
5. **Given** a new branch with complete local history and no verified
   destination baseline, **When** it is pushed, **Then** the guard scans
   the entire reachable history. A clean branch passes; an introduction
   followed by a revert blocks the push, even to an empty destination.

---

### User Story 2 - Generated locks never carry private origins into publishable source (Priority: P1)

A contributor runs frontend generation or the management tests through the
local private mirror. Private dependency resolution stays outside publishable
source: at no point during the run does a tracked file in the working copy or
index hold a private origin. Neither run writes to the tracked lock, even
temporarily. A contributor's own edits are never overwritten.

**Why this priority**: The generated frontend lock is the observed source of
#194, and the restore-after-run design leaves a window in which any commit can
capture it.

**Independent Test**: In an isolated fixture with a synthetic mirror origin,
pause each run while its disposable lock contains the synthetic origin.
Read and stage the tracked lock during that pause and compare both copies
with the original bytes during and after the run. Repeat with a concurrent
contributor edit and verify that the edit survives and is reported.

**Acceptance Scenarios**:

1. **Given** the local mirror settings, **When** frontend generation or the
   management tests run, **Then** packages are still downloaded through the
   configured mirror, all generated lock changes stay in an ignored,
   disposable location, and the tracked lock stays byte-identical throughout.
2. **Given** a contributor edited the frontend lock directory during a run,
   **When** the run ends, **Then** that edit is kept and the tool reports a
   fixed conflict diagnostic instead of overwriting it.
3. **Given** a run that fails or is interrupted, **When** it ends, **Then**
   the same guarantees hold as for a successful run.
4. **Given** either supported platform (Windows and Linux), **When** the
   normal and concurrent scenarios run, **Then** they behave identically.

---

### User Story 3 - Pull request CI blocks contaminated intermediate commits (Priority: P2)

A maintainer reviews a draft pull request. CI checks every commit the pull
request adds, not only its final tree, so an introduction followed by a clean
revert is flagged early, while the existing full-history scan and the check of
the clean merge candidate from a full checkout are retained.

**Why this priority**: Prevention can still be bypassed (a contributor without
hooks, a forced commit). Early detection limits the damage to one branch and
starts recovery before review.

**Independent Test**: Run the required history check on an isolated fixture
branch containing an introduction and a revert. In both draft and ready
states, assert failure, the introducing commit's SHA and recovery link,
and the absence of the synthetic origin and raw settings from all output.

**Acceptance Scenarios**:

1. **Given** a pull request whose final tree is clean but one of whose
   commits introduced a private origin, **When** CI runs on a draft or
   ready pull request, **Then** the required check fails and blocks merge.
   Its fixed diagnostic identifies the introducing commit by SHA and links
   the manual recovery procedure without exposing the origin or raw settings.
2. **Given** a pull request whose commits are all clean, **When** CI runs,
   **Then** the candidate-range check passes and the full-history and
   clean-candidate checks run unchanged.
3. **Given** CI lacks ancestry for the base, PR head or merge candidate, **When** the
   check runs, **Then** it fails with the fixed "history incomplete"
   diagnostic instead of passing.
4. **Given** a clean base, PR head and merge candidate and a private origin
   only on an unrelated branch, **When** both scans run, **Then** the PR
   check passes and the separate repository-wide scan reports and fails
   on the contaminated history. Neither scan prints the origin.

---

### User Story 4 - Maintainers recover with a documented manual procedure (Priority: P3)

When a private origin did reach a pushed commit, a maintainer follows a
documented manual procedure: record the exact current head, rebuild a clean
history, compare its final tree with the recorded head, keep a record of the
published commit identifiers, and verify the repaired branch with a fresh
guard run. Nothing is rewritten, allowlisted or force-pushed automatically.

**Why this priority**: Recovery is rare, but #193 and #194 showed that an
undocumented repair is slow and risky.

**Independent Test**: A maintainer follows the procedure on a fixture branch
and reaches a repaired branch whose final tree is identical to the recorded
head and that passes a fresh guard run, with every published identifier
recorded.

**Acceptance Scenarios**:

1. **Given** the recovery documentation, **When** a maintainer reads it,
   **Then** it names each step (exact head, final tree comparison, published
   identifier preservation, fresh verification) and states that history
   rewriting and force pushes are manual, maintainer-approved actions only.
2. **Given** the documentation of the guard, **When** a contributor reads it,
   **Then** it explains the difference between the local, shallow,
   candidate-range and all-ref checks and which entry point runs each one.
   A reader can trace the blocking checks from staging through review and
   see that private downloads end outside the publication path.

### Edge Cases

- A file is staged with a private origin and then removed from the working
  copy: the index check still rejects it.
- A binary or very large staged file: the check treats unreadable content as
  a fixed "input invalid" failure, not as clean.
- A rename or mode change only: no false positive.
- A stale tracking ref or a ref on another remote points to the introducing
  commit: neither proves the destination has it, so neither excludes it.
- A push that deletes a remote branch: nothing is published, so the outbound
  check passes.
- A repository check that cannot run (missing Git, timeout): a fixed
  "unavailable" failure, never a pass.
- An untracked local mirror settings file forcibly staged: rejected like any
  other private origin.
- Overlapping generation or test runs never share writable lock copies or
  remove each other's output.
- A reused or cached check result from #225 or a tiered draft selection from
  #226: the staged-content and outbound-history checks always run for the
  exact content being committed or pushed and are never satisfied by an
  earlier result.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The guard MUST check the exact staged (index) content of every
  file to be committed, independent of the working copy.
- **FR-002**: The guard MUST check every commit that a push would add to the
  remote (prospective outbound history), including commits whose changes were
  later reverted. It MAY exclude only commits verified as already present
  at that destination. For a new branch without a verified baseline it
  MUST scan every commit reachable from the proposed tip.
- **FR-003**: When the history needed for FR-002, FR-009 or FR-010 is not available
  locally, the guard MUST fail with a fixed "history incomplete" diagnostic
  that names the command to complete the history; it MUST NOT pass.
- **FR-004**: Every guard diagnostic MUST be a fixed code plus, where useful,
  a repository-relative path or commit position and a fixed next step. No
  diagnostic, log or test output MAY contain a private origin or a raw local
  setting.
- **FR-005**: Cloud-agent setup and the documented contributor setup MUST
  install dedicated guard-only pre-commit (FR-001) and pre-push (FR-002)
  hooks. They MUST block the respective operation on failure, including
  through the cloud agent's redirected hook chain, preserving existing hooks.
- **FR-006**: Private dependency resolution MUST continue to use the local
  mirror settings exactly as today; package-source policy MUST NOT change.
- **FR-007**: Frontend generation and management tests MUST each run in
  an isolated, ignored, disposable location. Neither may write or restore
  the tracked frontend lock, even temporarily, or introduce a private origin
  into tracked files or the index. The reviewed lock MUST stay byte-identical,
  including versions and integrity hashes, except for contributor edits
  (FR-008). This applies on success, failure and interruption.
- **FR-008**: Tooling MUST NOT overwrite a contributor's edit to a generated
  or tool-owned file made during a run; it MUST keep the edit and report a
  fixed conflict diagnostic.
- **FR-009**: On draft and ready pull requests alike, the required CI history
  check MUST inspect every commit added since the merge base through the PR
  head. A private origin MUST fail the check even after a clean revert.
  The fixed diagnostic MUST identify the introducing commit by SHA and link
  the manual recovery procedure (FR-014) without disclosing the origin or
  raw settings (FR-004).
- **FR-010**: CI MUST check the merge candidate with the unchanged all-ref
  guard in a full-depth checkout containing only the base, PR head and
  merge candidate and their complete ancestry. Unrelated branches MUST NOT
  affect this verdict. A separate repository-wide all-ref scan MUST still
  report and fail on contaminated history, including unrelated branches.
- **FR-011**: Automated reproductions MUST cover, with synthetic origins in
  isolated fixture repositories: a staged change hidden by a clean working
  copy, a generated lock changed during a test, and an introduction followed
  by a revert on the same branch, plus missing ancestry.
- **FR-012**: The normal and concurrent generation scenarios MUST be
  validated on both supported platforms (Windows and Linux).
- **FR-013**: The documentation MUST describe the local, shallow,
  candidate-range and all-ref checks, which entry point runs each, and what
  each can and cannot detect. One left-to-right diagram MUST show staging,
  the commit hook, outbound commits, the push hook, PR history and candidate
  checks, then review. Show private downloads and disposable generation
  alongside this flow, with no write-back to the tracked lock.
- **FR-014**: The documentation MUST describe a manual recovery procedure:
  record the exact head, compare the repaired branch's final tree with it,
  preserve the published commit identifiers, and verify with a fresh guard
  run. No automated history rewriting, blanket allowlisting or force push MAY
  be introduced.
- **FR-015**: Reusing a phase or selecting a draft tier (#225 and #226)
  MUST NOT skip or substitute a previous result for the index, outbound
  history or required PR history check.

### Key Entities

- **Private package origin**: a package-source location that is approved for
  local downloads only and must never appear in publishable content.
- **Staged content**: the exact file content recorded in the index for the
  next commit.
- **Outbound history**: commits reachable from the proposed tips, excluding
  only history verified as already present at the push destination.
- **Candidate range**: the commits a pull request adds, from the merge base
  with the target branch to the pull request head.
- **Tool-owned output**: a file that a repository tool generates or restores
  (for example the saved frontend lock), as opposed to content a contributor
  authored.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every hidden staged origin blocks commit. Every introduction
  followed by a revert blocks push and fails the required draft and ready PR
  checks with the introducing SHA and recovery link. Missing required history
  never passes. No fixture output contains a synthetic origin or raw setting.
- **SC-002**: On Windows and Linux, absent contributor edits, every read of
  the tracked lock during and after generation and management tests matches
  its initial bytes, even while the disposable lock contains a private origin.
- **SC-003**: A contributor's concurrent edit to a tool-owned file survives
  100% of runs and is reported with the fixed conflict diagnostic.
- **SC-004**: A maintainer can follow the recovery procedure on a fixture
  branch end to end without any step outside the documentation.
- **SC-005**: No existing guard, check or required job is removed or
  weakened. Clean controls pass. With contamination confined to an unrelated
  branch, the clean PR passes and the repository-wide scan fails.

## Assumptions

- The private origin patterns the current guard recognizes stay the
  definition of "private origin"; this feature changes where and when the
  guard runs, not what it matches.
- Synthetic origins in tests are built at run time from fragments (as the
  existing tests do) so the test sources never trip the guard.
- An unknown destination baseline widens the scan (FR-002). Missing local
  ancestry needed to perform that scan blocks publication (FR-003).
- Existing pull request history (#193, #194) is not altered, and no images
  are republished.
- Changing the cloud-agent setup, the CI workflow and the development tools
  is in scope: this is the dedicated pull request for this build hygiene.
