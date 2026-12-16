# Validation CLI and evidence contract

Proposed interface for `code/tools/scripts/verify_docs.py` after approval.

## Commands

| Invocation | Behavior |
| --- | --- |
| No arguments | Prepare once, validate all documents, render every diagram offline and check all SVGs. |
| `--prepare` | Prepare the selected renderer in a fresh job-local location. Emit preparation timings, never a verification result. |
| `--verify-prepared` | Require this job's matching preparation and lock identity. No install, online retry or alternate path. Run full validation. |
| `--affected BASE` | Explicit local shortcut against a verified commit. Limit only rendering, never document checks. With CI or GitHub Actions set, ignore the shortcut and perform full validation. |

Use a fixed job-local directory under runner temp for split steps, not a caller-supplied
executable. Check the entry stays under that directory. A missing handoff fails closed.
Keep the no-argument command self-contained. In limited mode render all on uncertainty,
including unknown browser identity. A known empty selection is valid only if the whole corpus
still contains diagrams.

## Results and timing

Keep newline-delimited JSON, the existing prepare/start/pass events and final full result
`documentation_verified` with `documents`, `rendered_mermaid_diagrams` and `browser_version`.
Use `documentation_limited` and include discovered and selected counts for local feedback,
even if all diagrams were selected. A failure exits nonzero without a successful summary.
Report a safe relative document path, one-based fence line and index on diagram errors.
Do not echo raw content, browser endpoints, command lines, registry URLs or child logs.

Report elapsed milliseconds and outcome per phase, including interrupted work:

- Preparation covers download restoration, verification, install and version checks. Record
  cache transfer costs separately where handled by CI, including save cost in total time.
- Document validation covers discovery, titles, local links, images, fragments and selection.
- Per diagram distinguish launcher overhead, observed browser startup through readiness,
  then offline render/export through exit. Report SVG validation separately and total rendering
  wall time. Do not double-count nested timings or substitute a browser version probe.
- Record end-to-end elapsed time from before preparation through final verification and cache
  work. Exclude unrelated suites and queue time. Compare unrounded durations.

## Hosted benchmark evidence

For the [temporary manual job](../plan.md#temporary-hosted-benchmark), identify each pair
by revision, run ID, attempt, OS, slot and cache state. Run the existing path first in
slot one and the candidate first in slot two. Use separate clean directories per leg.
The existing path has no hosted transfer: mark it **not applicable**. For its warm leg
seed only the job-local npm download cache outside timing; never reuse an npx installation.

Prefix the candidate's full `Downloads.key` with a benchmark-only namespace, run ID,
attempt and slot. No fallback keys or sharing with required jobs. Require a cold miss,
then explicitly save only verified downloads after successful cold validation. Clear local
state before restoring that exact key for warm validation. Require a verified hit and
no registry traffic. A warm save is **not applicable**, not a second upload.

Bracket each explicit restore and save step on the runner with monotonic timestamps.
Record actual elapsed milliseconds, outcome and bytes separately, including the cold lookup.
Include each operation once in its leg's wall time; do not estimate from validator output
or defer the save to post-job cleanup. A missing timing, unexpected hit or miss, failed
transfer or incomplete leg makes the pair ineligible; retain the failure for review.

Publish only allowlisted paired records per [data model](../data-model.md): identities,
transfer observations, phase and total durations, counts, per-location outcomes, fixed
failure categories and resource costs. Keep evidence separate from caches; exclude raw
logs, document contents, credentials, URLs from tools, profiles and workspaces.

## Platform decision

1. Use the same revisions on Windows and Ubuntu. On each platform alternate existing-first
   and candidate-first pairs on comparable idle runners. Hold architecture, Node, browser,
   CLI version and inputs constant within pairs. Start each leg with a clean install area.
   Cold means no renderer downloads; warm means a verified complete download set for that
   path, not an installed tree. Seed outside the timed leg. Record actual hits and misses;
   a failed restore is not a warm observation.
2. Match complete document and diagram counts, identities, per-diagram outcomes, SVG checks
   and overall results on every pair. Include negative fixtures separately. Record all failures
   and incomplete pairs; do not discard regressions as outliers or count failed runs as fast
   successes. Unexplained failures or missing evidence block adoption.
3. For **each** of Windows cold, Windows warm, Ubuntu cold and Ubuntu warm require at least
   20 successful matched full-run pairs. Within that group compute the median (mean of middle
   two for even counts) and nearest-rank p95 (sorted position `ceil(0.95 × n)`, one-based)
   separately for each path's totals and each phase. Report baseline minus candidate, not
   percentiles of pairwise differences. Report runner minutes, sampled peak owned-tree memory
   with sampling interval, and cache bytes. Compare median savings to the issue's ranges.
4. A platform qualifies only with parity **and** strictly smaller total median **and**
   strictly smaller total p95 for **each** cache state. No pooling, rounding ties into wins,
   or substitution of phase savings for total savings. Keep the existing full path otherwise.
   Example: even if warm median and p95 both halve, a tied cold p95 disqualifies that platform
   without affecting the other platform's decision.
