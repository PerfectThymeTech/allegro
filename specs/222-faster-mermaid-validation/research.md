# Design decisions: faster Mermaid validation

## What the baseline establishes

The documentation step on `f61cb3d` took 8:05 on
[Windows](https://github.com/PerfectThymeTech/allegro/actions/runs/49609665041/job/152775167472)
and 2:10 on [Ubuntu](https://github.com/PerfectThymeTech/allegro/actions/runs/49609665041/job/152775167361).
Both succeeded. This single pair and the historical medians in [#222](https://github.com/PerfectThymeTech/allegro/issues/222)
motivate the experiment; neither measures a candidate or establishes adoption.

## Preparation and trust

**Decision:** Give Mermaid CLI 12.0.0 its own npm manifest and lock. Use a clean, job-local
install with lifecycle scripts, audit, funding requests and browser downloads disabled. Cache
only content-addressed package downloads. Verify restored bytes against the reviewed lock,
not the cache key. Prove a complete offline install with the pinned Node/npm first.

**Why:** [The validator](../../code/tools/scripts/verify_docs.py) currently checks the CLI
version but invokes npx for every diagram. The version alone does not pin its dependencies.
Use [the existing environment helper](../../code/tools/scripts/ci.py) for registry selection;
the [audit](../../code/tools/scripts/audit_dependencies.py) already batches npm coordinates,
but its Bun tuple reader cannot read npm lock entries.

**Rejected:** Restoring `node_modules`, the whole npm cache or a workspace would reuse
executable state or unrelated metadata. Mixing the tool with Reflex would couple its lifecycle
to the frontend. A warm install that quietly consults the registry cannot prove offline reuse.

## One launcher, one browser per diagram

**Decision:** Resolve the installed CLI entry once and invoke it with Node and argument arrays.
Keep the same Mermaid executable, browser selection and SVG checks. Measure actual browser
startup on both paths using a unique Chromium profile per render, the owned browser process
and its readiness signal. Validate this signal on both runners before relying on the split.

**Why:** The Windows Playwright probe checks sandbox support, not the browser used by mmdc.
The Linux version probe does not launch a rendering session at all. Report observation
precision and distinguish launcher time from the post-ready render/export interval.

**Rejected:** Sharing a browser changes cleanup and state isolation. Parallel rendering adds
contention before the serial path is measured and is outside [round one](spec.md#clarifications).
The [owned-host constraint](../../docs/testing.md) also rules out overlapping editor suites.

## Evidence before adoption

**Decision:** Pair complete runs on the same revision and runner. Measure Windows cold,
Windows warm, Ubuntu cold and Ubuntu warm separately. Keep the existing full path on
unqualified platforms; retire it for qualified ones through a reviewed change.

**Why:** [Round two](https://github.com/PerfectThymeTech/allegro/pull/237#issuecomment-7778730362)
requires four strict duration improvements per platform and parity in both states. A pooled
percentile can move simply because more runs had a cache hit.

**Rejected:** A single time limit cannot detect a regression below it. An automatic retry on
the old path masks failures. Repeating the comparison on every PR would add at least 160 full
validations across both platforms rather than shortening the required check.
