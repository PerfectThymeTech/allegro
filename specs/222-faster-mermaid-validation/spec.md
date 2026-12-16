# Feature Specification: Faster Mermaid setup and rendering in documentation validation

**Feature Branch**: `copilot/ci-reduce-mermaid-setup-time`

**Created**: 2026-12-16

**Issue**: #222

**Status**: Draft

**Input**: User description: "Issue #222: CI: reduce Mermaid setup and rendering time on Windows and Ubuntu"

## Context

Documentation validation checks every maintained Markdown document (one title, local links and
heading fragments) and renders every Mermaid diagram to a checked SVG. Today it validates 200
documents and renders 99 diagrams. In 38 successful Foundation CI runs on 2026-12-15 and
2026-12-16 the step took a median 7:12 on Windows and 2:15 on Ubuntu. In ten paired log samples,
Windows spent 3:25 preparing the diagram renderer and 3:43 rendering. The preparation resolves the
renderer's packages from the registry on every run, and every diagram starts the package launcher
again before it starts its own browser. The longer Windows job limit added in #188 gives headroom,
not speed.

This feature makes the same validation faster on both platforms. It does not change what authors
must document, remove diagrams, suppress failures or allow network access while diagrams render.

## Clarifications

### Session 2026-12-16

[Round 1 answers](https://github.com/PerfectThymeTech/allegro/pull/237#issuecomment-7778316920)

- Q: Where may contributors limit rendering? → A: Only on explicit request locally. Every CI run performs full validation.
- Q: How are diagrams isolated? → A: Render one at a time in separate browser processes. Revisit concurrency in a later issue after measuring.
- Q: When is the old path retired? → A: Separately on each qualifying platform, with no automatic fallback.
- Q: Do smaller savings qualify? → A: Yes, if results match and both median and p95 duration decrease on that platform.
- Q: What should the validation diagram show? → A: One top-to-bottom flowchart showing timed phases, cache integrity, network use, offline renders and the local shortcut.

[Round 2 answer](https://github.com/PerfectThymeTech/allegro/pull/237#issuecomment-7778730362)

- Q: Must cold and warm runs qualify separately? → A: Yes. Each platform needs result parity and strictly lower median and p95 in both cache states. Never pool platforms or cache states.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Full validation finishes sooner with identical results (Priority: P1)

A contributor opens or updates a pull request. Foundation CI validates every document and renders
every diagram on Windows and Ubuntu, as today, but spends less time preparing the renderer and
rendering. The step reports the same document and diagram counts and the same per-diagram results
as before, and the log shows how long each phase took.

**Why this priority**: Windows documentation validation is the slowest avoidable part of the
required native checks, and every pull request waits for it.

**Independent Test**: Run the old and new validation on the same revision on both platforms and
compare counts, per-diagram results and phase timings.

**Acceptance Scenarios**:

1. **Given** a revision whose documents and diagrams are valid, **When** full validation runs on
   Windows or Ubuntu, **Then** it reports the same document and diagram counts as the existing
   path on that revision (200 and 99 today), every diagram passes its SVG checks, and every
   per-diagram result matches the existing path.
2. **Given** any validation run, **When** it finishes or fails, **Then** its output and the CI job
   show separate durations for renderer preparation, browser startup, rendering (each diagram and
   the total) and document validation.
3. **Given** two diagrams, **When** validation renders them, **Then** the first browser process
   exits before a new browser process starts for the second diagram.

---

### User Story 2 - The renderer toolchain is pinned, verified and reused safely (Priority: P1)

The diagram renderer and every package it depends on are pinned to exact versions with recorded
integrity hashes. CI keeps the downloaded packages between runs, scoped to the operating system,
CPU architecture, Node version and the toolchain's lock, so a warm run prepares without contacting
the registry. Every run still verifies the packages and renders every diagram itself.

**Why this priority**: Preparation is about half of the Windows time, and reusing downloads must
not weaken supply-chain guarantees.

**Independent Test**: Run preparation with an empty cache, a filled cache, an unavailable or
corrupted cache, and after a lock change, and check the outcome of each.

**Acceptance Scenarios**:

1. **Given** an empty cache (cold), **When** validation prepares the renderer, **Then** it
   downloads the pinned packages from the approved registry, verifies their integrity and passes.
2. **Given** a cache filled by an earlier run with the same lock, platform, architecture and Node
   version (warm), **When** validation prepares the renderer, **Then** it makes no registry request,
   verifies integrity and passes.
3. **Given** a cache that is unavailable or whose content fails integrity verification, **When**
   validation prepares the renderer, **Then** it discards that content and prepares cold; if the
   registry is also unavailable, it fails with a fixed category instead of rendering.
4. **Given** a changed toolchain lock, Node version, platform or architecture, **When** validation
   prepares the renderer, **Then** it does not reuse content cached for the earlier combination.
5. **Given** any cache state, **When** validation runs, **Then** no pass or fail result, rendered
   output or workspace content is restored from the cache.

---

### User Story 3 - Broken documentation is still caught and located (Priority: P1)

A reviewer relies on validation to reject malformed Markdown, broken local links or fragments, and
diagrams that fail to render, render empty or hang. Each failure still names the document and the
diagram's location, uses a fixed failure category, stops within the diagram deadline and cleans up
every process it started.

**Why this priority**: Speed is worthless if a broken diagram or link can pass.

**Independent Test**: Inject broken diagram syntax, a broken link, a renderer error and a renderer
hang into temporary documents and check that each fails as described.

**Acceptance Scenarios**:

1. **Given** a diagram with invalid syntax, **When** validation renders it, **Then** the run fails
   and reports the document path, the diagram's starting line and a fixed category.
2. **Given** a document with a broken local link or heading fragment, **When** validation runs,
   **Then** it fails with the existing link or fragment category and the document path.
3. **Given** a renderer that exits with an error, **When** validation renders a diagram, **Then**
   the run fails with a fixed renderer category without exposing raw logs or registry URLs.
4. **Given** a renderer that hangs, **When** the diagram deadline passes, **Then** validation stops
   every process it started, fails with a timeout category and reports the diagram's location.

---

### User Story 4 - Contributors get quick feedback on the diagrams they changed (Priority: P3)

A contributor working locally can opt in to feedback limited to the diagrams in the
documents they changed. Title, link and fragment validation still covers every document, and any
change that can affect all diagrams renders all of them. The output says that the run was limited
and never reports it as full verification.

**Why this priority**: It shortens the inner loop, but full validation remains the required gate.

**Independent Test**: Change one diagram, run the limited mode and check which diagrams render;
then change the renderer lock or validation tooling and check that all diagrams render.

**Acceptance Scenarios**:

1. **Given** a change to one document's diagram, **When** the contributor runs limited feedback,
   **Then** only that document's diagrams render, every document's titles, links and fragments are
   validated, and the summary marks the run as limited.
2. **Given** a change to the renderer lock, the validation tooling, the browser version or any
   shared rendering configuration, **When** limited feedback runs, **Then** every diagram renders.
3. **Given** a change that renames a heading another document links to, **When** limited feedback
   runs, **Then** the broken fragment in the other document is reported.
4. **Given** any CI run, including a draft pull request, **When** limited feedback is requested,
   **Then** validation still checks every document, renders every diagram and checks every SVG.
5. **Given** a local run without an explicit request for limited feedback, **When** validation
   runs, **Then** it performs the same full checks as CI.

---

### User Story 5 - Maintainers see evidence before the switch (Priority: P2)

A maintainer decides whether to adopt the faster path from measurements on the same revisions on
Windows and Ubuntu: counts and results for parity, median and 95th-percentile durations for each
phase, and resource cost.

**Why this priority**: The issue's savings are a hypothesis to test, not a promise.

**Independent Test**: Read the recorded comparison and check that it covers both platforms, the
same revisions for both paths, parity of counts and results, median, 95th percentile and cost.

**Acceptance Scenarios**:

1. **Given** benchmark runs of both paths on the same revisions, **When** the maintainer reads the
   comparison, **Then** it shows Windows cold, Windows warm, Ubuntu cold and Ubuntu warm
   separately, each with counts, per-diagram results, median and p95 for the full run and
   each phase, and resource cost.
2. **Given** only one platform qualifies, **When** the faster path is adopted, **Then** only
   that platform retires the old path. The other keeps its existing full validation.
3. **Given** a failure after adoption, **When** preparation or rendering fails, **Then** the
   run reports the failure without retrying through the old path.
4. **Given** matching results and smaller median savings than predicted in both cache states,
   **When** p95 also decreases in each state, **Then** the platform qualifies.
5. **Given** faster warm runs, **When** cold p95 ties or regresses, or any cold result differs,
   **Then** the platform keeps the existing path even if combined figures improve. The same
   rule applies with cold and warm reversed.

### Edge Cases

- The cache restores content for a different lock, Node version, platform or architecture: it is
  not used.
- The cache restores partial or tampered content: integrity verification fails and preparation
  starts cold.
- The registry is unavailable and the cache is cold: preparation fails with a fixed category within
  its deadline and nothing renders.
- A render needs a package that preparation did not provide: it fails offline instead of
  contacting the registry.
- The prepared browser is missing or reports an unexpected version: validation fails as today.
- A diagram hangs after the browser started: only that diagram's processes are stopped, the
  timeout names the diagram, and no process outlives the run.
- Two documents contain identical diagrams: both are rendered and reported separately.
- A document gains or loses diagrams between revisions: the counts change, and parity compares
  paths on the same revision only.
- Limited feedback is requested locally with no changes to documents or rendering inputs: no
  diagram renders, all documents are validated, and the summary says the run was limited.
- A run is cancelled: every process the validation started is stopped.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Validation MUST measure and report, as separate machine-readable events, the
  durations of renderer preparation, browser startup, each diagram's render, total rendering and
  document validation (titles, links and fragments).
- **FR-002**: The CI job MUST run renderer preparation and documentation validation as separately
  named steps, so each step's duration appears in the job summary.
- **FR-003**: The renderer toolchain MUST be pinned to exact versions, including every transitive
  package, with an integrity hash recorded in the repository for each package. A missing or
  mismatched hash MUST fail preparation.
- **FR-004**: CI MAY reuse downloaded toolchain packages only from a cache whose identity covers
  the operating system, CPU architecture, Node version and the full content of the toolchain lock.
  A change to any of them MUST miss.
- **FR-005**: The cache MUST hold only downloaded package content. It MUST NOT hold pass or fail
  results, rendered diagrams, logs, credentials or any workspace of a run with elevated
  permissions, and every run MUST verify integrity and render every required diagram itself.
- **FR-006**: An unavailable or corrupted cache MUST lead to cold preparation from the approved
  registry. If that also fails, validation MUST fail with a fixed category and render nothing.
- **FR-007**: After preparation, every diagram render MUST run without network access, as today.
- **FR-008**: Validation MUST prepare the renderer once per run and reuse it for every diagram,
  without resolving packages again per diagram.
- **FR-009**: Validation MUST render diagrams sequentially in a fresh browser process per diagram.
  Reusing the prepared launcher MUST NOT share a browser between diagrams.
- **FR-010**: Each diagram MUST keep a render deadline no longer than today's 300 seconds. A
  diagram that exceeds it MUST be stopped with every process the validation started for it, and
  the run MUST fail with a timeout category.
- **FR-011**: Every diagram failure MUST report the document path, the diagram's starting line and
  a fixed category, and MUST NOT expose raw renderer logs or registry URLs.
- **FR-012**: Every rendered diagram MUST pass the existing SVG checks (an SVG root, a positive
  view box and enough elements to be non-empty).
- **FR-013**: Full validation (every document's title, links and fragments, every diagram and its
  SVG checks) MUST be the local default and run in all CI, including draft and candidate pull
  requests, merge groups, default-branch pushes and manual runs. Only an explicit local request
  MAY limit rendering.
- **FR-014**: Limited feedback MUST validate every document's title, links and fragments and
  render the diagrams in changed documents and any others affected through dependencies or
  references. It MUST render all diagrams if the renderer lock, validation tooling, browser
  version or shared rendering configuration changes, or if the affected set is uncertain.
  Its summary MUST identify limited feedback, never full verification.
- **FR-015**: Benchmark both paths on the same revisions separately for each combination of
  platform (Windows, Ubuntu) and download cache (cold, warm). Each comparison MUST report
  document and diagram counts, per-diagram results, median and 95th-percentile (p95) durations
  for the full run and each phase, and resource cost (runner minutes, peak memory and cache
  storage). Results MUST NOT be pooled across cache states or platforms.
- **FR-016**: Decide independently for Windows and Ubuntu. Each platform MUST keep its existing
  full path until **both** its cold and warm comparisons independently demonstrate parity
  (SC-002) and qualifying time savings (SC-003). On adoption it MUST retire the old path, not
  retain it as an option or automatically switch back on failure. Cold preparation after a
  cache miss (FR-006) uses the same pinned
  toolchain and is not a switch to the old path.
- **FR-017**: Benchmarks MUST measure a single prepared launcher with sequential, isolated
  renders. Any increase in concurrency is a separate decision after measuring, outside this
  issue. Rendering MUST NOT overlap editor-host suites (`docs/testing.md`).
- **FR-018**: Automated tests MUST cover broken diagram syntax, broken links and fragments, a
  renderer error and a renderer hang, and the cold, warm, unavailable and changed-lock preparation
  paths.
- **FR-019**: The toolchain packages MUST be covered by the existing dependency vulnerability audit
  and dependency review, and any new CI action MUST be pinned to a full commit SHA.
- **FR-020**: Local runs MUST prepare the toolchain through the configured approved registry
  (including package mirrors) with the same integrity checks as CI.
- **FR-021**: `docs/development-setup.md` MUST explain the validation phases, cache rules,
  limited feedback and failure categories. Add one top-to-bottom Mermaid flowchart beside the
  validation instructions. Label timed phases: restore and verify downloads, fetch from the
  approved registry only during preparation on a cache miss or integrity failure and recheck
  integrity, validate all documents, then start a fresh browser, render offline and check the
  SVG for each diagram before summarizing. Mark the network boundary and show local opt-in
  selection as a side branch that narrows only the rendering loop.

### Key Entities

- **Renderer toolchain lock**: The exact versions and integrity hashes of the diagram renderer and
  all its packages; its content is part of the cache identity.
- **Toolchain cache entry**: Downloaded package content, identified by operating system, CPU
  architecture, Node version and lock content; it holds no results.
- **Validation phase timing**: A named phase (preparation, browser startup, render per diagram,
  total rendering, document validation) and its duration in one run.
- **Diagram location**: The document path and starting line of a Mermaid block, used in results
  and failures.
- **Benchmark comparison**: Paired runs of both paths on matching revisions for one platform
  and one cache state, with counts, per-diagram results, timings and resource cost.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Report cold and warm median savings per successful full run separately against
  the predictions of 2:35–4:25 on Windows and 0:35–1:15 on Ubuntu. These are hypotheses,
  not adoption thresholds.
- **SC-002**: On every paired revision in each platform and cache state, both paths report
  identical document and diagram counts and matching pass or fail results for every diagram.
- **SC-003**: On each platform compare end-to-end full validation time, including preparation,
  against the existing path on the same revisions. Cold median, cold p95, warm median and
  warm p95 must **each** be strictly lower than their respective baselines. Any tie, regression,
  missing comparison or parity failure in either state disqualifies that platform.
- **SC-004**: Each injected failure (broken syntax, broken link, renderer error, hang) fails the
  run in 100% of test runs, names the document (and the diagram's line for diagram failures), and
  leaves no process running.
- **SC-005**: Warm preparation makes no registry request, and no diagram render makes a network
  request, in every measured run.
- **SC-006**: Limited feedback after changing one document's diagrams renders only that document's
  diagrams, and never renders fewer than all diagrams after a change to the toolchain lock,
  validation tooling, browser version or shared rendering configuration.
- **SC-007**: Peak memory and runner minutes of the faster path are reported for both platforms
  and stay within the hosted runners' limits.

## Assumptions

- The baseline is the existing path at the same revision, not the historical run times.
- The benchmark uses at least 20 paired samples per platform **per cache state**. Measure
  preparation and documentation validation without running the full suites each time.
- The renderer and its version stay the same (Mermaid CLI 12.0.0 and the prepared Chromium); this
  feature changes how they are prepared and launched, not which versions render.
- The existing per-run limits stay unchanged: 300 seconds per child process, the 30-second Windows
  and 10-second Linux browser probes, the 30-second npm fetch timeout and zero retries.
- Diagrams in this repository have no shared rendering configuration today; if one is added, it is
  part of the change set that forces every diagram to render.
- Hosted runners provide the documented CPU and memory for `windows-2022` and `ubuntu-24.04`;
  the documentation step still runs after the test suites, never concurrently with them.
