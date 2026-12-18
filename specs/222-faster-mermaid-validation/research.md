# Design decisions and historical Mermaid evidence

## Current decision: measure the existing run

Use the ordinary validator with optional in-process observations. The pilot separated
launcher and browser costs, but its two pairs per group cannot establish a tail or
justify adoption. Reuse the location and timing work, not its alternate installation,
comparison or split command paths. A second renderer, dormant dispatch and cross-step
handoff all add dependencies and ways to diverge without helping diagnose one run.
Step duration alone cannot locate a slow fence. A version probe is not render startup;
report missing signals instead of estimating them or launching an extra browser.

## Full validation evidence (T028, 2026-12-17)

The [ordinary Ubuntu job](https://github.com/PerfectThymeTech/allegro/actions/runs/50082716391/job/154407528689)
on [e3883893](https://github.com/PerfectThymeTech/allegro/commit/e38838932e94dd65b4fd6bbac16d92ae2ffd3268)
passed `ci.py check` (971 tools tests passed, four skipped), full `verify_docs.py` and
the dependency audit. One preparation, 240 documents, all 105 diagram starts and passes
in order (indices 0–104), one `documentation_verified` summary, no opt-in timing events.
Discovery places the [new flowchart](../../docs/development-setup.md#diagnose-a-slow-or-failed-mermaid-validation)
at index 30, opening line 684. Harness checks, dependency review, SDD gates and
[Project checks](https://github.com/PerfectThymeTech/allegro/actions/runs/50082716391/job/154425459507)
passed on that revision. The workflows, renderer dependencies and audit match `04be7209`.

**Windows limitation:** Local document checks found the same counts, but the full
diagnostic run failed at the first existing diagram. In an isolated guide check,
the SVG was structurally valid but the renderer exceeded its 300-second deadline.
Process cleanup failed and the temporary profile remained locked. Both temporary
profiles were removed after the processes exited. This is not a Windows pass.
A disposable fixture on `e3883893` reproduced the diagnostic gap without starting
a browser: a renderer timeout alone reported `diagram_renderer_timeout:launcher_or_package`;
the same timeout followed by a cleanup error reported `diagram_renderer_failed:unclassified`.
Both exited 1 and preserved the location. The second lost the timeout and cleanup causes.
No benchmark or Windows workflow was dispatched.

Everything below records **historical** decisions and measurements, not current tasks,
approval or instructions to run a benchmark. See the [original plan](https://github.com/PerfectThymeTech/allegro/blob/4022d7bee2c5fdd4493094b687ae26d9e25c9a22/specs/222-faster-mermaid-validation/plan.md)
and [pre-rescope draft](https://github.com/PerfectThymeTech/allegro/tree/d4a2806c1c0b09b7a5bf5ed3800cabf2a26f9b95/specs/222-faster-mermaid-validation).

## What the baseline establishes

The documentation step on `f61cb3d` took 8:05 on
[Windows](https://github.com/PerfectThymeTech/allegro/actions/runs/49609665041/job/152775167472)
and 2:10 on [Ubuntu](https://github.com/PerfectThymeTech/allegro/actions/runs/49609665041/job/152775167361).
Both succeeded. This single pair and the historical medians in [#222](https://github.com/PerfectThymeTech/allegro/issues/222)
motivate the experiment; neither measures a candidate or establishes adoption.

### Pre-switch baseline (T001, 2026-12-16)

**Local, `4c59fdb` (Linux x86-64).** The unchanged [validator](../../code/tools/scripts/verify_docs.py)
discovered and checked 210 documents, including titles, links and fragments. It found
100 Mermaid blocks in 61 documents. These are discovery counts, not a local render result.
The tools environment used Python 3.14.10, pytest 9.2.0, markdown-it-py 4.3.0 and psutil
7.2.2. Node 24.22.3, npm 11.19.1 and Chrome 158.0.8127.88 were available; the validator
pins Mermaid CLI 12.0.0. With the prepared tools environment, **40 passed, 111 deselected**:

```text
uv run --offline --project code/tools --no-sync pytest -q code/tools/tests/test_static_checks.py -k 'test_documentation_structure or test_root_document or test_diagram_ or test_renderer_ or test_native_ci_collects'
```

**Hosted, `4022d7b` (before the approval record).** Foundation CI's full documentation
step passed in [7:43 on Windows](https://github.com/PerfectThymeTech/allegro/actions/runs/49865797839/job/153666670207)
and [2:22 on Ubuntu](https://github.com/PerfectThymeTech/allegro/actions/runs/49865797839/job/153666670615).
Both jobs subsequently failed the frontend dependency audit. These single observations
have no candidate or verified cache state and do not count toward platform qualification.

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

## T018 pilot — 2026-12-17

**Neither platform qualifies.** [Foundation CI 50018217715](https://github.com/PerfectThymeTech/allegro/actions/runs/50018217715)
was the [one authorized dispatch](questions.md#answered-questions-implementation-round-2),
attempt 1 at `dd3cc058f1c8903ee6aea3479b72eb96cf43ed2c`. The [comparison command](https://github.com/PerfectThymeTech/allegro/blob/dd3cc058f1c8903ee6aea3479b72eb96cf43ed2c/specs/222-faster-mermaid-validation/quickstart.md#comparison-before-switching)
accepted **2 of 20 required pairs in each group**, with zero invalid, failed or incomplete
pairs. Both totals improved in every group, but at n=2 nearest-rank p95 is just the slower
leg of each path. Keep both existing defaults and T018 open. No further runs are authorized.

### Provenance and parity

All four ZIPs matched the Actions SHA-256 digests and contained only `mermaid-evidence.json`
with four allowlisted full-run records each. Run, attempt, revision, OS and slot matched
the jobs. All used x64, Node 24.22.3 and Mermaid CLI 12.0.0. Slot 1 ran existing first
and slot 2 candidate first in both states. Chrome matched within each pair but differed
between Windows slots, so the order effect cannot be isolated there.

| Hosted runner / slot | Artifact ID | Chrome | ZIP SHA-256 |
| --- | --- | --- | --- |
| windows-2022 / 1 | 17102432051 | 158.0.8127.108 | `859cd6b5c94d8929bf17dc2de50713080b36788bd354b7c4175fd3027f798eea` |
| windows-2022 / 2 | 17101023418 | 159.0.8154.59 | `cb23f6332d463ccc6bfba8edc5843d933b0b5db64eb6c0f850d3d5e6db7056ca` |
| ubuntu-24.04 / 1 | 17103790601 | 158.0.8127.88 | `4bc98f05c924482b64688932c1cbb639d09ee5147da9cc0add14baf216e8259f` |
| ubuntu-24.04 / 2 | 17101783523 | 158.0.8127.88 | `d13ec408e95279b62cfda7d2a552b2ece3a0ffef90b6d56b41fef4466b892b55` |

All 16 legs reported `documentation_verified` for 220 documents and 101 diagrams.
Independent discovery at the measured commit matched every ordered path hash, fence
line and index. All 1,616 SVG outcomes passed; no failed phases. The common `locations`
array (compact JSON, sorted keys) hashes to SHA-256
`e1ee09f9833f6acda42b9a01dd4fa298da395f18e1492cec2634239668dfd9e4`.
This checks outcomes, not byte-identical SVGs. Negative fixtures are separate from this
successful corpus; the pilot artifacts do not establish their results.

### Matched observations and transfers

Totals are existing → candidate in seconds. Transfer columns are actual candidate
monotonic intervals in milliseconds, not job-step estimates. Each cold lookup missed
(0 bytes), then saved the listed payload. After local removal the exact warm hit
confirmed that save with the same verified byte count. Bytes exclude compression.
Existing hosted transfers and warm saves were `null` (not applicable).

| OS / slot | Cold total | Warm total | Cold miss | Cold save | Warm restore | Bytes each way |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Windows / 1 | 279.450 → 226.819 | 265.738 → 216.967 | 1278.898 | 11349.998 | 3684.113 | 99,136,419 |
| Windows / 2 | 279.764 → 247.757 | 272.344 → 219.718 | 1234.871 | 12155.094 | 2958.780 | 99,136,419 |
| Ubuntu / 1 | 201.713 → 155.282 | 185.770 → 154.251 | 460.965 | 2494.352 | 1239.417 | 97,878,671 |
| Ubuntu / 2 | 155.201 → 143.332 | 149.746 → 129.204 | 543.642 | 3497.733 | 2558.565 | 97,878,671 |

At this revision the [job](https://github.com/PerfectThymeTech/allegro/blob/dd3cc058f1c8903ee6aea3479b72eb96cf43ed2c/.github/workflows/ci.yml) and [collector](https://github.com/PerfectThymeTech/allegro/blob/dd3cc058f1c8903ee6aea3479b72eb96cf43ed2c/code/tools/scripts/verify_docs.py)
require the benchmark run/attempt/slot prefix and OS, architecture, Node and lock key
(lock SHA-256 `aee8314952ec566d2849783d322c0cb2dfa8b99118423af90fbc5c5b71e4eeea`).
Warm preparation requires the complete SHA-512-verified set and installs offline.
The records attest to these checks, not an independent network trace. The candidate
clock spans lookup through save or restore through validation. Every total covers
preparation, document checks, rendering and applicable transfers; do not add them again.

### Pilot statistics and cost

Times are **median / p95 in seconds**, rounded after computing each path independently.
Savings subtract candidate from existing before rounding. All median savings fell below
the hypotheses (Windows 155–265 s, Ubuntu 35–75 s). Most of the reduction was in launcher
time, not browser startup. These two observations per group cannot establish tail behavior.

| Group | Existing total | Candidate total | Savings | Lookup or restore | Save |
| --- | --- | --- | --- | --- | --- |
| Windows cold | 279.607 / 279.764 | 237.288 / 247.757 | 42.319 / 32.007 | 1.257 / 1.279 | 11.753 / 12.155 |
| Windows warm | 269.041 / 272.344 | 218.343 / 219.718 | 50.699 / 52.626 | 3.321 / 3.684 | — |
| Ubuntu cold | 178.457 / 201.713 | 149.307 / 155.282 | 29.150 / 46.431 | 0.502 / 0.544 | 2.996 / 3.498 |
| Ubuntu warm | 167.758 / 185.770 | 141.727 / 154.251 | 26.031 / 31.520 | 1.899 / 2.559 | — |

Rendering wall time includes the last four columns. Browser readiness polling was 10 ms.

| Group / path | Preparation | Documents | Rendering | Launcher | Browser startup | Render/export | SVG |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Windows cold / existing | 24.498/24.758 | 1.225/1.227 | 249.725/251.933 | 81.636/83.672 | 22.198/25.410 | 141.732/144.748 | 0.197/0.200 |
| Windows cold / candidate | 19.592/21.657 | 1.221/1.251 | 196.783/201.223 | 30.051/30.865 | 21.461/24.980 | 141.506/141.570 | 0.191/0.203 |
| Windows warm / existing | 18.437/19.160 | 1.207/1.231 | 248.119/250.730 | 80.980/82.477 | 22.239/25.704 | 140.874/143.258 | 0.193/0.194 |
| Windows warm / candidate | 16.605/17.033 | 1.203/1.212 | 194.124/195.215 | 29.870/30.704 | 21.522/24.922 | 138.966/142.259 | 0.195/0.211 |
| Ubuntu cold / existing | 13.177/15.273 | 0.795/0.901 | 163.178/182.947 | 48.174/53.552 | 16.238/19.253 | 96.464/107.877 | 0.099/0.108 |
| Ubuntu cold / candidate | 8.721/9.318 | 0.777/0.873 | 131.703/139.825 | 19.405/21.458 | 14.988/15.876 | 95.483/102.544 | 0.100/0.109 |
| Ubuntu warm / existing | 9.048/10.063 | 0.778/0.869 | 157.906/174.811 | 47.992/53.733 | 13.320/14.260 | 94.251/104.546 | 0.100/0.109 |
| Ubuntu warm / candidate | 7.440/8.286 | 0.787/0.874 | 128.370/141.563 | 19.475/21.718 | 13.533/14.352 | 93.583/103.771 | 0.101/0.110 |

Costs are existing → candidate across both slots. Runner minutes sum timed legs only
(54.718 total, excluding setup, seeding, queue and ordinary CI). Peak is the maximum
owned-tree RSS sampled every 100 ms, not a hard bound. Cache bytes sum local payloads
per group, not additional hosted storage for each warm read.

| Group | Runner minutes | Peak MiB | Cache bytes |
| --- | --- | --- | --- |
| Windows cold | 9.320 → 7.910 | 645.6 → 568.3 | 513,638,276 → 198,272,838 |
| Windows warm | 8.968 → 7.278 | 900.1 → 761.9 | 513,631,312 → 198,272,838 |
| Ubuntu cold | 5.949 → 4.977 | 1353.3 → 1252.7 | 511,122,077 → 195,757,342 |
| Ubuntu warm | 5.592 → 4.724 | 1347.8 → 1251.1 | 511,115,808 → 195,757,342 |
