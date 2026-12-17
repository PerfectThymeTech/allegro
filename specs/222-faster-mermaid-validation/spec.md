# Feature Specification: Full Mermaid validation timing and diagnostics

**Parent:** [#222](https://github.com/PerfectThymeTech/allegro/issues/222) (remains open)
**Draft:** [#237](https://github.com/PerfectThymeTech/allegro/pull/237) · `copilot/ci-reduce-mermaid-setup-time`
**Revised:** 2026-12-17 · Proposed, not approved

## Context and scope

Contributors need to tell whether checking documents, preparing the renderer or rendering
a particular diagram took time, and where a failure occurred. They should not need to
run a comparison or adopt another renderer to find out. This increment observes **one
ordinary full validation**, on request. Its value is diagnosis, not a promised speedup.

## Clarifications

### Session 2026-12-16

- Q: What must remain full and isolated? A: [Round 1](https://github.com/PerfectThymeTech/allegro/pull/237#issuecomment-7778316920)
  requires full CI, one fresh browser per diagram, sequentially. Use one top-to-bottom
  flowchart to show timing and the preparation/offline boundary. The local shortcut,
  cache branches and renderer retirement belong only to the original proposal.
- Q: Can evidence be pooled? A: [Round 2](https://github.com/PerfectThymeTech/allegro/pull/237#issuecomment-7778730362)
  requires parity and strictly lower median and p95 independently for each platform and
  cache state, even for smaller gains. That rule remains with the parent, not this increment.

### Session 2026-12-17

- Q: What proceeds now? A: Maintainer decision relayed by the Project: “Prepare both
  narrower scopes now; defer qualification and activation”. For #237 this means timing
  and diagnostics only. Renew approval before changing any implementation. The
  [single pilot](research.md#t018-pilot--2026-12-17) is history: **2/20 pairs per
  OS/cache group**, neither platform qualified. No further runs or retries authorized.

## User scenarios and testing

### US1 (P1): Identify where validation spent time

Given two identical diagrams at different fences, a contributor requests diagnostics.
Both render in order and have distinct locations and phase observations. If the browser
starts too quickly to observe readiness, the missing interval is explicit, not a zero
or a reason to rerun. Without the request the same validation runs as before.

### US2 (P1): Locate a failure without exposing input

Given a broken reference, validation fails before rendering. Given malformed syntax,
a failed or hung renderer, or invalid output, the contributor can identify the affected
fence and failure category without reading child logs. No failure produces a pass.

## Requirements

- **FR-001** (US1): On explicit request, report machine-readable durations and outcomes
  for document checks, preparation, total rendering and the whole run. Distinguish
  launcher, actual browser startup, render/export and SVG checking for each diagram.
  Report interrupted work and unavailable measurements honestly.
- **FR-009** (US1): Keep the existing renderer, approved preparation source, single
  preparation, sandboxed sequential offline renders and one fresh browser per diagram.
  No added launches, retries, downloads, result reuse or extension of existing limits.
- **FR-013** (US1): Preserve full local and CI discovery, title, link, image and fragment
  checks, every diagram and every SVG check. Keep Ubuntu required and Windows separate
  nightly/on demand per [#253](https://github.com/PerfectThymeTech/allegro/pull/253).
  No benchmark, comparison or alternate renderer entry point may ship.
- **FR-010** (US2): Preserve nonzero failures, cancellation, owned-process cleanup and the
  300-second render deadline. No stale or missing SVG can pass as a new render.
- **FR-011** (US2): In diagnostics, identify failures by fixed category, relative document
  when known, and one-based opening line and stable discovery index for diagram failures.
  Exclude source, raw logs, secrets, absolute paths and command lines. Untrusted names
  must not create extra records or commands.
- **FR-021** (US1, US2): Document opt-in, interpretation, limitations, failure recovery
  and return to defaults. Show only the retained phases in the agreed flowchart.
- **FR-022** (US1): Diagnostics default off. Absent, invalid or obsolete settings on
  upgrade preserve ordinary output and behavior, with no new side effects. Requesting
  diagnostics never changes the validation verdict, order, selection or success summary.

## Key entities and edge cases

A run checks the current corpus, not a fixed count. Each diagram occurrence has its own
location, even for duplicate text. An observation belongs to a run or one occurrence.
Missing documentation, an empty fence or no diagrams fails; a missing timing signal is
not missing validation. A preparation failure has no invented diagram location.

## Success criteria

- **SC-008**: On the same inputs, ordinary and diagnostic runs agree on every result,
  ordered location and count. A successful diagnostic run reports four run-level and
  four per-diagram observations, each measured or explicitly unavailable. No extra
  renderer work occurs. Ordinary runs emit no new observations.
- **SC-009**: Every failure fixture in US2 and the edge cases fails without a success
  summary. Diagnostic failures have the applicable location and category, leak no
  fixture secrets and leave no owned processes after timeout or cancellation.
- **SC-010**: The final change has no workflow, renderer dependency, cache or audit
  delta from the integrated base. A contributor can use the guide on a normal full
  run without a hosted comparison or additional runner allocation.

## Dependencies and non-goals

Integrate [#235](https://github.com/PerfectThymeTech/allegro/pull/235) first. Keep
qualification, caching, direct launch, renderer changes, concurrency, affected-only
feedback and any activation decision with #222. Earlier identifiers not used here
remain in the [parent design](https://github.com/PerfectThymeTech/allegro/blob/4022d7bee2c5fdd4493094b687ae26d9e25c9a22/specs/222-faster-mermaid-validation/spec.md);
they are not completed or waived by this increment.
