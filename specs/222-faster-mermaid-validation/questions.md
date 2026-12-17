---
feature: 222-faster-mermaid-validation
gate: implement
round: 3
status: answered
---

# Implementation: Windows cleanup after a failed render

## Answered: authorize the convergence fix

**Answer:** @marvinbuss [chose A](https://github.com/PerfectThymeTech/allegro/pull/237#issuecomment-7811248760)
at `c307a491e21d3bcbaf5e0d69291392d76535db54`: T029 only, then recheck
convergence. Preserve timeout or cancellation and report cleanup failures safely.
Only owned processes and temporary profiles are in scope. No change to the renderer,
deadlines or validation requirements, and no operational authorization.

**Question:** May the next session implement T029 only, to preserve the original timeout or cancellation and safely clean up owned Windows renderer processes and profiles?

Why it matters: The [recorded approval](https://github.com/PerfectThymeTech/allegro/pull/237#issuecomment-7805932128)
explicitly ends at T028. The [full Ubuntu check passed](research.md#full-validation-evidence-t028-2026-12-17),
but the Windows failure and a controlled reproduction showed that cleanup can hide the
primary cause. This blocks convergence. The existing criteria, renderer and deadlines
remain unchanged. No dispatch, retry, qualification, activation or merge is requested.

**Recommended:** Authorize the bounded regression fix and another convergence pass.

| Option | Description |
| --- | --- |
| A | Comment `@copilot Q1: authorize T029 only` on [#237](https://github.com/PerfectThymeTech/allegro/pull/237). |
| B | Keep implementation on hold and give direction. |

## Answered: narrowed design approval

**Answer:** @marvinbuss [approved T025–T028 only](https://github.com/PerfectThymeTech/allegro/pull/237#issuecomment-7805932128)
at `7aacb47304b82f37ff35e65fce49ecdd01596eb1`, conditional on #235 landing.
[#235](https://github.com/PerfectThymeTech/allegro/pull/235) merged at `255fbb9c`.
Return for renewed approval if reconciliation changes the design materially.

**Question:** Do you approve the revised spec, plan and tasks for full-run Mermaid timing and diagnostics only, with implementation after PR #235 lands?

Why it matters: Approval lets implementation start once that dependency lands. It
includes removing the draft comparison hooks, candidate renderer and split workflows,
not adopting them. The existing renderer and full validation remain the defaults.
The single pilot is historical (2/20 pairs per group). No benchmarking, retries,
qualification, activation or merge are authorized. Parent #222 stays open.

Review the [spec](spec.md), [plan](plan.md) and [T025–T028](tasks.md).
Analysis pass 3 found no outstanding issues. The earlier approval covered a different scope.

| Option | Description |
| --- | --- |
| A | After #235 lands, comment `@copilot approve` on [#237](https://github.com/PerfectThymeTech/allegro/pull/237) to implement this scope. |
| B | Request changes and describe them. |

## Historical decisions

The answers below refer to the prior design, not approval for this revision.

## Answered questions: implementation round 2

### Q1: T018 pilot run

**Question:** What is the Actions run URL for the one authorized Foundation CI pilot?

**Answer:** @marvinbuss [supplied](https://github.com/PerfectThymeTech/allegro/pull/237#issuecomment-7802467215)
[run 50018217715](https://github.com/PerfectThymeTech/allegro/actions/runs/50018217715),
attempt 1 at `dd3cc05`. The [verified pilot](research.md#t018-pilot--2026-12-17) provides
two matched pairs per group, not the required 20. Hold T018 here. No retries, further
dispatches, T019 changes or adoption are authorized.

## Answered questions: implementation round 1

### Q1: T018 dispatch scope

**Question:** After required checks pass, do you authorize one pilot Foundation CI dispatch with `benchmark_mermaid` enabled on this PR head, or should T018 stay on hold?

**Recommended:** Authorize one pilot only, capped at 200 additional runner minutes plus normal CI.

Check the [paired evidence](https://github.com/PerfectThymeTech/allegro/blob/4022d7bee2c5fdd4493094b687ae26d9e25c9a22/specs/222-faster-mermaid-validation/quickstart.md#comparison-before-switching) before spending runner
time on more batches. The pilot adds two Windows and two Ubuntu jobs, at most two concurrent.
A dispatch also repeats normal CI and cancels an active run on the same ref.

**Answer:** @marvinbuss [authorized one T018 pilot](https://github.com/PerfectThymeTech/allegro/pull/237#issuecomment-7799754826)
on 2026-12-17. No additional dispatches or retries are authorized. A pilot supplies at most two pairs per
group; qualification requires at least 20 per group and separate authorization for more
dispatches. Neither renderer default changes on dispatch.

## Answered questions: implementation approval

### Q1: Approve implementation

**Question:** Do you approve the spec, plan, and tasks for implementation?

Why it matters: Analysis pass 2 found no unresolved findings. Approving the [original design
and tasks](https://github.com/PerfectThymeTech/allegro/tree/4022d7bee2c5fdd4493094b687ae26d9e25c9a22/specs/222-faster-mermaid-validation) starts implementation automatically. It does **not**
authorize benchmark dispatch. T018 requires separate authorization.

| Option | Description |
| --- | --- |
| A | Approve: start implementation. |
| B | Request changes and describe them. |

**Answer:** @marvinbuss [approved implementation](https://github.com/PerfectThymeTech/allegro/pull/237#issuecomment-7786739872)
on 2026-12-16 at `4022d7b`. Benchmark dispatch still requires separate authorization under T018.

## Answered questions: analysis pass 1

### Q1: Measuring cache costs before adoption

**Question:** How should we measure actual cache restore and save time on both hosted platforms before either platform switches to the new renderer? (I1, HIGH)

Why it matters: The [original plan](https://github.com/PerfectThymeTech/allegro/blob/8e2153ae/specs/222-faster-mermaid-validation/plan.md#source-code-repository-root) limits caching to qualified
platforms, but T012 and T017–T018 need pre-adoption measurements that include
cache transfer time. A local stopwatch around
the validator misses the work done by CI.

**Recommended:** Option A — Use a temporary, opt-in benchmark job alongside normal CI.
It can measure both paths on the same hosted runner without changing the required checks.

| Option | Description |
| --- | --- |
| A | Amend the plan, contract, quickstart and T012/T017–T019 to add a temporary benchmark-only job to the existing manual dispatch in `.github/workflows/ci.yml`. Use bounded batches, isolated benchmark cache keys and sanitized per-pair evidence. Remove the job after measurement. |
| B | Keep the native-only workflow scope. Amend the same artifacts to collect paired runs in a separate maintainer-operated hosted benchmark workflow, with a documented import format and checks for revision, actual cache transfers and matching inputs. |
| Short | Your own resolution in ten words or fewer. |

**Answer:** @marvinbuss [chose A](https://github.com/PerfectThymeTech/allegro/pull/237#issuecomment-7780365913)
on 2026-12-16 for `8e2153a`. Use the temporary manual job for bounded, isolated measurements
and sanitized paired evidence, then remove it. Keep required checks full and all four
comparisons independent. Neither implementation nor benchmark dispatch was authorized.

## Answered questions: clarify round 2

### Q1: Cold and warm runs

**Question:** Must both the median and p95 improve separately with an empty cache and with a filled cache before a platform switches to the faster path? (SC-003)

Why it matters: A platform could be faster when downloads are cached but slower after a lock
change, and the proportion of cache hits could decide whether a combined benchmark passes.

**Recommended:** Option A — Compare cold and warm runs separately so frequent cache hits cannot
hide a slowdown on a fresh runner. This requires enough paired samples for both comparisons.

| Option | Description |
| --- | --- |
| A | Require lower median and p95 in both cold and warm runs separately. |
| B | Require lower median and p95 for warm runs only. Report cold performance separately. |
| C | Require lower median and p95 for a combined sample. Specify the cold-to-warm ratio in your reply. |

**Answer:** @marvinbuss [chose A](https://github.com/PerfectThymeTech/allegro/pull/237#issuecomment-7778730362)
on 2026-12-16. Require parity and strictly lower median and p95 separately in each cache
state on each platform. No pooling. This is clarification only, not implementation approval.

## Answered questions: clarify round 1

@marvinbuss [answered Q1–Q5](https://github.com/PerfectThymeTech/allegro/pull/237#issuecomment-7778316920)
on 2026-12-16: **Q1: A, Q2: A, Q3: A, Q4: A, Q5: A**. The
[decisions](spec.md#session-2026-12-16) clarify requirements only; they do not approve implementation.

<details>
<summary>Round 1 options (answered)</summary>

### Q1: Where limited diagram feedback may run

**Question:** Where may validation render only the diagrams of changed documents instead of every diagram? (FR-013)

Why it matters: A limited run on a pull request could turn the required check green without rendering every diagram, so this decides which runs reviewers can trust as full verification.

**Recommended:** Option A: Contributors get the quick feedback where they need it (their own machine), and every CI run stays a full, comparable verification. The faster full path makes full CI runs affordable, and CI needs no new trigger for drafts that become ready for review.

| Option | Description |
| --- | --- |
| A | Local runs only, on request; every CI run validates all documents and renders all diagrams |
| B | Local runs and draft pull request runs; CI re-runs in full when a draft becomes ready for review, and merge-group and default-branch runs are always full |
| C | Local runs and every pull request run; only merge-group and default-branch runs are full |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

### Q2: How isolated each diagram render must be

**Question:** Must every diagram keep its own browser process and render one at a time, or may renders run concurrently or share one browser? (FR-009, FR-017)

Why it matters: Sharing a browser or rendering in parallel saves more time but weakens today's isolation and timeout behavior and uses more memory on the hosted runners.

**Recommended:** Option A: Preparing the renderer once and starting it directly, without the package launcher per diagram, likely reaches the issue's savings on its own. It keeps today's isolation, deadlines and failure reporting unchanged, and the benchmark shows whether concurrency is worth a later issue.

| Option | Description |
| --- | --- |
| A | Own browser process per diagram, one diagram at a time; concurrency is left to a later issue if the benchmark misses the target |
| B | Own browser process per diagram, up to two at a time in CI, adopted only when the benchmark shows parity and a further gain |
| C | One browser per run with a fresh isolated page per diagram, one diagram at a time |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

### Q3: What happens to the current renderer path

**Question:** What should happen to today's path, which resolves the renderer package on every run and for every diagram, once the faster path is adopted? (FR-016)

Why it matters: An automatic fallback needs registry access and can hide a broken toolchain lock, while a kept opt-in mode is extra code to maintain and test.

**Recommended:** Option A: It is the simplest design (constitution Principle XVI), every failure stays visible, and a platform where parity fails simply keeps today's path.

| Option | Description |
| --- | --- |
| A | Remove it on a platform once parity holds there; a platform without parity keeps it as its only path; no automatic fallback |
| B | Keep it as an explicit opt-in mode after the switch, for diagnosis and comparison |
| C | Fall back to it automatically whenever the faster path cannot prepare |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

### Q4: Adopting a smaller saving than expected

**Question:** If parity holds but the measured median saving is below the issue's range (under 2:35 on Windows or 0:35 on Ubuntu), should the faster path still be adopted? (SC-001, SC-003)

Why it matters: This decides whether a real but smaller improvement merges or the work stops at the benchmark.

**Recommended:** Option A: The savings are a hypothesis to test, and any parity-preserving improvement in both the median and the 95th percentile helps every pull request; the comparison records whether the hypothesis held.

| Option | Description |
| --- | --- |
| A | Adopt on a platform when parity holds and both its median and 95th percentile improve, even below the range; record the hypothesis result |
| B | Adopt on a platform only when its median saving reaches the lower bound (Windows 2:35, Ubuntu 0:35) |
| C | Adopt only when both platforms reach their lower bounds |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

### Q5: The diagram that explains a validation run

**Question:** Which diagram should the maintained documentation add to explain a validation run, and what should a reader see in it at a glance? (FR-021)

Why it matters: Principle III requires a Mermaid diagram of the changed flow, and its structure decides whether readers can see where time goes, where network access is allowed and what limited feedback skips.

**Recommended:** Option A: One top-to-bottom flowchart in `docs/development-setup.md`, next to the existing validation text, answers all three at a glance with the fewest parts.

| Option | Description |
| --- | --- |
| A | One top-to-bottom flowchart in `docs/development-setup.md`: restore cache, verify integrity (on a miss or failure, cold download from the approved registry), validate all documents, start the browser, render each diagram offline, check each SVG, summary. Each timed phase is labelled, the only network step is marked, and limited feedback is a side branch that narrows only the rendering |
| B | One sequence diagram between the CI job, cache, registry, validator, renderer and browser, showing the calls for one diagram in order |
| C | Both: the flowchart of option A and the sequence diagram of option B in `docs/development-setup.md` |
| Short | Provide a different short answer (<=5 words) |

</details>
