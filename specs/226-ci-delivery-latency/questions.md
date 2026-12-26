---
feature: 226-ci-delivery-latency
gate: analyze
round: 12
status: answered
---

# Design decisions and approval

## Q13: Implementation approval

**Answer (2026-12-26):** A, for `63c33d53d8d59e65464920767fd2c2c0457a7ede`, in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-8080896572)
from @marvinbuss's account. The Copilot app decided it under his
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
to apply recommended options; it is not a new personal review by him. He made
the four deferrals himself in Q8, Q10 and Q12, and this only renews them for
the reworded text. Both #232 proofs stay required before first activation.

**Question:** Do you approve the spec, plan, and tasks for implementation at 63c33d53, and defer these four independent design reviews until before first activation or any affected live operation, whichever comes first: CI/check policy (#262, #265), Actions security (#264), runner/API cost (#266) and affected producers (#263)? Both #232 proofs stay required before first activation. Approving also confirms these agent decisions: the evidence labels added to the spec, plan, data model and contract (they summarize the existing design); the constitution reference updated from v6 to 8.0.0 (the deferral rules still apply); and the checklist note corrected to say that round 1 answered its three markers.

Why it matters: the harness 2.0.0 upgrade reopened the gates. Requirements,
design decisions and tasks are the same as in Q12, and all 31 tasks are done.
Once you approve, the agent rechecks the implementation and runs the one full
converge pass that the upgrade requires. Clarify round 5 and analyze pass 12
found nothing open, and no checklist item is unchecked.

**Recommended:** A. The tools stay disabled, so the deferred reviews are only needed before live use. This approves no activation, live operation or merge.

Design: [spec, plan and tasks at `63c33d53`](https://github.com/PerfectThymeTech/allegro/tree/63c33d53d8d59e65464920767fd2c2c0457a7ede/specs/226-ci-delivery-latency)
and [the four deferrals](gates.md#proposed-review-deferrals).

| Option | Reply on #236 |
| --- | --- |
| A | `@copilot Q13: A. I approve the spec, plan and tasks at 63c33d53, and defer the CI/check policy, Actions security, runner/API cost and affected producer design reviews until before first activation or any affected live operation, whichever comes first. Both #232 proofs stay required before first activation.` |
| B | `@copilot Q13: B` with the changes you want, the agent decision to overturn, or the reviews you require before approval. |

## Answered question: analysis pass 11

### Q12: Renewed approval for the offline tools

**Answer (2026-12-18):** @marvinbuss selected A for
`fe7ff54beb811ec414f7f29de9aa2fdb07374ebe`: T015 then T029, with all
four reviews explicitly deferred until before first activation or any
affected live operation, whichever comes first. Keep both proofs on #232
and all other controls. No activation, live operation or merge authorized.

**Question:** Do you approve the revised offline-only spec, plan and tasks at fe7ff54b (T015 then T029), require both Q11 proofs on #232 before first activation and renew all four Q8 design-review deferrals?

Why it matters: Q11 changed two acceptance deadlines, not the results.
The previous approval does not cover this revision. Pass 11 found no
unresolved issues; both remaining tasks are unchecked.

**Recommended:** A. Keep the tools disabled. Require all four reviews before first activation or any affected live operation, whichever comes first. No operational change or merge is authorized.

Under the [revised proposal](https://github.com/PerfectThymeTech/allegro/tree/fe7ff54beb811ec414f7f29de9aa2fdb07374ebe/specs/226-ci-delivery-latency):

- **T015:** verify reporting, interrupted runs, cross-digest fixture parity
  under simulated quota and real isolated overhead below 10 s per job on
  success and failure. Confirm the activation handoff.
- **T029:** verify inactive defaults in every environment, upgrades, rollback,
  configuration comparisons, workflow lint and pins, documents, scans and
  the full existing candidate suite and independent checks. Independent
  code and spec reviews and human merge remain mandatory.
- **Before first activation:** CI maintainers must complete both
  [pending #232 proofs](https://github.com/PerfectThymeTech/allegro/issues/232#issuecomment-7847005214):
  independent real-history comparison for the same UTC window and cutoff,
  separating scheduled and manual Windows, and timed maintainer diagnosis
  within 120 seconds. Neither is satisfied by offline tests.

| Option | Reply on #236 |
| --- | --- |
| A | `@copilot Q12: A. I approve the offline-only spec, plan and tasks at fe7ff54b (T015 then T029), require both Q11 proofs on #232 before first activation, and defer CI/check policy, Actions security, runner/API cost and affected producer design reviews until before first activation or any affected live operation, whichever comes first. All other controls stand.` |
| B | `@copilot Q12: B` with required changes, or require outstanding independent design reviews before approval. |

## Answered question: implementation round 3

### Q11: Retained history and timed diagnosis

**Scope decision, 2026-12-18:** @marvinbuss chose “Yes — narrow #236 to
offline tooling and require both proofs under #232 before activation”.
The [two proofs](https://github.com/PerfectThymeTech/allegro/issues/232#issuecomment-7847005214)
are still missing, not passed. The following records the original request;
the revised design and tasks require renewed approval.

**Question:** Can a maintainer supply the two outstanding offline inputs for T015: retained history with an independent same-cutoff comparison and a timed diagnosis of one recent completed run?

The [supplied Windows job](gates.md#retained-historical-foundation-observations)
is recorded as a pre-#253 Foundation PR observation. Its job-level
cross-check is useful; it does not establish the tested merge revision,
the full comparison window or a maintainer's diagnosis time.

CI maintainers must record the remaining inputs on #232 before activation:

1. A link to or attachment of the existing sanitized Foundation history
   and independent reference for the **same UTC window and cutoff**.
   Include run, attempt, job, step and applicable check timing/outcome,
   tested merge revision and its workflow blob, not just the PR head.
   Include run 49665112582 if retained.
   Separate post-#253 nightly and manual Windows observations from Foundation.
2. A maintainer's timed result using the retained report:
   `run ID; elapsed seconds; queue; phases or unavailable detail; outcome`.
   Time from opening the report to locating those facts. Target: ≤120 seconds.

**Recommended:** Use retained records only. Do not fetch live data or
start a run. No raw logs, credentials, personal data or private paths.

The [local measurements](gates.md#t015-offline-measurements) cannot
replace either input.

## Answered question: analysis pass 10

### Q10: Renewed approval for the offline task order

[Q10:A by @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7812113888)
approves `a651d87b` and resumes offline work at T016. T015 and T029 remain
mandatory before convergence. All four Q8 review deferrals and operational
restrictions stand.

**Question:** Do you approve the offline-only spec, plan and reordered tasks at a651d87b (T016–T028 by phase, then T030, T015 and T029), retaining all mandatory pre-merge evidence and the four Q8 review deferrals?

Why it matters: approval resumes at T016, not at the pending evidence check.
Pass 10 found no unresolved issues. The [revised sequence](https://github.com/PerfectThymeTech/allegro/blob/a651d87b669478d388577fa98ecf4b917a88dcae/specs/226-ci-delivery-latency/tasks.md#dependencies-and-execution-order)
changes no task wording, checkbox, acceptance criterion or evidence deadline.

**Recommended:** A. Allow independent offline work first. Keep T015 and T029 mandatory before convergence and merge. No live reads, permission or workflow changes, dispatch, activation, enforcement or merge.

T015 stays open until retained Foundation and separate nightly/manual Windows
history, independent same-cutoff comparison, a maintainer diagnosis within
120 seconds and real isolated overhead below 10 seconds per job on success
and failure are verified. T029 still requires full candidate proof. The
[four independent design reviews](gates.md#proposed-review-deferrals)
remain due before first activation or any affected live operation, whichever
comes first. Independent code and spec reviews still precede merge.

| Option | Reply on #236 |
| --- | --- |
| A | `@copilot Q10: A. I approve the offline-only spec, plan and reordered tasks at a651d87b (T016–T028 by phase, then T030, T015, T029). Keep all pre-merge evidence mandatory and retain the four Q8 review deferrals and operational restrictions.` |
| B | `@copilot Q10: B` with requested changes. |

## Answered question: implementation round 2

### Q9: Retained evidence for T015

[@marvinbuss at c81fd9bd](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7811885733)
requested a revised task order for approval, not a waiver. The evidence
below remains outstanding and mandatory before merge. No further
implementation, live reads, dispatches or activation authorized.

**Question:** Can a CI maintainer supply the already retained, sanitized run evidence and timed diagnosis needed to finish offline verification?

Why it matters: the retained Ubuntu clock excerpt verifies one interval,
not full organic replay or a maintainer's ability to diagnose a recent
run in two minutes. Q8 does not authorize live reads or new runs.

**Recommended:** Supply existing offline evidence only. Keep T015 open if it is unavailable.

On #236 reply `@copilot Q9:` with approved offline evidence references:

- Retained sanitized Foundation run, attempt, job, step and applicable
  independent check observations plus comparison evidence at the same UTC
  cutoff. Include run 49665112582 where available and separate post-#253
  nightly/manual Windows samples. Identify the reviewed workflow blobs and
  tested revisions; no logs, credentials, raw payloads or private paths.
- For one recent completed run, a maintainer's timed offline result: run ID,
  elapsed seconds, queue, phases or explicitly unavailable detail, and
  outcome. The target is at most 120 seconds.

See the [evidence checklist](quickstart.md#pre-merge-evidence-after-approval).
The isolated local samples in [the ledger](gates.md) are not full per-job
or hosted proof. Do not substitute fixture results, waive missing evidence
or start a live operation to supply it.

## Answered question: analysis pass 9

### Q8: Renewed approval for disabled tools and review timing

[Q8:A by @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7811086344)
approves the offline-only design and tasks at `4cc6dbc2` and explicitly
defers all four design reviews to the deadline below. All pre-merge
proof, independent code and spec reviews, and operational restrictions stand.

**Question:** Do you approve the offline-only spec, plan and tasks at 4cc6dbc2 (T031 first, then T013–T030) and explicitly defer all four Enhanced design reviews until before first activation or any affected live operation, whichever comes first?

Why it matters: approval would start T031, removing live reads and automatic
producer hooks. Neither Q5's conditional answer nor Q6/Q7 granted this approval.

**Recommended:** A. Approve only the revised offline work and defer CI/check policy, Actions security, runner/API cost and affected producer design reviews. Keep all pre-merge evidence and separate operational approvals.

The [revised design and tasks](https://github.com/PerfectThymeTech/allegro/tree/4cc6dbc2cc178e88cc34b0e804807d97b9645db0/specs/226-ci-delivery-latency)
keep all five fixture pushes independently passing and pair each behavior
test with its implementation. The research now distinguishes the historical
empty-list case from today's five mandatory successes. Pass 9 found no
remaining issues. The [owners and follow-ups](gates.md#proposed-review-deferrals)
must complete all four reviews on the resulting revision before the earliest
affected operation. No workflow change, permission, live read, dispatch,
activation, enforcement or merge is included.

| Option | Reply on #236 |
| --- | --- |
| A | `@copilot Q8: A. I approve the offline-only spec, plan and tasks at 4cc6dbc2 (T031 first, then T013–T030) and explicitly defer CI/check policy, Actions security, runner/API cost and affected producer design reviews until before first activation or any affected live operation, whichever comes first.` |
| B | `@copilot Q8: B` with changes or a request to complete independent reviews before approval. |

## Answered questions: analysis pass 8

[Q6: A, Q7: A by @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7810787049)
at `3d217420`: keep fixture checks independently passing, test behavior first
in its implementation push and correct the historical comparison. Reanalyze
and return for approval. No implementation or review deferral authorized.

### Q6: Independently passing test and implementation pushes

**Question:** Should the five early test tasks validate fixtures independently and put each behavior test first in the same push as its implementation? (C1, HIGH)

Why it matters: [tasks](tasks.md) T016/T017/T021/T024/T025 and the
execution order require confirming failure before later pushes add the
cancellation decision (T018), receipt evaluator (T019), classifier (T023),
snapshot validation (T026) and shadow comparison (T027). For example,
T021 cannot exercise `ci_impact.py` before T023. The
[native job](https://github.com/PerfectThymeTech/allegro/blob/66a9afdf6d0c5107ef83c101d983d3bd92ac67f7/.github/workflows/ci.yml#L260) runs
[all tools tests](https://github.com/PerfectThymeTech/allegro/blob/66a9afdf6d0c5107ef83c101d983d3bd92ac67f7/code/tools/scripts/ci.py#L895) at each push.
[One push per task](https://github.com/PerfectThymeTech/allegro/blob/66a9afdf6d0c5107ef83c101d983d3bd92ac67f7/docs/process.md#L189-L207) requires
tests first within the behavior change, not a separate failing push.

**Recommended:** A. Keep every ID, expected result and negative case. Make fixture checks pass on their own, then add the behavior assertions before the code in each paired task.

| Option | Action |
| --- | --- |
| A | Revise the five pairs and execution order as above. Cite the [quickstart](quickstart.md#offline-checks-first) pytest command for each pair and require it to pass at each push. No skips, placeholders or relaxed checks. |
| B | Move each behavior change into its earlier test task after writing its tests, then use the later ID for independent edge-case verification. Update dependencies and parallel markers. |

### Q7: Landed candidate check behavior

**Question:** Should the research distinguish the historical empty-list behavior from the current five-result check? (I4, MEDIUM)

Why it matters: [research](research.md#preserve-job-and-candidate-identity) says an empty list passes
and the native matrix collapses to one result. The
[landed workflow](https://github.com/PerfectThymeTech/allegro/blob/255fbb9ca2e00b1084ec8dda851a1bf254fd0fd2/.github/workflows/ci.yml#L357-L380)
requires exactly five successful results and has a single Ubuntu native
job. A count still cannot establish which job supplied a receipt for a
particular checkout and attempt.

**Recommended:** A. Correct the historical comparison without changing the check, candidate inventory or future receipt requirements.

| Option | Action |
| --- | --- |
| A | Date the matrix and empty-list claims to the [original workflow](https://github.com/PerfectThymeTech/allegro/blob/e0cac8a/.github/workflows/ci.yml); document the current count guard and remaining receipt gap in `research.md`. |
| B | Replace the outdated comparison with only the current five-result guard and the receipt gap. |

## Answered question: clarify round 4

### Q5: Disabled scope and four review deferrals

[A by @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7810292458):
offline only, with approval conditional on unchanged revalidation and no
new findings. Otherwise stop for a new decision before implementation.

**Question:** Do you approve the offline-only scope, design and tasks at 66a9afdf (T031 first, then T013–T030) and explicitly defer all four Enhanced design reviews until before the first activation or affected live operation, whichever comes first?

Why it matters: the draft can still call GitHub and write observer files.
The [revised proposal](https://github.com/PerfectThymeTech/allegro/tree/66a9afdf6d0c5107ef83c101d983d3bd92ac67f7/specs/226-ci-delivery-latency)
removes these paths first, before inventory, replay and shadow work. It
keeps all pre-merge proof, including retained organic history, real isolated
overhead, full checks, upgrade and rollback. It supersedes unanswered Q4.

**Recommended:** A. Approve only the disabled increment and defer the CI/check policy, Actions security, runner/API cost and affected producer design reviews. No live operation is authorized.

The [owners and activation issues](gates.md#proposed-review-deferrals)
remain accountable. No workflow change, permission, live read, dispatch,
activation, enforcement or merge is authorized.

| Option | Reply on #236 |
| --- | --- |
| A | `@copilot Q5: A. I approve the offline-only spec, design and tasks at 66a9afdf (T031 first, then T013–T030) and explicitly defer CI/check policy, Actions security, runner/API cost and affected producer design reviews until before first activation or affected live operation, whichever comes first.` |
| B | `@copilot Q5: B` with changes or require the four independent reviews before approval. |

Under XI, record the human decision and repeat clarification and analysis.
Apply approval only if those checks close against the same proposal without
new findings or material changes. A bare approval does not defer reviews.

## Superseded question: analysis pass 7 (unanswered)

### Q4: Independent review and renewed tools-only approval

**Question:** After independent domain review of 28f2ea0, do you approve the spec, plan and tasks for tools-only implementation in #236?

First link the independent reviews of [28f2ea0](https://github.com/PerfectThymeTech/allegro/commit/28f2ea0eeabb5bca89733fb85302320ba1dad580)
for CI/check policy, Actions security, runner/API cost and affected
producers on #236. Include the reviewed revision,
reviewer and outcome for each domain so they can be recorded in the
[ledger](gates.md). Resolve requested changes before approval. Q3 confirmed
roles only; it did not supply reviews or approval.

| Option | Next step |
| --- | --- |
| A | After the reviews are recorded, comment `@copilot approve` to resume at T013. |
| B | Comment `@copilot Q4: B` with the changes needed before approval. |

Approval covers only inactive tools, offline tests and documentation.
The [five integrations](plan.md#integration-register) require separate
approvals. No workflow edits, permission changes, dispatches, activation
or enforcement are included.

## Answered question: analysis pass 6

### Q3: Dedicated workflow issues and owners

**Question:** Which issue numbers and owners should we link to the five workflow integrations before approval? (U2, HIGH)

Why it matters: Q2 resolved the delivery order. The [integration register](plan.md#integration-register)
defines dependencies and acceptance criteria, but no dedicated issue links
were found under #226 or #232. #232 tracks overall rollout; #238 T024
covers recognition only. Neither supplies the missing workflow assignments.

**Recommended:** Option A — provide the five issue links and confirm the proposed owners so each PR has an accountable reviewer and a place to record evidence.

| Option | Resolution |
| --- | --- |
| A | Link existing or newly filed SDD issues for W1 producers, W2 scheduled reporting, W3 candidate validation, W4 cancellation and W5 shadow. Confirm the register's owners or name replacements. |
| B | Provide a different linked issue and owner mapping that preserves separate workflow approval and all acceptance criteria. |

**Answer:** [@marvinbuss, 2026-12-17](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7801354524)
chose A at `ff5d0cb8`: W1 #263, W2 #266, W3 #262, W4 #264 and W5 #265.
The roles are confirmed, not individual assignments or independent reviews.
Serialize shared CI edits. Keep #236 tools-only and repeat analysis before
independent review and renewed approval. No implementation, workflow edits,
permission changes, dispatches or activation authorized.

## Answered question: analysis pass 5

### Q2: Delivery order for the tools and their workflow integrations

**Question:** Which change should deliver the tools to `main` before the separate workflows use them? (I3, CRITICAL)

Why it matters: [the plan](plan.md#constitution-check) assigns the tools to
#236 but [T013, T014, T018 and T026](tasks.md) require evidence from separate
workflows that call those tools before #236 can finish. Merging the workflows
first would leave them without their scripts. [Principle XIII](../../.specify/memory/constitution.md#xiii-one-issue-one-feature-one-branch-one-pull-request)
requires independently mergeable increments with safe defaults.

**Recommended:** A — land the inactive tools first and keep the integration evidence mandatory in the PRs that can produce it.

| Option | Delivery and evidence |
| --- | --- |
| A | Scope #236 to the tools, offline tests and documentation. Before approval, identify linked integration issues, owners and acceptance criteria in the plan and tasks. Require safe defaults, regression, overhead and full-suite evidence for the tools here. Require workflow-specific receipts, notice round-trip and shadow evidence in the respective dedicated PRs before their merge. Track overall completion separately from the tools increment. |
| B | Keep #236 as the final integration evidence PR for #226. Land the inactive tools in separately approved prerequisite PRs, then the dedicated workflow changes. Reconcile the tool changes already on this branch against those landed revisions before verifying the combined result here. |

**Answer:** [@marvinbuss, 2026-12-17](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7799807813)
chose A at `b8e3020`. Keep the tools inactive; require safe defaults,
regression, overhead and full-suite evidence here. Identify linked workflow
issues, owners and acceptance before approval. Each integration owns its
live evidence; track overall completion separately. Use landed #253 identities;
#238's new approval covers only its T024 producer recognition. Repeat analysis
and require independent domain review and renewed approval. Design only.

## Answered question: implementation round 1

### Q1: Reconcile the approved inventory and workflow ownership

**Question:** Should we revise the #226 design now against [#253](https://github.com/PerfectThymeTech/allegro/pull/253), or wait for its final workflow revision?

**Answer:** [@marvinbuss, 2026-12-17](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7791638437)
chose A at `c8a89d3`: reconcile now, preserving historical inventories.
Apply #253 and #235 independently by landed revision; Windows diagnostics
and #238 profiles are never candidate evidence. Keep all four checks and
shadow-only selection. Return after analysis for independent review and
fresh approval. No implementation, workflow changes, additional permissions,
benchmark dispatch or enforcement authorized.

## Prior implementation approval (superseded for the revised design)

Analysis pass 4 found no unresolved findings or accepted risks. All
16 [requirements checklist](checklists/requirements.md) items pass.

### Q2: Implementation approval

**Question:** Do you approve the spec, plan, and tasks for implementation?

**Answer:** [@marvinbuss, 2026-12-16](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7787889209)
approved the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) at
`ced6128` for implementation.

## Answered question: analysis pass 3

**Answer:** [@marvinbuss, 2026-12-16](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7786846334)
on `3bd9b1d`: Q1: A (I1, carried forward from pass 2). Use a separate
trusted controller and [recheck supersession](contracts/delivery.md#pr-cancellation)
before targeting an older run. Leave ambiguous cases running. This is
a design decision, not implementation approval.

### Q1: Protect the newest ready run

**Question:** Should a separate trusted workflow cancel proven older PR runs, or should overlapping runs finish when safe cancellation cannot be guaranteed? (I1, HIGH, reappeared after remediation)

Why it matters: The [agreed policy](spec.md#full-suite-policy-for-merge-candidates)
requires fresh validation even on the same SHA. The [plan](plan.md#2-candidate-validation-us2)
and T016/T018 require ordering before cancellation but do not identify a
mechanism that can enforce it. [GitHub concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)
can replace a pending run **before** a job checks freshness, in a different
order from the original transitions. Cancelling a specific run instead
requires [`actions: write`](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#permissions),
which neither Foundation CI nor the reporter has.

**Recommended:** Option A: keep both existing permission boundaries and isolate cancellation from PR code. Require proof of ordering before cancelling any run.

| Option | Description |
| --- | --- |
| A | Name a separate trusted default-branch controller in the plan and tasks. Give only it cancellation authority, with no PR checkout or artifact execution. Match provider-confirmed Foundation run IDs to the same PR and ordered revision or ready transitions, recheck before targeting an older run, and leave ambiguous cases running. Require tests for stale, repeated, ambiguous and non-PR events. |
| B | Keep all workflows read-only. Amend FR-009 and T016/T018 to isolate runs and permit older work to finish where safe replacement is not possible, including active same-head drafts. Report the extra runner time. |
| Short | Your own resolution (10 words or fewer). |

Both options require fresh full validation, never reuse draft results,
and protect the newest ready run, other PRs, main and merge groups.

## Answered questions: analysis pass 1

**Answers:** [@marvinbuss, 2026-12-16](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7780326441)
on `2054b8b`: Q1: A, Q2: A, Q3: A, Q4: A, Q5: A.
See [the five integrated decisions](spec.md#clarifications).
No risk acceptance, dispatch or implementation approval.

**[Q1 addendum](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7780424374):**
Five application legs are today's baseline. On integration, require #235's
single candidate-history job under `Project checks`, including on drafts.
Q2–Q5 are unchanged.

### Q1: Which jobs Project checks verifies

**Question:** Should `Project checks` verify the five application jobs while the other required checks continue to block independently? (A1, HIGH)

Why it matters: FR-011 says “any required job,” but [the aggregator](../../.github/workflows/ci.yml) only receives the two native legs, images, Terraform and journey. `SDD gates` can finish independently and does not run on main pushes. Waiting for it everywhere would block valid runs.

**Recommended:** Option A: keep the existing gate boundaries and report the last applicable required result separately.

| Option | Description |
| --- | --- |
| A | Clarify FR-011 and US2 scenario 4 in `spec.md` to cover every mandatory application job and leg. Keep T019's five receipts; T009/T020 verify separate event-specific reporting and independent blocking checks. |
| B | Revise FR-011, `plan.md` and T017–T020 to also require Harness and Dependency review as direct Foundation dependencies of Project. Keep external checks independent and required. |
| Short | Your own resolution (10 words or fewer). |

### Q2: Same-head runs already in progress

**Question:** When a draft becomes ready while its full run is still active on the same commit, should the new ready run replace that work or run alongside it? (I1, HIGH)

Why it matters: FR-009 allows cancellation only for superseded PR revisions. The per-PR group in `plan.md` can also evict work without a SHA change. The fresh ready run itself is mandatory either way.

**Recommended:** Option A: treat each new ready transition as superseding the previous validation for that PR, never as reusing it.

| Option | Description |
| --- | --- |
| A | Define supersession in FR-009 to include a new ready transition. Update the candidate policy and T016/T018 to protect the latest ready run from late, older events and test repeated transitions. |
| B | Preserve concurrent same-head runs. Revise the policy and T016/T018 to isolate them and cancel only work for verifiably older heads, without widening permissions. |
| Short | Your own resolution (10 words or fewer). |

### Q3: Evidence that only exists after rollout

**Question:** How should we separate pre-merge acceptance from observations that require the new workflow on `main` and upstream checkpoint batching? (I2, HIGH)

Why it matters: T015 precedes shadow work but requires 30 comparable runs per class. A draft cannot produce those main runs or demonstrate a [default-branch schedule](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule). T030 also depends on a future upstream rollout. Fixtures cannot count as real measurements.

**Recommended:** Option A: verify the reporting and shadow logic before merge, then track the real thresholds and rollout comparison explicitly under #232.

| Option | Description |
| --- | --- |
| A | Separate release checks from rollout evidence in SC-002, `plan.md`, `quickstart.md` and T015/T026/T029/T030. Require fixture parity, available organic history, overhead and full-suite evidence here. Keep the 30-run threshold for real baselines; require owners to verify weekly execution, cohorts and before/after evidence under #232 before any #241 decision. |
| B | Split delivery as suggested by #232: narrow this PR to measurement and reporting, then plan the remaining candidate and shadow work in a separate issue after baseline and catalog readiness. Retain all mandatory checks and keep enforcement in #241. |
| Short | Your own resolution (10 words or fewer). |

### Q4: Weekly reporting at observed volume

**Question:** How should the weekly report collect complete job and phase details without exhausting the repository's API allowance? (U1, HIGH)

Why it matters: At 416 runs, even one jobs request and two annotation reads per run would take 1,248 requests before pagination and retries. GitHub's [standard Actions allowance](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) is 1,000 requests per repository per hour (higher on Enterprise Cloud). A bounded one-shot reader can repeatedly return incomplete weeks.

**Recommended:** Option A: collect bounded slices in the reporting workflow and combine validated, sanitized observations weekly. Keep Foundation CI and its permissions unchanged.

| Option | Description |
| --- | --- |
| A | Revise `contracts/delivery.md`, `plan.md` and T006/T008–T010/T014 for incremental collection, short-lived reporting-only artifacts, deduplication, late retries, gap recovery and weekly parity under a simulated quota. No extra benchmark or browser runs. |
| B | Keep a single weekly reader. Require a proven request budget and batched retrieval for the observed volume before enabling the schedule; test explicit incomplete results on exhaustion without new credentials. |
| Short | Your own resolution (10 words or fewer). |

### Q5: Work cancelled before telemetry can run

**Question:** What evidence should count for a run cancelled before it can emit a summary, test counts or a draft selection? (A2, MEDIUM)

Why it matters: FR-001, FR-008, FR-016 and SC-001 expect evidence for every run, while the [contract](contracts/delivery.md#optional-producer-data) can recover only provider history when no job starts. Missing data must not look like a pass or a successful prediction.

**Recommended:** Option A: require a history entry for every run and explicitly mark unavailable observations without inventing results.

| Option | Description |
| --- | --- |
| A | Align those requirements and T002/T007/T015/T025 with the edge cases: reconstruct available clocks and outcome, show not-started or interrupted, and exclude unknown comparisons. Require local summaries and selections when the producing steps execute. |
| B | Add a retrospective per-run summary to the read-only reporting surface for every interrupted run, separate from local summaries. Keep unavailable counts and predictions explicit and test this in T006/T010. |
| C | Accept as a known risk with a reason (`accept Q5: <reason>`). |
| Short | Your own resolution (10 words or fewer). |

## Answered questions: clarify round 1

**Answers:** [@marvinbuss, 2026-12-16](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7778232173):
Q1: A, Q2: A, Q3: A, Q4: C, Q5: A. See the [clarified requirements](spec.md#clarifications).
These decisions do not approve implementation or workflow dispatch.

### Q1: Shadow mode or enforcement

**Question:** Should this feature stop at shadow mode for draft pull requests, where the selection is only recorded and the full suite still runs and decides, or should it also enforce the selection on drafts? (FR-016)

Why it matters: Enforcement is the only part that saves draft runner time, but the issue asks to compare selections with full results before enforcing, and an enforced selection that misses a failure weakens feedback.

**Recommended:** Option A: the issue requires a comparison before enforcement, so this feature delivers the evidence; enforcement becomes a separate, reviewed change once the pilot shows no missed failures.

| Option | Description |
| --- | --- |
| A | Shadow mode only. Drafts keep running the full suite; enforcement is a later issue decided on the pilot's evidence |
| B | Shadow mode plus an enforcement switch that is off by default; a maintainer turns it on after the pilot without a code change |
| C | Enforce the selection on drafts now, with the full suite still on ready, merge-queue and `main` runs |
| Short | Provide a different short answer (<=5 words) |

### Q2: Ready for review with an unchanged head

**Question:** When a draft pull request is marked ready for review without a new commit, should Foundation CI always run the complete suite again, or may it reuse an existing complete full-suite pass for the identical head commit? (FR-010)

Why it matters: Always re-running is the simplest way to guarantee that no draft result satisfies a merge gate, but in shadow mode drafts already run the full suite, so a re-run costs one extra complete run per pull request.

**Recommended:** Option A: it gives a single, easily audited rule (every ready event has its own complete run), works the same once drafts are tiered, and the cost is one run per pull request.

| Option | Description |
| --- | --- |
| A | Always run the complete suite on the ready-for-review event, even for an unchanged head |
| B | Reuse a complete, passing, non-draft-tiered full-suite run of the identical head; run the suite only when none exists |
| C | Always run, but cancel the still-running draft run of the same head when the ready run starts |
| Short | Provide a different short answer (<=5 words) |

### Q3: Cancelling superseded main and merge-queue runs

**Question:** Should a newer commit on `main` (or a newer merge-queue group) still cancel the run in progress for the previous one, as it does today for every reference? (FR-009, SC-006)

Why it matters: Today every reference shares one cancel-in-progress group, so a quick second push to `main` leaves the first commit without a complete result, which conflicts with "the complete suite for every push to `main`" and hides which commit broke `main`.

**Recommended:** Option A: `main` results attribute breakages to a commit and are few, so keeping them is worth the minutes; pull request revisions stay cancellable because the newer head supersedes them.

| Option | Description |
| --- | --- |
| A | Never cancel `main` and merge-queue runs; keep cancelling superseded pull request runs |
| B | Keep today's behaviour for every event; the report shows cancelled `main` time separately |
| C | Never cancel `main` runs; keep cancelling superseded merge-queue groups and pull request runs |
| Short | Provide a different short answer (<=5 words) |

### Q4: How the delivery report reaches maintainers

**Question:** How should maintainers get the delivery report: by running an on-demand command over a chosen period, from a scheduled workflow that publishes it, or both? (FR-008)

Why it matters: It decides whether the baseline accumulates without anyone acting, how long timing records must be retained, and whether a new workflow with read access to the run history is added.

**Recommended:** Option A: an on-demand command plus a per-run summary on each Foundation CI run adds no new scheduled workflow or stored data, and the run history already keeps the job timings it needs.

| Option | Description |
| --- | --- |
| A | On-demand maintainer command over a period, plus a short timing summary on every Foundation CI run |
| B | Scheduled weekly workflow that publishes the report (for example as a run summary and artifact), plus the per-run summary |
| C | Both A and B |
| Short | Provide a different short answer (<=5 words) |

### Q5: What the report shows at a glance

**Question:** Which structure should the delivery report and its documentation follow so that a reader sees where the time goes at a glance?

Why it matters: The report and the updated testing documentation (with a Mermaid diagram) are this feature's visual output, and their layout decides which question a maintainer answers first: queueing versus execution, or which phase is slow.

**Recommended:** Option A: it answers the issue's first question (queue versus execution per event class) on top, then drills into phases and the shadow comparison, and the diagram shows where each measured interval starts and ends.

| Option | Description |
| --- | --- |
| A | Top: one table per event class (pull request, merge queue, `main`) with median and p95 queue time, execution time, time to last required result, runner minutes and cancelled share. Then a phase table per job, then the shadow-selection comparison. Docs add a Mermaid timeline from run creation through queue, phases and `Project checks` |
| B | One flat table per run (newest first) with every field, followed by the aggregates; no diagram |
| C | Aggregates by job first (each job's queue, phases and minutes across all events), then per event class; Docs add a flowchart of jobs and their dependencies |
| Short | Provide a different short answer (<=5 words) |
