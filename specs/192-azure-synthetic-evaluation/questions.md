---
feature: 192-azure-synthetic-evaluation
gate: analyze
round: 1
status: open
---

# Open questions: analysis pass 1

Review [the plan](plan.md), [contract](contracts/evaluation.md) and
[tasks](tasks.md) at `849fe25`. Answer on [PR #193](https://github.com/PerfectThymeTech/allegro/pull/193)
in one comment: `@copilot Q1: …, Q2: …, Q3: …, Q4: …`.
All four findings require resolution. Answers guide revisions and a new
analysis pass, not implementation approval or permission to deploy.

## Q1: Prevent execution overrides

**Question:** May GitHub invoke a fixed Azure start operation instead of holding direct job-start permission? (I1, HIGH)

Why it matters: FR-014 limits the federated identity to one job, but even
on that one job [Azure's start API](research.md#4-authorize-only-a-fixed-start)
allows replacement of the reviewed template. FR-016 requires prevention,
not detection after launch. T014 and T023 depend on this boundary.

**Recommended:** Option A: split start authority so the GitHub identity cannot submit a replacement template.

| Option | Description |
| --- | --- |
| A | Amend FR-014 and the run contract: GitHub invokes one fixed, no-input ARM trigger and reads/stops only that job. Only its Azure mediator can start the job. Require proof of no alternate invocation, replay or overrides, and unique correlation before activation. |
| B | Keep the literal one-job permission scope and replan around a different workload with a demonstrably non-overridable ARM start. Do not grant direct Container Apps Job start. |
| Short | Another preventive design (10 words or fewer). |

## Q2: Enforce the deadline without GitHub

**Question:** How should Azure enforce 30 minutes from the start request even if the runner disappears? (U1, HIGH)

Why it matters: the [run contract](contracts/evaluation.md#run-control) starts
the clock at the request. A replica timeout alone does not account for
startup delay. The proposed start identity cannot stop overdue work.
T013–T014 and T024 need a testable deadline independent of runner cleanup.

**Recommended:** Option A: enforce an absolute deadline in Azure as well as the replica limit.

| Option | Description |
| --- | --- |
| A | Extend the fixed Azure controller's role to stop only this job's execution. Budget startup and shutdown within 1,800 seconds, refuse late work, stop before the deadline and block admission on uncertain termination. Add delayed-start and runner-loss tests to the contract and tasks. |
| B | Require a workload with a native whole-execution deadline including startup; revise the compute choice and tests before implementation. |
| Short | Another independent time bound (10 words or fewer). |

## Q3: Deliver the protected workflow

**Question:** Which dedicated shared-assets PR will supply the protected workflow and checks required by T025? (C1, HIGH)

Why it matters: Principle XIII reserves `.github/` for its own PR. T025
verifies the caller but does not deliver it. FR-001, FR-014 and FR-017
cannot be demonstrated with only local helpers.

**Recommended:** Option A: track a separate workflow prerequisite, merged disabled before T025.

| Option | Description |
| --- | --- |
| A | Assign a dedicated workflow issue/PR for dispatch, publication, protected environments, Terraform integration and CI. Require its link in the dependency list and block T025 until merged. Fail closed if trusted main helpers are absent. |
| B | Identify an existing dedicated workflow PR and bind T025 to verification of its merged contract instead. |
| Short | Another compliant delivery sequence (10 words or fewer). |

## Q4: Own the live proof and handoff

**Question:** Who will record the live acceptance evidence and post-merge #183 handoff that offline tasks cannot supply? (C2, HIGH)

Why it matters: T029–T030 test the procedure, not hosted reachability, a real
deployment, network refusal, or a passing smoke run. Main-only delivery and
the merged reference in SC-008 require follow-up. No provisioning is authorized.

**Recommended:** Option A: assign explicit post-merge qualification to the platform owner and handoff to #183's maintainer.

| Option | Description |
| --- | --- |
| A | Add a linked, independently tracked qualification step to the spec and tasks. Require explicit separate authorization, FR-004/005, hosted proof, private and external checks, smoke and cancellation evidence. #183 records the merged references and proof before any T033 unblock. |
| B | Split live acceptance into a dedicated gated follow-up feature with an explicit dependency from #183, preserving every live success criterion and blocking T033 until verified. |
| Short | Another accountable verification path (10 words or fewer). |

## Clarify round 2: answered

[Round 2 answers on PR #193](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7727891449)
on `0b6bd73`: Q1 A, Q2 A, Q3 A. See the [specification](spec.md#clarifications).
The maintainer retains model selection and approval. These answers do not
authorize implementation or deployment. T033 remains blocked pending verification.

### Prior Q1: Evidence freshness

**Question:** When should a dated evidence item become too old to use for a plan or apply? (FR-004, SC-002)

Why it matters: a record can be current when the plan is reviewed but stale
by the time the platform owner confirms it.

**Answer:** A. Recheck at plan and apply. Changes to capacity, terms or
workload assumptions require new evidence and sizing even within the window.

| Option | Description |
| --- | --- |
| A | Reject evidence older than 30 days or past its stated expiry, whichever comes first. |
| B | Require a platform-owner expiry date per item and use it instead of a fixed maximum age. |

### Prior Q2: Reporting outside Sweden Central

**Question:** Which content-free results may the hosted workflow record in GitHub outside Sweden Central? (FR-009, FR-021)

Why it matters: the spec keeps results and logs in the region but also asks
the hosted workflow to report the outcome and counts.

**Answer:** A. Only the FR-021 summary may appear on GitHub. The execution
reference must be non-sensitive. Underlying results and Azure logs stay in
Sweden Central.

| Option | Description |
| --- | --- |
| A | Allow only status, SHA, image digest, model version, execution reference and aggregate counts on GitHub. Keep underlying results and Azure logs regional. |
| B | Allow only status and a non-sensitive execution reference on GitHub. Keep the full content-free report, including counts, in Sweden Central. |

Neither option permits sample content in reports or logs or expands where
evaluation data may be processed.

### Prior Q3: Runbook diagrams

**Question:** How should the runbook arrange the diagrams so readers can see at a glance who deploys, who starts the job and where private calls happen? (FR-023)

Why it matters: operators must distinguish the hosted runner's control
actions from the Azure job's private model and Language requests.

**Answer:** A. Show the deployment and private data paths first, then the
sequence from review to reporting.

| Option | Description |
| --- | --- |
| A | Start with a left-to-right GitHub → Azure control plane → private workload map showing deployment and data paths. Follow with a top-to-bottom sequence from review through start, observation and reporting. |
| B | Use two side-by-side sequences, one for deployment and one for evaluation. Align the GitHub, Azure control and private workload columns to show which actions and data cross each boundary. |

## Round 1: answered

[Original questions](https://github.com/PerfectThymeTech/allegro/blob/4d93baea0396ded5e2be84ba75a821ca43f4d876/specs/192-azure-synthetic-evaluation/questions.md)
· [Answers](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7719184202)
on `18b64ae`: Q1 A, Q2 C, Q3 A, Q4 A, Q5 A. See the
[specification](spec.md#clarifications). No implementation or deployment
approval was granted. T033 remains blocked.
