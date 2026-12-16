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
- **The guard reads the wrong copy and the wrong history.** Its file scan
  reads the working copy, and its history scan covers whatever history the
  clone has. A shallow clone hides missing ancestry and reports a pass, and a
  continuous-integration checkout of the pull request sees only the merge
  result, so an introduction followed by a clean revert passes every check.

## Clarifications

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The exact commit is checked before it leaves the workspace (Priority: P1)

A contributor or an agent prepares an unrelated commit while locked checks or
frontend generation run. Before the commit is created and again before it is
pushed, the guard checks exactly what will be published: the staged content
and every commit that the push would add to the remote. If a private origin is
present, the commit or push stops with a fixed, actionable diagnostic that
names the affected path or commit position but never the origin.

**Why this priority**: Prevention before the first push is the only outcome
that avoids history repair. Everything else is detection after the fact.

**Independent Test**: In an isolated fixture repository with a synthetic
private origin, stage a contaminated file and then restore the working copy
to clean content; attempt a commit and a push through every supported entry
point (contributor hook, check command, cloud-agent checkpoint). Each attempt
stops with the fixed diagnostic and no origin text in the output.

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
4. **Given** a cloud-agent session, **When** the agent creates a progress
   checkpoint, **Then** the same staged-content and outbound-history checks
   run before the checkpoint is pushed. [NEEDS CLARIFICATION: How should the
   guard be enforced for cloud-agent checkpoints and contributors: a
   dedicated guard-only Git hook (pre-commit and pre-push) installed by the
   cloud-agent setup and the documented contributor setup, the full
   pre-commit suite installed as Git hooks, or a mandatory explicit guard
   command that agents and contributors run before each checkpoint?]

---

### User Story 2 - Generated locks never carry private origins into publishable source (Priority: P1)

A contributor runs frontend generation or the management tests through the
local private mirror. Private dependency resolution stays outside publishable
source: at no point during the run does a tracked file in the working copy or
index hold a private origin, and the reviewed lock (versions and integrity
hashes) is unchanged afterwards. A contributor's own edits made during the run
are never overwritten.

**Why this priority**: The generated frontend lock is the observed source of
#194, and the restore-after-run design leaves a window in which any commit can
capture it.

**Independent Test**: In an isolated fixture with a synthetic mirror origin,
run a generation step that rewrites the lock with the synthetic origin while
a concurrent observer repeatedly reads the tracked lock and stages files.
The observer never sees the origin, the reviewed lock is byte-identical
afterwards, and an edit made by the observer during the run is preserved or
reported, never silently overwritten.

**Acceptance Scenarios**:

1. **Given** the local mirror settings, **When** frontend generation or the
   management tests run, **Then** packages are still downloaded through the
   configured mirror, the reviewed lock's versions and integrity hashes are
   unchanged, and the tracked lock never contains the mirror origin during
   or after the run. [NEEDS CLARIFICATION: Should generation run in an
   isolated copy so the tracked lock is never rewritten (generated output
   isolated), or keep running in place but verify and restore only the
   tool-owned outputs and refuse to restore over a contributor's concurrent
   edit?]
2. **Given** a contributor edited the frontend lock directory during a run,
   **When** the run ends, **Then** that edit is kept and the tool reports a
   fixed conflict diagnostic instead of overwriting it.
3. **Given** a run that fails or is interrupted, **When** it ends, **Then**
   the same guarantees hold as for a successful run.
4. **Given** either supported platform (Windows and Linux), **When** the
   normal and concurrent scenarios run, **Then** they behave identically.

---

### User Story 3 - Pull request CI flags contaminated intermediate commits (Priority: P2)

A maintainer reviews a draft pull request. CI checks every commit the pull
request adds, not only its final tree, so an introduction followed by a clean
revert is flagged early, while the existing full-history scan and the check of
the clean merge candidate from a full checkout are retained.

**Why this priority**: Prevention can still be bypassed (a contributor without
hooks, a forced commit). Early detection limits the damage to one branch and
starts recovery before review.

**Independent Test**: Push a fixture branch with a commit that introduces a
synthetic origin and a later commit that reverts it; the pull request check
reports the contaminated commit with a fixed diagnostic and no origin text.

**Acceptance Scenarios**:

1. **Given** a pull request whose final tree is clean but one of whose
   commits introduced a private origin, **When** CI runs on the draft,
   **Then** the check identifies the contaminated commit with a fixed
   diagnostic. [NEEDS CLARIFICATION: Should a contaminated intermediate
   commit fail the required check (blocking the merge until a maintainer
   repairs the branch history) or be reported as a non-blocking warning on
   the pull request while the final-tree and full-history checks keep
   blocking?]
2. **Given** a pull request whose commits are all clean, **When** CI runs,
   **Then** the candidate-range check passes and the full-history and
   clean-candidate checks run unchanged.
3. **Given** CI cannot obtain the complete candidate range, **When** the
   check runs, **Then** it fails with the fixed "history incomplete"
   diagnostic instead of passing.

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

### Edge Cases

- A file is staged with a private origin and then removed from the working
  copy: the index check still rejects it.
- A binary or very large staged file: the check treats unreadable content as
  a fixed "input invalid" failure, not as clean.
- A rename or mode change only: no false positive.
- A new branch with no remote-tracking reference: the outbound range is every
  commit not already on any remote reference.
- A push that deletes a remote branch: nothing is published, so the outbound
  check passes.
- A repository check that cannot run (missing Git, timeout): a fixed
  "unavailable" failure, never a pass.
- An untracked local mirror settings file forcibly staged: rejected like any
  other private origin.
- Two generation runs at the same time in one workspace: the second waits or
  stops with a fixed diagnostic; neither overwrites the other's restore.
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
  later reverted.
- **FR-003**: When the history needed for FR-002 or FR-009 is not available
  locally, the guard MUST fail with a fixed "history incomplete" diagnostic
  that names the command to complete the history; it MUST NOT pass.
- **FR-004**: Every guard diagnostic MUST be a fixed code plus, where useful,
  a repository-relative path or commit position and a fixed next step. No
  diagnostic, log or test output MAY contain a private origin or a raw local
  setting.
- **FR-005**: Cloud-agent checkpoints and contributor commits MUST run the
  checks of FR-001 and FR-002 before a commit leaves the workspace, with the
  enforcement mechanism decided in clarification (User Story 1, scenario 4).
- **FR-006**: Private dependency resolution MUST continue to use the local
  mirror settings exactly as today; package-source policy MUST NOT change.
- **FR-007**: Frontend generation and the management tests MUST never leave a
  private origin in a tracked file of the working copy or index, during or
  after the run, and MUST leave the reviewed lock's versions and integrity
  hashes unchanged.
- **FR-008**: Tooling MUST NOT overwrite a contributor's edit to a generated
  or tool-owned file made during a run; it MUST keep the edit and report a
  fixed conflict diagnostic.
- **FR-009**: Pull request CI MUST check every commit in the pull request's
  candidate range (from the merge base to the head) for private origins, with
  the outcome (blocking or warning) decided in clarification.
- **FR-010**: The existing full-history (all-ref) guard and the check of the
  clean merge candidate MUST be retained, and the candidate check MUST run
  from a checkout that has the history it needs.
- **FR-011**: Automated reproductions MUST cover, with synthetic origins in
  isolated fixture repositories: a staged change hidden by a clean working
  copy, a generated lock changed during a test, and an introduction followed
  by a revert on the same branch, plus missing ancestry.
- **FR-012**: The normal and concurrent generation scenarios MUST be
  validated on both supported platforms (Windows and Linux).
- **FR-013**: The documentation MUST describe the local, shallow,
  candidate-range and all-ref checks, which entry point runs each, and what
  each can and cannot detect.
- **FR-014**: The documentation MUST describe a manual recovery procedure:
  record the exact head, compare the repaired branch's final tree with it,
  preserve the published commit identifiers, and verify with a fresh guard
  run. No automated history rewriting, blanket allowlisting or force push MAY
  be introduced.
- **FR-015**: A cached, reused or tier-selected check result MUST NOT satisfy
  the staged-content or outbound-history checks for different content
  (coordination with #225 and #226).

### Key Entities

- **Private package origin**: a package-source location that is approved for
  local downloads only and must never appear in publishable content.
- **Staged content**: the exact file content recorded in the index for the
  next commit.
- **Outbound history**: the commits a push would add to the remote, from the
  newest remote-known ancestor to the pushed head.
- **Candidate range**: the commits a pull request adds, from the merge base
  with the target branch to the pull request head.
- **Tool-owned output**: a file that a repository tool generates or restores
  (for example the saved frontend lock), as opposed to content a contributor
  authored.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In 100% of the reproduction fixtures (hidden staged change,
  generated lock changed during a test, introduction followed by revert,
  missing ancestry), the guard stops the commit, push or pull request check
  before publication or flags it, and 0 outputs contain the synthetic origin.
- **SC-002**: After frontend generation or the management tests on either
  platform, the reviewed frontend lock is unchanged in versions and integrity
  hashes, and a concurrent observer sees a private origin in a tracked file in
  0 of its reads.
- **SC-003**: A contributor's concurrent edit to a tool-owned file survives
  100% of runs or is reported with the fixed conflict diagnostic.
- **SC-004**: A maintainer can follow the recovery procedure on a fixture
  branch end to end without any step outside the documentation.
- **SC-005**: No existing guard, check or required job is removed or
  weakened; the repository check command and the full CI still pass on a
  clean branch.

## Assumptions

- The private origin patterns the current guard recognizes stay the
  definition of "private origin"; this feature changes where and when the
  guard runs, not what it matches.
- Synthetic origins in tests are built at run time from fragments (as the
  existing tests do) so the test sources never trip the guard.
- The remote-tracking references available in a workspace (including a
  cloud agent's shallow clone) are the boundary of "already published"
  history; when they are missing, FR-003 applies.
- Existing pull request history (#193, #194) is not altered, and no images
  are republished.
- Changing the cloud-agent setup, the CI workflow and the development tools
  is in scope: this is the dedicated pull request for this build hygiene.
